import os
import logging
from datetime import datetime, timezone
from typing import Any, Generator, Optional

import psycopg2
from psycopg2.extras import Json, RealDictCursor

logger = logging.getLogger("gsp.db")

MAX_PAGE_SIZE = 500
EXPORT_BATCH_SIZE = 1000
AUDIT_ACTOR_WORKER = "MQTT_WORKER"

TELEMETRY_COLUMNS = """
    log_id,
    device_id,
    seq_no,
    ts_rtc,
    EXTRACT(EPOCH FROM ts_rtc)::BIGINT AS ts_epoch,
    received_at,
    is_backfill,
    temp_c::FLOAT8 AS temp_c,
    hum_pct::FLOAT8 AS hum_pct,
    bat_v::FLOAT8 AS bat_v,
    alert_code,
    sha256_hash,
    ecdsa_sig,
    sig_verified
"""

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://gsp_user:gsp_pass@timescaledb:5432/gsp_coldchain",
)


def get_connection():
    """Khởi tạo kết nối tới PostgreSQL / TimescaleDB với RealDictCursor."""
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)


def parse_timestamp(ts_val: int | float | str | datetime) -> datetime:
    """
    Chuyển đổi Unix timestamp (giây) hoặc chuỗi ISO-8601 sang đối tượng datetime chuẩn UTC.
    Chuỗi không ghi múi giờ được hiểu là UTC. Ném ValueError nếu không đọc được.
    """
    try:
        return _to_utc_datetime(ts_val)
    except (OverflowError, OSError) as exc:
        raise ValueError(f"Mốc thời gian nằm ngoài phạm vi cho phép: {ts_val}") from exc


def _to_utc_datetime(ts_val: int | float | str | datetime) -> datetime:
    if isinstance(ts_val, datetime):
        return ts_val.astimezone(timezone.utc)
    if isinstance(ts_val, (int, float)):
        return datetime.fromtimestamp(float(ts_val), tz=timezone.utc)
    if isinstance(ts_val, str):
        ts_str = ts_val.strip()
        if ts_str.isdigit():
            return datetime.fromtimestamp(float(ts_str), tz=timezone.utc)
        try:
            return datetime.fromtimestamp(float(ts_str), tz=timezone.utc)
        except ValueError:
            if ts_str.endswith("Z"):
                ts_str = ts_str[:-1] + "+00:00"
            dt = datetime.fromisoformat(ts_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
    raise ValueError(f"Định dạng thời gian không hợp lệ: {ts_val}")


def _insert_audit(
    cur,
    event_type: str,
    actor: str,
    device_id: str,
    description: str,
    metadata: dict[str, Any],
) -> None:
    """Ghi một dòng audit_logs trong transaction đang mở của cur."""
    cur.execute(
        """
        INSERT INTO audit_logs (event_type, actor, device_id, description, metadata)
        VALUES (%s, %s, %s, %s, %s);
        """,
        (event_type, actor, device_id, description, Json(metadata)),
    )


def insert_audit_log(event_type: str, device_id: str, description: str, metadata: dict[str, Any]) -> None:
    """Ghi sự kiện do MQTT Worker phát hiện. Lỗi CSDL chỉ ghi log để không chặn luồng cảnh báo."""
    conn = None
    try:
        conn = get_connection()
        with conn:
            with conn.cursor() as cur:
                _insert_audit(cur, event_type, AUDIT_ACTOR_WORKER, device_id, description, metadata)
    except Exception as exc:
        logger.error("Lỗi khi ghi audit_logs (%s, thiết bị %s): %s", event_type, device_id, exc)
    finally:
        if conn is not None:
            conn.close()


def get_device_public_key(device_id: str) -> Optional[str]:
    """Lấy public key ECDSA của thiết bị; trả về None nếu thiết bị không tồn tại."""
    conn = None
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT ecdsa_pub_key FROM devices WHERE device_id = %s;", (device_id,))
            row = cur.fetchone()
            return str(row["ecdsa_pub_key"]) if row else None
    finally:
        if conn is not None:
            conn.close()


def replace_device_public_key(device_id: str, new_pem: str, expected_pem: str) -> bool:
    """
    Đổi public key và ghi vết vào audit_logs trong cùng một transaction.
    Trả về False nếu khóa hiện tại không còn là expected_pem.
    """
    conn = None
    try:
        conn = get_connection()
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE devices SET ecdsa_pub_key = %s WHERE device_id = %s AND ecdsa_pub_key = %s;",
                    (new_pem, device_id, expected_pem),
                )
                if cur.rowcount != 1:
                    return False
                _insert_audit(
                    cur,
                    "DEVICE_KEY_REGISTERED",
                    "REGISTER_KEY_CLI",
                    device_id,
                    "Dang ky public key ECDSA secp256r1 cho thiet bi",
                    {"old_key": expected_pem, "new_key": new_pem},
                )
                return True
    finally:
        if conn is not None:
            conn.close()


def insert_telemetry(record: dict[str, Any]) -> bool:
    """
    Chèn bản ghi đo vi khí hậu vào Hypertable telemetry_logs (chỉ ghi thêm - Append-Only).
    Chống trùng lặp bản ghi đẩy bù (Auto-Sync) bằng ON CONFLICT (device_id, ts_rtc) DO NOTHING.
    Đồng thời cập nhật trạng thái trực tuyến và thời điểm xuất hiện gần nhất của thiết bị.
    Trả về True nếu bản ghi mới được chèn, False nếu bản ghi bị trùng lặp.
    """
    ts_utc = parse_timestamp(record["ts_rtc"])
    device_id = str(record["device_id"])

    insert_sql = """
        INSERT INTO telemetry_logs (
            device_id,
            seq_no,
            ts_rtc,
            is_backfill,
            temp_c,
            hum_pct,
            bat_v,
            alert_code,
            sha256_hash,
            ecdsa_sig,
            sig_verified
        ) VALUES (
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s
        )
        ON CONFLICT (device_id, ts_rtc) DO NOTHING
        RETURNING log_id;
    """

    update_device_sql = """
        UPDATE devices
        SET last_seen_at = NOW(),
            is_online = TRUE
        WHERE device_id = %s;
    """

    conn = None
    try:
        conn = get_connection()
        with conn:
            with conn.cursor() as cur:
                cur.execute(update_device_sql, (device_id,))
                cur.execute(
                    insert_sql,
                    (
                        device_id,
                        int(record["seq_no"]),
                        ts_utc,
                        bool(record.get("is_backfill", False)),
                        round(float(record["temp_c"]), 2),
                        round(float(record["hum_pct"]), 2),
                        round(float(record["bat_v"]), 2),
                        int(record.get("alert_code", 0)),
                        str(record["sha256_hash"]),
                        str(record["ecdsa_sig"]),
                        bool(record["sig_verified"]),
                    ),
                )
                inserted_row = cur.fetchone()
                return inserted_row is not None
    except Exception as exc:
        logger.error("Lỗi khi chèn bản ghi telemetry cho thiết bị %s: %s", device_id, exc)
        raise
    finally:
        if conn is not None:
            conn.close()


def is_telemetry_stored(record: dict[str, Any]) -> bool:
    """
    Kiểm tra bản ghi giống hệt đã nằm trong CSDL hay chưa. Phân biệt bản tin QoS 1 bị giao lặp
    với gói tin giả dùng lại (device_id, ts_rtc) của một bản ghi thật.
    """
    sql = """
        SELECT 1 FROM telemetry_logs
        WHERE device_id = %(device_id)s
          AND ts_rtc = %(ts_rtc)s
          AND seq_no = %(seq_no)s
          AND temp_c = %(temp_c)s::NUMERIC(5,2)
          AND hum_pct = %(hum_pct)s::NUMERIC(5,2)
          AND alert_code = %(alert_code)s
          AND sha256_hash = %(sha256_hash)s
          AND ecdsa_sig = %(ecdsa_sig)s;
    """
    conn = None
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(sql, {**record, "ts_rtc": parse_timestamp(record["ts_rtc"])})
            return cur.fetchone() is not None
    finally:
        if conn is not None:
            conn.close()


def insert_alert(alert_record: dict[str, Any]) -> Optional[int]:
    """
    Lưu bản ghi cảnh báo khẩn cấp khi thiết bị phát hiện vượt ngưỡng GSP.
    MQTT QoS 1 có thể giao lặp một bản tin, nên cảnh báo trùng (device_id, seq_no, ts_rtc) bị bỏ qua.
    Cảnh báo mới được ghi vào audit_logs trong cùng transaction.
    Trả về None nếu trùng lặp; ném ngoại lệ psycopg2 nếu không lưu được.
    """
    ts_utc = parse_timestamp(alert_record["ts_rtc"])
    sql = """
        INSERT INTO alerts (
            device_id,
            seq_no,
            alert_code,
            severity,
            temp_c,
            hum_pct,
            message,
            ts_rtc
        )
        SELECT %(device_id)s, %(seq_no)s, %(alert_code)s, %(severity)s,
               %(temp_c)s, %(hum_pct)s, %(message)s, %(ts_rtc)s
        WHERE NOT EXISTS (
            SELECT 1 FROM alerts
            WHERE device_id = %(device_id)s AND ts_rtc = %(ts_rtc)s AND seq_no = %(seq_no)s
        )
        RETURNING alert_id;
    """
    params = {
        "device_id": str(alert_record["device_id"]),
        "seq_no": int(alert_record.get("seq_no", 0)),
        "alert_code": int(alert_record.get("alert_code", 1)),
        "severity": str(alert_record.get("severity", "CRITICAL")),
        "temp_c": round(float(alert_record.get("temp_c", 0.0)), 2),
        "hum_pct": round(float(alert_record.get("hum_pct", 0.0)), 2),
        "message": str(alert_record.get("message", "Vi phạm ngưỡng nhiệt độ bảo quản GSP")),
        "ts_rtc": ts_utc,
    }
    conn = None
    try:
        conn = get_connection()
        with conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                row = cur.fetchone()
                if row is None:
                    return None
                alert_id = int(row["alert_id"])
                _insert_audit(
                    cur,
                    "THRESHOLD_VIOLATION",
                    AUDIT_ACTOR_WORKER,
                    params["device_id"],
                    f"Nhiet do {params['temp_c']:.2f}C vi pham nguong bao quan GSP",
                    {
                        "alert_id": alert_id,
                        "seq_no": params["seq_no"],
                        "alert_code": params["alert_code"],
                        "temp_c": params["temp_c"],
                        "hum_pct": params["hum_pct"],
                        "ts_rtc": ts_utc.isoformat(),
                    },
                )
                return alert_id
    finally:
        if conn is not None:
            conn.close()


def update_device_status(device_id: str, is_online: bool) -> None:
    """
    Cập nhật trạng thái kết nối của thiết bị khi nhận bản tin status {"state": "ONLINE"}
    hoặc bản tin Di chúc LWT {"state": "OFFLINE"}.

    Bản tin status có cờ retain nên Broker gửi lại mỗi khi Backend kết nối; audit_logs chỉ thêm dòng
    khi trạng thái khác với sự kiện kết nối gần nhất. Không so với devices.is_online vì cột này
    còn bị insert_telemetry cập nhật.
    """
    event_type = "DEVICE_ONLINE" if is_online else "DEVICE_OFFLINE"
    sql = """
        UPDATE devices
        SET is_online = %s,
            last_seen_at = CASE WHEN %s = TRUE THEN NOW() ELSE last_seen_at END
        WHERE device_id = %s;
    """
    conn = None
    try:
        conn = get_connection()
        with conn:
            with conn.cursor() as cur:
                cur.execute(sql, (is_online, is_online, device_id))
                if cur.rowcount != 1:
                    logger.warning("Bỏ qua trạng thái của thiết bị chưa khai báo: %s", device_id)
                    return
                cur.execute(
                    """
                    SELECT event_type FROM audit_logs
                    WHERE device_id = %s AND event_type IN ('DEVICE_ONLINE', 'DEVICE_OFFLINE')
                    ORDER BY audit_id DESC
                    LIMIT 1;
                    """,
                    (device_id,),
                )
                last_event = cur.fetchone()
                if last_event is None or last_event["event_type"] != event_type:
                    state = "ONLINE" if is_online else "OFFLINE"
                    _insert_audit(
                        cur,
                        event_type,
                        AUDIT_ACTOR_WORKER,
                        device_id,
                        f"Thiet bi chuyen trang thai {state}",
                        {"state": state},
                    )
    except Exception as exc:
        logger.error("Lỗi khi cập nhật trạng thái thiết bị %s: %s", device_id, exc)
    finally:
        if conn is not None:
            conn.close()


def record_sensor_state(device_id: str, sensor_ok: bool) -> bool:
    """
    Ghi SENSOR_FAULT hoặc SENSOR_RECOVERED vào audit_logs khi trạng thái cảm biến thay đổi.
    Bản tin status có cờ retain nên cùng một trạng thái có thể đến nhiều lần.
    Trả về True nếu là thay đổi mới; cảm biến bình thường ngay từ đầu không phải là thay đổi.
    """
    event_type = "SENSOR_RECOVERED" if sensor_ok else "SENSOR_FAULT"
    conn = None
    try:
        conn = get_connection()
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT (
                        SELECT event_type FROM audit_logs
                        WHERE device_id = d.device_id AND event_type IN ('SENSOR_FAULT', 'SENSOR_RECOVERED')
                        ORDER BY audit_id DESC
                        LIMIT 1
                    ) AS last_event
                    FROM devices d
                    WHERE d.device_id = %s;
                    """,
                    (device_id,),
                )
                row = cur.fetchone()
                if row is None:
                    logger.warning("Bỏ qua trạng thái cảm biến của thiết bị chưa khai báo: %s", device_id)
                    return False
                if (row["last_event"] or "SENSOR_RECOVERED") == event_type:
                    return False
                description = "Cam bien hoat dong tro lai" if sensor_ok else "Cam bien mat tin hieu, ngung ghi so do"
                _insert_audit(
                    cur, event_type, AUDIT_ACTOR_WORKER, device_id, description, {"sensor_ok": sensor_ok}
                )
                return True
    finally:
        if conn is not None:
            conn.close()


def get_devices() -> list[dict[str, Any]]:
    """
    Lấy danh sách toàn bộ thiết bị từ bảng devices kèm theo thông số đo mới nhất
    (nhiệt độ, độ ẩm, điện áp pin, mã cảnh báo, trạng thái chữ ký số) bằng LEFT JOIN LATERAL.
    """
    sql = """
        SELECT
            d.device_id,
            d.device_name,
            d.storage_type,
            d.temp_min_c::FLOAT8 AS temp_min_c,
            d.temp_max_c::FLOAT8 AS temp_max_c,
            d.fw_version,
            d.is_online,
            d.last_seen_at,
            d.created_at,
            t.seq_no AS latest_seq_no,
            t.ts_rtc AS latest_ts_rtc,
            t.temp_c::FLOAT8 AS temp_c,
            t.hum_pct::FLOAT8 AS hum_pct,
            t.bat_v::FLOAT8 AS bat_v,
            t.alert_code,
            t.is_backfill,
            t.sig_verified,
            COALESCE(s.event_type <> 'SENSOR_FAULT', TRUE) AS sensor_ok,
            s.created_at AS sensor_changed_at
        FROM devices d
        LEFT JOIN LATERAL (
            SELECT
                seq_no,
                ts_rtc,
                temp_c,
                hum_pct,
                bat_v,
                alert_code,
                is_backfill,
                sig_verified
            FROM telemetry_logs tl
            WHERE tl.device_id = d.device_id
            ORDER BY tl.ts_rtc DESC
            LIMIT 1
        ) t ON TRUE
        LEFT JOIN LATERAL (
            SELECT event_type, created_at
            FROM audit_logs a
            WHERE a.device_id = d.device_id AND a.event_type IN ('SENSOR_FAULT', 'SENSOR_RECOVERED')
            ORDER BY a.audit_id DESC
            LIMIT 1
        ) s ON TRUE
        ORDER BY d.device_id ASC;
    """
    conn = None
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
            return [dict(r) for r in rows]
    finally:
        if conn is not None:
            conn.close()


def _telemetry_filter(
    device_id: str,
    from_ts: Optional[datetime],
    to_ts: Optional[datetime],
    cursor_ts: Optional[datetime] = None,
) -> tuple[str, list[Any]]:
    """Dựng mệnh đề WHERE và tham số; from_ts và to_ts tính cả hai đầu mút."""
    conditions = [
        ("device_id = %s", device_id),
        ("ts_rtc >= %s", from_ts),
        ("ts_rtc <= %s", to_ts),
        ("ts_rtc < %s", cursor_ts),
    ]
    active = [(clause, value) for clause, value in conditions if value is not None]
    return " AND ".join(clause for clause, _ in active), [value for _, value in active]


def get_device_telemetry(
    device_id: str,
    limit: int = 50,
    cursor_ts: Optional[datetime] = None,
    from_ts: Optional[datetime] = None,
    to_ts: Optional[datetime] = None,
) -> tuple[list[dict[str, Any]], bool]:
    """
    Lấy một trang lịch sử đo, sắp xếp từ mới nhất về cũ nhất (ts_rtc DESC).
    Trả về (danh sách bản ghi, còn trang cũ hơn hay không).
    """
    safe_limit = max(1, min(int(limit), MAX_PAGE_SIZE))
    where, params = _telemetry_filter(device_id, from_ts, to_ts, cursor_ts)
    sql = f"SELECT {TELEMETRY_COLUMNS} FROM telemetry_logs WHERE {where} ORDER BY ts_rtc DESC LIMIT %s;"
    conn = None
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            # Đọc dư một dòng để biết còn trang sau hay không.
            cur.execute(sql, (*params, safe_limit + 1))
            rows = [dict(r) for r in cur.fetchall()]
            return rows[:safe_limit], len(rows) > safe_limit
    finally:
        if conn is not None:
            conn.close()


def iter_device_telemetry(
    device_id: str,
    from_ts: Optional[datetime] = None,
    to_ts: Optional[datetime] = None,
) -> Generator[dict[str, Any], None, None]:
    """
    Duyệt toàn bộ bản ghi trong khoảng thời gian, cũ nhất trước, không nạp hết vào RAM.
    Bên gọi phải duyệt hết hoặc gọi close() để đóng kết nối CSDL.
    """
    where, params = _telemetry_filter(device_id, from_ts, to_ts)
    sql = f"SELECT {TELEMETRY_COLUMNS} FROM telemetry_logs WHERE {where} ORDER BY ts_rtc ASC;"
    conn = get_connection()
    try:
        with conn.cursor(name="telemetry_export") as cur:
            cur.itersize = EXPORT_BATCH_SIZE
            cur.execute(sql, params)
            for row in cur:
                yield dict(row)
    finally:
        conn.close()


def verify_device_chain(device_id: str) -> dict[str, Any]:
    """
    Thống kê và kiểm tra tính toàn vẹn chuỗi bản ghi của thiết bị:
    Tổng số bản ghi hợp lệ (sig_verified = TRUE) và bị giả mạo/sai lệch (sig_verified = FALSE).
    """
    sql = """
        SELECT
            COUNT(*)::BIGINT AS total_records,
            COUNT(*) FILTER (WHERE sig_verified = TRUE)::BIGINT AS valid_records,
            COUNT(*) FILTER (WHERE sig_verified = FALSE)::BIGINT AS tampered_records,
            COUNT(*) FILTER (WHERE is_backfill = TRUE)::BIGINT AS backfill_records,
            MIN(ts_rtc) AS first_record_at,
            MAX(ts_rtc) AS last_record_at
        FROM telemetry_logs
        WHERE device_id = %s;
    """
    conn = None
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(sql, (device_id,))
            stats = dict(cur.fetchone() or {})
            tampered_count = int(stats.get("tampered_records", 0))
            total_count = int(stats.get("total_records", 0))
            return {
                "device_id": device_id,
                "total_records": total_count,
                "valid_records": int(stats.get("valid_records", 0)),
                "tampered_records": tampered_count,
                "backfill_records": int(stats.get("backfill_records", 0)),
                "chain_intact": (tampered_count == 0),
                "gsp_compliance_status": "VERIFIED" if tampered_count == 0 else "COMPROMISED",
                "first_record_at": stats.get("first_record_at"),
                "last_record_at": stats.get("last_record_at"),
            }
    finally:
        if conn is not None:
            conn.close()

"""
Tìm bản ghi bị thiếu dựa trên seq_no.

Thiết bị tăng seq_no đúng 1 đơn vị cho mỗi lần đo và ký số này cùng số đo, nên xóa một dòng trên
thẻ nhớ sẽ để lại một số bị nhảy, còn đánh số lại thì làm hỏng chữ ký.
"""

from datetime import datetime
from typing import Any, Optional

from app.db import get_connection, verify_device_chain

MAX_GAPS_RETURNED = 100
# Khi có mạng lại, bản ghi trực tiếp đến trước dữ liệu tồn trên thẻ. Chỉ kết luận là thiếu khi
# hai đầu khoảng trống đã đứng yên đủ lâu.
SETTLE_SECONDS = 30

# Chỉ bản ghi đã xác thực mới làm mốc hai đầu: seq_no trong gói tin giả không đáng tin.
# Thiết bị ghi tối đa một bản ghi mỗi giây, nên số nhảy nhanh hơn thời gian trôi là do đổi nguồn
# dữ liệu (ví dụ chuyển từ Simulator sang mạch thật), không phải mất bản ghi.
# Đổi nguồn sau một thời gian dài nghỉ thì không còn dấu hiệu đó, nhưng luôn kèm một lần đăng ký khóa.
# Số đã có trong CSDL gần đó (bản ghi TAMPERED hoặc lệch thứ tự thời gian) không tính là thiếu.
_GAPS_SQL = """
    WITH ordered AS (
        SELECT seq_no, ts_rtc, received_at,
               LAG(seq_no) OVER by_time AS prev_seq,
               LAG(ts_rtc) OVER by_time AS prev_ts,
               LAG(received_at) OVER by_time AS prev_received_at
        FROM telemetry_logs
        WHERE device_id = %(device_id)s
          AND sig_verified
          AND (%(from_ts)s::TIMESTAMPTZ IS NULL OR ts_rtc >= COALESCE(
              -- Lấy thêm bản ghi ngay trước mốc đầu để không bỏ sót khoảng trống vắt qua mốc này.
              (SELECT MAX(b.ts_rtc) FROM telemetry_logs b
               WHERE b.device_id = %(device_id)s AND b.sig_verified AND b.ts_rtc < %(from_ts)s),
              %(from_ts)s))
          AND (%(to_ts)s::TIMESTAMPTZ IS NULL OR ts_rtc <= %(to_ts)s)
        WINDOW by_time AS (ORDER BY ts_rtc)
    ),
    gaps AS (
        SELECT o.prev_seq + 1 AS first_seq,
               o.seq_no - 1 AS last_seq,
               o.seq_no - o.prev_seq - 1 - present.total AS missing_count,
               o.prev_ts AS after_ts,
               o.ts_rtc AS before_ts,
               GREATEST(o.received_at, o.prev_received_at)
                   <= NOW() - make_interval(secs => %(settle_seconds)s) AS is_settled
        FROM ordered o
        CROSS JOIN LATERAL (
            SELECT COUNT(DISTINCT p.seq_no) AS total
            FROM telemetry_logs p
            WHERE p.device_id = %(device_id)s
              AND p.seq_no > o.prev_seq AND p.seq_no < o.seq_no
              AND p.ts_rtc BETWEEN o.prev_ts - INTERVAL '1 hour' AND o.ts_rtc + INTERVAL '1 hour'
        ) present
        WHERE o.seq_no > o.prev_seq + 1
          AND o.seq_no - o.prev_seq <= EXTRACT(EPOCH FROM o.ts_rtc - o.prev_ts)
          AND NOT EXISTS (
              SELECT 1 FROM audit_logs a
              WHERE a.device_id = %(device_id)s
                AND a.event_type = 'DEVICE_KEY_REGISTERED'
                AND a.created_at BETWEEN o.prev_received_at AND o.received_at
          )
    )
    SELECT *,
           COUNT(*) FILTER (WHERE is_settled) OVER () AS gap_count,
           (COALESCE(SUM(missing_count) FILTER (WHERE is_settled) OVER (), 0))::BIGINT AS missing_records,
           (COALESCE(SUM(missing_count) FILTER (WHERE NOT is_settled) OVER (), 0))::BIGINT AS pending_records
    FROM gaps
    WHERE missing_count > 0
    ORDER BY before_ts DESC
    LIMIT %(limit)s;
"""

_TOTAL_COLUMNS = ("gap_count", "missing_records", "pending_records")


def find_sequence_gaps(
    device_id: str,
    from_ts: Optional[datetime] = None,
    to_ts: Optional[datetime] = None,
) -> dict[str, Any]:
    """
    Các khoảng seq_no bị thiếu, mới nhất trước, tối đa MAX_GAPS_RETURNED khoảng; các tổng tính trên
    mọi khoảng. missing_records chỉ gồm khoảng đã ổn định, phần còn chờ đẩy bù nằm ở pending_records.
    """
    params = {
        "device_id": device_id,
        "from_ts": from_ts,
        "to_ts": to_ts,
        "settle_seconds": SETTLE_SECONDS,
        "limit": MAX_GAPS_RETURNED,
    }
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(_GAPS_SQL, params)
            rows = [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()
    totals = {name: rows[0][name] if rows else 0 for name in _TOTAL_COLUMNS}
    items = [{key: value for key, value in row.items() if key not in _TOTAL_COLUMNS} for row in rows]
    return {"device_id": device_id, **totals, "items": items}


def audit_device_chain(device_id: str) -> dict[str, Any]:
    """Kết quả kiểm toán đầy đủ: chữ ký của từng bản ghi và tính liên tục của seq_no."""
    chain = verify_device_chain(device_id)
    gaps = find_sequence_gaps(device_id)
    status = chain["gsp_compliance_status"]
    if gaps["missing_records"] and status == "VERIFIED":
        status = "INCOMPLETE"
    return {
        **chain,
        "gap_count": gaps["gap_count"],
        "missing_records": gaps["missing_records"],
        "chain_intact": chain["chain_intact"] and not gaps["missing_records"],
        "gsp_compliance_status": status,
    }

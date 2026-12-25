"""Truy vấn chỉ đọc phục vụ các lệnh tra cứu trên Telegram."""

from datetime import datetime
from typing import Any, Optional

from app.db import get_connection


def _fetch_all(sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def get_recent_alerts(limit: int) -> list[dict[str, Any]]:
    """Các vi phạm nhiệt độ gần nhất của mọi thiết bị, mới nhất trước."""
    return _fetch_all(
        """
        SELECT device_id, alert_code, temp_c::FLOAT8 AS temp_c, ts_rtc
        FROM alerts
        ORDER BY ts_rtc DESC, alert_id DESC
        LIMIT %(limit)s;
        """,
        {"limit": limit},
    )


def get_temperature_summary(from_ts: datetime, to_ts: datetime) -> list[dict[str, Any]]:
    """
    Thống kê nhiệt độ của từng thiết bị trong khoảng [from_ts, to_ts).
    Bản ghi không qua xác thực chữ ký chỉ được đếm riêng, không tính vào số liệu nhiệt độ.
    """
    return _fetch_all(
        """
        SELECT
            d.device_id,
            d.device_name,
            COUNT(t.ts_rtc) FILTER (WHERE t.sig_verified) AS readings,
            COUNT(t.ts_rtc) FILTER (WHERE NOT t.sig_verified) AS unverified,
            COUNT(t.ts_rtc) FILTER (
                WHERE t.sig_verified AND t.temp_c NOT BETWEEN d.temp_min_c AND d.temp_max_c
            ) AS violations,
            (MIN(t.temp_c) FILTER (WHERE t.sig_verified))::FLOAT8 AS min_temp_c,
            (MAX(t.temp_c) FILTER (WHERE t.sig_verified))::FLOAT8 AS max_temp_c,
            (AVG(t.temp_c) FILTER (WHERE t.sig_verified))::FLOAT8 AS avg_temp_c
        FROM devices d
        LEFT JOIN telemetry_logs t
            ON t.device_id = d.device_id AND t.ts_rtc >= %(from_ts)s AND t.ts_rtc < %(to_ts)s
        GROUP BY d.device_id
        ORDER BY d.device_id;
        """,
        {"from_ts": from_ts, "to_ts": to_ts},
    )


def get_last_tampering(device_id: str) -> Optional[dict[str, Any]]:
    """
    Lần nghi giả mạo gần nhất và tổng số lần (total); None nếu chưa từng xảy ra.
    Đọc từ audit_logs vì gói tin giả trùng (device_id, ts_rtc) không được lưu vào telemetry_logs.
    """
    rows = _fetch_all(
        """
        SELECT created_at, metadata->>'reason' AS reason, COUNT(*) OVER () AS total
        FROM audit_logs
        WHERE device_id = %(device_id)s AND event_type = 'TAMPER_DETECTED'
        ORDER BY audit_id DESC
        LIMIT 1;
        """,
        {"device_id": device_id},
    )
    return rows[0] if rows else None

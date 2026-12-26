"""Nội dung tin nhắn Telegram gửi cho người vận hành."""

from datetime import datetime, timedelta, timezone
from typing import Any

from app.late_violations import LateSummary
from app.sensor_state import SensorNotice
from app.signature import SignatureStatus

VIETNAM_TIME = timezone(timedelta(hours=7))
# Bản ghi cũ hơn mức này được coi là gửi trễ (đẩy bù từ thẻ MicroSD hoặc đồng hồ thiết bị chạy chậm).
LATE_AFTER_SECONDS = 120

VIOLATION_LABELS = {1: "cao hơn ngưỡng trên", 2: "thấp hơn ngưỡng dưới"}
TAMPER_REASONS = {
    SignatureStatus.HASH_MISMATCH: "mã băm SHA-256 không khớp dữ liệu",
    SignatureStatus.SIGNATURE_INVALID: "chữ ký ECDSA không hợp lệ",
}


def is_late(ts_rtc: int, now: datetime) -> bool:
    return now.timestamp() - ts_rtc > LATE_AFTER_SECONDS


def format_local_time(ts_rtc: int) -> str:
    return datetime.fromtimestamp(ts_rtc, tz=VIETNAM_TIME).strftime("%H:%M:%S %d/%m/%Y")


def violation_message(alert: dict[str, Any]) -> str:
    label = VIOLATION_LABELS[alert["alert_code"]]
    return "\n".join([
        "🚨 CẢNH BÁO NHIỆT ĐỘ GSP",
        f"Thiết bị: {alert['device_id']}",
        f"Nhiệt độ: {alert['temp_c']:.2f}°C ({label})",
        f"Độ ẩm: {alert['hum_pct']:.2f}%",
        f"Thời điểm đo: {format_local_time(alert['ts_rtc'])}",
        f"Gói tin: #{alert['seq_no']}",
    ])


def late_violation_message(summary: LateSummary) -> str:
    return "\n".join([
        "🕘 VI PHẠM NHIỆT ĐỘ (DỮ LIỆU GỬI TRỄ)",
        f"Thiết bị: {summary.device_id}",
        f"Số lần đo {VIOLATION_LABELS[summary.alert_code]}: {summary.count}",
        f"Nhiệt độ: {summary.min_temp_c:.2f}°C đến {summary.max_temp_c:.2f}°C",
        f"Đo từ: {format_local_time(summary.first_ts)}",
        f"Đến: {format_local_time(summary.last_ts)}",
    ])


def sensor_message(notice: SensorNotice) -> str:
    if notice.sensor_ok:
        title, note = "✅ CẢM BIẾN HOẠT ĐỘNG TRỞ LẠI", "Thiết bị đã tiếp tục ghi số đo."
    else:
        title = "🔌 MẤT TÍN HIỆU CẢM BIẾN"
        note = "Thiết bị không đo được nhiệt độ. Kiểm tra dây và nguồn của cảm biến."
    return "\n".join([
        title,
        f"Thiết bị: {notice.device_id}",
        f"Thời điểm: {format_local_time(notice.changed_at)}",
        note,
    ])


def tamper_message(record: dict[str, Any], status: SignatureStatus) -> str:
    return "\n".join([
        "🛑 PHÁT HIỆN DỮ LIỆU GIẢ MẠO",
        f"Thiết bị: {record['device_id']}",
        f"Lý do: {TAMPER_REASONS.get(status, status.value)}",
        f"Giá trị trong gói tin (không đáng tin cậy): {record['temp_c']:.2f}°C, {record['hum_pct']:.2f}%",
        f"Thời điểm ghi trong gói tin: {format_local_time(record['ts_rtc'])}",
        f"Gói tin: #{record['seq_no']}",
    ])

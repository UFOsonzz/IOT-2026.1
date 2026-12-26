"""Nội dung trả lời các lệnh tra cứu trên Telegram. Mọi lệnh đều chỉ đọc dữ liệu."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, Iterable

from app.alert_messages import LATE_AFTER_SECONDS, TAMPER_REASONS, VIETNAM_TIME, VIOLATION_LABELS, format_local_time
from app.db import get_devices
from app.sequence_gaps import audit_device_chain
from app.status_queries import get_last_tampering, get_recent_alerts, get_temperature_summary

RECENT_ALERT_COUNT = 5
NO_DEVICES = "Chưa có thiết bị nào trong hệ thống."


@dataclass(frozen=True)
class Command:
    description: str
    build_reply: Callable[[datetime], str]


def build_reply(name: str, now: datetime) -> str:
    """Soạn câu trả lời cho lệnh name (không có dấu /); now phải có múi giờ."""
    command = COMMANDS.get(name)
    if command is None:
        return "Không có lệnh này. Gửi /help để xem danh sách lệnh."
    return command.build_reply(now)


def help_reply(_now: datetime) -> str:
    return "\n".join(["📋 CÁC LỆNH TRA CỨU", *(f"/{name} - {cmd.description}" for name, cmd in COMMANDS.items())])


def temperature_reply(now: datetime) -> str:
    return _join_devices(_temperature_section(device, now) for device in get_devices())


def status_reply(now: datetime) -> str:
    return _join_devices(_status_section(device, now) for device in get_devices())


def alerts_reply(_now: datetime) -> str:
    alerts = get_recent_alerts(RECENT_ALERT_COUNT)
    if not alerts:
        return "✅ Chưa ghi nhận vi phạm nhiệt độ nào."
    lines = (
        f"• {_local_time(alert['ts_rtc'])}, {alert['device_id']}: {alert['temp_c']:.2f}°C "
        f"({VIOLATION_LABELS.get(alert['alert_code'], 'không rõ loại')})"
        for alert in alerts
    )
    return "\n".join([f"🚨 {len(alerts)} CẢNH BÁO GẦN NHẤT", *lines])


def today_reply(now: datetime) -> str:
    """Thống kê từ 0 giờ hôm nay theo giờ Việt Nam."""
    start = now.astimezone(VIETNAM_TIME).replace(hour=0, minute=0, second=0, microsecond=0)
    summaries = get_temperature_summary(start, start + timedelta(days=1))
    return _join_devices(_today_section(summary, start) for summary in summaries)


def integrity_reply(_now: datetime) -> str:
    return _join_devices(_integrity_section(device) for device in get_devices())


def _temperature_section(device: dict[str, Any], now: datetime) -> str:
    title = f"🌡 {_device_title(device)}"
    if device["temp_c"] is None:
        return f"{title}\nChưa có số liệu đo."
    lines = [
        title,
        f"Nhiệt độ: {device['temp_c']:.2f}°C {_threshold_label(device)}",
        f"Độ ẩm: {device['hum_pct']:.2f}%",
        f"Đo lúc: {_local_time(device['latest_ts_rtc'])} ({_describe_age(device['latest_ts_rtc'], now)})",
    ]
    age_seconds = (now - device["latest_ts_rtc"]).total_seconds()
    if age_seconds > LATE_AFTER_SECONDS:
        lines.append("⚠️ Số liệu đã cũ, có thể thiết bị đang mất kết nối.")
    if not device["sensor_ok"]:
        lines.append("🔌 Cảm biến đang mất tín hiệu, đây là lần đo cuối cùng trước đó.")
    if not device["sig_verified"]:
        lines.append("⚠️ Bản ghi này không qua xác thực chữ ký, số liệu không đáng tin cậy.")
    return "\n".join(lines)


def _status_section(device: dict[str, Any], now: datetime) -> str:
    last_seen = device["last_seen_at"]
    # Firmware báo 0V khi không gắn pin hoặc điện áp ngoài dải hợp lệ.
    battery = f"{device['bat_v']:.2f}V" if device["bat_v"] else "không có số liệu"
    return "\n".join([
        f"📡 {_device_title(device)}",
        f"Trạng thái: {'🟢 Online' if device['is_online'] else '🔴 Offline'}",
        f"Cảm biến: {'🟢 Bình thường' if device['sensor_ok'] else '🔴 Mất tín hiệu'}",
        "Liên lạc lần cuối: "
        + (f"{_local_time(last_seen)} ({_describe_age(last_seen, now)})" if last_seen else "chưa từng"),
        f"Pin: {battery}",
        f"Firmware (theo khai báo): {device['fw_version'] or 'không rõ'}",
    ])


def _today_section(summary: dict[str, Any], start: datetime) -> str:
    lines = [f"📊 {_device_title(summary)}", f"Ngày {start:%d/%m/%Y}"]
    if summary["readings"]:
        lines += [
            f"Thấp nhất: {summary['min_temp_c']:.2f}°C",
            f"Cao nhất: {summary['max_temp_c']:.2f}°C",
            f"Trung bình: {summary['avg_temp_c']:.2f}°C",
            f"Số lần đo: {summary['readings']}",
            f"Số lần đo ngoài ngưỡng: {summary['violations']}",
        ]
    else:
        lines.append("Chưa có số liệu đo hợp lệ.")
    if summary["unverified"]:
        lines.append(f"⚠️ Đã loại {summary['unverified']} bản ghi không qua xác thực chữ ký.")
    return "\n".join(lines)


def _integrity_section(device: dict[str, Any]) -> str:
    chain = audit_device_chain(device["device_id"])
    tampering = get_last_tampering(device["device_id"])
    lines = [
        f"🔐 {_device_title(device)}",
        f"Tổng số bản ghi: {chain['total_records']}",
        f"Chữ ký ECDSA hợp lệ: {chain['valid_records']}",
        f"Không qua xác thực: {chain['tampered_records']}",
        f"Bản ghi bị thiếu (nhảy seq_no): {chain['missing_records']}",
    ]
    if tampering is None:
        return "\n".join([*lines, "Chưa phát hiện giả mạo."])
    reason = TAMPER_REASONS.get(tampering["reason"], "không rõ lý do")
    return "\n".join([
        *lines,
        f"🛑 Số lần nghi giả mạo: {tampering['total']}",
        f"Gần nhất: {_local_time(tampering['created_at'])}, {reason}",
    ])


def _join_devices(sections: Iterable[str]) -> str:
    return "\n\n".join(sections) or NO_DEVICES


def _device_title(device: dict[str, Any]) -> str:
    return f"{device['device_name']} ({device['device_id']})"


def _threshold_label(device: dict[str, Any]) -> str:
    low, high = device["temp_min_c"], device["temp_max_c"]
    allowed = f"ngưỡng {low:g}-{high:g}°C"
    if device["temp_c"] < low:
        return f"⚠️ thấp hơn {allowed}"
    if device["temp_c"] > high:
        return f"⚠️ cao hơn {allowed}"
    return f"✅ trong {allowed}"


def _local_time(moment: datetime) -> str:
    return format_local_time(int(moment.timestamp()))


def _describe_age(moment: datetime, now: datetime) -> str:
    seconds = int((now - moment).total_seconds())
    if seconds < -LATE_AFTER_SECONDS:
        return "đồng hồ thiết bị đang chạy nhanh"
    for unit_seconds, unit in ((86400, "ngày"), (3600, "giờ"), (60, "phút")):
        if seconds >= unit_seconds:
            return f"cách đây {seconds // unit_seconds} {unit}"
    return f"cách đây {max(seconds, 0)} giây"


COMMANDS = {
    "nhietdo": Command("Nhiệt độ và độ ẩm hiện tại", temperature_reply),
    "trangthai": Command("Kết nối, cảm biến, pin và firmware của thiết bị", status_reply),
    "canhbao": Command(f"{RECENT_ALERT_COUNT} cảnh báo nhiệt độ gần nhất", alerts_reply),
    "homnay": Command("Thống kê nhiệt độ trong ngày", today_reply),
    "xacthuc": Command("Kết quả xác thực chữ ký, giả mạo và bản ghi bị thiếu", integrity_reply),
    "help": Command("Danh sách lệnh", help_reply),
}

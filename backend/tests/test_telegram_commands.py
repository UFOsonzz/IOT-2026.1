import threading
from datetime import datetime, timedelta, timezone

import pytest

from app import command_replies, telegram_client
from app.command_replies import COMMANDS, NO_DEVICES, build_reply
from app.telegram_client import TelegramClient, TelegramConfig, TelegramError
from app.telegram_commands import DATA_ERROR, POLL_TIMEOUT_SECONDS, TelegramCommandBot, parse_command

TOKEN = "123456789:" + "A" * 35
CONFIG = TelegramConfig(bot_token=TOKEN, chat_id="42")
# 00:30 ngày 25/12 tại Việt Nam, vẫn là ngày 24/12 theo UTC.
NOW = datetime(2026, 12, 24, 17, 30, tzinfo=timezone.utc)


def device(**changes) -> dict:
    return {"device_id": "T1", "device_name": "Xe 1", "temp_min_c": 2.0, "temp_max_c": 8.0, "fw_version": "1.0.0",
            "is_online": True, "last_seen_at": NOW - timedelta(seconds=8), "temp_c": 4.5, "hum_pct": 60.0,
            "bat_v": 4.1, "latest_ts_rtc": NOW - timedelta(seconds=8), "sig_verified": True,
            "sensor_ok": True, **changes}


@pytest.fixture
def show(monkeypatch):
    """Trả lời lệnh với danh sách thiết bị cho trước."""

    def run(command, *devices):
        monkeypatch.setattr(command_replies, "get_devices", lambda: list(devices))
        return build_reply(command, NOW)

    return run


# --- Nội dung trả lời ---

@pytest.mark.parametrize(
    "temp, label",
    [(1.99, "thấp hơn ngưỡng 2-8°C"), (2.0, "✅"), (8.0, "✅"), (8.01, "cao hơn ngưỡng 2-8°C")],
)
def test_temperature_is_compared_with_the_device_threshold(show, temp, label):
    text = show("nhietdo", device(temp_c=temp))
    assert f"{temp:.2f}°C" in text and label in text
    assert "00:29:52 25/12/2026 (cách đây 8 giây)" in text and "đã cũ" not in text


def test_old_or_unverified_reading_is_flagged(show):
    text = show("nhietdo", device(latest_ts_rtc=NOW - timedelta(hours=3), sig_verified=False))
    assert "cách đây 3 giờ" in text and "đã cũ" in text and "không đáng tin cậy" in text
    assert "chạy nhanh" in show("nhietdo", device(latest_ts_rtc=NOW + timedelta(hours=1)))


def test_every_device_is_listed_even_without_readings(show):
    text = show("nhietdo", device(), device(device_id="T2", temp_c=None, latest_ts_rtc=None))
    assert "(T1)" in text and "(T2)\nChưa có số liệu đo." in text
    assert show("nhietdo") == NO_DEVICES


def test_status_shows_connection_and_battery(show):
    text = show("trangthai", device())
    assert "Online" in text and "Pin: 4.10V" in text and "1.0.0" in text
    text = show("trangthai", device(is_online=False, bat_v=0.0, last_seen_at=None))
    assert "Offline" in text and "Pin: không có số liệu" in text and "chưa từng" in text


def test_sensor_fault_is_shown_next_to_the_stale_reading(show):
    assert "Cảm biến: 🟢" in show("trangthai", device()) and "mất tín hiệu" not in show("nhietdo", device())
    assert "Cảm biến: 🔴 Mất tín hiệu" in show("trangthai", device(sensor_ok=False))
    assert "lần đo cuối cùng" in show("nhietdo", device(sensor_ok=False))


def test_recent_alerts_are_listed(monkeypatch):
    alerts = [{"device_id": "T1", "alert_code": code, "temp_c": 1.4, "ts_rtc": NOW} for code in (2, 1, 9)]
    monkeypatch.setattr(command_replies, "get_recent_alerts", lambda limit: alerts[:limit])
    text = build_reply("canhbao", NOW)
    assert "3 CẢNH BÁO" in text and "00:30:00 25/12/2026, T1: 1.40°C (thấp hơn ngưỡng dưới)" in text
    assert "không rõ loại" in text
    monkeypatch.setattr(command_replies, "get_recent_alerts", lambda limit: [])
    assert "Chưa ghi nhận" in build_reply("canhbao", NOW)


def test_today_follows_vietnam_time(monkeypatch):
    ranges = []
    summary = {"device_id": "T1", "device_name": "Xe 1", "readings": 10, "unverified": 2, "violations": 3,
               "min_temp_c": 1.4, "max_temp_c": 9.0, "avg_temp_c": 4.567}
    empty = {**summary, "device_id": "T2", "readings": 0, "unverified": 0}

    def query(from_ts, to_ts):
        ranges.append((from_ts, to_ts))
        return [summary, empty]

    monkeypatch.setattr(command_replies, "get_temperature_summary", query)
    text = build_reply("homnay", NOW)
    midnight = datetime(2026, 12, 24, 17, 0, tzinfo=timezone.utc)
    assert ranges == [(midnight, midnight + timedelta(days=1))]
    assert "Ngày 25/12/2026" in text and "Trung bình: 4.57°C" in text and "ngoài ngưỡng: 3" in text
    assert "Đã loại 2 bản ghi" in text and text.endswith("Chưa có số liệu đo hợp lệ.")


def test_integrity_reports_the_last_tampering(monkeypatch, show):
    monkeypatch.setattr(
        command_replies,
        "audit_device_chain",
        lambda device_id: {"total_records": 12, "valid_records": 10, "tampered_records": 2, "missing_records": 5},
    )
    monkeypatch.setattr(command_replies, "get_last_tampering", lambda device_id: None)
    text = show("xacthuc", device())
    assert "bị thiếu (nhảy seq_no): 5" in text
    assert "hợp lệ: 10" in text and "Không qua xác thực: 2" in text and "Chưa phát hiện giả mạo" in text
    event = {"created_at": NOW, "reason": "HASH_MISMATCH", "total": 4}
    monkeypatch.setattr(command_replies, "get_last_tampering", lambda device_id: event)
    text = show("xacthuc", device())
    assert "nghi giả mạo: 4" in text and "00:30:00 25/12/2026, mã băm SHA-256 không khớp" in text


def test_help_lists_every_command_and_unknown_ones_point_to_it():
    assert all(f"/{name} - " in build_reply("help", NOW) for name in COMMANDS)
    assert "/help" in build_reply("xoa", NOW)


# --- Nhận lệnh ---

@pytest.mark.parametrize(
    "text, expected",
    [
        ("/nhietdo", "nhietdo"),
        ("/NhietDo@GSP_bot xe 1", "nhietdo"),
        ("/start", "help"),
        ("/nhietdo@other_bot", None),
        ("nhiệt độ bao nhiêu?", None),
        ("xem /nhietdo", None),
        ("/", None),
        ("", None),
    ],
)
def test_command_parsing(text, expected):
    assert parse_command(text, "gsp_bot") == expected


class FakeClient:
    """Trả lần lượt các lô updates; ném phần tử là ngoại lệ. Hết lô thì báo done."""

    def __init__(self, *batches, menu_error=None, send_error=None):
        self.batches = list(batches)
        self.menu_error, self.send_error = menu_error, send_error
        self.calls, self.sent = [], []
        self.done = threading.Event()

    def call(self, method, payload=None, timeout=None):
        self.calls.append((method, payload, timeout))
        if method == "getMe":
            return {"username": "gsp_bot"}
        if method == "setMyCommands":
            if self.menu_error:
                raise self.menu_error
            return True
        if not self.batches:
            self.done.set()
            self.done.wait(0.01)
            return []
        batch = self.batches.pop(0)
        if isinstance(batch, Exception):
            raise batch
        return batch

    def send_message(self, chat_id, text):
        if self.send_error:
            raise self.send_error
        self.sent.append((chat_id, text))

    def offsets(self):
        return [payload["offset"] for method, payload, _ in self.calls if method == "getUpdates"]


def update(update_id=1, text="/nhietdo", chat_id=42, age=0, kind="message", **chat):
    return {"update_id": update_id,
            kind: {"text": text, "date": NOW.timestamp() - age, "chat": {"id": chat_id, **chat}}}


def run_bot(client, config=CONFIG, reply=lambda name, now: f"reply:{name}"):
    bot = TelegramCommandBot(config, client, reply, clock=NOW.timestamp)
    bot._stopping.wait = lambda delay: False  # không chờ thật khi thử lại
    bot.start()
    try:
        assert client.done.wait(5)
    finally:
        bot.stop()
    return bot


def test_command_is_answered_once_and_acknowledged():
    client = FakeClient([update(7), update(8, "chào bot")])
    run_bot(client)
    assert client.sent == [("42", "reply:nhietdo")]
    assert client.offsets()[:2] == [0, 9]
    menu = next(payload for method, payload, _ in client.calls if method == "setMyCommands")
    assert [item["command"] for item in menu["commands"]] == list(COMMANDS)
    assert menu["scope"] == {"type": "chat", "chat_id": "42"}


def test_strangers_get_no_reply(caplog):
    client = FakeClient([update(1, chat_id=99), update(2, chat_id=-42)])
    run_bot(client)
    assert client.sent == [] and "không được phép: 99" in caplog.text


def test_channel_can_be_configured_by_username():
    config = TelegramConfig(bot_token=TOKEN, chat_id="@Kho_Lanh")
    client = FakeClient([
        update(1, chat_id=-100, kind="channel_post", username="kho_lanh"),
        update(2, chat_id=-200, kind="channel_post", username="other"),
        update(3, chat_id=5),
    ])
    run_bot(client, config)
    assert client.sent == [("@Kho_Lanh", "reply:nhietdo")]


def test_stale_commands_and_other_updates_are_skipped():
    client = FakeClient([update(1, age=301), {"update_id": 2, "my_chat_member": {}}, update(3, "/help", age=299)])
    run_bot(client)
    assert client.sent == [("42", "reply:help")]


def test_database_failure_is_reported_to_the_user(caplog):
    def reply(name, now):
        raise OSError("mật khẩu CSDL")

    client = FakeClient([update()])
    run_bot(client, reply=reply)
    assert client.sent == [("42", DATA_ERROR)] and "Lỗi khi soạn" in caplog.text


def test_bot_survives_network_and_send_failures(caplog):
    client = FakeClient(
        TelegramError("net", retryable=True), ValueError("lạ"), [update()], menu_error=TelegramError("menu")
    )
    run_bot(client)
    assert client.sent == [("42", "reply:nhietdo")] and "menu" in caplog.text
    client = FakeClient([update(1)], [update(2)], send_error=TelegramError("blocked"))
    run_bot(client)
    assert client.offsets()[:3] == [0, 2, 3] and "Không trả lời được" in caplog.text


def test_disabled_bot_does_nothing():
    client = FakeClient()
    bot = TelegramCommandBot(TelegramConfig(bot_token=TOKEN), client)
    bot.start()
    bot.stop()
    assert client.calls == []


def test_long_polling_outlasts_the_default_http_timeout(monkeypatch):
    timeouts = []

    def urlopen(request, timeout):
        timeouts.append(timeout)
        raise TimeoutError()

    monkeypatch.setattr(telegram_client.urllib.request, "urlopen", urlopen)
    bot = TelegramCommandBot(CONFIG, TelegramClient(TOKEN))
    with pytest.raises(TelegramError):
        bot._poll()
    assert timeouts == [POLL_TIMEOUT_SECONDS]

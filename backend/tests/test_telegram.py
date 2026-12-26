import http.client
import io
import json
import threading
import urllib.error

import pytest

from app import telegram_client, telegram_setup
from app.alert_messages import late_violation_message
from app.late_violations import LateViolationDigest
from app.sensor_state import MIN_INTERVAL_SECONDS, SensorNotice, SensorStateDigest
from app.telegram_client import TelegramClient, TelegramConfig, TelegramError
from app.telegram_notifier import RETRY_WINDOW_SECONDS, TelegramNotifier

TOKEN = "123456789:" + "A" * 35
CONFIG = TelegramConfig(bot_token=TOKEN, chat_id="42", cooldown_seconds=300)


class FakeClient:
    """Ghi lại tin đã gửi; ném lần lượt các lỗi trong failures trước khi thành công."""

    def __init__(self, failures=(), responses=None):
        self.failures = list(failures)
        self.responses = responses or {}
        self.sent = []
        self.attempts = 0
        self.settled = threading.Event()

    def send_message(self, chat_id, text):
        self.attempts += 1
        if self.failures:
            raise self.failures.pop(0)
        self.sent.append((chat_id, text))
        self.settled.set()

    def call(self, method, payload=None):
        return self.responses[method]


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


def deliver_all(notifier):
    while not notifier._queue.empty():
        notifier._deliver(notifier._queue.get_nowait())


def http_error(code, body):
    return urllib.error.HTTPError("https://x", code, "err", {}, io.BytesIO(json.dumps(body).encode()))


# --- Notifier ---

def test_repeated_alerts_are_grouped_until_cooldown_ends():
    clock, client = Clock(), FakeClient()
    notifier = TelegramNotifier(CONFIG, client, clock)
    assert notifier.notify("a", "first") is True
    assert notifier.notify("a", "second") is False
    assert notifier.notify("a", "third") is False
    assert notifier.notify("b", "other incident") is True
    clock.now += 300
    assert notifier.notify("a", "fourth") is True
    deliver_all(notifier)
    texts = [text for _, text in client.sent]
    assert texts[:2] == ["first", "other incident"]
    assert texts[2].startswith("fourth") and "gộp 2 cảnh báo" in texts[2]


def test_temporary_failure_is_retried(monkeypatch):
    failures = [TelegramError("net", retryable=True, retry_after=after) for after in (90, None, None)]
    client = FakeClient(failures)
    notifier = TelegramNotifier(CONFIG, client)
    delays = []
    monkeypatch.setattr(notifier._stopping, "wait", lambda delay: delays.append(delay) or False)
    notifier.notify("a", "text")
    deliver_all(notifier)
    assert client.sent == [("42", "text")] and delays == [90, 2, 4]


def test_permanent_error_is_not_retried_and_releases_the_cooldown():
    client = FakeClient([TelegramError("x")])
    notifier = TelegramNotifier(CONFIG, client)
    notifier.notify("a", "lost")
    deliver_all(notifier)
    assert client.sent == [] and client.attempts == 1
    assert notifier.notify("a", "next") is True


def test_outage_is_survived_until_the_retry_window_ends(monkeypatch):
    clock, client = Clock(), FakeClient([TelegramError("net", retryable=True)] * 1000)
    notifier = TelegramNotifier(CONFIG, client, clock)

    def wait(delay):
        clock.now += delay
        return False

    monkeypatch.setattr(notifier._stopping, "wait", wait)
    notifier.notify("a", "lost")
    deliver_all(notifier)
    assert RETRY_WINDOW_SECONDS - 60 <= clock.now - Clock.now <= RETRY_WINDOW_SECONDS
    assert client.sent == []


def late(ts, temp, code=1):
    return {"device_id": "T1", "alert_code": code, "temp_c": temp, "ts_rtc": ts}


def test_backlog_is_summarised_with_its_worst_reading():
    clock = Clock()
    digest = LateViolationDigest(300, clock)
    for ts, temp in ((1000, 9.0), (1010, 8.5), (9000, 20.0)):
        digest.add(late(ts, temp))
        clock.now += 10
        assert digest.pop_ready() == []
    clock.now += 10
    summary, = digest.pop_ready()
    text = late_violation_message(summary)
    assert summary.count == 3 and "8.50°C đến 20.00°C" in text and "GỬI TRỄ" in text
    assert len(digest) == 0


def test_endless_backlog_is_reported_periodically():
    clock = Clock()
    digest = LateViolationDigest(300, clock)
    reports = 0
    for second in range(0, 900, 10):
        digest.add(late(second, 9.0))
        reports += len(digest.pop_ready())
        clock.now += 10
    assert reports == 2


def test_digest_is_delivered_by_the_background_thread(monkeypatch):
    monkeypatch.setattr("app.late_violations.QUIET_SECONDS", 0)
    client = FakeClient()
    notifier = TelegramNotifier(CONFIG, client)
    notifier.start()
    try:
        notifier.notify_late_violation(late(1000, 9.0))
        assert client.settled.wait(5)
    finally:
        notifier.stop()
    assert "GỬI TRỄ" in client.sent[0][1]


def test_first_sensor_change_is_immediate_and_the_final_state_is_always_reported():
    clock = Clock()
    digest = SensorStateDigest(clock)

    def change(sensor_ok, wait=1):
        clock.now += wait
        digest.update(SensorNotice("T1", sensor_ok, 1000))
        return [notice.sensor_ok for notice in digest.pop_ready()]

    assert change(False) == [False]
    assert change(True) == [] and change(False) == [] and change(True) == []
    clock.now += MIN_INTERVAL_SECONDS
    assert [notice.sensor_ok for notice in digest.pop_ready()] == [True]
    # Lỗi lại rồi hồi phục trong lúc chờ: trạng thái không đổi so với tin trước nên không gửi thêm.
    assert change(False) == [] and change(True) == []
    clock.now += MIN_INTERVAL_SECONDS
    assert digest.pop_ready() == [] and len(digest) == 0
    assert change(False) == [False]


def test_sensor_messages_are_delivered_by_the_background_thread():
    client = FakeClient()
    notifier = TelegramNotifier(CONFIG, client)
    notifier.start()
    try:
        notifier.notify_sensor(SensorNotice("T1", False, 1000))
        assert client.settled.wait(5)
    finally:
        notifier.stop()
    assert "MẤT TÍN HIỆU CẢM BIẾN" in client.sent[0][1] and "T1" in client.sent[0][1]


def test_unsent_messages_are_logged_on_stop(caplog):
    notifier = TelegramNotifier(CONFIG, FakeClient())
    notifier.notify("a", "x")
    notifier.stop()
    assert "còn 1 cảnh báo" in caplog.text


def test_background_thread_survives_unexpected_error():
    client = FakeClient([RuntimeError("bug")])
    notifier = TelegramNotifier(CONFIG, client)
    notifier.start()
    try:
        notifier.notify("a", "crash")
        notifier.notify("b", "ok")
        assert client.settled.wait(5)
    finally:
        notifier.stop()
    assert client.sent == [("42", "ok")] and not notifier._thread.is_alive()


def test_disabled_without_credentials(caplog):
    notifier = TelegramNotifier(TelegramConfig(), FakeClient())
    notifier.start()
    assert notifier._thread is None and notifier.notify("a", "x") is False
    assert "đang TẮT" in caplog.text
    notifier.stop()


def test_full_queue_does_not_block(monkeypatch, caplog):
    monkeypatch.setattr("app.telegram_notifier.MAX_QUEUED_MESSAGES", 1)
    notifier = TelegramNotifier(CONFIG, FakeClient())
    assert notifier.notify("a", "x") is True
    assert notifier.notify("b", "x") is False
    assert "đầy" in caplog.text


# --- Cấu hình ---

def test_config_reads_environment_and_hides_token(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", f" {TOKEN} ")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-1001234567890")
    monkeypatch.setenv("TELEGRAM_COOLDOWN_SECONDS", "60")
    config = TelegramConfig.from_env()
    assert config.is_enabled and config.bot_token == TOKEN and config.cooldown_seconds == 60
    assert TOKEN not in repr(config)


def test_malformed_values_are_ignored_without_leaking(monkeypatch, caplog):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "bot token\nsecret")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "my group")
    monkeypatch.setenv("TELEGRAM_COOLDOWN_SECONDS", "-5")
    config = TelegramConfig.from_env()
    assert not config.is_enabled and config.cooldown_seconds == 300
    assert "TELEGRAM_BOT_TOKEN" in caplog.text and "secret" not in caplog.text


# --- HTTP client ---

def test_client_posts_plain_text_json(monkeypatch):
    calls = []

    def urlopen(request, timeout):
        calls.append((request.full_url, json.loads(request.data), timeout))
        return io.BytesIO(b'{"ok": true, "result": {"message_id": 1}}')

    monkeypatch.setattr(telegram_client.urllib.request, "urlopen", urlopen)
    TelegramClient(TOKEN).send_message("42", "x" * 5000)
    (url, payload, timeout), = calls
    assert url == f"https://api.telegram.org/bot{TOKEN}/sendMessage" and timeout == 5
    assert payload == {"chat_id": "42", "text": "x" * 4096}


@pytest.mark.parametrize(
    ("failure", "retryable", "retry_after"),
    [
        (http_error(429, {"description": "slow", "parameters": {"retry_after": 9}}), True, 9),
        (http_error(502, []), True, None),
        (http_error(401, {"description": "Unauthorized"}), False, None),
        (urllib.error.URLError("no route"), True, None),
        (TimeoutError(), True, None),
        (http.client.BadStatusLine("x"), True, None),
    ],
)
def test_client_errors_never_contain_the_token(monkeypatch, failure, retryable, retry_after):
    def urlopen(request, timeout):
        raise failure

    monkeypatch.setattr(telegram_client.urllib.request, "urlopen", urlopen)
    with pytest.raises(TelegramError) as caught:
        TelegramClient(TOKEN).call("getMe")
    assert (caught.value.retryable, caught.value.retry_after) == (retryable, retry_after)
    assert TOKEN not in str(caught.value) and caught.value.__suppress_context__


def test_unreadable_response_is_an_error(monkeypatch):
    monkeypatch.setattr(telegram_client.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"<html>"))
    with pytest.raises(TelegramError, match="không đọc được"):
        TelegramClient(TOKEN).call("getMe")


# --- Lệnh cài đặt ---

def test_setup_guides_through_each_step():
    with pytest.raises(TelegramError, match="BotFather"):
        telegram_setup.run_setup(TelegramConfig(), FakeClient())

    no_chat = TelegramConfig(bot_token=TOKEN)
    bot = {"getMe": {"username": "gsp_bot"}}
    assert "https://t.me/gsp_bot" in telegram_setup.run_setup(no_chat, FakeClient(responses={**bot, "getUpdates": []}))

    updates = [
        {"message": {"chat": {"id": 42, "type": "private", "first_name": "An"}}},
        {"my_chat_member": {"chat": {"id": -1009, "type": "supergroup", "title": "Kho lạnh"}}},
        {"edited_message": {}},
    ]
    text = telegram_setup.run_setup(no_chat, FakeClient(responses={**bot, "getUpdates": updates}))
    assert "TELEGRAM_CHAT_ID=42 " in text and "TELEGRAM_CHAT_ID=-1009 " in text and "Kho lạnh" in text

    client = FakeClient(responses=bot)
    assert "đã gửi tin thử" in telegram_setup.run_setup(CONFIG, client)
    assert client.sent[0][0] == "42"


def test_setup_command_exit_codes(monkeypatch, capsys):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    assert telegram_setup.main() == 1
    assert "[LỖI]" in capsys.readouterr().err
    monkeypatch.setattr(telegram_setup, "run_setup", lambda config, client: "xong")
    assert telegram_setup.main() == 0

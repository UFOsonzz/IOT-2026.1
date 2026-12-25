"""Gửi cảnh báo Telegram trên luồng riêng để MQTT Worker không phải chờ mạng."""

import logging
import queue
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Hashable, Optional

from app.alert_messages import late_violation_message, sensor_message
from app.late_violations import LateViolationDigest
from app.sensor_state import SensorNotice, SensorStateDigest
from app.telegram_client import TelegramClient, TelegramConfig, TelegramError

logger = logging.getLogger("gsp.telegram")

MAX_QUEUED_MESSAGES = 100
# Broker đã nhận PUBACK nên bản tin không đến lại: phải tự thử lại đủ lâu để qua đợt mất mạng.
RETRY_WINDOW_SECONDS = 3600
MAX_BACKOFF_SECONDS = 60
STOP_TIMEOUT_SECONDS = 6


@dataclass(frozen=True)
class _Message:
    key: Hashable
    text: str
    created_at: float


@dataclass(frozen=True)
class _Cooldown:
    started_at: float
    suppressed: int = 0


class TelegramNotifier:
    """
    Mỗi khóa (thiết bị + loại sự cố) chỉ gửi một tin trong khoảng cooldown. Thiết bị báo động
    lặp lại mỗi 10 giây, nên các lần sau được đếm và ghi kèm vào tin kế tiếp.
    """

    def __init__(
        self,
        config: TelegramConfig,
        client: Optional[TelegramClient] = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._config = config
        self._client = client or TelegramClient(config.bot_token)
        self._clock = clock
        self._queue: queue.Queue[_Message] = queue.Queue(maxsize=MAX_QUEUED_MESSAGES)
        self._cooldowns: dict[Hashable, _Cooldown] = {}
        self._late_violations = LateViolationDigest(max(config.cooldown_seconds, 1), clock)
        self._sensor_states = SensorStateDigest(clock)
        self._lock = threading.Lock()
        self._stopping = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if not self._config.is_enabled:
            logger.warning("Cảnh báo Telegram đang TẮT: thiếu TELEGRAM_BOT_TOKEN hoặc TELEGRAM_CHAT_ID.")
            return
        self._thread = threading.Thread(target=self._run, name="telegram-notifier", daemon=True)
        self._thread.start()
        logger.info("Cảnh báo Telegram đang BẬT (cooldown=%d giây).", self._config.cooldown_seconds)

    def stop(self) -> None:
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(timeout=STOP_TIMEOUT_SECONDS)
        unsent = self._queue.qsize() + len(self._late_violations) + len(self._sensor_states)
        if unsent:
            logger.error("Dừng khi còn %d cảnh báo Telegram chưa gửi; xem lại bảng alerts và audit_logs.", unsent)

    def notify_late_violation(self, alert: dict[str, Any]) -> None:
        """Ghi nhận vi phạm gửi trễ; tin tóm tắt được gửi khi đợt đẩy bù kết thúc."""
        if self._config.is_enabled:
            self._late_violations.add(alert)

    def notify_sensor(self, notice: SensorNotice) -> None:
        """Ghi nhận cảm biến mất tín hiệu hoặc hồi phục; trạng thái cuối cùng luôn được gửi."""
        if self._config.is_enabled:
            self._sensor_states.update(notice)

    def notify(self, key: Hashable, text: str) -> bool:
        """Đưa tin vào hàng đợi. Trả về False nếu Telegram tắt, đang cooldown hoặc hàng đợi đầy."""
        if not self._config.is_enabled:
            return False
        suppressed = self._begin_cooldown(key)
        if suppressed is None:
            return False
        if suppressed > 0:
            text = f"{text}\n(Đã gộp {suppressed} cảnh báo cùng loại kể từ tin trước)"
        return self._enqueue(key, text)

    def _enqueue(self, key: Hashable, text: str) -> bool:
        try:
            self._queue.put_nowait(_Message(key, text, self._clock()))
            return True
        except queue.Full:
            logger.error("Hàng đợi Telegram đầy, bỏ qua cảnh báo %s", key)
            self._cancel_cooldown(key)
            return False

    def _begin_cooldown(self, key: Hashable) -> Optional[int]:
        """Trả về số cảnh báo đã gộp nếu được phép gửi, None nếu còn trong cooldown."""
        now = self._clock()
        with self._lock:
            current = self._cooldowns.get(key)
            if current and now - current.started_at < self._config.cooldown_seconds:
                self._cooldowns[key] = _Cooldown(current.started_at, current.suppressed + 1)
                return None
            self._cooldowns[key] = _Cooldown(now)
            return current.suppressed if current else 0

    def _cancel_cooldown(self, key: Hashable) -> None:
        """Tin không gửi được: cho phép cảnh báo kế tiếp cùng loại thử lại ngay."""
        with self._lock:
            self._cooldowns.pop(key, None)

    def _run(self) -> None:
        while not self._stopping.is_set():
            for summary in self._late_violations.pop_ready():
                self._enqueue((summary.device_id, "LATE_VIOLATION"), late_violation_message(summary))
            for notice in self._sensor_states.pop_ready():
                self._enqueue((notice.device_id, "SENSOR"), sensor_message(notice))
            try:
                message = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self._deliver(message)
            except Exception:
                logger.exception("Lỗi ngoài dự kiến khi gửi cảnh báo Telegram %s", message.key)
                self._cancel_cooldown(message.key)

    def _deliver(self, message: _Message) -> None:
        """Gửi một tin, thử lại lỗi tạm thời với thời gian chờ tăng dần trong RETRY_WINDOW_SECONDS."""
        backoff = 1
        while True:
            try:
                self._client.send_message(self._config.chat_id, message.text)
                logger.info("Đã gửi cảnh báo Telegram %s", message.key)
                return
            except TelegramError as exc:
                delay = exc.retry_after or backoff
                expired = self._clock() + delay - message.created_at > RETRY_WINDOW_SECONDS
                if not exc.retryable or expired:
                    logger.error("Bỏ cảnh báo Telegram %s: %s", message.key, exc)
                    break
                logger.warning("Gửi Telegram thất bại, thử lại sau %d giây: %s", delay, exc)
                if self._stopping.wait(delay):
                    logger.error("Dừng khi chưa gửi được cảnh báo Telegram %s", message.key)
                    break
                backoff = min(backoff * 2, MAX_BACKOFF_SECONDS)
        self._cancel_cooldown(message.key)

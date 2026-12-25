"""Nhận lệnh tra cứu từ Telegram bằng long polling trên luồng riêng."""

import logging
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from app.command_replies import COMMANDS, build_reply
from app.telegram_client import TelegramClient, TelegramConfig, TelegramError

logger = logging.getLogger("gsp.telegram")

POLL_SECONDS = 25
# Thời gian chờ HTTP phải dài hơn thời gian Telegram giữ kết nối.
POLL_TIMEOUT_SECONDS = POLL_SECONDS + 10
MAX_BACKOFF_SECONDS = 60
# Telegram giữ tin tới 24 giờ: bỏ lệnh cũ để không trả lời dồn dập sau khi Backend ngừng lâu.
MAX_COMMAND_AGE_SECONDS = 300
# Luồng có thể đang chờ long polling; là daemon nên không cần đợi nó kết thúc.
STOP_TIMEOUT_SECONDS = 1

COMMAND = re.compile(r"/([A-Za-z0-9_]+)(?:@(\w+))?(?:\s|$)")
DATA_ERROR = "Chưa đọc được dữ liệu, hãy thử lại sau ít phút."


def parse_command(text: str, bot_username: str) -> Optional[str]:
    """Trả về tên lệnh viết thường; None nếu không phải lệnh hoặc lệnh gửi cho bot khác trong nhóm."""
    match = COMMAND.match(text)
    if match is None:
        return None
    name, addressee = match.groups()
    if addressee and addressee.lower() != bot_username.lower():
        return None
    # Nút Start của Telegram luôn gửi /start.
    return "help" if name.lower() == "start" else name.lower()


class TelegramCommandBot:
    """Chỉ trả lời cuộc trò chuyện TELEGRAM_CHAT_ID, vì ai tìm thấy bot cũng nhắn được cho nó."""

    def __init__(
        self,
        config: TelegramConfig,
        client: Optional[TelegramClient] = None,
        reply: Callable[[str, datetime], str] = build_reply,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._config = config
        self._client = client or TelegramClient(config.bot_token)
        self._reply = reply
        self._clock = clock
        self._username = ""
        self._next_update_id = 0
        self._stopping = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if not self._config.is_enabled:
            return
        self._thread = threading.Thread(target=self._run, name="telegram-commands", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(timeout=STOP_TIMEOUT_SECONDS)

    def _run(self) -> None:
        backoff = 1
        while not self._stopping.is_set():
            try:
                if not self._username:
                    self._connect()
                self._poll()
                backoff = 1
            except Exception as exc:
                delay = getattr(exc, "retry_after", None) or backoff
                # Lỗi Telegram đã có mô tả đủ rõ; chỉ lỗi ngoài dự kiến mới cần traceback.
                logger.warning(
                    "Không nhận được lệnh Telegram, thử lại sau %d giây: %s",
                    delay,
                    exc,
                    exc_info=not isinstance(exc, TelegramError),
                )
                self._stopping.wait(delay)
                backoff = min(backoff * 2, MAX_BACKOFF_SECONDS)

    def _connect(self) -> None:
        """Lấy username của bot và đăng ký danh sách lệnh gợi ý cho cuộc trò chuyện được phép."""
        username = self._client.call("getMe")["username"]
        menu = [{"command": name, "description": command.description} for name, command in COMMANDS.items()]
        try:
            self._client.call(
                "setMyCommands", {"commands": menu, "scope": {"type": "chat", "chat_id": self._config.chat_id}}
            )
        except TelegramError as exc:
            logger.warning("Không đăng ký được menu lệnh Telegram (các lệnh vẫn dùng được): %s", exc)
        self._username = username
        logger.info("Bot @%s đang nhận lệnh tra cứu.", username)

    def _poll(self) -> None:
        updates = self._client.call(
            "getUpdates",
            {"offset": self._next_update_id, "timeout": POLL_SECONDS},
            timeout=POLL_TIMEOUT_SECONDS,
        )
        for update in updates:
            if self._stopping.is_set():
                return
            # Tăng trước khi xử lý để một tin gây lỗi không bị nhận lại mãi.
            self._next_update_id = update["update_id"] + 1
            self._handle(update)

    def _handle(self, update: dict[str, Any]) -> None:
        message = update.get("message") or update.get("channel_post") or {}
        name = parse_command(message.get("text", ""), self._username)
        if name is None:
            return
        if not self._is_allowed(message["chat"]):
            logger.warning("Bỏ qua lệnh Telegram từ cuộc trò chuyện không được phép: %s", message["chat"]["id"])
            return
        if self._clock() - message["date"] > MAX_COMMAND_AGE_SECONDS:
            logger.info("Bỏ qua lệnh Telegram đã cũ: /%s", name)
            return
        try:
            self._client.send_message(self._config.chat_id, self._build_reply(name))
        except TelegramError as exc:
            logger.error("Không trả lời được lệnh Telegram /%s: %s", name, exc)

    def _is_allowed(self, chat: dict[str, Any]) -> bool:
        allowed = self._config.chat_id
        if allowed.startswith("@"):
            return str(chat.get("username", "")).lower() == allowed[1:].lower()
        return str(chat["id"]) == allowed

    def _build_reply(self, name: str) -> str:
        try:
            return self._reply(name, datetime.now(timezone.utc))
        except Exception:
            logger.exception("Lỗi khi soạn câu trả lời cho lệnh /%s", name)
            return DATA_ERROR

"""Cấu hình và lời gọi HTTPS tới Telegram Bot API. Token không bao giờ được ghi ra log."""

import http.client
import json
import logging
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Optional

logger = logging.getLogger("gsp.telegram")

API_BASE_URL = "https://api.telegram.org"
REQUEST_TIMEOUT_SECONDS = 5
MAX_MESSAGE_CHARS = 4096
DEFAULT_COOLDOWN_SECONDS = 300
HTTP_TOO_MANY_REQUESTS = 429
HTTP_SERVER_ERROR = 500

BOT_TOKEN = re.compile(r"\d+:[A-Za-z0-9_-]{30,}")
CHAT_ID = re.compile(r"-?\d+|@\w+")


class TelegramError(Exception):
    """Lỗi gọi Telegram Bot API; nội dung hiển thị được cho người vận hành."""

    def __init__(self, message: str, retryable: bool = False, retry_after: Optional[int] = None) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.retry_after = retry_after


@dataclass(frozen=True)
class TelegramConfig:
    bot_token: str = field(default="", repr=False)
    chat_id: str = ""
    cooldown_seconds: int = DEFAULT_COOLDOWN_SECONDS

    @classmethod
    def from_env(cls) -> "TelegramConfig":
        """Đọc biến môi trường; giá trị sai định dạng bị bỏ qua kèm log lỗi."""
        return cls(
            bot_token=_read_env("TELEGRAM_BOT_TOKEN", BOT_TOKEN),
            chat_id=_read_env("TELEGRAM_CHAT_ID", CHAT_ID),
            cooldown_seconds=int(
                _read_env("TELEGRAM_COOLDOWN_SECONDS", re.compile(r"\d{1,6}")) or DEFAULT_COOLDOWN_SECONDS
            ),
        )

    @property
    def is_enabled(self) -> bool:
        return bool(self.bot_token and self.chat_id)


def _read_env(name: str, pattern: re.Pattern[str]) -> str:
    value = os.getenv(name, "").strip()
    if value and not pattern.fullmatch(value):
        logger.error("Biến môi trường %s sai định dạng nên bị bỏ qua.", name)
        return ""
    return value


class TelegramClient:
    def __init__(self, bot_token: str) -> None:
        self._bot_token = bot_token

    def send_message(self, chat_id: str, text: str) -> None:
        # Không dùng parse_mode: dữ liệu từ thiết bị được gửi như văn bản thuần, không cần escape.
        self.call("sendMessage", {"chat_id": chat_id, "text": text[:MAX_MESSAGE_CHARS]})

    def call(
        self,
        method: str,
        payload: Optional[dict[str, Any]] = None,
        timeout: float = REQUEST_TIMEOUT_SECONDS,
    ) -> Any:
        """Gọi một phương thức Bot API và trả về trường result; ném TelegramError nếu thất bại."""
        request = urllib.request.Request(
            f"{API_BASE_URL}/bot{self._bot_token}/{method}",
            data=json.dumps(payload or {}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        # "from None" để URL chứa token không lọt vào traceback.
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read())["result"]
        except urllib.error.HTTPError as exc:
            raise _error_from_response(exc) from None
        except (OSError, http.client.HTTPException) as exc:
            reason = getattr(exc, "reason", None) or type(exc).__name__
            raise TelegramError(f"Không kết nối được tới Telegram: {reason}", retryable=True) from None
        except (ValueError, KeyError, TypeError):
            raise TelegramError("Telegram trả về nội dung không đọc được", retryable=True) from None


def _error_from_response(exc: urllib.error.HTTPError) -> TelegramError:
    try:
        body = json.loads(exc.read())
        description = str(body.get("description", ""))
        retry_after = body.get("parameters", {}).get("retry_after")
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        description, retry_after = "", None
    return TelegramError(
        f"Telegram từ chối yêu cầu (HTTP {exc.code}): {description or 'không có mô tả'}",
        retryable=exc.code == HTTP_TOO_MANY_REQUESTS or exc.code >= HTTP_SERVER_ERROR,
        retry_after=retry_after if isinstance(retry_after, int) else None,
    )

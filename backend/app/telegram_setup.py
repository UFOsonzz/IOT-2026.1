"""
Kiểm tra cấu hình Telegram, tìm chat ID và gửi tin thử.

    docker compose exec backend python -m app.telegram_setup
"""

import sys
from typing import Any

from app.telegram_client import TelegramClient, TelegramConfig, TelegramError

TEST_MESSAGE = "✅ Hệ thống GSP Cold-Chain đã kết nối Telegram thành công."


def find_chats(updates: list[dict[str, Any]]) -> dict[int, str]:
    """Lấy các cuộc trò chuyện đã nhắn cho bot, dạng {chat_id: tên hiển thị}."""
    events = [
        update[kind]
        for update in updates
        for kind in ("message", "channel_post", "my_chat_member")
        if kind in update
    ]
    return {
        event["chat"]["id"]: event["chat"].get("title") or event["chat"].get("first_name") or event["chat"]["type"]
        for event in events
    }


def run_setup(config: TelegramConfig, client: TelegramClient) -> str:
    """Trả về thông báo cho người vận hành; ném TelegramError nếu Telegram từ chối."""
    if not config.bot_token:
        raise TelegramError("Chưa có TELEGRAM_BOT_TOKEN hợp lệ trong .env. Tạo bot bằng @BotFather để lấy token.")

    username = client.call("getMe")["username"]
    if config.chat_id:
        client.send_message(config.chat_id, TEST_MESSAGE)
        return f"Bot @{username}: đã gửi tin thử tới chat {config.chat_id}."

    chats = find_chats(client.call("getUpdates"))
    if not chats:
        return (
            f"Bot @{username} hoạt động nhưng chưa ai nhắn tin cho nó.\n"
            f"Mở https://t.me/{username}, gửi /start (hoặc thêm bot vào nhóm rồi gửi /start@{username}), "
            "sau đó chạy lại lệnh này."
        )
    return "\n".join([
        f"Bot @{username} hoạt động. Chọn một chat và thêm vào .env:",
        *(f"  TELEGRAM_CHAT_ID={chat_id}   # {name}" for chat_id, name in chats.items()),
        "Sau đó chạy: docker compose up -d backend",
    ])


def main() -> int:
    config = TelegramConfig.from_env()
    try:
        print(run_setup(config, TelegramClient(config.bot_token)))
    except TelegramError as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

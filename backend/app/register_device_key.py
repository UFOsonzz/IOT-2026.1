"""
Đăng ký public key ECDSA của thiết bị vào CSDL (thao tác của quản trị viên, không qua REST API).

    docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01 < device_public.pem
"""

import argparse
import re
import sys

from cryptography.hazmat.primitives import serialization

from app.db import get_device_public_key, replace_device_public_key
from app.signature import load_public_key

MAX_INPUT_CHARS = 8192
PEM_BLOCK = re.compile(r"-----BEGIN PUBLIC KEY-----.+?-----END PUBLIC KEY-----", re.DOTALL)


class RegistrationError(Exception):
    """Không thể đăng ký khóa; nội dung lỗi hiển thị cho người vận hành."""


def normalize_public_key(text: str) -> str:
    """
    Kiểm tra khóa secp256r1 và trả về PEM chuẩn. Chấp nhận nội dung copy từ Serial Monitor,
    kể cả khi mỗi dòng có tiền tố thời gian "12:34:56.789 > ".
    """
    lines = "\n".join(line.split(" > ")[-1].strip() for line in text.splitlines())
    match = PEM_BLOCK.search(lines)
    key = load_public_key(match.group(0) + "\n") if match else None
    if key is None:
        raise RegistrationError("Đầu vào không phải public key ECDSA secp256r1 dạng PEM.")
    return key.public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")


def register_key(device_id: str, pem_text: str, replace: bool = False) -> str:
    """Đăng ký khóa và trả về thông báo kết quả. Không tự ghi đè khóa hợp lệ đang dùng."""
    new_pem = normalize_public_key(pem_text)
    current = get_device_public_key(device_id)
    if current is None:
        raise RegistrationError(f"Thiết bị {device_id} không có trong bảng devices.")
    if current == new_pem:
        return f"Thiết bị {device_id} đã đăng ký đúng khóa này."
    if load_public_key(current) is not None and not replace:
        raise RegistrationError(
            f"Thiết bị {device_id} đang dùng một khóa khác. Thêm --replace nếu chắc chắn muốn thay; "
            "bản ghi ký bằng khóa cũ gửi lên sau đó sẽ bị đánh dấu TAMPERED."
        )
    if not replace_device_public_key(device_id, new_pem, expected_pem=current):
        raise RegistrationError("Khóa vừa bị thay đổi bởi tiến trình khác, hãy chạy lại.")
    return f"Đã đăng ký public key cho thiết bị {device_id}."


def main() -> int:
    parser = argparse.ArgumentParser(description="Đăng ký public key ECDSA cho thiết bị (đọc PEM từ stdin)")
    parser.add_argument("device_id")
    parser.add_argument("--replace", action="store_true", help="Cho phép thay khóa đang dùng")
    args = parser.parse_args()
    try:
        print(register_key(args.device_id, sys.stdin.read(MAX_INPUT_CHARS), args.replace))
    except RegistrationError as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

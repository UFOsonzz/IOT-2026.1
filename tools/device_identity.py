#!/usr/bin/env python3
"""
Định danh mật mã của thiết bị giả lập: chuỗi chuẩn hóa, SHA-256 và chữ ký ECDSA secp256r1.

Mỗi máy tự sinh cặp khóa riêng trong tools/keys/ (không đưa lên Git). Chạy trực tiếp để in public key:

    python tools/device_identity.py GSP-TRUCK-01 | \\
        docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01
"""

import argparse
import hashlib
import os
import time
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

KEY_DIR = Path(__file__).resolve().parent / "keys"
DEFAULT_DEVICE_ID = os.getenv("DEVICE_ID", "GSP-TRUCK-01")


def build_canonical_string(
    device_id: str,
    seq_no: int,
    ts_rtc: int,
    temp_c: float,
    hum_pct: float,
    alert_code: int,
) -> str:
    """
    Ghép chuỗi chuẩn hóa ký số đúng theo Data Contract:
    "<device_id>|<seq_no>|<ts_rtc>|<temp_2dec>|<hum_2dec>|<alert_code>"
    """
    return f"{device_id}|{int(seq_no)}|{int(ts_rtc)}|{float(temp_c):.2f}|{float(hum_pct):.2f}|{int(alert_code)}"


def compute_sha256_hex(canonical_str: str) -> str:
    """Băm SHA-256 chuỗi chuẩn hóa (64 ký tự hex chữ thường)."""
    return hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()


class DeviceIdentity:
    """Cặp khóa ECDSA của một thiết bị giả lập, tương đương khóa lưu trong NVS của ESP32."""

    def __init__(self, private_key: ec.EllipticCurvePrivateKey) -> None:
        self._private_key = private_key

    @classmethod
    def load_or_create(cls, device_id: str, key_dir: Path = KEY_DIR) -> "DeviceIdentity":
        path = key_dir / f"{Path(device_id).name}_private.pem"
        if path.exists():
            return cls(serialization.load_pem_private_key(path.read_bytes(), password=None))

        private_key = ec.generate_private_key(ec.SECP256R1())
        pem = private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        key_dir.mkdir(parents=True, exist_ok=True)
        # Chỉ chủ sở hữu đọc được; O_EXCL tránh ghi đè khóa do tiến trình khác vừa tạo.
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(pem)
        return cls(private_key)

    def public_key_pem(self) -> str:
        return self._private_key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("ascii")

    def sign_hex(self, canonical_str: str) -> str:
        """Ký chuỗi chuẩn hóa, trả về chữ ký DER mã hóa hex như firmware."""
        return self._private_key.sign(canonical_str.encode("utf-8"), ec.ECDSA(hashes.SHA256())).hex()

    def seal(self, canonical_str: str) -> dict[str, Any]:
        """Hai trường toàn vẹn đính kèm mỗi gói tin."""
        return {
            "sha256_hash": compute_sha256_hex(canonical_str),
            "ecdsa_sig": self.sign_hex(canonical_str),
        }


class SequenceCounter:
    """
    Số thứ tự bản ghi, lưu ra file để lần chạy sau đếm tiếp như seq_no lưu trong NVS của ESP32.
    Nếu mỗi lần chạy bắt đầu từ một số khác, máy chủ sẽ hiểu nhầm là thiếu bản ghi.
    """

    def __init__(self, device_id: str, key_dir: Path = KEY_DIR) -> None:
        self._path = key_dir / f"{Path(device_id).name}_seq.txt"
        try:
            self.last = int(self._path.read_text())
        except (FileNotFoundError, ValueError):
            self.last = int(time.time()) % 10000 + 1000

    def next(self) -> int:
        self.last += 1
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(str(self.last))
        return self.last


def main() -> None:
    parser = argparse.ArgumentParser(description="In public key của thiết bị giả lập (tự sinh khóa nếu chưa có)")
    parser.add_argument("device_id", nargs="?", default=DEFAULT_DEVICE_ID)
    print(DeviceIdentity.load_or_create(parser.parse_args().device_id).public_key_pem(), end="")


if __name__ == "__main__":
    main()

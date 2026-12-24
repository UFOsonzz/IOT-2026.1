"""Xác thực toàn vẹn bản ghi đo: SHA-256 trên chuỗi chuẩn hóa và chữ ký ECDSA secp256r1."""

import hashlib
import re
from enum import Enum
from functools import lru_cache
from typing import Optional

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec


SHA256_HEX = re.compile(r"[0-9a-f]{64}")
# Chữ ký DER của P-256 dài tối đa 72 byte.
SIGNATURE_HEX = re.compile(r"(?:[0-9a-f]{2}){1,72}")


class SignatureStatus(str, Enum):
    VALID = "VALID"
    HASH_MISMATCH = "HASH_MISMATCH"
    SIGNATURE_INVALID = "SIGNATURE_INVALID"
    KEY_NOT_REGISTERED = "KEY_NOT_REGISTERED"


def build_canonical_string(
    device_id: str,
    seq_no: int,
    ts_rtc: int,
    temp_c: float,
    hum_pct: float,
    alert_code: int,
) -> str:
    """
    Tái tạo chuỗi chuẩn hóa (Canonical String) đúng theo Data Contract:
    "<device_id>|<seq_no>|<ts_rtc>|<temp_2dec>|<hum_2dec>|<alert_code>"
    Ví dụ: "GSP-TRUCK-01|1042|1761526800|4.25|62.50|0"
    """
    return f"{device_id}|{int(seq_no)}|{int(ts_rtc)}|{float(temp_c):.2f}|{float(hum_pct):.2f}|{int(alert_code)}"


def compute_sha256_hex(canonical_str: str) -> str:
    """Tính mã băm SHA-256 (64 ký tự hex chữ thường) của chuỗi chuẩn hóa."""
    return hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()


@lru_cache(maxsize=256)
def load_public_key(pem: str) -> Optional[ec.EllipticCurvePublicKey]:
    """Đọc public key PEM; trả về None nếu không phải khóa ECDSA secp256r1 hợp lệ."""
    try:
        key = serialization.load_pem_public_key(pem.encode("ascii"))
    except (ValueError, UnsupportedAlgorithm):
        return None
    if not isinstance(key, ec.EllipticCurvePublicKey) or not isinstance(key.curve, ec.SECP256R1):
        return None
    return key


def verify_signature(
    canonical_str: str,
    received_hash: str,
    signature_hex: str,
    public_key_pem: Optional[str],
) -> SignatureStatus:
    """
    Bản ghi chỉ hợp lệ khi mã băm khớp và chữ ký (DER, mã hóa hex) khớp với public key
    đã đăng ký. Mã băm khớp thôi là chưa đủ: kẻ tấn công có thể tự tính lại SHA-256.
    """
    if not SHA256_HEX.fullmatch(received_hash) or received_hash != compute_sha256_hex(canonical_str):
        return SignatureStatus.HASH_MISMATCH

    public_key = load_public_key(public_key_pem) if public_key_pem else None
    if public_key is None:
        return SignatureStatus.KEY_NOT_REGISTERED

    if not SIGNATURE_HEX.fullmatch(signature_hex):
        return SignatureStatus.SIGNATURE_INVALID
    try:
        public_key.verify(bytes.fromhex(signature_hex), canonical_str.encode("utf-8"), ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return SignatureStatus.SIGNATURE_INVALID
    return SignatureStatus.VALID

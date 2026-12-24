import json
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

FIXTURES = Path(__file__).parent / "fixtures"


def pem_of(private_key) -> str:
    return private_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()


def sign_hex(private_key, text: str) -> str:
    return private_key.sign(text.encode(), ec.ECDSA(hashes.SHA256())).hex()


@pytest.fixture
def device_key():
    return ec.generate_private_key(ec.SECP256R1())


@pytest.fixture
def firmware_vectors() -> dict:
    """Gói tin do chính mã nguồn firmware ký (tạo bởi firmware/test/host/test_crypto.cpp)."""
    return json.loads((FIXTURES / "firmware_vectors.json").read_text())

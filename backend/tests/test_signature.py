import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from app.signature import (
    SignatureStatus,
    build_canonical_string,
    compute_sha256_hex,
    load_public_key,
    verify_signature,
)
from tests.conftest import pem_of, sign_hex

CANONICAL = "GSP-TRUCK-01|1042|1761526800|4.25|62.50|0"


def canonical_of(packet: dict) -> str:
    fields = ("device_id", "seq_no", "ts_rtc", "temp_c", "hum_pct", "alert_code")
    return build_canonical_string(**{name: packet[name] for name in fields})


def test_canonical_string_matches_data_contract():
    assert build_canonical_string("GSP-TRUCK-01", 1042, 1761526800, 4.25, 62.5, 0) == CANONICAL


def test_accepts_packets_signed_by_firmware_code(firmware_vectors):
    assert len(firmware_vectors["packets"]) == 4
    for packet in firmware_vectors["packets"]:
        status = verify_signature(
            canonical_of(packet), packet["sha256_hash"], packet["ecdsa_sig"], firmware_vectors["public_key_pem"]
        )
        assert status is SignatureStatus.VALID, packet


def test_rejects_firmware_packet_with_changed_temperature(firmware_vectors):
    packet = {**firmware_vectors["packets"][1], "temp_c": 4.50, "alert_code": 0}
    status = verify_signature(
        canonical_of(packet), packet["sha256_hash"], packet["ecdsa_sig"], firmware_vectors["public_key_pem"]
    )
    assert status is SignatureStatus.HASH_MISMATCH


def test_rejects_changed_data_even_when_attacker_recomputes_hash(device_key):
    forged = CANONICAL.replace("4.25", "4.50")
    status = verify_signature(
        forged, compute_sha256_hex(forged), sign_hex(device_key, CANONICAL), pem_of(device_key)
    )
    assert status is SignatureStatus.SIGNATURE_INVALID


def test_rejects_signature_from_another_device(device_key):
    other = ec.generate_private_key(ec.SECP256R1())
    status = verify_signature(
        CANONICAL, compute_sha256_hex(CANONICAL), sign_hex(other, CANONICAL), pem_of(device_key)
    )
    assert status is SignatureStatus.SIGNATURE_INVALID


@pytest.mark.parametrize(
    "signature", ["", "UNSIGNED", "DUMMY_SIG_OK_ESP32_SECP256R1", "ab" * 32, "f" * 145, "chữ ký"]
)
def test_rejects_dummy_and_malformed_signatures(device_key, signature):
    status = verify_signature(CANONICAL, compute_sha256_hex(CANONICAL), signature, pem_of(device_key))
    assert status is SignatureStatus.SIGNATURE_INVALID


def test_only_canonical_hex_encoding_is_accepted(device_key):
    good_hash, good_sig, pem = compute_sha256_hex(CANONICAL), sign_hex(device_key, CANONICAL), pem_of(device_key)
    assert verify_signature(CANONICAL, good_hash, good_sig, pem) is SignatureStatus.VALID
    assert verify_signature(CANONICAL, good_hash.upper(), good_sig, pem) is SignatureStatus.HASH_MISMATCH
    spaced = " ".join(good_sig[i : i + 2] for i in range(0, len(good_sig), 2))
    for variant in (spaced, good_sig.upper(), good_sig + "\n"):
        assert verify_signature(CANONICAL, good_hash, variant, pem) is SignatureStatus.SIGNATURE_INVALID


def test_public_key_must_be_registered_p256(device_key):
    p384 = pem_of(ec.generate_private_key(ec.SECP384R1()))
    for pem in (None, "", "UNREGISTERED", "DUMMY_PUBLIC_KEY_SECP256R1", "khóa", p384):
        status = verify_signature(
            CANONICAL, compute_sha256_hex(CANONICAL), sign_hex(device_key, CANONICAL), pem
        )
        assert status is SignatureStatus.KEY_NOT_REGISTERED
    assert load_public_key(pem_of(device_key)) is not None

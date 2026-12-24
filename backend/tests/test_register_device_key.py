import pytest

from app import register_device_key as cli
from cryptography.hazmat.primitives.asymmetric import ec
from tests.conftest import pem_of


@pytest.fixture
def devices(monkeypatch):
    table = {"GSP-TRUCK-01": "UNREGISTERED"}

    def replace(device_id, new_pem, expected_pem):
        if table.get(device_id) != expected_pem:
            return False
        table[device_id] = new_pem
        return True

    monkeypatch.setattr(cli, "get_device_public_key", table.get)
    monkeypatch.setattr(cli, "replace_device_public_key", replace)
    return table


def test_registers_key_and_is_idempotent(devices, device_key):
    pem = pem_of(device_key)
    assert "Đã đăng ký" in cli.register_key("GSP-TRUCK-01", pem)
    assert devices["GSP-TRUCK-01"] == pem
    assert "đã đăng ký đúng" in cli.register_key("GSP-TRUCK-01", pem)


def test_accepts_serial_monitor_paste_with_timestamps(devices, device_key):
    pem = pem_of(device_key)
    pasted = "\r\n".join(f"10:21:33.456 > {line}" for line in ["[STATUS] SHT40=OK", *pem.splitlines(), "[SD] Ready"])
    cli.register_key("GSP-TRUCK-01", pasted)
    assert devices["GSP-TRUCK-01"] == pem


def test_active_key_needs_explicit_replace(devices, device_key):
    old = devices["GSP-TRUCK-01"] = pem_of(ec.generate_private_key(ec.SECP256R1()))
    with pytest.raises(cli.RegistrationError, match="--replace"):
        cli.register_key("GSP-TRUCK-01", pem_of(device_key))
    assert devices["GSP-TRUCK-01"] == old
    cli.register_key("GSP-TRUCK-01", pem_of(device_key), replace=True)
    assert devices["GSP-TRUCK-01"] == pem_of(device_key)


def test_rejects_unknown_device_and_bad_input(devices, device_key):
    with pytest.raises(cli.RegistrationError, match="không có trong bảng"):
        cli.register_key("GSP-UNKNOWN", pem_of(device_key))
    for text in ("", "hello", pem_of(ec.generate_private_key(ec.SECP384R1()))):
        with pytest.raises(cli.RegistrationError, match="secp256r1"):
            cli.register_key("GSP-TRUCK-01", text)


def test_reports_concurrent_change(devices, device_key, monkeypatch):
    monkeypatch.setattr(cli, "replace_device_public_key", lambda *a, **k: False)
    with pytest.raises(cli.RegistrationError, match="tiến trình khác"):
        cli.register_key("GSP-TRUCK-01", pem_of(device_key))

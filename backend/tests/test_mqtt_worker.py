import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app import mqtt_worker
from app.signature import build_canonical_string, compute_sha256_hex
from tests.conftest import pem_of, sign_hex


@pytest.fixture
def worker(monkeypatch, device_key):
    saved = []
    monkeypatch.setattr(mqtt_worker, "get_device_public_key", {"GSP-TRUCK-01": pem_of(device_key)}.get)
    monkeypatch.setattr(mqtt_worker, "insert_telemetry", lambda record: saved.append(record) or True)
    instance = mqtt_worker.GSPMqttWorker(event_queue=MagicMock(), loop=MagicMock())
    instance.saved = saved
    return instance


def signed_payload(key, **changes) -> dict:
    data = {"device_id": "GSP-TRUCK-01", "seq_no": 7, "ts_rtc": 1761526800, "temp_c": 4.25,
            "hum_pct": 62.5, "alert_code": 0}
    canonical = build_canonical_string(**data)
    return {**data, "bat_v": 4.1, "sha256_hash": compute_sha256_hex(canonical),
            "ecdsa_sig": sign_hex(key, canonical), **changes}


def receive(worker, payload: dict, channel: str = "telemetry") -> dict:
    topic = f"gsp/v1/GSP-TRUCK-01/{channel}"
    worker._on_message(None, None, SimpleNamespace(topic=topic, payload=json.dumps(payload).encode()))
    return worker.saved[-1]


def test_genuine_packet_is_verified(worker, device_key):
    record = receive(worker, signed_payload(device_key))
    assert record["sig_verified"] is True and record["is_backfill"] is False


def test_backfill_uses_the_same_verification(worker, device_key):
    assert receive(worker, signed_payload(device_key), "sync")["sig_verified"] is True
    record = receive(worker, signed_payload(device_key, temp_c=4.5), "sync")
    assert record["sig_verified"] is False and record["is_backfill"] is True


def test_dummy_signature_is_stored_but_not_verified(worker, device_key):
    record = receive(worker, signed_payload(device_key, ecdsa_sig="DUMMY_SIG_OK_ESP32_SECP256R1"))
    assert record["sig_verified"] is False


def test_unregistered_device_is_reported_separately(worker, device_key, monkeypatch, caplog):
    monkeypatch.setattr(mqtt_worker, "get_device_public_key", lambda _: "UNREGISTERED")
    assert receive(worker, signed_payload(device_key))["sig_verified"] is False
    assert "chưa đăng ký public key" in caplog.text and "GIẢ MẠO" not in caplog.text

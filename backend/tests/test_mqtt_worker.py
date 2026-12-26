import json
import time
from types import SimpleNamespace
from unittest.mock import MagicMock

import psycopg2
import pytest

from app import mqtt_worker
from app.signature import build_canonical_string, compute_sha256_hex
from tests.conftest import pem_of, sign_hex


@pytest.fixture
def worker(monkeypatch, device_key):
    saved = []
    monkeypatch.setattr(mqtt_worker, "get_device_public_key", {"GSP-TRUCK-01": pem_of(device_key)}.get)
    monkeypatch.setattr(mqtt_worker, "insert_telemetry", lambda record: saved.append(record) or True)
    monkeypatch.setattr(mqtt_worker, "is_telemetry_stored", lambda record: False)
    monkeypatch.setattr(mqtt_worker, "insert_alert", lambda record: 1)
    monkeypatch.setattr(mqtt_worker, "update_device_status", lambda *args: None)
    monkeypatch.setattr(mqtt_worker, "record_sensor_state", lambda *args: True)
    audits = []
    monkeypatch.setattr(mqtt_worker, "insert_audit_log", lambda *args: audits.append(args))
    instance = mqtt_worker.GSPMqttWorker(event_queue=MagicMock(), loop=MagicMock(), notifier=MagicMock())
    instance.loop.is_closed.return_value = False
    instance.saved = saved
    instance.audits = audits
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


def test_oversized_forged_fields_are_kept_as_evidence(worker, device_key):
    record = receive(worker, signed_payload(device_key, sha256_hash="a" * 500, ecdsa_sig="b" * 500))
    assert record["sig_verified"] is False
    assert len(record["sha256_hash"]) == 64 and len(record["ecdsa_sig"]) == 160


@pytest.mark.parametrize("field", ["temp_c", "hum_pct", "bat_v"])
def test_non_finite_measurements_are_rejected(worker, device_key, field, caplog):
    topic = "gsp/v1/GSP-TRUCK-01/telemetry"
    body = json.dumps(signed_payload(device_key, **{field: float("nan")})).encode()
    worker._on_message(None, None, SimpleNamespace(topic=topic, payload=body))
    assert worker.saved == [] and "không phải số hữu hạn" in caplog.text


def send_alert(worker, **changes) -> None:
    alert = {"device_id": "GSP-TRUCK-01", "seq_no": 8, "ts_rtc": int(time.time()), "alert_code": 1,
             "temp_c": "9.50", "hum_pct": "70.00", "message": "x", **changes}
    worker._on_message(
        None, None, SimpleNamespace(topic="gsp/v1/GSP-TRUCK-01/alert", payload=json.dumps(alert).encode())
    )


@pytest.mark.parametrize(
    ("changes", "reason"),
    [({"temp_c": 4.5}, "HASH_MISMATCH"), ({"ecdsa_sig": "UNSIGNED"}, "SIGNATURE_INVALID")],
)
def test_tampering_is_audited_and_sent_to_telegram(worker, device_key, changes, reason):
    receive(worker, signed_payload(device_key, **changes))
    (event_type, device_id, _, metadata), = worker.audits
    assert (event_type, device_id, metadata["reason"]) == ("TAMPER_DETECTED", "GSP-TRUCK-01", reason)
    key, text = worker.notifier.notify.call_args.args
    assert key == ("GSP-TRUCK-01", "TAMPER") and "GIẢ MẠO" in text and "#7" in text


def test_genuine_and_unregistered_packets_raise_no_incident(worker, device_key, monkeypatch):
    receive(worker, signed_payload(device_key))
    monkeypatch.setattr(mqtt_worker, "get_device_public_key", lambda _: "UNREGISTERED")
    receive(worker, signed_payload(device_key))
    assert worker.audits == [] and not worker.notifier.notify.called


def test_duplicate_forgery_is_reported_unless_it_is_a_redelivery(worker, device_key, monkeypatch):
    monkeypatch.setattr(mqtt_worker, "insert_telemetry", lambda record: worker.saved.append(record) or False)
    receive(worker, signed_payload(device_key, temp_c=4.5))
    assert worker.audits[0][3]["stored_in_telemetry_logs"] is False
    monkeypatch.setattr(mqtt_worker, "is_telemetry_stored", lambda record: True)
    receive(worker, signed_payload(device_key, temp_c=4.5))
    assert len(worker.audits) == 1 and worker.notifier.notify.call_count == 1


def test_live_violation_notifies_with_measured_values(worker):
    send_alert(worker)
    key, text = worker.notifier.notify.call_args.args
    assert key == ("GSP-TRUCK-01", "VIOLATION", 1)
    assert "9.50°C (cao hơn ngưỡng trên)" in text and "CẢNH BÁO NHIỆT ĐỘ" in text


def test_backfilled_violation_goes_to_the_digest(worker):
    send_alert(worker, ts_rtc=int(time.time()) - 3600, alert_code=2, temp_c="1.00")
    assert worker.notifier.notify_late_violation.call_args.args[0]["temp_c"] == 1.0
    assert not worker.notifier.notify.called


@pytest.mark.parametrize("alert_code", [0, 3, 100])
def test_unknown_alert_code_cannot_bypass_the_cooldown(worker, alert_code, caplog):
    send_alert(worker, alert_code=alert_code)
    assert not worker.notifier.notify.called and "alert_code không hợp lệ" in caplog.text


def test_redelivered_alert_is_not_notified_again(worker, monkeypatch):
    monkeypatch.setattr(mqtt_worker, "insert_alert", lambda record: None)
    send_alert(worker)
    assert not worker.notifier.notify.called


def test_alert_is_still_sent_when_database_is_down_but_not_for_unknown_device(worker, monkeypatch):
    def fail(error):
        def insert(record):
            raise error
        return insert

    monkeypatch.setattr(mqtt_worker, "insert_alert", fail(psycopg2.errors.ForeignKeyViolation()))
    send_alert(worker)
    assert not worker.notifier.notify.called
    monkeypatch.setattr(mqtt_worker, "insert_alert", fail(psycopg2.OperationalError("down")))
    send_alert(worker)
    assert worker.notifier.notify.call_count == 1


def send_status(worker, **payload) -> dict:
    topic = "gsp/v1/GSP-TRUCK-01/status"
    worker._on_message(None, None, SimpleNamespace(topic=topic, payload=json.dumps(payload).encode()))
    return worker.loop.call_soon_threadsafe.call_args.args[1]["data"]


def test_sensor_fault_reaches_dashboard_and_telegram(worker):
    event = send_status(worker, state="ONLINE", sensor="ERROR")
    assert event["is_online"] is True and event["sensor_ok"] is False
    notice, = worker.notifier.notify_sensor.call_args.args
    assert (notice.device_id, notice.sensor_ok) == ("GSP-TRUCK-01", False)


@pytest.mark.parametrize("payload", [{"state": "OFFLINE"}, {"state": "ONLINE"}, {"state": "ONLINE", "sensor": "???"}])
def test_status_without_sensor_field_keeps_the_known_state(worker, payload):
    assert send_status(worker, **payload)["sensor_ok"] is None
    assert not worker.notifier.notify_sensor.called


def test_retained_sensor_state_is_not_notified_again(worker, monkeypatch):
    monkeypatch.setattr(mqtt_worker, "record_sensor_state", lambda *args: False)
    send_status(worker, state="ONLINE", sensor="ERROR")
    assert not worker.notifier.notify_sensor.called


def test_sensor_fault_is_still_sent_when_database_is_down(worker, monkeypatch):
    def fail(*args):
        raise psycopg2.OperationalError("down")

    monkeypatch.setattr(mqtt_worker, "record_sensor_state", fail)
    send_status(worker, state="ONLINE", sensor="OK")
    assert not worker.notifier.notify_sensor.called
    send_status(worker, state="ONLINE", sensor="ERROR")
    assert worker.notifier.notify_sensor.call_count == 1

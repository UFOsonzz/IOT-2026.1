"""Kiểm thử SQL trên TimescaleDB thật. Chạy: docker compose exec -e RUN_DB_TESTS=1 backend python -m pytest"""

import os
import time
import uuid

import pytest

from app import db

pytestmark = pytest.mark.skipif(os.getenv("RUN_DB_TESTS") != "1", reason="cần TimescaleDB (RUN_DB_TESTS=1)")


def execute(sql: str, params: tuple = ()) -> list[dict]:
    conn = db.get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()] if cur.description else []
    finally:
        conn.close()


@pytest.fixture
def device_id():
    # Bảng telemetry_logs bất biến nên mỗi lần chạy dùng một thiết bị mới thay vì dọn dữ liệu.
    name = f"TEST-{uuid.uuid4().hex[:12]}"
    execute(
        "INSERT INTO devices (device_id, device_name, storage_type, ecdsa_pub_key, mqtt_token_hash) "
        "VALUES (%s, 'pytest', 'MEDICAL_2_8C', 'UNREGISTERED', 'x')",
        (name,),
    )
    return name


def test_public_key_replacement_is_atomic_and_audited(device_id):
    assert db.get_device_public_key(device_id) == "UNREGISTERED"
    assert db.get_device_public_key("NO-SUCH-DEVICE") is None
    assert db.replace_device_public_key(device_id, "NEW", expected_pem="STALE") is False
    assert db.replace_device_public_key(device_id, "NEW", expected_pem="UNREGISTERED") is True
    assert db.get_device_public_key(device_id) == "NEW"
    logs = execute("SELECT event_type, metadata FROM audit_logs WHERE device_id = %s", (device_id,))
    assert logs == [
        {"event_type": "DEVICE_KEY_REGISTERED", "metadata": {"old_key": "UNREGISTERED", "new_key": "NEW"}}
    ]


def test_redelivered_alert_is_stored_once(device_id):
    alert = {"device_id": device_id, "seq_no": 5, "alert_code": 1, "temp_c": 9.5, "hum_pct": 60,
             "message": "quá nhiệt", "ts_rtc": int(time.time())}
    assert db.insert_alert(alert) is not None
    assert db.insert_alert(alert) is None
    assert db.insert_alert({**alert, "seq_no": 6, "ts_rtc": alert["ts_rtc"] + 10}) is not None
    assert execute("SELECT COUNT(*) AS n FROM alerts WHERE device_id = %s", (device_id,))[0]["n"] == 2


def test_resynced_telemetry_is_stored_once_with_full_length_signature(device_id):
    record = {"device_id": device_id, "seq_no": 1, "ts_rtc": int(time.time()), "temp_c": 4.25, "hum_pct": 62.5,
              "bat_v": 4.1, "sha256_hash": "a" * 64, "ecdsa_sig": "f" * 144, "sig_verified": True}
    assert db.insert_telemetry(record) is True
    assert db.insert_telemetry({**record, "is_backfill": True}) is False
    summary = db.verify_device_chain(device_id)
    assert summary["total_records"] == 1 and summary["chain_intact"] is True

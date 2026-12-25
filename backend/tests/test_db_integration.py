"""Kiểm thử SQL trên TimescaleDB thật. Chạy: docker compose exec -e RUN_DB_TESTS=1 backend python -m pytest"""

import os
import time
import uuid

import psycopg2
import pytest

from app import command_replies, db, sequence_gaps, status_queries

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


def audit_events(device_id) -> list[str]:
    rows = execute("SELECT event_type FROM audit_logs WHERE device_id = %s ORDER BY audit_id", (device_id,))
    return [row["event_type"] for row in rows]


def telemetry(device_id, index=0, **changes) -> dict:
    return {"device_id": device_id, "seq_no": index, "ts_rtc": 1_790_000_000 + 10 * index, "temp_c": 4.25,
            "hum_pct": 62.5, "bat_v": 4.1, "alert_code": 0, "sha256_hash": "a" * 64, "ecdsa_sig": "ff",
            "sig_verified": True, **changes}


def test_alert_and_audit_row_are_written_together(device_id):
    alert = {"device_id": device_id, "seq_no": 5, "alert_code": 1, "temp_c": 9.5, "hum_pct": 60,
             "message": "quá nhiệt", "ts_rtc": int(time.time())}
    alert_id = db.insert_alert(alert)
    db.insert_alert(alert)
    rows = execute("SELECT event_type, actor, metadata FROM audit_logs WHERE device_id = %s", (device_id,))
    assert len(rows) == 1 and rows[0]["event_type"] == "THRESHOLD_VIOLATION" and rows[0]["actor"] == "MQTT_WORKER"
    assert rows[0]["metadata"]["alert_id"] == alert_id and rows[0]["metadata"]["temp_c"] == 9.5


def test_alert_of_unknown_device_is_refused():
    with pytest.raises(psycopg2.errors.ForeignKeyViolation):
        db.insert_alert({"device_id": "NO-SUCH", "seq_no": 1, "ts_rtc": int(time.time())})


def test_connectivity_is_audited_only_on_change(device_id):
    db.update_device_status(device_id, True)
    db.update_device_status(device_id, True)  # retained message sau khi Backend khởi động lại
    db.update_device_status(device_id, False)
    db.insert_telemetry(telemetry(device_id))  # đặt is_online = TRUE
    db.update_device_status(device_id, False)
    db.update_device_status(device_id, True)
    assert audit_events(device_id) == ["DEVICE_ONLINE", "DEVICE_OFFLINE", "DEVICE_ONLINE"]
    db.update_device_status("NO-SUCH", True)
    assert audit_events("NO-SUCH") == []


def test_redelivery_is_distinguished_from_forgery(device_id):
    record = telemetry(device_id, temp_c=4.33)
    db.insert_telemetry(record)
    assert db.is_telemetry_stored(record) is True
    assert db.is_telemetry_stored({**record, "temp_c": 5.0}) is False


def test_time_range_and_cursor_paginate_without_gaps(device_id):
    for index in range(7):
        db.insert_telemetry(telemetry(device_id, index))
    low, high = (db.parse_timestamp(1_790_000_000 + 10 * i) for i in (1, 5))
    seen, cursor, more = [], None, True
    while more:
        page, more = db.get_device_telemetry(device_id, 2, cursor, low, high)
        seen += [row["seq_no"] for row in page]
        cursor = page[-1]["ts_rtc"]
    assert seen == [5, 4, 3, 2, 1]
    assert [row["seq_no"] for row in db.iter_device_telemetry(device_id, low, high)] == [1, 2, 3, 4, 5]
    _, more = db.get_device_telemetry(device_id, 7)
    assert more is False


def test_audit_failure_does_not_raise(device_id, caplog):
    db.insert_audit_log("X" * 51, device_id, "quá dài", {})
    assert "audit_logs" in caplog.text and audit_events(device_id) == []


def test_sensor_state_is_audited_only_on_change(device_id):
    def sensor_ok():
        return next(row for row in db.get_devices() if row["device_id"] == device_id)["sensor_ok"]

    assert db.record_sensor_state(device_id, True) is False and sensor_ok() is True
    assert db.record_sensor_state(device_id, False) is True and sensor_ok() is False
    assert db.record_sensor_state(device_id, False) is False
    assert db.record_sensor_state(device_id, True) is True and sensor_ok() is True
    assert audit_events(device_id) == ["SENSOR_FAULT", "SENSOR_RECOVERED"]
    assert db.record_sensor_state("NO-SUCH", False) is False and audit_events("NO-SUCH") == []


# --- Phát hiện bản ghi bị thiếu ---

@pytest.fixture
def settled(monkeypatch):
    """Coi mọi khoảng trống là đã ổn định, không phải chờ đẩy bù."""
    monkeypatch.setattr(sequence_gaps, "SETTLE_SECONDS", 0)


def store(device_id, *indexes, **changes):
    for index in indexes:
        db.insert_telemetry(telemetry(device_id, index, **changes))


def ranges(device_id, *bounds) -> list[tuple]:
    items = sequence_gaps.find_sequence_gaps(device_id, *bounds)["items"]
    return [(gap["first_seq"], gap["last_seq"], gap["missing_count"]) for gap in items]


def test_deleted_records_are_reported_with_their_time_window(device_id, settled):
    store(device_id, 1, 2, 4, 5, 9)
    result = sequence_gaps.find_sequence_gaps(device_id)
    assert ranges(device_id) == [(6, 8, 3), (3, 3, 1)]
    assert (result["gap_count"], result["missing_records"], result["pending_records"]) == (2, 4, 0)
    newest = result["items"][0]
    assert (newest["after_ts"], newest["before_ts"]) == tuple(db.parse_timestamp(1_790_000_000 + 10 * i) for i in (5, 9))
    assert ranges(device_id, None, db.parse_timestamp(1_790_000_050)) == [(3, 3, 1)]


def test_audit_is_incomplete_until_the_missing_record_arrives(device_id, settled):
    store(device_id, 1, 3)
    audit = sequence_gaps.audit_device_chain(device_id)
    assert (audit["gsp_compliance_status"], audit["chain_intact"], audit["missing_records"]) == ("INCOMPLETE", False, 1)
    store(device_id, 2, is_backfill=True)
    audit = sequence_gaps.audit_device_chain(device_id)
    assert (audit["gsp_compliance_status"], audit["chain_intact"], audit["missing_records"]) == ("VERIFIED", True, 0)


def test_gap_is_pending_while_the_card_may_still_be_syncing(device_id):
    store(device_id, 1, 5)
    result = sequence_gaps.find_sequence_gaps(device_id)
    assert (result["gap_count"], result["missing_records"], result["pending_records"]) == (0, 0, 3)
    assert result["items"][0]["is_settled"] is False
    assert sequence_gaps.audit_device_chain(device_id)["gsp_compliance_status"] == "VERIFIED"


def test_tampered_record_is_not_missing_but_cannot_hide_or_invent_a_gap(device_id, settled):
    store(device_id, 1, 2, 5, 6)
    store(device_id, 3, sig_verified=False)
    assert ranges(device_id) == [(3, 4, 1)]
    db.insert_telemetry(telemetry(device_id, 7, seq_no=40, sig_verified=False))
    store(device_id, 8)
    assert ranges(device_id) == [(7, 7, 1), (3, 4, 1)]
    assert sequence_gaps.audit_device_chain(device_id)["gsp_compliance_status"] == "COMPROMISED"


def test_changing_data_source_or_restarting_the_counter_is_not_a_gap(device_id, settled):
    store(device_id, 1, 2)
    db.insert_telemetry(telemetry(device_id, 3, seq_no=5000))  # Simulator
    db.insert_telemetry(telemetry(device_id, 4, seq_no=3))     # quay lại mạch thật
    assert ranges(device_id) == []


def test_registering_a_new_key_starts_a_new_numbering(device_id, settled):
    store(device_id, 1)
    db.replace_device_public_key(device_id, "NEW", expected_pem="UNREGISTERED")
    store(device_id, 5000, 5002)
    assert ranges(device_id) == [(5001, 5001, 1)]


def test_gap_crossing_the_start_of_the_window_is_reported(device_id, settled):
    store(device_id, 1, 3, 9)
    assert ranges(device_id, db.parse_timestamp(1_790_000_060)) == [(4, 8, 5)]


def test_records_stored_out_of_time_order_are_not_missing(device_id, settled):
    store(device_id, 100, 104)
    for offset, seq in enumerate((101, 102, 103)):
        db.insert_telemetry(telemetry(device_id, 80 + offset, seq_no=seq))
    assert ranges(device_id) == []


# --- Truy vấn cho lệnh Telegram ---

def test_temperature_summary_ignores_unverified_and_out_of_range_rows(device_id):
    readings = [(0, 1.5, True), (1, 2.0, True), (2, 8.0, True), (3, 30.0, False), (4, 9.0, True)]
    for index, temp, verified in readings:
        db.insert_telemetry(telemetry(device_id, index, temp_c=temp, sig_verified=verified))
    low, high = (db.parse_timestamp(1_790_000_000 + 10 * i) for i in (0, 4))

    def summary(from_ts, to_ts):
        rows = status_queries.get_temperature_summary(from_ts, to_ts)
        return next(row for row in rows if row["device_id"] == device_id)

    result = summary(low, high)
    assert (result["readings"], result["unverified"], result["violations"]) == (3, 1, 1)
    assert (result["min_temp_c"], result["max_temp_c"]) == (1.5, 8.0)
    assert result["avg_temp_c"] == pytest.approx(11.5 / 3)
    empty = summary(db.parse_timestamp(1), db.parse_timestamp(2))
    assert (empty["readings"], empty["unverified"], empty["min_temp_c"]) == (0, 0, None)


def test_recent_alerts_are_newest_first(device_id):
    future = 4_000_000_000  # mới hơn mọi cảnh báo khác trong CSDL
    for index in (1, 3, 2):
        db.insert_alert({"device_id": device_id, "seq_no": index, "alert_code": 2, "temp_c": index,
                         "hum_pct": 60, "ts_rtc": future + index})
    assert [row["temp_c"] for row in status_queries.get_recent_alerts(2)] == [3.0, 2.0]


def test_last_tampering_is_read_from_the_audit_log(device_id):
    assert status_queries.get_last_tampering(device_id) is None
    for reason in ("HASH_MISMATCH", "SIGNATURE_INVALID"):
        db.insert_audit_log("TAMPER_DETECTED", device_id, "x", {"reason": reason})
    event = status_queries.get_last_tampering(device_id)
    assert (event["reason"], event["total"]) == ("SIGNATURE_INVALID", 2)


def test_every_command_runs_against_the_real_schema(device_id):
    db.insert_telemetry(telemetry(device_id))
    now = db.parse_timestamp(1_790_000_000)
    for name in command_replies.COMMANDS:
        assert command_replies.build_reply(name, now)
    assert device_id in command_replies.build_reply("nhietdo", now)

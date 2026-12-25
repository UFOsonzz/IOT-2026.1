import asyncio
import csv
import io
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import main
from app.csv_export import CSV_HEADER, ROWS_PER_CHUNK, export_filename, stream_csv
from app.signature import build_canonical_string

T0 = datetime(2026, 12, 24, 3, 0, tzinfo=timezone.utc)
URL = "/api/v1/devices/GSP-TRUCK-01/telemetry"


def record(index: int = 0, **changes) -> dict:
    ts = T0 + timedelta(seconds=10 * index)
    return {"log_id": index, "device_id": "GSP-TRUCK-01", "seq_no": index, "ts_rtc": ts,
            "ts_epoch": int(ts.timestamp()), "received_at": ts, "is_backfill": False, "temp_c": 4.5,
            "hum_pct": 60.0, "bat_v": 4.1, "alert_code": 0, "sha256_hash": "a" * 64, "ecdsa_sig": "30",
            "sig_verified": True, **changes}


@pytest.fixture
def client():
    # Không dùng "with" để khỏi chạy lifespan (MQTT, UDP).
    return TestClient(main.app)


@pytest.fixture
def queries(monkeypatch):
    calls = []
    monkeypatch.setattr(
        main, "get_device_telemetry", lambda **kwargs: calls.append(kwargs) or ([record(1), record(0)], True)
    )
    return calls


def test_time_range_is_parsed_to_utc(client, queries):
    response = client.get(URL, params={"from": "2026-12-24T10:00:00+07:00", "to": "2026-12-24T04:00:00Z", "limit": 2})
    assert response.status_code == 200
    assert queries[0]["from_ts"] == T0 and queries[0]["to_ts"] == T0 + timedelta(hours=1)
    assert response.json()["next_cursor"] == T0.isoformat()


def test_last_page_has_no_cursor(client, monkeypatch):
    monkeypatch.setattr(main, "get_device_telemetry", lambda **kwargs: ([record()], False))
    assert client.get(URL, params={"limit": 1}).json()["next_cursor"] is None


@pytest.mark.parametrize("path", ["", "/export"])
@pytest.mark.parametrize(
    "params", [{"from": "hôm qua"}, {"to": "1e300"}, {"from": "nan"}, {"from": "200", "to": "100"}]
)
def test_invalid_range_is_rejected(client, queries, path, params):
    response = client.get(URL + path, params=params)
    assert response.status_code == 400 and "Tham số" in response.json()["detail"]
    assert queries == []


def test_gaps_are_filtered_by_time_range(client, monkeypatch):
    calls = []
    monkeypatch.setattr(main, "find_sequence_gaps", lambda *args: calls.append(args) or {"missing_records": 1})
    url = "/api/v1/devices/GSP-TRUCK-01/gaps"
    assert client.get(url, params={"from": "2026-12-24T03:00:00Z"}).json() == {"missing_records": 1}
    assert calls == [("GSP-TRUCK-01", T0, None)]
    assert client.get(url, params={"from": "200", "to": "100"}).status_code == 400


def test_invalid_cursor_is_rejected(client, queries):
    assert client.get(URL, params={"cursor": "abc"}).status_code == 400


def test_database_error_is_hidden(client, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("password=secret")

    monkeypatch.setattr(main, "get_device_telemetry", fail)
    monkeypatch.setattr(main, "iter_device_telemetry", fail)
    monkeypatch.setattr(main, "find_sequence_gaps", fail)
    for url in (URL, URL + "/export", "/api/v1/devices/GSP-TRUCK-01/gaps"):
        response = client.get(url)
        assert response.status_code == 500 and "secret" not in response.text


def generate(records: list[dict]):
    yield from records


def test_export_closes_the_database_cursor_when_client_disconnects(monkeypatch):
    closed = []

    def endless(*args):
        try:
            index = 0
            while True:
                yield record(index)
                index += 1
        finally:
            closed.append(True)

    monkeypatch.setattr(main, "iter_device_telemetry", endless)
    response = main.api_export_device_telemetry("GSP-TRUCK-01", None, None)

    async def receive():
        return {"type": "http.disconnect"}

    async def send(message):
        await asyncio.sleep(0)

    asyncio.run(asyncio.wait_for(response({"type": "http", "asgi": {}}, receive, send), 10))
    assert closed == [True]


def parse(text: str) -> list[dict]:
    assert text.startswith("\ufeff")
    return list(csv.DictReader(io.StringIO(text[1:])))


def test_export_downloads_filtered_csv(client, monkeypatch):
    calls = []
    monkeypatch.setattr(main, "iter_device_telemetry", lambda *args: calls.append(args) or generate([record(0), record(1)]))
    response = client.get(URL + "/export", params={"from": "2026-12-24T03:00:00Z"})
    assert response.headers["content-disposition"] == (
        'attachment; filename="gsp_GSP-TRUCK-01_20261224T030000Z_nay.csv"'
    )
    assert calls == [("GSP-TRUCK-01", T0, None)]
    rows = parse(response.text)
    assert [row["seq_no"] for row in rows] == ["0", "1"]
    # Đủ dữ liệu để dựng lại Canonical String từ file CSV.
    first = rows[0]
    assert "|".join(first[c] for c in ("device_id", "seq_no", "ts_epoch", "temp_c", "hum_pct", "alert_code")) == (
        build_canonical_string("GSP-TRUCK-01", 0, int(T0.timestamp()), 4.5, 60, 0)
    )


def test_export_without_data_returns_header_only(client, monkeypatch):
    monkeypatch.setattr(main, "iter_device_telemetry", lambda *args: generate([]))
    assert client.get(URL + "/export").text == "\ufeff" + ",".join(CSV_HEADER) + "\r\n"


def test_forged_fields_cannot_become_spreadsheet_formulas():
    text = "".join(stream_csv([record(sha256_hash='=HYPERLINK("http://x")', ecdsa_sig="@SUM(1)")]))
    row = parse(text)[0]
    assert row["sha256_hash"].startswith("'=") and row["ecdsa_sig"] == "'@SUM(1)"


def test_large_export_is_split_into_chunks():
    chunks = list(stream_csv(record(i) for i in range(ROWS_PER_CHUNK + 1)))
    assert len(chunks) == 3 and len(parse("".join(chunks))) == ROWS_PER_CHUNK + 1


def test_filename_is_safe_for_headers():
    assert export_filename('a"\r\nX: 1', None, T0) == "gsp_a___X__1_dau_20261224T030000Z.csv"

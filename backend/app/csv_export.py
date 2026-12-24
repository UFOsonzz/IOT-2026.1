"""Chuyển lịch sử đo thành file CSV phục vụ thanh tra GSP."""

import csv
import io
import re
from datetime import datetime, timezone
from itertools import islice
from typing import Any, Iterable, Iterator, Optional

ROWS_PER_CHUNK = 500
# BOM giúp Excel nhận đúng bảng mã UTF-8.
UTF8_BOM = "\ufeff"
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

CSV_HEADER = [
    "device_id", "seq_no", "ts_rtc_utc", "ts_epoch", "received_at_utc", "is_backfill",
    "temp_c", "hum_pct", "bat_v", "alert_code", "sig_verified", "sha256_hash", "ecdsa_sig",
]


def _safe_text(value: str) -> str:
    """Mã băm và chữ ký của gói tin giả là chuỗi tùy ý: chặn Excel chạy chúng như công thức."""
    return f"'{value}" if value.startswith(FORMULA_PREFIXES) else value


def _utc_text(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _to_row(record: dict[str, Any]) -> list[Any]:
    # Số đo giữ 2 chữ số thập phân như Canonical String để kiểm tra lại được chữ ký từ file này.
    return [
        _safe_text(record["device_id"]),
        record["seq_no"],
        _utc_text(record["ts_rtc"]),
        record["ts_epoch"],
        _utc_text(record["received_at"]),
        str(record["is_backfill"]).lower(),
        f"{record['temp_c']:.2f}",
        f"{record['hum_pct']:.2f}",
        f"{record['bat_v']:.2f}",
        record["alert_code"],
        str(record["sig_verified"]).lower(),
        _safe_text(record["sha256_hash"]),
        _safe_text(record["ecdsa_sig"]),
    ]


def _encode(rows: Iterable[list[Any]]) -> str:
    buffer = io.StringIO()
    csv.writer(buffer).writerows(rows)
    return buffer.getvalue()


def stream_csv(records: Iterable[dict[str, Any]]) -> Iterator[str]:
    """Sinh nội dung CSV theo từng khối để không giữ toàn bộ dữ liệu trong RAM."""
    yield UTF8_BOM + _encode([CSV_HEADER])
    iterator = iter(records)
    while batch := list(islice(iterator, ROWS_PER_CHUNK)):
        yield _encode(_to_row(record) for record in batch)


def export_filename(device_id: str, from_ts: Optional[datetime], to_ts: Optional[datetime]) -> str:
    safe_device = re.sub(r"[^A-Za-z0-9_-]", "_", device_id)
    bounds = [f"{ts:%Y%m%dT%H%M%SZ}" if ts else name for ts, name in ((from_ts, "dau"), (to_ts, "nay"))]
    return f"gsp_{safe_device}_{bounds[0]}_{bounds[1]}.csv"

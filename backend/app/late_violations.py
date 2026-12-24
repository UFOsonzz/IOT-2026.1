"""Gộp các vi phạm nhiệt độ gửi trễ (đẩy bù từ thẻ MicroSD) thành một tin tóm tắt."""

import threading
from dataclasses import dataclass, replace
from typing import Any, Callable

QUIET_SECONDS = 15


@dataclass(frozen=True)
class LateSummary:
    device_id: str
    alert_code: int
    count: int
    min_temp_c: float
    max_temp_c: float
    first_ts: int
    last_ts: int
    opened_at: float
    updated_at: float


class LateViolationDigest:
    """
    Dữ liệu tồn được đẩy lên trong vài giây, nên cooldown theo thời gian nhận sẽ che mất các đợt
    vi phạm sau. Tin tóm tắt được gửi khi hết dữ liệu mới, hoặc sau max_age_seconds nếu vẫn còn đến.
    """

    def __init__(self, max_age_seconds: float, clock: Callable[[], float]) -> None:
        self._max_age = max_age_seconds
        self._clock = clock
        self._pending: dict[tuple[str, int], LateSummary] = {}
        self._lock = threading.Lock()

    def add(self, alert: dict[str, Any]) -> None:
        key = (alert["device_id"], alert["alert_code"])
        temp, ts, now = alert["temp_c"], alert["ts_rtc"], self._clock()
        with self._lock:
            current = self._pending.get(key) or LateSummary(*key, 0, temp, temp, ts, ts, now, now)
            self._pending[key] = replace(
                current,
                count=current.count + 1,
                min_temp_c=min(current.min_temp_c, temp),
                max_temp_c=max(current.max_temp_c, temp),
                first_ts=min(current.first_ts, ts),
                last_ts=max(current.last_ts, ts),
                updated_at=now,
            )

    def pop_ready(self) -> list[LateSummary]:
        now = self._clock()
        with self._lock:
            ready = {
                key: summary
                for key, summary in self._pending.items()
                if now - summary.updated_at >= QUIET_SECONDS or now - summary.opened_at >= self._max_age
            }
            self._pending = {key: value for key, value in self._pending.items() if key not in ready}
        return list(ready.values())

    def __len__(self) -> int:
        with self._lock:
            return len(self._pending)

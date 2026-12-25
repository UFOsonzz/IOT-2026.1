"""Chọn thời điểm báo Telegram khi cảm biến của thiết bị mất tín hiệu hoặc hoạt động trở lại."""

import threading
from dataclasses import dataclass
from typing import Callable

MIN_INTERVAL_SECONDS = 30


@dataclass(frozen=True)
class SensorNotice:
    device_id: str
    sensor_ok: bool
    changed_at: int


@dataclass(frozen=True)
class _Sent:
    sensor_ok: bool
    at: float


class SensorStateDigest:
    """
    Lần đổi trạng thái đầu tiên được báo ngay; các lần sau của cùng thiết bị cách nhau ít nhất
    MIN_INTERVAL_SECONDS để dây lỏng không làm tràn Telegram. Khác với cooldown thông thường,
    trạng thái cuối cùng luôn được báo: người vận hành không bị bỏ lại với tin "đã hồi phục" cũ.
    """

    def __init__(self, clock: Callable[[], float]) -> None:
        self._clock = clock
        self._pending: dict[str, SensorNotice] = {}
        self._sent: dict[str, _Sent] = {}
        self._lock = threading.Lock()

    def update(self, notice: SensorNotice) -> None:
        with self._lock:
            self._pending[notice.device_id] = notice

    def pop_ready(self) -> list[SensorNotice]:
        now = self._clock()
        with self._lock:
            due = {device_id: notice for device_id, notice in self._pending.items() if self._is_due(device_id, now)}
            self._pending = {key: value for key, value in self._pending.items() if key not in due}
            ready = [notice for notice in due.values() if self._differs_from_last_sent(notice)]
            self._sent = {**self._sent, **{n.device_id: _Sent(n.sensor_ok, now) for n in ready}}
        return ready

    def _is_due(self, device_id: str, now: float) -> bool:
        last = self._sent.get(device_id)
        return last is None or now - last.at >= MIN_INTERVAL_SECONDS

    def _differs_from_last_sent(self, notice: SensorNotice) -> bool:
        last = self._sent.get(notice.device_id)
        return last is None or last.sensor_ok != notice.sensor_ok

    def __len__(self) -> int:
        with self._lock:
            return len(self._pending)

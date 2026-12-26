import { useEffect, useState } from "react";
import { fetchSequenceGaps, type TimeRange } from "../lib/api";
import type { SequenceGaps } from "../types";

const REFRESH_INTERVAL_MS = 10_000;
export const LIVE_WINDOW_HOURS = 24;

/** Bản ghi bị thiếu: 24 giờ gần nhất khi xem trực tiếp, hoặc khoảng thời gian đang lọc. */
export function useSequenceGaps(deviceId: string, range: TimeRange, isLive: boolean) {
  const [gaps, setGaps] = useState<SequenceGaps | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const load = async () => {
      const since = isLive ? new Date(Date.now() - LIVE_WINDOW_HOURS * 3_600_000) : undefined;
      try {
        const result = await fetchSequenceGaps(deviceId, { range, since, signal: controller.signal });
        if (controller.signal.aborted) return;
        setGaps(result);
        setError(null);
      } catch (err) {
        if (!controller.signal.aborted) setError((err as Error).message);
      }
    };
    load();
    // Khoảng trống tự đóng khi thẻ nhớ đẩy bù xong, nên phải kiểm tra lại định kỳ.
    const timer = window.setInterval(load, REFRESH_INTERVAL_MS);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [deviceId, range, isLive]);

  // Không hiển thị kết quả của thiết bị trước dưới tên thiết bị vừa chọn.
  return { gaps: gaps?.device_id === deviceId ? gaps : null, error };
}

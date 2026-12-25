import { useCallback, useEffect, useState } from "react";
import type { TelemetryPage } from "../types";
import { fetchTelemetry, NO_RANGE, type TimeRange } from "../lib/api";

interface Query {
  range: TimeRange;
  /** Con trỏ của từng trang đã mở; trang đầu tiên của khoảng thời gian không có con trỏ. */
  cursors: string[];
}

const LIVE_QUERY: Query = { range: NO_RANGE, cursors: [] };

/** Trạng thái xem lịch sử: khoảng thời gian, phân trang con trỏ và trang đang hiển thị. */
export function useHistory(deviceId: string, pageSize: number) {
  const [query, setQuery] = useState<Query>(LIVE_QUERY);
  const [page, setPage] = useState<TelemetryPage | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { range, cursors } = query;
  const isLive = !range.from && !range.to && cursors.length === 0;

  useEffect(() => {
    setError(null);
    if (isLive) {
      setPage(null);
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    setLoading(true);
    fetchTelemetry(deviceId, {
      limit: pageSize,
      range,
      cursor: cursors[cursors.length - 1],
      signal: controller.signal,
    })
      .then((result) => {
        setPage(result);
        setLoading(false);
      })
      .catch((err: Error) => {
        if (controller.signal.aborted) return;
        setPage(null);
        setError(err.message);
        setLoading(false);
      });
    return () => controller.abort();
  }, [deviceId, pageSize, range, cursors, isLive]);

  const applyRange = useCallback((next: TimeRange) => setQuery({ range: next, cursors: [] }), []);
  const goLive = useCallback(() => setQuery(LIVE_QUERY), []);
  const goOlder = useCallback(
    (cursor: string) => setQuery((q) => ({ ...q, cursors: [...q.cursors, cursor] })),
    []
  );
  const goNewer = useCallback(() => setQuery((q) => ({ ...q, cursors: q.cursors.slice(0, -1) })), []);

  return {
    range,
    isLive,
    // Không hiển thị trang của thiết bị trước dưới tên thiết bị vừa chọn.
    page: page?.device_id === deviceId ? page : null,
    pageNumber: cursors.length + 1,
    loading,
    error,
    applyRange,
    goLive,
    goOlder,
    goNewer,
  };
}

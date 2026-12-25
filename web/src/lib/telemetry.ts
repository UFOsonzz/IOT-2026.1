import type { TelemetryRecord } from "../types";
import { recordMillis } from "./time";

/** Gộp hai danh sách, bỏ bản ghi trùng thời điểm, mới nhất trước, giữ tối đa limit dòng. */
export function mergeRecords(
  incoming: TelemetryRecord[],
  existing: TelemetryRecord[],
  limit: number
): TelemetryRecord[] {
  const byTime = new Map(
    [...existing, ...incoming].map((record) => [recordMillis(record), record] as const)
  );
  return [...byTime.values()]
    .sort((a, b) => recordMillis(b) - recordMillis(a))
    .slice(0, limit);
}

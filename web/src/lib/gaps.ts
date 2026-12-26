import type { SequenceGap, SequenceGaps, TelemetryRecord } from "../types";
import { epochMillis, recordMillis } from "./time";

/** "#3120" hoặc "#3120–#3124". */
export function gapRange(gap: SequenceGap): string {
  return gap.first_seq === gap.last_seq ? `#${gap.first_seq}` : `#${gap.first_seq}–#${gap.last_seq}`;
}

/** Số bản ghi trong khoảng nhưng vẫn có mặt, ví dụ bản ghi TAMPERED. */
export function presentInGap(gap: SequenceGap): number {
  return gap.last_seq - gap.first_seq + 1 - gap.missing_count;
}

/** Khoảng trống nằm ngay trước (cũ hơn) một bản ghi trong bảng, nếu có. */
export function gapBefore(record: TelemetryRecord, gaps: SequenceGap[]): SequenceGap | undefined {
  return gaps.find(
    (gap) =>
      record.sig_verified &&
      gap.last_seq + 1 === record.seq_no &&
      epochMillis(gap.before_ts) === recordMillis(record)
  );
}

export function settledGaps(gaps: SequenceGaps | null): SequenceGap[] {
  return gaps?.items.filter((gap) => gap.is_settled) ?? [];
}

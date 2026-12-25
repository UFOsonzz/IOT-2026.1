import { FileWarning } from "lucide-react";
import type { SequenceGaps } from "../types";
import { gapRange, presentInGap, settledGaps } from "../lib/gaps";
import { formatTimestamp } from "../lib/time";

const MAX_LISTED = 5;

interface Props {
  gaps: SequenceGaps | null;
  error: string | null;
  scope: string;
}

/** Tóm tắt các bản ghi bị thiếu do nhảy seq_no. */
export function GapNotice({ gaps, error, scope }: Props) {
  if (error) {
    return (
      <p role="alert" className="rounded-xl border border-amber-700 bg-amber-950/40 px-4 py-3 text-sm text-amber-200">
        Chưa kiểm tra được bản ghi bị thiếu: {error}
      </p>
    );
  }
  if (!gaps || gaps.gap_count === 0) return null;
  const listed = settledGaps(gaps).slice(0, MAX_LISTED);

  return (
    <section role="alert" className="rounded-xl border border-amber-500 bg-amber-950/50 p-4 flex gap-3">
      <FileWarning className="w-6 h-6 text-amber-400 shrink-0" />
      <div className="text-sm text-amber-100">
        <h2 className="font-bold">
          THIẾU {gaps.missing_records} BẢN GHI ({scope})
        </h2>
        <ul className="mt-1 space-y-0.5">
          {listed.map((gap) => (
            <li key={gap.before_ts}>
              Thiếu <strong className="font-mono">{gapRange(gap)}</strong>, từ {formatTimestamp(gap.after_ts)} đến{" "}
              {formatTimestamp(gap.before_ts)}
              {presentInGap(gap) > 0 && ` (${presentInGap(gap)} bản ghi trong khoảng này vẫn còn)`}
            </li>
          ))}
        </ul>
        {gaps.gap_count > listed.length && (
          <p className="mt-1">và {gaps.gap_count - listed.length} khoảng khác.</p>
        )}
        <p className="mt-2 text-xs text-amber-300">
          Thiết bị đánh số liên tục nên số bị nhảy nghĩa là bản ghi đã bị xóa khỏi thẻ nhớ, hoặc mất trước khi kịp lưu
          (ví dụ mất điện).
        </p>
      </div>
    </section>
  );
}

import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { downloadCsv, NO_RANGE, type TimeRange } from "../lib/api";
import { toLocalInput } from "../lib/time";

const HOUR_MS = 3_600_000;
const PRESETS = [
  { label: "1 giờ", hours: 1 },
  { label: "24 giờ", hours: 24 },
  { label: "7 ngày", hours: 24 * 7 },
];

const FIELD = "rounded-md border border-line bg-panel px-2.5 py-1.5 text-sm text-ink hover:border-muted";
const BUTTON =
  "flex items-center gap-2 rounded-md border border-line bg-panel px-3.5 py-1.5 text-sm font-semibold transition-colors hover:border-muted disabled:opacity-50 disabled:hover:border-line";

interface SegmentProps {
  label: string;
  isActive: boolean;
  onClick: () => void;
  isExpanded?: boolean;
}

function Segment({ label, isActive, onClick, isExpanded }: SegmentProps) {
  return (
    <button
      type="button"
      aria-pressed={isActive}
      aria-expanded={isExpanded}
      onClick={onClick}
      className={`rounded-md px-2 py-1.5 sm:px-3 text-sm font-medium whitespace-nowrap transition-colors ${
        isActive ? "bg-accent text-white" : "text-muted hover:text-ink"
      }`}
    >
      {label}
    </button>
  );
}

interface Props {
  deviceId: string;
  range: TimeRange;
  isLive: boolean;
  onApply: (range: TimeRange) => void;
  onLive: () => void;
}

export function HistoryFilters({ deviceId, range, isLive, onApply, onLive }: Props) {
  const [draft, setDraft] = useState<TimeRange>(range);
  /** Số giờ của nút chọn nhanh đang áp dụng; null khi khoảng thời gian do người dùng tự nhập. */
  const [presetHours, setPresetHours] = useState<number | null>(null);
  const [isCustomOpen, setIsCustomOpen] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => setDraft(range), [range]);

  const hasRange = Boolean(range.from || range.to);
  const isDraftApplied = draft.from === range.from && draft.to === range.to;

  const selectLive = () => {
    setError(null);
    setDraft(NO_RANGE);
    setIsCustomOpen(false);
    onLive();
  };

  const selectPreset = (hours: number) => {
    setError(null);
    setPresetHours(hours);
    setIsCustomOpen(false);
    onApply({ from: toLocalInput(new Date(Date.now() - hours * HOUR_MS)), to: "" });
  };

  const applyCustom = () => {
    if (draft.from && draft.to && draft.from > draft.to) {
      setError("Thời điểm bắt đầu phải trước thời điểm kết thúc");
      return;
    }
    setError(null);
    setPresetHours(null);
    onApply(draft);
  };

  const exportCsv = async () => {
    setExporting(true);
    setError(null);
    try {
      await downloadCsv(deviceId, range);
    } catch (err) {
      setError(`Xuất CSV thất bại: ${(err as Error).message}`);
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="group" aria-label="Khoảng thời gian" className="flex rounded-lg bg-ground p-1 max-sm:w-full max-sm:justify-between sm:gap-1">
          <Segment label="Trực tiếp" isActive={isLive} onClick={selectLive} />
          {PRESETS.map(({ label, hours }) => (
            <Segment
              key={hours}
              label={label}
              isActive={hasRange && presetHours === hours}
              onClick={() => selectPreset(hours)}
            />
          ))}
          <Segment
            label="Tùy chọn"
            isActive={hasRange && presetHours === null}
            isExpanded={isCustomOpen}
            onClick={() => setIsCustomOpen((open) => !open)}
          />
        </div>
        <button
          type="button"
          onClick={exportCsv}
          disabled={exporting || !isDraftApplied}
          title={
            isDraftApplied
              ? "Tải mọi bản ghi trong khoảng thời gian đang chọn, không chỉ trang đang xem"
              : "Bấm Lọc trước khi xuất"
          }
          className={BUTTON}
        >
          <Download className="size-4" />
          {exporting ? "Đang xuất..." : hasRange ? "Xuất CSV" : "Xuất CSV toàn bộ"}
        </button>
      </div>

      {isCustomOpen && (
        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            applyCustom();
          }}
        >
          <label className="flex flex-col gap-1 text-sm text-muted">
            Từ
            <input
              type="datetime-local"
              className={FIELD}
              value={draft.from}
              onChange={(event) => setDraft({ ...draft, from: event.target.value })}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm text-muted">
            Đến
            <input
              type="datetime-local"
              className={FIELD}
              value={draft.to}
              onChange={(event) => setDraft({ ...draft, to: event.target.value })}
            />
          </label>
          <button type="submit" disabled={isDraftApplied} className={BUTTON}>
            Lọc
          </button>
        </form>
      )}
      {error && (
        <p role="alert" className="text-sm font-medium text-danger">
          {error}
        </p>
      )}
    </div>
  );
}

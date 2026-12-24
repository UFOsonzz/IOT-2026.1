import { useEffect, useState } from "react";
import { Download, Radio, Search } from "lucide-react";
import type { Device } from "../types";
import { downloadCsv, NO_RANGE, type TimeRange } from "../lib/api";
import { toLocalInput } from "../lib/time";

const HOUR_MS = 3_600_000;
const PRESETS = [
  { label: "1 giờ", hours: 1 },
  { label: "24 giờ", hours: 24 },
  { label: "7 ngày", hours: 24 * 7 },
];
export const PAGE_SIZES = [50, 100, 200, 500];

const FIELD =
  "bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100 [color-scheme:dark]";
const BUTTON =
  "flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold border transition cursor-pointer disabled:opacity-50 disabled:cursor-default";
const PLAIN = "bg-slate-900 hover:bg-slate-800 border-slate-700 text-slate-200";

interface Props {
  devices: Device[];
  deviceId: string;
  range: TimeRange;
  isLive: boolean;
  pageSize: number;
  onDeviceChange: (deviceId: string) => void;
  onApply: (range: TimeRange) => void;
  onLive: () => void;
  onPageSizeChange: (size: number) => void;
}

export function HistoryFilters(props: Props) {
  const { devices, deviceId, range, isLive, pageSize } = props;
  const [draft, setDraft] = useState<TimeRange>(range);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => setDraft(range), [range]);

  const deviceIds = devices.map((d) => d.device_id);
  const options = deviceIds.includes(deviceId) ? deviceIds : [deviceId, ...deviceIds];
  const isDraftApplied = draft.from === range.from && draft.to === range.to;

  const apply = (next: TimeRange) => {
    if (next.from && next.to && next.from > next.to) {
      setError("Thời điểm bắt đầu phải trước thời điểm kết thúc");
      return;
    }
    setError(null);
    props.onApply(next);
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
    <section className="bg-slate-900/90 border border-slate-800 rounded-xl p-4 space-y-3">
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          apply(draft);
        }}
      >
        <label className="flex flex-col gap-1 text-xs text-slate-400">
          Thiết bị
          <select className={FIELD} value={deviceId} onChange={(e) => props.onDeviceChange(e.target.value)}>
            {options.map((id) => (
              <option key={id}>{id}</option>
            ))}
          </select>
        </label>

        <button
          type="button"
          onClick={() => {
            setError(null);
            setDraft(NO_RANGE);
            props.onLive();
          }}
          aria-pressed={isLive}
          className={`${BUTTON} ${isLive ? "bg-cyan-950 border-cyan-600 text-cyan-200" : PLAIN}`}
        >
          <Radio className="w-3.5 h-3.5" />
          Trực tiếp
        </button>
        {PRESETS.map(({ label, hours }) => (
          <button
            key={label}
            type="button"
            className={`${BUTTON} ${PLAIN}`}
            onClick={() => apply({ from: toLocalInput(new Date(Date.now() - hours * HOUR_MS)), to: "" })}
          >
            {label}
          </button>
        ))}

        <label className="flex flex-col gap-1 text-xs text-slate-400">
          Từ
          <input
            type="datetime-local"
            className={FIELD}
            value={draft.from}
            onChange={(e) => setDraft({ ...draft, from: e.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-xs text-slate-400">
          Đến
          <input
            type="datetime-local"
            className={FIELD}
            value={draft.to}
            onChange={(e) => setDraft({ ...draft, to: e.target.value })}
          />
        </label>
        <button type="submit" disabled={isDraftApplied} className={`${BUTTON} ${PLAIN}`}>
          <Search className="w-3.5 h-3.5" />
          Lọc
        </button>

        <label className="flex flex-col gap-1 text-xs text-slate-400">
          Số dòng
          <select
            className={FIELD}
            value={pageSize}
            onChange={(e) => props.onPageSizeChange(Number(e.target.value))}
          >
            {PAGE_SIZES.map((size) => (
              <option key={size}>{size}</option>
            ))}
          </select>
        </label>

        <button
          type="button"
          onClick={exportCsv}
          disabled={exporting || !isDraftApplied}
          title={
            isDraftApplied
              ? "Tải mọi bản ghi trong khoảng thời gian đang chọn, không chỉ trang đang xem"
              : "Bấm Lọc trước khi xuất"
          }
          className={`${BUTTON} lg:ml-auto bg-cyan-600 hover:bg-cyan-500 border-cyan-600 text-white`}
        >
          <Download className="w-3.5 h-3.5" />
          {exporting ? "Đang xuất..." : range.from || range.to ? "Xuất CSV" : "Xuất CSV toàn bộ"}
        </button>
      </form>
      {error && (
        <p role="alert" className="text-xs text-rose-300">
          {error}
        </p>
      )}
    </section>
  );
}

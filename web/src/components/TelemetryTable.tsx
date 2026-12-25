import { Fragment, useState } from "react";
import { ChevronDown, FileWarning, HardDriveDownload, ShieldAlert, ShieldCheck } from "lucide-react";
import type { SequenceGap, TelemetryRecord } from "../types";
import { gapBefore, gapRange } from "../lib/gaps";
import { tempLevel, type TempLimits } from "../lib/status";
import { formatTimestamp } from "../lib/time";

const COLUMN_COUNT = 7;
const CELL = "px-1.5 py-2.5 first:pl-4 last:pr-3 sm:px-3 sm:first:pl-5 sm:last:pr-5 md:first:pl-7 md:last:pr-7";

interface Props {
  records: TelemetryRecord[];
  gaps: SequenceGap[];
  loading: boolean;
  limits: TempLimits;
  emptyText: string;
}

function GapRow({ gap }: { gap: SequenceGap }) {
  return (
    <tr className={gap.is_settled ? "bg-warn-soft text-warn" : "text-muted"}>
      <td colSpan={COLUMN_COUNT} className={`${CELL} font-semibold`}>
        <FileWarning className="mr-2 inline size-4" />
        {gap.is_settled
          ? `Thiếu ${gap.missing_count} bản ghi: ${gapRange(gap)}`
          : `Đang chờ đẩy bù ${gap.missing_count} bản ghi: ${gapRange(gap)}`}
      </td>
    </tr>
  );
}

function DetailRow({ record, id }: { record: TelemetryRecord; id: string }) {
  const fields = [
    { label: "Mã băm SHA-256", value: record.sha256_hash || "—", isCode: true },
    { label: "Chữ ký ECDSA", value: record.ecdsa_sig || "—", isCode: true },
    { label: "Độ ẩm", value: `${Number(record.hum_pct).toFixed(2)}%` },
    { label: "Pin dự phòng", value: record.bat_v > 0 ? `${Number(record.bat_v).toFixed(2)} V` : "Chưa đo" },
    { label: "Kênh truyền", value: record.is_backfill ? "Đẩy bù từ thẻ nhớ" : "Trực tiếp" },
    { label: "Máy chủ nhận lúc", value: formatTimestamp(record.received_at) },
  ];
  return (
    <tr id={id} className="bg-ground">
      <td colSpan={COLUMN_COUNT} className="px-5 py-4 md:px-7">
        <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-[auto_1fr]">
          {fields.map(({ label, value, isCode }) => (
            <Fragment key={label}>
              <dt className="text-muted">{label}</dt>
              <dd className={isCode ? "font-mono text-xs leading-5 break-all" : ""}>{value}</dd>
            </Fragment>
          ))}
        </dl>
      </td>
    </tr>
  );
}

interface RecordRowProps {
  record: TelemetryRecord;
  limits: TempLimits;
  detailId: string;
  isOpen: boolean;
  onToggle: () => void;
}

function RecordRow({ record, limits, detailId, isOpen, onToggle }: RecordRowProps) {
  const isViolation = tempLevel(record.temp_c, record.alert_code, limits) !== "ok";
  return (
    <tr
      onClick={onToggle}
      className={`cursor-pointer transition-colors ${record.sig_verified ? "hover:bg-ground" : "bg-danger-soft"}`}
    >
      <td className={`${CELL} font-medium`}>#{record.seq_no}</td>
      <td className={`${CELL} sm:whitespace-nowrap`}>{formatTimestamp(record.ts_iso || record.ts_rtc)}</td>
      <td className={`${CELL} text-right whitespace-nowrap ${isViolation ? "font-semibold text-danger" : ""}`}>
        {Number(record.temp_c).toFixed(2)}°C
      </td>
      <td className={`${CELL} hidden text-right sm:table-cell`}>{Number(record.hum_pct).toFixed(2)}%</td>
      <td className={`${CELL} hidden md:table-cell md:pl-10`}>
        {record.is_backfill ? (
          <span className="flex items-center gap-1.5 font-medium text-warn">
            <HardDriveDownload className="size-4" />
            Đẩy bù từ thẻ nhớ
          </span>
        ) : (
          <span className="text-muted">Trực tiếp</span>
        )}
      </td>
      <td className={CELL}>
        {record.sig_verified ? (
          <span className="flex items-center gap-1.5 text-safe">
            <ShieldCheck className="size-4" />
            <span className="max-sm:sr-only">Verified</span>
          </span>
        ) : (
          <span className="flex w-fit items-center gap-1.5 rounded-md bg-danger px-1.5 py-0.5 font-semibold text-white max-sm:text-xs sm:px-2">
            <ShieldAlert className="size-4 max-sm:hidden" />
            TAMPERED
          </span>
        )}
      </td>
      <td className={`${CELL} text-right`}>
        <button
          type="button"
          aria-expanded={isOpen}
          aria-controls={isOpen ? detailId : undefined}
          aria-label={`Chi tiết bản ghi #${record.seq_no}`}
          onClick={(event) => {
            event.stopPropagation();
            onToggle();
          }}
          className="rounded p-1 align-middle text-muted hover:text-ink"
        >
          <ChevronDown className={`size-4 transition-transform ${isOpen ? "rotate-180" : ""}`} />
        </button>
      </td>
    </tr>
  );
}

export function TelemetryTable({ records, gaps, loading, limits, emptyText }: Props) {
  const [openKey, setOpenKey] = useState<string | null>(null);

  return (
    <div className={`max-h-[36rem] overflow-auto transition-opacity ${loading ? "opacity-60" : ""}`}>
      <table className="w-full border-collapse text-left text-sm tabular-nums">
        <thead className="sticky top-0 bg-panel text-muted shadow-[inset_0_-1px_0_var(--color-line)]">
          <tr className="[&>th]:font-medium">
            <th className={CELL}>Bản ghi</th>
            <th className={CELL}>Thời gian</th>
            <th className={`${CELL} text-right`}>Nhiệt độ</th>
            <th className={`${CELL} hidden text-right sm:table-cell`}>Độ ẩm</th>
            <th className={`${CELL} hidden md:table-cell md:pl-10`}>Kênh truyền</th>
            <th className={CELL}>Chữ ký</th>
            <th className={CELL}>
              <span className="sr-only">Chi tiết</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {records.length === 0 ? (
            <tr>
              <td colSpan={COLUMN_COUNT} className="px-5 py-12 text-center text-muted">
                {loading ? "Đang tải dữ liệu..." : emptyText}
              </td>
            </tr>
          ) : (
            records.map((record) => {
              const key = `${record.device_id}-${record.seq_no}-${record.ts_rtc}`;
              const detailId = `chi-tiet-${record.seq_no}`;
              const gap = gapBefore(record, gaps);
              const isOpen = openKey === key;
              return (
                <Fragment key={key}>
                  <RecordRow
                    record={record}
                    limits={limits}
                    detailId={detailId}
                    isOpen={isOpen}
                    onToggle={() => setOpenKey(isOpen ? null : key)}
                  />
                  {isOpen && <DetailRow record={record} id={detailId} />}
                  {gap && <GapRow gap={gap} />}
                </Fragment>
              );
            })
          )}
        </tbody>
      </table>
    </div>
  );
}

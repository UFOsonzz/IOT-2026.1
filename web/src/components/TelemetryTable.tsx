import { Fragment } from "react";
import { CheckCircle2, FileWarning, HardDriveDownload, XCircle } from "lucide-react";
import type { SequenceGap, TelemetryRecord } from "../types";
import { gapBefore, gapRange } from "../lib/gaps";
import { formatTimestamp } from "../lib/time";

interface Props {
  records: TelemetryRecord[];
  gaps: SequenceGap[];
  loading: boolean;
  tempMin: number;
  tempMax: number;
  emptyText: string;
}

function shortenHash(hash: string): string {
  if (!hash || hash.length < 16) return hash || "—";
  return `${hash.slice(0, 10)}...${hash.slice(-8)}`;
}

function GapRow({ gap }: { gap: SequenceGap }) {
  return (
    <tr className={gap.is_settled ? "bg-amber-950/50 text-amber-200" : "text-slate-400"}>
      <td colSpan={8} className="py-2 px-4 font-semibold">
        <FileWarning className="inline w-4 h-4 mr-2" />
        {gap.is_settled
          ? `Thiếu ${gap.missing_count} bản ghi: ${gapRange(gap)}`
          : `Đang chờ đẩy bù ${gap.missing_count} bản ghi: ${gapRange(gap)}`}
      </td>
    </tr>
  );
}

export function TelemetryTable({ records, gaps, loading, tempMin, tempMax, emptyText }: Props) {
  return (
    <div className={`overflow-auto max-h-[36rem] transition-opacity ${loading ? "opacity-60" : ""}`}>
      <table className="w-full text-left border-collapse text-xs md:text-sm">
        <thead>
          <tr className="sticky top-0 bg-slate-950 text-slate-400 border-b border-slate-800 uppercase text-[11px] tracking-wider">
            <th className="py-3 px-4">Seq No</th>
            <th className="py-3 px-4">Thời gian</th>
            <th className="py-3 px-4">Kênh truyền</th>
            <th className="py-3 px-4">Nhiệt độ</th>
            <th className="py-3 px-4">Độ ẩm</th>
            <th className="py-3 px-4">Pin 18650</th>
            <th className="py-3 px-4">Mã băm SHA-256</th>
            <th className="py-3 px-4">Xác thực ECDSA</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800/80">
          {loading && records.length === 0 ? (
            <tr>
              <td
                colSpan={8}
                className="py-10 text-center text-slate-400"
              >
                Đang tải dữ liệu từ TimescaleDB...
              </td>
            </tr>
          ) : records.length === 0 ? (
            <tr>
              <td
                colSpan={8}
                className="py-10 text-center text-slate-400"
              >
                {emptyText}
              </td>
            </tr>
          ) : (
            records.map((row) => {
              const rowTempViolation =
                row.temp_c > tempMax ||
                row.temp_c < tempMin ||
                row.alert_code > 0;
              const gap = gapBefore(row, gaps);

              return (
                <Fragment key={`${row.device_id}-${row.seq_no}-${row.ts_rtc}`}>
                  <tr
                    className={`hover:bg-slate-800/50 transition ${
                      !row.sig_verified
                        ? "bg-rose-950/30"
                        : rowTempViolation
                        ? "bg-red-950/20"
                        : ""
                    }`}
                  >
                    <td className="py-3 px-4 font-mono font-semibold text-cyan-300">
                      #{row.seq_no}
                    </td>
                    <td className="py-3 px-4 text-slate-200 whitespace-nowrap">
                      {formatTimestamp(row.ts_iso || row.ts_rtc)}
                    </td>
                    <td className="py-3 px-4">
                      {row.is_backfill ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-amber-500/20 text-amber-300 border border-amber-600/40">
                          <HardDriveDownload className="w-3 h-3" />
                          AUTO-SYNC (SD)
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-cyan-500/15 text-cyan-300 border border-cyan-600/30">
                          REALTIME
                        </span>
                      )}
                    </td>
                    <td
                      className={`py-3 px-4 font-bold ${
                        rowTempViolation
                          ? "text-red-400"
                          : "text-emerald-300"
                      }`}
                    >
                      {Number(row.temp_c).toFixed(2)}°C
                    </td>
                    <td className="py-3 px-4 text-sky-300">
                      {Number(row.hum_pct).toFixed(2)}%
                    </td>
                    <td className="py-3 px-4 text-slate-300">
                      {row.bat_v > 0 ? `${Number(row.bat_v).toFixed(2)}V` : "—"}
                    </td>
                    <td
                      className="py-3 px-4 font-mono text-xs text-slate-400"
                      title={row.sha256_hash}
                    >
                      {shortenHash(row.sha256_hash)}
                    </td>
                    <td className="py-3 px-4">
                      {row.sig_verified ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          Verified
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold bg-rose-600/30 text-rose-200 border border-rose-500 animate-pulse">
                          <XCircle className="w-3.5 h-3.5" />
                          TAMPERED
                        </span>
                      )}
                    </td>
                  </tr>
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

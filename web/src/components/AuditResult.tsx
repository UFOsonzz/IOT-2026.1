import { ShieldAlert, ShieldCheck, X } from "lucide-react";
import type { VerifyChainSummary } from "../types";
import { formatTimestamp } from "../lib/time";

const VERDICTS: Record<VerifyChainSummary["gsp_compliance_status"], string> = {
  VERIFIED: "Chuỗi bản ghi toàn vẹn",
  INCOMPLETE: "Chuỗi bản ghi bị thiếu",
  COMPROMISED: "Chuỗi bản ghi đã bị can thiệp",
};

interface Props {
  summary: VerifyChainSummary;
  onClose: () => void;
}

export function AuditResult({ summary, onClose }: Props) {
  const isIntact = summary.chain_intact;
  const figures = [
    { label: "Tổng bản ghi", value: summary.total_records },
    { label: "Verified", value: summary.valid_records },
    { label: "TAMPERED", value: summary.tampered_records, isBad: summary.tampered_records > 0 },
    { label: "Bị thiếu", value: summary.missing_records, isBad: summary.missing_records > 0 },
    { label: "Đẩy bù từ thẻ nhớ", value: summary.backfill_records },
  ];

  return (
    <section
      aria-label="Kết quả kiểm toán"
      className={`relative rounded-lg border bg-panel p-5 md:px-7 ${isIntact ? "border-safe/50" : "border-danger/50"}`}
    >
      <div className="flex items-start gap-3 pr-10">
        {isIntact ? (
          <ShieldCheck className="size-6 shrink-0 text-safe" />
        ) : (
          <ShieldAlert className="size-6 shrink-0 text-danger" />
        )}
        <div role="status">
          <h2 className={`text-lg font-semibold ${isIntact ? "text-safe" : "text-danger"}`}>
            {VERDICTS[summary.gsp_compliance_status]} ({summary.gsp_compliance_status})
          </h2>
          <p className="text-sm text-muted">
            {summary.device_id}, từ {formatTimestamp(summary.first_record_at)} đến{" "}
            {formatTimestamp(summary.last_record_at)}
          </p>
        </div>
      </div>
      <dl className="mt-4 flex flex-wrap gap-x-10 gap-y-3">
        {figures.map(({ label, value, isBad }) => (
          <div key={label}>
            <dt className="text-sm text-muted">{label}</dt>
            <dd className={`text-2xl font-semibold tabular-nums ${isBad ? "text-danger" : ""}`}>
              {value.toLocaleString("vi-VN")}
            </dd>
          </div>
        ))}
      </dl>
      <button
        type="button"
        onClick={onClose}
        aria-label="Đóng kết quả kiểm toán"
        className="absolute top-3 right-3 rounded-md p-2 text-muted transition-colors hover:bg-ground hover:text-ink"
      >
        <X className="size-4" />
      </button>
    </section>
  );
}

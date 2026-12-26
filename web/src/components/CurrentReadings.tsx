import type { ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Clock, ShieldAlert, ShieldCheck } from "lucide-react";
import type { TelemetryRecord } from "../types";
import type { TempLevel, TempLimits } from "../lib/status";
import { formatTimestamp } from "../lib/time";
import { RangeStrip } from "./RangeStrip";

const LOW_BATTERY_V = 3.5;

const LEVEL_TEXT: Record<TempLevel, string> = {
  none: "Chưa có số đo",
  ok: "Đạt chuẩn GSP",
  high: "Vượt ngưỡng trên",
  low: "Dưới ngưỡng dưới",
};

interface LevelBadgeProps {
  level: TempLevel;
  isStale: boolean;
  isTampered: boolean;
}

function LevelBadge({ level, isStale, isTampered }: LevelBadgeProps) {
  const base = "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-sm font-semibold [&>svg]:size-4";
  if (level === "none") return <span className={`${base} bg-ground text-muted`}>{LEVEL_TEXT.none}</span>;
  if (level !== "ok") {
    return (
      <span className={`${base} bg-danger text-white`}>
        <AlertTriangle />
        {LEVEL_TEXT[level]}
      </span>
    );
  }
  if (isTampered) {
    return (
      <span className={`${base} bg-danger-soft text-danger`}>
        <ShieldAlert />
        Số đo không đáng tin cậy
      </span>
    );
  }
  // Số đo cũ không nói lên tình trạng hiện tại nên không ghi là đạt chuẩn.
  if (isStale) return null;
  return (
    <span className={`${base} bg-safe-soft text-safe`}>
      <CheckCircle2 />
      {LEVEL_TEXT.ok}
    </span>
  );
}

function Stat({ label, note, children }: { label: string; note?: ReactNode; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 py-3.5">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="flex items-center gap-3 text-xl font-semibold tabular-nums">
        {note}
        {children}
      </dd>
    </div>
  );
}

const EMPTY = <span className="text-base font-medium text-muted">Chưa đo</span>;
const STALE_NOTE = <span className="text-sm font-medium text-warn">Số đo cũ</span>;

interface Props {
  temp: number | null;
  hum: number | null;
  battery: number | null;
  level: TempLevel;
  limits: TempLimits;
  isStale: boolean;
  lastReadingAt: string | number | null | undefined;
  latestRecord: TelemetryRecord | undefined;
}

export function CurrentReadings(props: Props) {
  const { temp, hum, battery, level, limits, isStale, latestRecord } = props;
  const isViolating = level === "high" || level === "low";
  const isLowBattery = battery !== null && battery < LOW_BATTERY_V;

  return (
    <section
      aria-label="Số đo hiện tại"
      className="grid rounded-lg border border-line bg-panel lg:grid-cols-[1.7fr_1fr]"
    >
      <div className="grid items-center gap-x-10 gap-y-4 p-5 sm:grid-cols-[auto_1fr] md:p-7">
        <div>
          <h2 className="text-sm text-muted">Nhiệt độ kho / thùng xe</h2>
          <p
            className={`mt-1 text-6xl font-semibold tracking-tight tabular-nums md:text-7xl ${
              isViolating ? "text-danger" : isStale ? "text-muted" : ""
            }`}
          >
            {temp !== null ? temp.toFixed(2) : "--"}
            <span className="ml-1 text-3xl font-medium">°C</span>
          </p>
        </div>
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <LevelBadge level={level} isStale={isStale} isTampered={latestRecord?.sig_verified === false} />
            {isStale && level !== "none" && (
              <span className="inline-flex items-center gap-1.5 rounded-md bg-warn-soft px-2.5 py-1 text-sm font-semibold text-warn">
                <Clock className="size-4" />
                Số đo cũ
              </span>
            )}
          </div>
          {temp !== null && <RangeStrip value={temp} limits={limits} isViolating={isViolating} />}
          <p className="mt-2 text-sm text-muted">
            {temp !== null ? `Đo lúc ${formatTimestamp(props.lastReadingAt)}` : "Chưa nhận được số đo nào."}
          </p>
        </div>
      </div>

      <dl className="divide-y divide-line border-t border-line px-5 py-1 md:px-7 lg:flex lg:flex-col lg:justify-center lg:border-t-0 lg:border-l">
        <Stat label="Độ ẩm" note={hum !== null && isStale && STALE_NOTE}>
          {hum !== null ? `${hum.toFixed(2)}%` : EMPTY}
        </Stat>
        <Stat label="Pin dự phòng" note={isLowBattery && <span className="text-sm font-medium text-warn">Pin yếu</span>}>
          {battery !== null ? `${battery.toFixed(2)} V` : EMPTY}
        </Stat>
        <Stat label={latestRecord ? `Chữ ký bản ghi #${latestRecord.seq_no}` : "Chữ ký bản ghi"}>
          {!latestRecord ? (
            <span className="text-base font-medium text-muted">Chưa có bản ghi</span>
          ) : latestRecord.sig_verified ? (
            <span className="flex items-center gap-1.5 text-base text-safe">
              <ShieldCheck className="size-5" />
              Verified
            </span>
          ) : (
            <span className="flex items-center gap-1.5 rounded-md bg-danger px-2.5 py-1 text-base text-white">
              <ShieldAlert className="size-5" />
              TAMPERED
            </span>
          )}
        </Stat>
      </dl>
    </section>
  );
}

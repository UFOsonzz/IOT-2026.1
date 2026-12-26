import type { ReactNode } from "react";
import { AlertTriangle, CloudOff, FileWarning, Unplug, WifiOff } from "lucide-react";
import type { RealtimeAlertPayload, SequenceGaps } from "../types";
import { gapRange, presentInGap, settledGaps } from "../lib/gaps";
import type { TempLevel, TempLimits } from "../lib/status";
import { formatTimestamp } from "../lib/time";

const MAX_LISTED_GAPS = 5;

type Tone = "danger" | "warn" | "neutral";
const TONES: Record<Tone, string> = {
  danger: "bg-danger-soft text-danger",
  warn: "bg-warn-soft text-warn",
  neutral: "bg-panel text-muted",
};

interface RowProps {
  tone: Tone;
  icon: ReactNode;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}

function AlertRow({ tone, icon, title, children, action }: RowProps) {
  return (
    <li role={tone === "neutral" ? "status" : "alert"} className={`flex items-start gap-3 px-4 py-3 ${TONES[tone]}`}>
      <span className="mt-0.5 shrink-0 [&>svg]:size-5">{icon}</span>
      <div className="min-w-0 flex-1 text-sm">
        <h2 className="font-semibold">{title}</h2>
        {children && <div className="mt-0.5 text-ink">{children}</div>}
      </div>
      {action}
    </li>
  );
}

function GapDetails({ gaps }: { gaps: SequenceGaps }) {
  const listed = settledGaps(gaps).slice(0, MAX_LISTED_GAPS);
  return (
    <details>
      <summary className="w-fit underline decoration-warn/50 underline-offset-4">Xem các khoảng bị thiếu</summary>
      <ul className="mt-2 space-y-1">
        {listed.map((gap) => (
          <li key={gap.before_ts}>
            Thiếu <strong className="tabular-nums">{gapRange(gap)}</strong>, từ {formatTimestamp(gap.after_ts)} đến{" "}
            {formatTimestamp(gap.before_ts)}
            {presentInGap(gap) > 0 && ` (${presentInGap(gap)} bản ghi trong khoảng này vẫn còn)`}
          </li>
        ))}
      </ul>
      {gaps.gap_count > listed.length && <p className="mt-1">và {gaps.gap_count - listed.length} khoảng khác.</p>}
      <p className="mt-2 max-w-[70ch] text-muted">
        Thiết bị đánh số liên tục nên số bị nhảy nghĩa là bản ghi đã bị xóa khỏi thẻ nhớ, hoặc mất trước khi kịp lưu
        (ví dụ mất điện).
      </p>
    </details>
  );
}

interface Props {
  deviceId: string;
  level: TempLevel;
  temp: number | null;
  limits: TempLimits;
  lastReadingAt: string | number | null | undefined;
  latestAlert: RealtimeAlertPayload | null;
  onDismissAlert: () => void;
  /** null: thiết bị đang online hoặc chưa từng kết nối. */
  offlineSince: string | null;
  /** null: cảm biến bình thường. */
  sensorFault: { since: string | null } | null;
  gaps: SequenceGaps | null;
  gapScope: string;
  gapError: string | null;
  loadError: string | null;
  isRealtimeLost: boolean;
}

/** Mọi cảnh báo nằm trong một khối, việc nặng nhất ở trên cùng. */
export function AlertCenter(props: Props) {
  const { level, temp, limits, latestAlert, offlineSince, sensorFault, gaps, gapError, loadError } = props;
  const isViolating = level === "high" || level === "low";
  const limitText = level === "low" ? `dưới ngưỡng ${limits.min.toFixed(1)}°C` : `trên ngưỡng ${limits.max.toFixed(1)}°C`;
  // Vi phạm đang diễn ra trên thiết bị này đã có dòng riêng nên không lặp lại.
  const pastAlert = latestAlert && !(isViolating && latestAlert.device_id === props.deviceId) ? latestAlert : null;
  const hasGaps = gaps !== null && gaps.gap_count > 0;
  const hasAny =
    isViolating || pastAlert || loadError || offlineSince || sensorFault || hasGaps || gapError || props.isRealtimeLost;
  if (!hasAny) return null;

  return (
    <ul aria-label="Cảnh báo" className="divide-y divide-line overflow-hidden rounded-lg border border-line">
      {isViolating && temp !== null && (
        <AlertRow
          tone="danger"
          icon={<AlertTriangle className="motion-safe:animate-pulse" />}
          title={`Vi phạm nhiệt độ GSP: ${temp.toFixed(2)}°C, ${limitText}`}
        >
          Đo lúc {formatTimestamp(props.lastReadingAt)}.
        </AlertRow>
      )}
      {pastAlert && (
        <AlertRow
          tone="danger"
          icon={<AlertTriangle />}
          title={`Đã có vi phạm nhiệt độ: ${pastAlert.temp_c.toFixed(2)}°C lúc ${formatTimestamp(pastAlert.ts_iso)}`}
          action={
            <button
              type="button"
              onClick={props.onDismissAlert}
              className="shrink-0 rounded-md border border-danger/40 bg-panel px-3 py-1.5 text-sm font-semibold transition-colors hover:border-danger"
            >
              Đã xem
            </button>
          }
        >
          {pastAlert.device_id}: {pastAlert.message}
        </AlertRow>
      )}
      {loadError && (
        <AlertRow tone="danger" icon={<CloudOff />} title="Không tải được dữ liệu">
          {loadError}
        </AlertRow>
      )}
      {offlineSince && (
        <AlertRow
          tone="warn"
          icon={<WifiOff />}
          title={`Thiết bị mất kết nối từ ${formatTimestamp(offlineSince)}`}
        >
          Nếu thiết bị vẫn có điện, số đo được lưu vào thẻ nhớ và gửi bù khi có mạng trở lại.
        </AlertRow>
      )}
      {sensorFault && (
        <AlertRow
          tone="warn"
          icon={<Unplug />}
          title={`Mất tín hiệu cảm biến từ ${formatTimestamp(sensorFault.since)}`}
        >
          Thiết bị vẫn kết nối nhưng không đo được. Kiểm tra dây và nguồn của cảm biến.
        </AlertRow>
      )}
      {hasGaps && (
        <AlertRow
          tone="warn"
          icon={<FileWarning />}
          title={`Thiếu ${gaps.missing_records} bản ghi (${props.gapScope})`}
        >
          <GapDetails gaps={gaps} />
        </AlertRow>
      )}
      {gapError && (
        <AlertRow tone="warn" icon={<FileWarning />} title="Chưa kiểm tra được bản ghi bị thiếu">
          {gapError}
        </AlertRow>
      )}
      {props.isRealtimeLost && (
        <AlertRow tone="neutral" icon={<WifiOff />} title="Mất kết nối trực tiếp, đang kết nối lại">
          Số liệu trên trang chưa tự cập nhật.
        </AlertRow>
      )}
    </ul>
  );
}

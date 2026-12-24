import { useEffect, useMemo, useRef, useState } from "react";
import type { TelemetryRecord } from "../types";
import { nearestIndex, niceScale, splitAtGaps, type ChartPoint } from "../lib/chart";
import { recordMillis } from "../lib/time";

const HEIGHT = 180;
const MARGIN = { top: 12, right: 14, bottom: 24, left: 44 };
const X_TICK_SPACING = 110;
const DAY_MS = 86_400_000;
// Ba màu đã kiểm tra độ phân biệt cho người mù màu trên nền tối.
const SERIES = {
  temp: "#338ced",
  hum: "#e76624",
  bat: "#00a888",
};

interface Threshold {
  label: string;
  value: number;
  /** Độ lệch dọc của nhãn, đặt nhãn ngoài dải an toàn để không đè lên đường đo. */
  labelOffset: number;
}

interface ChartProps {
  title: string;
  unit: string;
  color: string;
  points: ChartPoint[];
  tampered: ChartPoint[];
  domain: [number, number];
  thresholds?: Threshold[];
  emptyText: string;
  hoverTime: number | null;
  onHover: (time: number | null) => void;
}

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return { ref, width };
}

function formatAxisTime(time: number, span: number): string {
  const date = new Date(time);
  const clock = date.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit", hour12: false });
  if (span < DAY_MS) return clock;
  return `${date.toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" })} ${clock}`;
}

function LineChart(props: ChartProps) {
  const { title, unit, color, points, tampered, domain, thresholds = [], hoverTime, onHover } = props;
  const { ref, width } = useWidth();

  const scale = niceScale([
    ...points.map((p) => p.value),
    ...tampered.map((p) => p.value),
    ...(points.length ? thresholds.map((t) => t.value) : []),
  ]);
  const span = domain[1] - domain[0] || 1;
  const innerWidth = Math.max(width - MARGIN.left - MARGIN.right, 1);
  const innerHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const x = (time: number) => MARGIN.left + ((time - domain[0]) / span) * innerWidth;
  const y = (value: number) =>
    MARGIN.top + (1 - (value - scale.min) / (scale.max - scale.min)) * innerHeight;

  const last = points[points.length - 1];
  const active = hoverTime !== null && points.length ? points[nearestIndex(points, hoverTime)] : last;
  const xTickCount = Math.max(1, Math.floor(innerWidth / X_TICK_SPACING));
  const xTicks = Array.from({ length: xTickCount + 1 }, (_, i) => domain[0] + (span * i) / xTickCount);

  const handleKey = (event: React.KeyboardEvent) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step || !points.length) return;
    event.preventDefault();
    const index = nearestIndex(points, hoverTime ?? last.time) + step;
    onHover(points[Math.min(Math.max(index, 0), points.length - 1)].time);
  };

  return (
    <figure className="bg-slate-900 border border-slate-800 rounded-xl p-4 min-w-0">
      <figcaption className="flex items-baseline justify-between gap-3 mb-2">
        <span className="text-xs font-semibold text-slate-300">
          {title} ({unit})
        </span>
        {active && (
          <span className="text-xs text-slate-400 whitespace-nowrap">
            <strong className="text-sm text-white">
              {active.value.toFixed(2)} {unit}
            </strong>{" "}
            lúc {new Date(active.time).toLocaleTimeString("vi-VN", { hour12: false })}
          </span>
        )}
      </figcaption>
      <div ref={ref}>
        {!points.length && !tampered.length ? (
          <p className="flex items-center justify-center text-xs text-slate-400" style={{ height: HEIGHT }}>
            {props.emptyText}
          </p>
        ) : (
          <svg
            width={width}
            height={HEIGHT}
            role="img"
            aria-label={`Biểu đồ ${title}, ${points.length} điểm đo. Dùng phím mũi tên trái phải để đọc từng điểm.`}
            tabIndex={0}
            className="block touch-pan-y outline-none focus-visible:ring-1 focus-visible:ring-cyan-500 rounded"
            onPointerMove={(event) => {
              const offset = event.clientX - event.currentTarget.getBoundingClientRect().left;
              onHover(domain[0] + ((offset - MARGIN.left) / innerWidth) * span);
            }}
            onPointerLeave={() => onHover(null)}
            onBlur={() => onHover(null)}
            onKeyDown={handleKey}
          >
            {scale.ticks.map((tick) => (
              <g key={tick}>
                <line x1={MARGIN.left} x2={width - MARGIN.right} y1={y(tick)} y2={y(tick)} stroke="#1e293b" />
                <text
                  x={MARGIN.left - 8}
                  y={y(tick)}
                  dy="0.32em"
                  textAnchor="end"
                  className="fill-slate-400 text-[11px] tabular-nums"
                >
                  {tick}
                </text>
              </g>
            ))}
            {xTicks.map((tick, i) => (
              <text
                key={i}
                x={x(tick)}
                y={HEIGHT - 6}
                textAnchor={i === 0 ? "start" : i === xTickCount ? "end" : "middle"}
                className="fill-slate-400 text-[11px] tabular-nums"
              >
                {formatAxisTime(tick, span)}
              </text>
            ))}
            {thresholds.map(({ label, value, labelOffset }) => (
              <g key={label}>
                <line
                  x1={MARGIN.left}
                  x2={width - MARGIN.right}
                  y1={y(value)}
                  y2={y(value)}
                  stroke="#94a3b8"
                  strokeWidth={1.5}
                  strokeDasharray="6 4"
                />
                <text
                  x={width - MARGIN.right}
                  y={y(value) + labelOffset}
                  textAnchor="end"
                  className="fill-slate-300 text-[11px]"
                >
                  {label} {value.toFixed(1)}
                </text>
              </g>
            ))}
            {splitAtGaps(points).map((segment) =>
              segment.length === 1 ? (
                <circle key={segment[0].time} cx={x(segment[0].time)} cy={y(segment[0].value)} r={2} fill={color} />
              ) : (
                <polyline
                  key={segment[0].time}
                  points={segment.map((p) => `${x(p.time)},${y(p.value)}`).join(" ")}
                  fill="none"
                  stroke={color}
                  strokeWidth={2}
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
              )
            )}
            {tampered.map((p) => (
              <text
                key={p.time}
                x={x(p.time)}
                y={y(p.value)}
                dy="0.35em"
                textAnchor="middle"
                className="fill-rose-400 text-sm font-bold"
              >
                ✕
              </text>
            ))}
            {active && (
              <>
                {hoverTime !== null && (
                  <line
                    x1={x(active.time)}
                    x2={x(active.time)}
                    y1={MARGIN.top}
                    y2={HEIGHT - MARGIN.bottom}
                    stroke="#64748b"
                  />
                )}
                <circle cx={x(active.time)} cy={y(active.value)} r={4} fill={color} stroke="#0f172a" strokeWidth={2} />
              </>
            )}
          </svg>
        )}
      </div>
    </figure>
  );
}

interface Props {
  records: TelemetryRecord[];
  tempMin: number;
  tempMax: number;
}

/** Ba biểu đồ dùng chung trục thời gian, vẽ đúng các bản ghi đang có trong bảng bên dưới. */
export function TelemetryCharts({ records, tempMin, tempMax }: Props) {
  const [hoverTime, setHoverTime] = useState<number | null>(null);

  const data = useMemo(() => {
    const ordered = [...records].reverse();
    const pick = (rows: TelemetryRecord[], field: "temp_c" | "hum_pct" | "bat_v"): ChartPoint[] =>
      rows.map((row) => ({ time: recordMillis(row), value: row[field] }));
    const verified = ordered.filter((row) => row.sig_verified);
    const tampered = ordered.filter((row) => !row.sig_verified);
    const domain: [number, number] = ordered.length
      ? [recordMillis(ordered[0]), recordMillis(ordered[ordered.length - 1])]
      : [0, 1];
    return {
      domain,
      tamperedCount: tampered.length,
      temp: { points: pick(verified, "temp_c"), tampered: pick(tampered, "temp_c") },
      hum: { points: pick(verified, "hum_pct"), tampered: pick(tampered, "hum_pct") },
      // 0 V nghĩa là mạch chưa nối phần đo pin.
      bat: { points: pick(verified.filter((row) => row.bat_v > 0), "bat_v"), tampered: [] },
    };
  }, [records]);

  const shared = { domain: data.domain, hoverTime, onHover: setHoverTime };

  return (
    <section aria-label="Biểu đồ chuỗi thời gian" className="space-y-2">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <LineChart
          {...shared}
          {...data.temp}
          title="Nhiệt độ"
          unit="°C"
          color={SERIES.temp}
          thresholds={[
            { label: "Ngưỡng trên", value: tempMax, labelOffset: -5 },
            { label: "Ngưỡng dưới", value: tempMin, labelOffset: 14 },
          ]}
          emptyText="Chưa có bản ghi để vẽ"
        />
        <LineChart
          {...shared}
          {...data.hum}
          title="Độ ẩm"
          unit="%"
          color={SERIES.hum}
          emptyText="Chưa có bản ghi để vẽ"
        />
        <LineChart
          {...shared}
          {...data.bat}
          title="Điện áp pin"
          unit="V"
          color={SERIES.bat}
          emptyText="Chưa đo pin"
        />
      </div>
      {data.tamperedCount > 0 && (
        <p className="text-xs text-slate-400">
          <span className="text-rose-400 font-bold">✕</span> {data.tamperedCount} bản ghi TAMPERED, không nối vào
          đường vì số liệu không đáng tin cậy.
        </p>
      )}
    </section>
  );
}

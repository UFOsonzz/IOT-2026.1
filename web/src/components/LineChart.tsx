import { useEffect, useRef, useState } from "react";
import { nearestIndex, niceScale, splitAtGaps, type ChartPoint } from "../lib/chart";
import type { TempLimits } from "../lib/status";

const MARGIN = { top: 12, right: 14, bottom: 24, left: 44 };
const X_TICK_SPACING = 110;
const DAY_MS = 86_400_000;
const CROSS_SIZE = 5;
/** Khoảng trống phía ngoài hai ngưỡng để nhãn ngưỡng không bị cắt. */
const BAND_PADDING = 1;

interface Props {
  title: string;
  unit: string;
  color: string;
  height: number;
  points: ChartPoint[];
  tampered: ChartPoint[];
  domain: [number, number];
  /** Dải an toàn, tô nền phía sau đường đo. */
  band?: TempLimits;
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

interface BandProps {
  band: TempLimits;
  left: number;
  right: number;
  y: (value: number) => number;
}

function SafeBand({ band, left, right, y }: BandProps) {
  const limits = [
    { label: "Ngưỡng trên", value: band.max, offset: -6 },
    { label: "Ngưỡng dưới", value: band.min, offset: 15 },
  ];
  return (
    <>
      <rect
        x={left}
        y={y(band.max)}
        width={Math.max(right - left, 0)}
        height={y(band.min) - y(band.max)}
        className="fill-safe-soft"
      />
      {limits.map(({ label, value, offset }) => (
        <g key={label}>
          <line
            x1={left}
            x2={right}
            y1={y(value)}
            y2={y(value)}
            className="stroke-muted"
            strokeWidth={1.5}
            strokeDasharray="6 4"
          />
          <text
            x={left + 6}
            y={y(value) + offset}
            className="fill-muted stroke-panel text-xs [paint-order:stroke]"
            strokeWidth={3}
          >
            {label} {value.toFixed(1)}
          </text>
        </g>
      ))}
    </>
  );
}

export function LineChart(props: Props) {
  const { title, unit, color, height, points, tampered, domain, band, hoverTime, onHover } = props;
  const { ref, width } = useWidth();

  const scale = niceScale([
    ...points.map((p) => p.value),
    ...tampered.map((p) => p.value),
    ...(band ? [band.min - BAND_PADDING, band.max + BAND_PADDING] : []),
  ]);
  const span = domain[1] - domain[0] || 1;
  const right = width - MARGIN.right;
  const innerWidth = Math.max(right - MARGIN.left, 1);
  const innerHeight = height - MARGIN.top - MARGIN.bottom;
  const x = (time: number) => MARGIN.left + ((time - domain[0]) / span) * innerWidth;
  const y = (value: number) => MARGIN.top + (1 - (value - scale.min) / (scale.max - scale.min)) * innerHeight;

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
    <figure className="min-w-0">
      <figcaption className="mb-1 flex items-baseline justify-between gap-3 text-sm">
        <span className="font-semibold">{title}</span>
        {active && (
          <span className="whitespace-nowrap tabular-nums text-muted">
            <strong className="font-semibold text-ink">
              {active.value.toFixed(2)} {unit}
            </strong>{" "}
            lúc {new Date(active.time).toLocaleTimeString("vi-VN", { hour12: false })}
          </span>
        )}
      </figcaption>
      <div ref={ref}>
        {!points.length && !tampered.length ? (
          <p className="flex items-center justify-center text-sm text-muted" style={{ height }}>
            {props.emptyText}
          </p>
        ) : (
          <svg
            width={width}
            height={height}
            role="img"
            aria-label={`Biểu đồ ${title}, ${points.length} điểm đo. Dùng phím mũi tên trái phải để đọc từng điểm.`}
            tabIndex={0}
            className="block touch-pan-y rounded"
            onPointerMove={(event) => {
              const offset = event.clientX - event.currentTarget.getBoundingClientRect().left;
              onHover(domain[0] + ((offset - MARGIN.left) / innerWidth) * span);
            }}
            onPointerLeave={() => onHover(null)}
            onBlur={() => onHover(null)}
            onKeyDown={handleKey}
          >
            {band && <SafeBand band={band} left={MARGIN.left} right={right} y={y} />}
            {scale.ticks.map((tick) => (
              <g key={tick}>
                <line x1={MARGIN.left} x2={right} y1={y(tick)} y2={y(tick)} className="stroke-line" />
                <text
                  x={MARGIN.left - 8}
                  y={y(tick)}
                  dy="0.32em"
                  textAnchor="end"
                  className="fill-muted text-xs tabular-nums"
                >
                  {tick}
                </text>
              </g>
            ))}
            {xTicks.map((tick, i) => (
              <text
                key={i}
                x={x(tick)}
                y={height - 6}
                textAnchor={i === 0 ? "start" : i === xTickCount ? "end" : "middle"}
                className="fill-muted text-xs tabular-nums"
              >
                {formatAxisTime(tick, span)}
              </text>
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
              <path
                key={p.time}
                d={`M${-CROSS_SIZE},${-CROSS_SIZE}L${CROSS_SIZE},${CROSS_SIZE}M${CROSS_SIZE},${-CROSS_SIZE}L${-CROSS_SIZE},${CROSS_SIZE}`}
                transform={`translate(${x(p.time)},${y(p.value)})`}
                className="stroke-danger"
                strokeWidth={2.5}
                strokeLinecap="round"
              />
            ))}
            {active && (
              <>
                {hoverTime !== null && (
                  <line
                    x1={x(active.time)}
                    x2={x(active.time)}
                    y1={MARGIN.top}
                    y2={height - MARGIN.bottom}
                    className="stroke-muted"
                  />
                )}
                <circle
                  cx={x(active.time)}
                  cy={y(active.value)}
                  r={4.5}
                  fill={color}
                  className="stroke-panel"
                  strokeWidth={2}
                />
              </>
            )}
          </svg>
        )}
      </div>
    </figure>
  );
}

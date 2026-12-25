import type { TempLimits } from "../lib/status";
import { stripPosition } from "../lib/status";

interface Props {
  value: number;
  limits: TempLimits;
  isViolating: boolean;
}

/** Vị trí của số đo trong dải an toàn, để thấy còn cách ngưỡng bao xa. */
export function RangeStrip({ value, limits, isViolating }: Props) {
  const at = (temp: number) => `${stripPosition(temp, limits) * 100}%`;

  return (
    <div
      role="img"
      aria-label={`${value.toFixed(2)}°C trên thang có dải an toàn từ ${limits.min}°C đến ${limits.max}°C`}
      className="relative h-16"
    >
      <div className="absolute inset-x-0 top-5 h-4 rounded-full bg-danger-soft" />
      <div
        className="absolute top-5 h-4 border-x-2 border-safe bg-[#a9dcc0]"
        style={{ left: at(limits.min), right: `calc(100% - ${at(limits.max)})` }}
      />
      <div
        className={`absolute top-2.5 h-9 w-1.5 -translate-x-1/2 rounded-full ring-2 ring-panel transition-[left] duration-500 ease-out motion-reduce:transition-none ${
          isViolating ? "bg-danger" : "bg-ink"
        }`}
        style={{ left: at(value) }}
      />
      {[limits.min, limits.max].map((limit) => (
        <span
          key={limit}
          className="absolute bottom-0 -translate-x-1/2 text-sm tabular-nums text-muted"
          style={{ left: at(limit) }}
        >
          {limit}°C
        </span>
      ))}
    </div>
  );
}

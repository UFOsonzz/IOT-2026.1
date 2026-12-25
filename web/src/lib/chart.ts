export interface ChartPoint {
  time: number;
  value: number;
}

export interface Scale {
  min: number;
  max: number;
  ticks: number[];
}

const TICK_STEPS = [1, 2, 2.5, 5, 10];

/** Chọn khoảng trục Y với các vạch chia tròn, bao trọn mọi giá trị. */
export function niceScale(values: number[], tickCount = 4): Scale {
  if (values.length === 0) return { min: 0, max: 1, ticks: [0, 1] };
  const low = Math.min(...values);
  const high = Math.max(...values);
  const span = high - low || 1;
  const magnitude = 10 ** Math.floor(Math.log10(span / tickCount));
  const step = magnitude * (TICK_STEPS.find((s) => s * magnitude * tickCount >= span) ?? 10);
  const first = Math.floor(low / step);
  const last = Math.max(Math.ceil(high / step), first + 1);
  const ticks = Array.from({ length: last - first + 1 }, (_, i) =>
    Number(((first + i) * step).toFixed(6))
  );
  return { min: ticks[0], max: ticks[ticks.length - 1], ticks };
}

/** Ngắt đường khi hai điểm cách nhau quá xa, để khoảng mất dữ liệu hiện thành chỗ trống. */
export function splitAtGaps(points: ChartPoint[]): ChartPoint[][] {
  if (points.length === 0) return [];
  const intervals = points
    .slice(1)
    .map((point, i) => point.time - points[i].time)
    .sort((a, b) => a - b);
  const median = intervals[Math.floor(intervals.length / 2)] ?? 0;
  const maxGap = median * 5;
  return points.slice(1).reduce<ChartPoint[][]>(
    (segments, point) => {
      const current = segments[segments.length - 1];
      return point.time - current[current.length - 1].time > maxGap
        ? [...segments, [point]]
        : [...segments.slice(0, -1), [...current, point]];
    },
    [[points[0]]]
  );
}

/** Vị trí của điểm gần thời điểm cho trước nhất (points tăng dần theo thời gian). */
export function nearestIndex(points: ChartPoint[], time: number): number {
  return points.reduce(
    (best, point, i) =>
      Math.abs(point.time - time) < Math.abs(points[best].time - time) ? i : best,
    0
  );
}

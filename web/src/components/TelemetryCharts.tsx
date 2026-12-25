import { useMemo, useState } from "react";
import { X } from "lucide-react";
import type { TelemetryRecord } from "../types";
import type { ChartPoint } from "../lib/chart";
import type { TempLimits } from "../lib/status";
import { recordMillis } from "../lib/time";
import { LineChart } from "./LineChart";

const MAIN_HEIGHT = 280;
const SMALL_HEIGHT = 150;
const EMPTY_TEXT = "Chưa có bản ghi để vẽ";

interface Props {
  records: TelemetryRecord[];
  limits: TempLimits;
}

/** Các biểu đồ dùng chung trục thời gian, vẽ đúng các bản ghi đang có trong bảng bên dưới. */
export function TelemetryCharts({ records, limits }: Props) {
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

  const shared = { domain: data.domain, hoverTime, onHover: setHoverTime, emptyText: EMPTY_TEXT };
  const hasBattery = data.bat.points.length > 0;

  return (
    <section aria-label="Biểu đồ chuỗi thời gian" className="space-y-5">
      <LineChart
        {...shared}
        {...data.temp}
        title="Nhiệt độ"
        unit="°C"
        color="var(--color-series-temp)"
        height={MAIN_HEIGHT}
        band={limits}
      />
      <div className={`grid gap-x-8 gap-y-5 ${hasBattery ? "lg:grid-cols-2" : ""}`}>
        <LineChart
          {...shared}
          {...data.hum}
          title="Độ ẩm"
          unit="%"
          color="var(--color-series-hum)"
          height={SMALL_HEIGHT}
        />
        {hasBattery && (
          <LineChart
            {...shared}
            {...data.bat}
            title="Điện áp pin"
            unit="V"
            color="var(--color-series-bat)"
            height={SMALL_HEIGHT}
          />
        )}
      </div>
      {data.tamperedCount > 0 && (
        <p className="flex items-start gap-1.5 text-sm text-muted">
          <X className="mt-0.5 size-4 shrink-0 text-danger" strokeWidth={3} />
          {data.tamperedCount} bản ghi TAMPERED, không nối vào đường vì số liệu không đáng tin cậy.
        </p>
      )}
    </section>
  );
}

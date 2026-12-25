export interface TempLimits {
  min: number;
  max: number;
}

/** none: chưa có số đo, không được coi là đạt chuẩn. */
export type TempLevel = "none" | "ok" | "high" | "low";

const ALERT_LOW = 2;

/** So nhiệt độ với ngưỡng; alert_code của thiết bị được ưu tiên hơn giá trị đã làm tròn. */
export function tempLevel(temp: number | null, alertCode: number, limits: TempLimits): TempLevel {
  if (temp === null) return "none";
  if (temp > limits.max) return "high";
  if (temp < limits.min) return "low";
  if (alertCode > 0) return alertCode === ALERT_LOW ? "low" : "high";
  return "ok";
}

const STRIP_MARGIN_C = 2;

/** Vị trí 0..1 trên thang rộng hơn dải an toàn mỗi bên 2°C; số đo ngoài thang nằm ở mép. */
export function stripPosition(temp: number, { min, max }: TempLimits): number {
  const low = min - STRIP_MARGIN_C;
  const high = max + STRIP_MARGIN_C;
  return Math.min(Math.max((temp - low) / (high - low), 0), 1);
}

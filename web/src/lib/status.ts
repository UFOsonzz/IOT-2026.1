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

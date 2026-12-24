import type { TelemetryRecord } from "../types";

export function epochMillis(ts: string | number | null | undefined): number {
  if (ts === null || ts === undefined) return 0;
  return typeof ts === "number" ? ts * 1000 : Date.parse(ts) || 0;
}

export function recordMillis(record: TelemetryRecord): number {
  return epochMillis(record.ts_iso || record.ts_rtc);
}

export function formatTimestamp(ts: string | number | null | undefined): string {
  if (ts === null || ts === undefined) return "—";
  const dateObj = typeof ts === "number" ? new Date(ts * 1000) : new Date(ts);
  if (Number.isNaN(dateObj.getTime())) return String(ts);
  return dateObj.toLocaleString("vi-VN", {
    hour12: false,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

/** Đổi giá trị của ô datetime-local (giờ trình duyệt) sang ISO-8601 UTC cho API. */
export function localInputToIso(value: string): string | null {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}

/** Mốc kết thúc: ô nhập chỉ có độ chính xác đến phút nên lấy trọn phút đã chọn. */
export function localInputToEndIso(value: string): string | null {
  const start = localInputToIso(value);
  return start && new Date(Date.parse(start) + 59_999).toISOString();
}

/** Đổi mốc thời gian sang định dạng ô datetime-local (giờ trình duyệt). */
export function toLocalInput(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  );
}

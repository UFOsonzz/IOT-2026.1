import type { Device, RealtimeStatusPayload, TelemetryRecord } from "../types";
import { recordMillis } from "./time";

/** Gộp hai danh sách, bỏ bản ghi trùng thời điểm, mới nhất trước, giữ tối đa limit dòng. */
export function mergeRecords(
  incoming: TelemetryRecord[],
  existing: TelemetryRecord[],
  limit: number
): TelemetryRecord[] {
  const byTime = new Map(
    [...existing, ...incoming].map((record) => [recordMillis(record), record] as const)
  );
  return [...byTime.values()]
    .sort((a, b) => recordMillis(b) - recordMillis(a))
    .slice(0, limit);
}

/** Cập nhật kết nối và cảm biến của thiết bị theo bản tin status. */
export function withStatus(device: Device, status: RealtimeStatusPayload): Device {
  if (device.device_id !== status.device_id) return device;
  const sensorOk = status.sensor_ok ?? device.sensor_ok;
  return {
    ...device,
    is_online: status.is_online,
    last_seen_at: status.updated_at,
    sensor_ok: sensorOk,
    sensor_changed_at: sensorOk === device.sensor_ok ? device.sensor_changed_at : status.updated_at,
  };
}

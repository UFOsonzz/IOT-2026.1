import type { Device, SequenceGaps, TelemetryPage, VerifyChainSummary } from "../types";
import { localInputToEndIso, localInputToIso } from "./time";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

/** Khoảng thời gian theo giá trị ô datetime-local; chuỗi rỗng là không giới hạn. */
export interface TimeRange {
  from: string;
  to: string;
}

export const NO_RANGE: TimeRange = { from: "", to: "" };

function deviceUrl(deviceId: string, path: string): string {
  return `${API_BASE_URL}/api/v1/devices/${encodeURIComponent(deviceId)}/${path}`;
}

export function rangeParams(range: TimeRange): URLSearchParams {
  const params = new URLSearchParams();
  const from = localInputToIso(range.from);
  const to = localInputToEndIso(range.to);
  if (from) params.set("from", from);
  if (to) params.set("to", to);
  return params;
}

export function exportUrl(deviceId: string, range: TimeRange): string {
  const query = rangeParams(range).toString();
  return deviceUrl(deviceId, `telemetry/export${query ? `?${query}` : ""}`);
}

async function request(url: string, signal?: AbortSignal): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(url, { signal });
  } catch (err) {
    if (signal?.aborted) throw err;
    throw new Error("Không kết nối được tới Backend");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(
      typeof body?.detail === "string" ? body.detail : `Backend trả về lỗi ${response.status}`
    );
  }
  return response;
}

export async function fetchDevices(): Promise<Device[]> {
  return (await (await request(`${API_BASE_URL}/api/v1/devices`)).json()).items;
}

export async function fetchTelemetry(
  deviceId: string,
  options: { limit: number; range?: TimeRange; cursor?: string | null; signal?: AbortSignal }
): Promise<TelemetryPage> {
  const params = rangeParams(options.range ?? NO_RANGE);
  params.set("limit", String(options.limit));
  if (options.cursor) params.set("cursor", options.cursor);
  return (await request(deviceUrl(deviceId, `telemetry?${params}`), options.signal)).json();
}

export async function fetchSequenceGaps(
  deviceId: string,
  options: { range: TimeRange; since?: Date; signal?: AbortSignal }
): Promise<SequenceGaps> {
  const params = rangeParams(options.range);
  if (options.since) params.set("from", options.since.toISOString());
  return (await request(deviceUrl(deviceId, `gaps?${params}`), options.signal)).json();
}

export async function fetchVerifyChain(deviceId: string): Promise<VerifyChainSummary> {
  return (await request(deviceUrl(deviceId, "verify-chain"))).json();
}

/** Tải CSV qua fetch để lỗi từ Backend hiện trên giao diện thay vì mở trang lỗi. */
export async function downloadCsv(deviceId: string, range: TimeRange): Promise<void> {
  const blob = await (await request(exportUrl(deviceId, range))).blob();
  const stamp = new Date().toISOString().slice(0, 19).replace(/[-:]/g, "");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `gsp_${deviceId}_${stamp}Z.csv`;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

import { describe, expect, it } from "vitest";
import type { TelemetryRecord } from "../types";
import { exportUrl, NO_RANGE, rangeParams } from "./api";
import { nearestIndex, niceScale, splitAtGaps } from "./chart";
import { mergeRecords } from "./telemetry";
import { epochMillis, localInputToIso, toLocalInput } from "./time";

const record = (seconds: number, seq = seconds): TelemetryRecord => ({
  device_id: "D",
  seq_no: seq,
  ts_rtc: new Date(seconds * 1000).toISOString(),
  is_backfill: false,
  temp_c: 4,
  hum_pct: 60,
  bat_v: 4,
  alert_code: 0,
  sha256_hash: "",
  ecdsa_sig: "",
  sig_verified: true,
});
const points = (...times: number[]) => times.map((time) => ({ time, value: time }));

describe("time", () => {
  it("round-trips the datetime-local format through UTC", () => {
    const iso = localInputToIso("2026-12-24T10:30");
    expect(iso).toMatch(/Z$/);
    expect(toLocalInput(new Date(iso!))).toBe("2026-12-24T10:30");
  });
  it("treats empty or invalid input as no limit", () => {
    expect(localInputToIso("")).toBeNull();
    expect(localInputToIso("abc")).toBeNull();
    expect(epochMillis(null)).toBe(0);
  });
});

describe("api urls", () => {
  it("only sends the bounds that are set", () => {
    expect(rangeParams(NO_RANGE).toString()).toBe("");
    expect([...rangeParams({ from: "2026-12-24T10:30", to: "" }).keys()]).toEqual(["from"]);
  });
  it("covers the whole selected end minute", () => {
    const params = rangeParams({ from: "2026-12-24T10:30", to: "2026-12-24T10:30" });
    expect(Date.parse(params.get("to")!) - Date.parse(params.get("from")!)).toBe(59_999);
  });
  it("escapes the device id", () => {
    expect(exportUrl("a/b", NO_RANGE)).toMatch(/devices\/a%2Fb\/telemetry\/export$/);
  });
});

describe("mergeRecords", () => {
  it("sorts late backfill into place, drops duplicates and trims", () => {
    const merged = mergeRecords([record(20), record(30, 99)], [record(40), record(30), record(10)], 3);
    expect(merged.map((r) => r.seq_no)).toEqual([40, 99, 20]);
  });
});

describe("chart", () => {
  it("covers all values with round ticks", () => {
    const scale = niceScale([2, 8, 9.5]);
    expect(scale.min).toBeLessThanOrEqual(2);
    expect(scale.max).toBeGreaterThanOrEqual(9.5);
    expect(scale.ticks).toEqual([2, 4, 6, 8, 10]);
  });
  it("handles flat, negative and empty data", () => {
    const flat = niceScale([4.1, 4.1]);
    expect(flat.max).toBeGreaterThan(flat.min);
    expect(niceScale([-25, -18]).min).toBeLessThanOrEqual(-25);
    expect(niceScale([]).ticks).toHaveLength(2);
  });
  it("breaks the line where data is missing", () => {
    expect(splitAtGaps(points(0, 10, 20, 200, 210)).map((s) => s.length)).toEqual([3, 2]);
    expect(splitAtGaps(points(0, 10, 25, 40))).toHaveLength(1);
    expect(splitAtGaps([])).toEqual([]);
  });
  it("finds the nearest point", () => {
    expect(nearestIndex(points(0, 10, 20), 14)).toBe(1);
    expect(nearestIndex(points(0, 10, 20), 99)).toBe(2);
  });
});

import { describe, expect, it } from "vitest";
import type { Device, SequenceGap, TelemetryRecord } from "../types";
import { exportUrl, NO_RANGE, rangeParams } from "./api";
import { nearestIndex, niceScale, splitAtGaps } from "./chart";
import { gapBefore, gapRange, presentInGap } from "./gaps";
import { mergeRecords, withStatus } from "./telemetry";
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

describe("sequence gaps", () => {
  const gap = (first: number, last: number, missing = last - first + 1): SequenceGap => ({
    first_seq: first,
    last_seq: last,
    missing_count: missing,
    after_ts: "2026-12-25T03:54:00+00:00",
    before_ts: new Date((last + 1) * 1000).toISOString().replace("Z", "+00:00"),
    is_settled: true,
  });
  it("names a single record or a range", () => {
    expect(gapRange(gap(3120, 3120))).toBe("#3120");
    expect(gapRange(gap(3120, 3124))).toBe("#3120–#3124");
    expect(presentInGap(gap(3120, 3124, 4))).toBe(1);
  });
  it("attaches a gap only to the record right after it", () => {
    const gaps = [gap(11, 14)];
    expect(gapBefore(record(15), gaps)).toBe(gaps[0]);
    expect(gapBefore({ ...record(15), ts_rtc: 15 }, gaps)).toBe(gaps[0]);
    expect(gapBefore(record(10), gaps)).toBeUndefined();
    expect(gapBefore(record(99, 15), gaps)).toBeUndefined();
    expect(gapBefore({ ...record(15), sig_verified: false }, gaps)).toBeUndefined();
  });
});

describe("withStatus", () => {
  const device = { device_id: "D", is_online: true, sensor_ok: true, sensor_changed_at: null } as Device;
  const status = (sensor_ok: boolean | null, updated_at = "t1") =>
    ({ device_id: "D", state: "ONLINE", is_online: true, sensor_ok, updated_at }) as const;
  it("records when the sensor state changed", () => {
    const faulty = withStatus(device, status(false));
    expect(faulty).toMatchObject({ sensor_ok: false, sensor_changed_at: "t1" });
    expect(withStatus(faulty, status(false, "t2")).sensor_changed_at).toBe("t1");
    expect(withStatus(faulty, status(true, "t3"))).toMatchObject({ sensor_ok: true, sensor_changed_at: "t3" });
  });
  it("keeps the sensor state when the message does not carry one", () => {
    expect(withStatus({ ...device, sensor_ok: false }, status(null)).sensor_ok).toBe(false);
    expect(withStatus(device, { ...status(false), device_id: "X" })).toBe(device);
  });
});

import { describe, expect, it } from "vitest";
import { stripPosition, tempLevel } from "./status";

const LIMITS = { min: 2, max: 8 };

describe("tempLevel", () => {
  it("does not call a missing reading compliant", () => {
    expect(tempLevel(null, 0, LIMITS)).toBe("none");
  });
  it("treats the limits themselves as safe", () => {
    expect(tempLevel(2, 0, LIMITS)).toBe("ok");
    expect(tempLevel(8, 0, LIMITS)).toBe("ok");
  });
  it("reports which limit was crossed", () => {
    expect(tempLevel(8.01, 0, LIMITS)).toBe("high");
    expect(tempLevel(1.99, 0, LIMITS)).toBe("low");
  });
  it("trusts the alert code of the device when the value looks safe", () => {
    expect(tempLevel(7.9, 1, LIMITS)).toBe("high");
    expect(tempLevel(2.1, 2, LIMITS)).toBe("low");
  });
});

describe("stripPosition", () => {
  it("places the limits inside the scale and pins outliers to its ends", () => {
    expect(stripPosition(5, LIMITS)).toBe(0.5);
    expect(stripPosition(2, LIMITS)).toBeCloseTo(0.2);
    expect(stripPosition(-20, LIMITS)).toBe(0);
    expect(stripPosition(40, LIMITS)).toBe(1);
  });
});

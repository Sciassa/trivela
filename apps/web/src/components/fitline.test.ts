import { describe, expect, it } from "vitest";
import { fitPlan } from "./fitline";

describe("FitLine plan (v28, SPEC §12.11)", () => {
  it("keeps a text that fits at full size", () => {
    expect(fitPlan(80, null, 100)).toEqual({ k: 1, useShort: false, cut: false });
  });
  it("shrinks down to the minimum before anything else", () => {
    const p = fitPlan(150, 60, 100, 0.6);
    expect(p.useShort).toBe(false);
    expect(p.k).toBeCloseTo(100 / 150);
  });
  it("switches to the short text below the minimum", () => {
    const p = fitPlan(300, 90, 100, 0.6);
    expect(p).toEqual({ k: 1, useShort: true, cut: false });
  });
  it("is cut only when even the short text does not fit", () => {
    expect(fitPlan(300, 250, 100, 0.6)).toEqual({ k: 0.6, useShort: true, cut: true });
    expect(fitPlan(300, null, 100, 0.6).cut).toBe(true);
  });
});

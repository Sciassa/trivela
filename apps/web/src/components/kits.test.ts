import { describe, expect, it } from "vitest";
import { DEFAULT_COLORS, KITS, sideColors } from "./kits";

/** The palette ids of the version before MANITA (v23–v29): what an older device in the same room knows. */
const V29_IDS = ["ciano", "magenta", "oro", "verde", "arancio", "rosso", "viola", "bianco", "azzurro", "lime"];

describe("side colours across versions", () => {
  it("offers only ids an older device accepts, and loses none a profile may have saved", () => {
    expect(KITS.map((k) => k.id).sort()).toEqual([...V29_IDS].sort());
  });

  it("starts from the blue and red of the logo with old ids", () => {
    expect(DEFAULT_COLORS).toEqual([["azzurro", "bianco"], ["rosso", "bianco"]]);
    for (const id of DEFAULT_COLORS.flat()) expect(V29_IDS).toContain(id);
  });

  it("keeps a saved choice and never repeats the other side's main colour", () => {
    expect(sideColors(["ciano", "oro"], 0)).toEqual(["ciano", "oro"]);
    expect(sideColors(["magenta", "bianco"], 1, ["ciano", "bianco"])).toEqual(["magenta", "bianco"]);
    expect(sideColors(["rosso", "bianco"], 1, ["rosso", "bianco"])[0]).not.toBe("rosso");
    // an unknown id (a future version) falls back to the side's default, as on the older devices
    expect(sideColors(["fucsia", "bianco"], 1)).toEqual(["rosso", "bianco"]);
  });
});

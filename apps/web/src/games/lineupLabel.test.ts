import { describe, expect, it } from "vitest";
import { teamLabel } from "./lineupLabel";

describe("La Formazione: team label (SPEC §0.16)", () => {
  it("shows the formation when the source gives one", () => {
    expect(teamLabel("Italia", "3-5-2")).toBe("Italia (3-5-2)");
    expect(teamLabel("Italia", " 4-4-2 ")).toBe("Italia (4-4-2)");
  });
  it("shows the bare name when there is no formation, never empty brackets or a placeholder", () => {
    for (const f of ["", "   ", null, undefined]) expect(teamLabel("Italia", f)).toBe("Italia");
  });
});

import { describe, expect, it } from "vitest";
import { avatarModel, compose, decode, DEFAULT_AVATAR, encode, fromName, PARTS, randomAvatar, sanitize, THEMES, TROPHY_INFO, trophyFor, withUnlocked, type Avatar } from "./avatar";

describe("avatar (SPEC §14.4)", () => {
  it("survives a round trip through its code, for every theme and random avatars", () => {
    let seed = 1;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const all: Avatar[] = [...THEMES.map((t) => t.avatar), ...Array.from({ length: 200 }, () => randomAvatar(["corona", "mantello", "guanti_oro"], rnd))];
    for (const a of all) {
      const code = encode(a);
      expect(code).toMatch(/^a[0-9a-z]{16}$/);
      expect(decode(code)).toEqual(sanitize(a));
    }
  });

  it("never fails on a malformed code: it gives the fallback", () => {
    for (const bad of [null, undefined, "", "zzz", "b00000000000000000", "a!!!!!!!!!!!!!!!!", "a" + "z".repeat(16)]) {
      const fb = fromName("Anna");
      const out = decode(bad as string, fb);
      // either the fallback or a sanitized avatar: always valid
      for (const k of Object.keys(PARTS) as (keyof typeof PARTS)[]) expect(out[k]).toBeLessThan(PARTS[k]);
      if (bad === null || bad === "" || bad === "zzz") expect(out).toEqual(fb);
    }
  });

  it("clamps values out of range", () => {
    const a = sanitize({ skin: 99, hair: -1, num: 400, paint: [20, 1, 2] } as unknown as Avatar);
    expect(a.skin).toBe(DEFAULT_AVATAR.skin);
    expect(a.hair).toBe(DEFAULT_AVATAR.hair);
    expect(a.num).toBe(DEFAULT_AVATAR.num);
    expect(a.paint).toEqual([DEFAULT_AVATAR.paint[0], 1, 2]);
  });

  it("gives the same avatar to the same name, and no trophy accessory", () => {
    expect(fromName("Luca")).toEqual(fromName(" luca "));
    expect(fromName("Luca")).not.toEqual(fromName("Sara"));
    for (const n of ["a", "Bomber_10", "Ultrà", "x".repeat(40)]) {
      const a = fromName(n);
      expect(trophyFor("head", a.head)).toBeNull();
      expect(trophyFor("body", a.body)).toBeNull();
    }
  });

  it("takes off the trophy accessories that are not earned", () => {
    const crowned = { ...DEFAULT_AVATAR, head: TROPHY_INFO.corona.part, body: TROPHY_INFO.mantello.part };
    expect(withUnlocked(crowned, [])).toMatchObject({ head: 0, body: 0 });
    expect(withUnlocked(crowned, ["corona"])).toMatchObject({ head: TROPHY_INFO.corona.part, body: 0 });
    expect(randomAvatar([], () => 0.999).head).toBeLessThan(6);
  });

  it("draws a 16×16 bust and a bounded voxel model", () => {
    for (const t of THEMES) {
      const g = compose(t.avatar, "happy");
      expect(g).toHaveLength(16);
      expect(g.every((r) => r.length === 16)).toBe(true);
      expect(g.flat().filter(Boolean).length).toBeGreaterThan(80);
      const m = avatarModel(t.avatar);
      expect(m.voxels.length).toBeGreaterThan(200);
      for (const [x, y, z, c] of m.voxels) {
        expect(Math.abs(x)).toBeLessThanOrEqual(8);
        expect(Math.abs(y)).toBeLessThanOrEqual(8);
        expect(z).toBeGreaterThanOrEqual(-3);
        expect(z).toBeLessThanOrEqual(3);
        expect(m.palette[c]).toBeDefined();
      }
    }
  });

  it("changes the face with the mood", () => {
    const a = THEMES[0]!.avatar;
    const moods = ["neutral", "happy", "sad", "sweat", "cheer"] as const;
    const faces = moods.map((m) => JSON.stringify(compose(a, m)));
    expect(new Set(faces).size).toBe(moods.length);
  });
});

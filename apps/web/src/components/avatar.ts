/**
 * Avatars (SPEC §14.4, v21): a 16×16 pixel-art bust composed from layers (skin, face, eyes, hair, beard, shirt, two
 * accessories), the same look as the sprites, and the same bust extruded into voxels for the 3D views. Pure functions:
 * an avatar travels as a short code (profile, rooms, match config) that `decode` always turns into a valid avatar.
 */
import type { VoxelModel } from "./voxel";

export const SKINS = ["#ffe0c4", "#f5c49c", "#e0a370", "#b97a4a", "#8a5634", "#5c3a24"];
export const HAIR_COLORS = ["#1a1420", "#4a2e1c", "#8a5426", "#ecc45a", "#d0582e", "#a8a8b8", "#f2f2ff", "#3a6bff"];
export const KIT_COLORS = ["#f2f2ff", "#16162a", "#e8283a", "#2a5bff", "#7fd0ff", "#21a84a", "#ffd23f", "#ff8a1c", "#8a3cff", "#0e2a5a"];
const GOLD = "#ffd23f";
const GOLD_DARK = "#c99a10";

export type Mood = "neutral" | "happy" | "sad" | "sweat" | "cheer";

export interface Avatar {
  skin: number;
  face: number;
  eyes: number;
  hair: number;
  hairColor: number;
  beard: number;
  kit: number;
  kit1: number;
  kit2: number;
  head: number;
  body: number;
  num: number;
  paint: [number, number, number];
}

/** How many choices each part has (the editor's grids and `decode`'s bounds). */
export const PARTS = {
  skin: SKINS.length,
  face: 3,
  eyes: 5,
  hair: 12,
  hairColor: HAIR_COLORS.length,
  beard: 5,
  kit: 7,
  kit1: KIT_COLORS.length,
  kit2: KIT_COLORS.length,
  head: 8,
  body: 9,
} as const;
export type PartKey = keyof typeof PARTS;

/** The six trophies (SPEC §14.4): each unlocks one accessory; nothing is bought, everything is earned by playing. */
export const TROPHIES = ["corona", "fascia_oro", "scarpa_oro", "guanti_oro", "aureola", "mantello"] as const;
export type Trophy = (typeof TROPHIES)[number];
export const TROPHY_INFO: Record<Trophy, { name: string; how: string; slot: "head" | "body"; part: number }> = {
  corona: { name: "CORONA", how: "Vinci un torneo", slot: "head", part: 6 },
  aureola: { name: "AUREOLA", how: "Gioca tutti e 13 i giochi", slot: "head", part: 7 },
  fascia_oro: { name: "FASCIA D'ORO", how: "Vinci 10 partite", slot: "body", part: 5 },
  guanti_oro: { name: "GUANTI D'ORO", how: "Fai un tris all'Incrocio", slot: "body", part: 6 },
  scarpa_oro: { name: "SCARPA D'ORO", how: "Dai 50 risposte giuste", slot: "body", part: 7 },
  mantello: { name: "MANTELLO", how: "Vinci una Sfida Rapida senza errori", slot: "body", part: 8 },
};
/** The trophy an accessory needs, if any. */
export function trophyFor(slot: "head" | "body", part: number): Trophy | null {
  return (Object.keys(TROPHY_INFO) as Trophy[]).find((t) => TROPHY_INFO[t].slot === slot && TROPHY_INFO[t].part === part) ?? null;
}

export const HEAD_NAMES = ["NIENTE", "BERRETTO", "CUFFIA", "FASCIA", "OCCHIALI", "VISO DIPINTO", "CORONA", "AUREOLA"];
export const BODY_NAMES = ["NIENTE", "FASCIA DA CAPITANO", "GUANTONI", "SCIARPA", "FISCHIETTO", "FASCIA D'ORO", "GUANTI D'ORO", "SCARPA D'ORO", "MANTELLO"];
export const KIT_NAMES = ["TINTA UNITA", "RIGHE", "CERCHI", "METÀ E METÀ", "BANDA", "COLLETTO RETRÒ", "GIACCA DA MISTER"];

export const DEFAULT_AVATAR: Avatar = { skin: 1, face: 0, eyes: 0, hair: 1, hairColor: 1, beard: 0, kit: 0, kit1: 3, kit2: 0, head: 0, body: 0, num: 10, paint: [5, 0, 2] };

/** The eight ready-made avatars (original, generic characters: no real player, SPEC §0 invariant 8). */
export const THEMES: { name: string; text: string; avatar: Avatar }[] = [
  { name: "IL BOMBER", text: "cresta, pizzetto, maglia a righe", avatar: { ...DEFAULT_AVATAR, skin: 1, face: 1, eyes: 4, hair: 2, hairColor: 0, beard: 2, kit: 1, kit1: 2, kit2: 1, num: 9 } },
  { name: "IL REGISTA", text: "riga di lato, barba curata, fascia da capitano", avatar: { ...DEFAULT_AVATAR, skin: 0, hair: 8, hairColor: 2, beard: 3, kit: 3, kit1: 3, kit2: 0, body: 1, num: 10 } },
  { name: "IL PORTIERE", text: "berretto e guantoni", avatar: { ...DEFAULT_AVATAR, skin: 3, face: 1, eyes: 1, hair: 1, hairColor: 0, beard: 4, kit: 0, kit1: 5, kit2: 1, head: 1, body: 2, num: 1 } },
  { name: "IL MISTER", text: "giacca a zip, baffi, fischietto", avatar: { ...DEFAULT_AVATAR, skin: 1, face: 2, eyes: 3, hair: 9, hairColor: 5, beard: 1, kit: 6, kit1: 9, kit2: 9, body: 4, num: 0 } },
  { name: "L'ULTRÀ", text: "cuffia e sciarpa nei colori del cuore", avatar: { ...DEFAULT_AVATAR, skin: 4, hair: 1, hairColor: 0, kit: 2, kit1: 7, kit2: 1, head: 2, body: 3, num: 12 } },
  { name: "IL VETERANO", text: "mullet grigio, baffi, colletto retrò", avatar: { ...DEFAULT_AVATAR, skin: 2, face: 2, eyes: 4, hair: 5, hairColor: 5, beard: 1, kit: 5, kit1: 2, kit2: 0, num: 7 } },
  { name: "IL FANTASISTA", text: "capelli lunghi, fascia, banda diagonale", avatar: { ...DEFAULT_AVATAR, skin: 5, eyes: 2, hair: 7, hairColor: 0, kit: 4, kit1: 0, kit2: 8, head: 3, num: 10 } },
  { name: "ESTATE MONDIALE", text: "viso dipinto con tre colori a scelta", avatar: { ...DEFAULT_AVATAR, skin: 2, hair: 10, hairColor: 1, kit: 0, kit1: 4, kit2: 0, head: 5, paint: [5, 0, 2], num: 11 } },
];

/* ------------------------------------------------------------ code */

const ORDER: PartKey[] = ["skin", "face", "eyes", "hair", "hairColor", "beard", "kit", "kit1", "kit2", "head", "body"];
const VERSION = "a";

/** A short, URL-safe code: version letter, one base-36 digit per part, the shirt number, the three paint colours. */
export function encode(a: Avatar): string {
  const v = sanitize(a);
  return VERSION + ORDER.map((k) => v[k].toString(36)).join("") + v.num.toString(36).padStart(2, "0") + v.paint.map((p) => p.toString(36)).join("");
}

const clamp = (n: unknown, max: number, dflt: number) => (typeof n === "number" && Number.isInteger(n) && n >= 0 && n < max ? n : dflt);

/** Any object into a valid avatar: values out of range fall back to the default ones. */
export function sanitize(a: Partial<Avatar> | null | undefined): Avatar {
  const src = a ?? {};
  const out = { ...DEFAULT_AVATAR };
  for (const k of ORDER) out[k] = clamp(src[k], PARTS[k], DEFAULT_AVATAR[k]);
  out.num = clamp(src.num, 100, DEFAULT_AVATAR.num);
  const p = Array.isArray(src.paint) ? src.paint : DEFAULT_AVATAR.paint;
  out.paint = [0, 1, 2].map((i) => clamp(p[i], KIT_COLORS.length, DEFAULT_AVATAR.paint[i]!)) as Avatar["paint"];
  return out;
}

/** A code back into an avatar; anything malformed (or from another version) becomes `fallback`, never an error. */
export function decode(code: string | null | undefined, fallback: Avatar = DEFAULT_AVATAR): Avatar {
  if (typeof code !== "string" || code.length !== 1 + ORDER.length + 2 + 3 || code[0] !== VERSION || !/^[0-9a-z]+$/.test(code)) return fallback;
  const d = (i: number) => parseInt(code[i]!, 36);
  const raw: Partial<Avatar> = {};
  ORDER.forEach((k, i) => (raw[k] = d(1 + i)));
  raw.num = parseInt(code.slice(1 + ORDER.length, 3 + ORDER.length), 36);
  raw.paint = [d(3 + ORDER.length), d(4 + ORDER.length), d(5 + ORDER.length)];
  return sanitize(raw);
}

function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619) >>> 0;
  return h;
}

/** The avatar of whoever has not chosen one: always the same for the same name (no trophy accessory). */
export function fromName(name: string): Avatar {
  let h = hash(name.trim().toLowerCase() || "giocatore");
  const pick = (n: number) => {
    const v = h % n;
    h = Math.imul(h ^ (h >>> 13), 0x5bd1e995) >>> 0;
    return v;
  };
  return sanitize({
    skin: pick(PARTS.skin),
    face: pick(PARTS.face),
    eyes: pick(PARTS.eyes),
    hair: pick(PARTS.hair),
    hairColor: pick(6),
    beard: pick(3) === 0 ? pick(PARTS.beard) : 0,
    kit: pick(6),
    kit1: pick(PARTS.kit1),
    kit2: pick(PARTS.kit2),
    head: 0,
    body: 0,
    num: 1 + pick(99),
    paint: [pick(10), pick(10), pick(10)],
  });
}

/** A random avatar for the dice button (UI only: the engine never uses it); trophies only if unlocked. */
export function randomAvatar(unlocked: readonly Trophy[] = [], rnd: () => number = Math.random): Avatar {
  const r = (n: number) => Math.floor(rnd() * n);
  const heads = [0, 0, 0, 1, 2, 3, 4, 5, ...unlocked.filter((t) => TROPHY_INFO[t].slot === "head").map((t) => TROPHY_INFO[t].part)];
  const bodies = [0, 0, 0, 1, 2, 3, 4, ...unlocked.filter((t) => TROPHY_INFO[t].slot === "body").map((t) => TROPHY_INFO[t].part)];
  return sanitize({
    skin: r(PARTS.skin), face: r(PARTS.face), eyes: r(PARTS.eyes), hair: r(PARTS.hair), hairColor: r(PARTS.hairColor),
    beard: r(2) ? 0 : r(PARTS.beard), kit: r(PARTS.kit), kit1: r(10), kit2: r(10),
    head: heads[r(heads.length)]!, body: bodies[r(bodies.length)]!, num: 1 + r(99), paint: [r(10), r(10), r(10)],
  });
}

/** An avatar can only wear the trophy accessories its owner has earned; the others are taken off. */
export function withUnlocked(a: Avatar, unlocked: readonly Trophy[]): Avatar {
  const ok = (slot: "head" | "body", part: number) => {
    const t = trophyFor(slot, part);
    return !t || unlocked.includes(t);
  };
  return { ...a, head: ok("head", a.head) ? a.head : 0, body: ok("body", a.body) ? a.body : 0 };
}

/* ------------------------------------------------------------ composition */

/** One pixel: colour, depth in voxels and the depth it starts at (the nose sticks out, the cape is behind). */
export interface Px {
  c: string;
  d: number;
  z: number;
}
export type Grid = (Px | null)[][];

function shade(hex: string, f: number): string {
  const n = parseInt(hex.slice(1), 16);
  const c = [n >> 16, (n >> 8) & 255, n & 255].map((v) => Math.max(0, Math.min(255, Math.round(v * f))));
  return "#" + c.map((v) => v.toString(16).padStart(2, "0")).join("");
}

function mix(a: string, b: string, t: number): string {
  const pa = parseInt(a.slice(1), 16);
  const pb = parseInt(b.slice(1), 16);
  const ch = (s: number) => Math.round(((pa >> s) & 255) * (1 - t) + ((pb >> s) & 255) * t);
  return "#" + [16, 8, 0].map((s) => ch(s).toString(16).padStart(2, "0")).join("");
}

const INK = "#010d25";
const WHITE = "#ffffff";
const MOUTH = "#5a1a24";

/** The 16×16 bust, layer by layer (back to front). */
export function compose(av: Avatar, mood: Mood = "neutral"): Grid {
  const a = sanitize(av);
  const g: Grid = Array.from({ length: 16 }, () => Array<Px | null>(16).fill(null));
  const set = (x: number, y: number, c: string, d = 4, z = 0) => {
    if (x >= 0 && x < 16 && y >= 0 && y < 16) g[y]![x] = { c, d, z };
  };
  const rect = (x: number, y: number, w: number, h: number, c: string, d?: number, z?: number) => {
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) set(x + i, y + j, c, d, z);
  };
  const clear = (x: number, y: number) => {
    if (g[y]) g[y]![x] = null;
  };
  const skin = SKINS[a.skin]!;
  const skinDark = shade(skin, 0.8);
  const skinMid = shade(skin, 0.9);
  const hair = HAIR_COLORS[a.hairColor]!;
  const hairDark = shade(hair, 0.75);
  const c1 = KIT_COLORS[a.kit1]!;
  const c2raw = KIT_COLORS[a.kit2]!;
  const c2 = c2raw === c1 ? shade(c1, 0.7) : c2raw;

  // behind everything: the cape, long hair
  if (a.body === 8) {
    rect(0, 11, 16, 5, "#c81e3a", 1, 4);
    rect(1, 10, 14, 1, "#c81e3a", 1, 4);
  }
  if (a.hair === 7) {
    rect(3, 4, 1, 8, hairDark, 3, 1);
    rect(12, 4, 1, 8, hairDark, 3, 1);
  }
  if (a.hair === 5) {
    rect(3, 5, 1, 6, hairDark, 3, 1);
    rect(12, 5, 1, 6, hairDark, 3, 1);
    rect(4, 10, 1, 2, hairDark, 3, 1);
    rect(11, 10, 1, 2, hairDark, 3, 1);
  }

  // shirt
  for (let y = 12; y < 16; y++) {
    const x0 = y === 12 ? 3 : 1;
    const x1 = y === 12 ? 12 : 14;
    for (let x = x0; x <= x1; x++) {
      let c = c1;
      if (a.kit === 1) c = x % 2 ? c1 : c2;
      if (a.kit === 2) c = y % 2 ? c1 : c2;
      if (a.kit === 3) c = x < 8 ? c1 : c2;
      if (a.kit === 4) {
        const k = (x - y + 16) % 16;
        c = k >= 2 && k <= 4 ? c2 : c1;
      }
      if (a.kit === 6) c = x === 7 || x === 8 ? shade(c1, 0.6) : x === 1 || x === 14 ? shade(c1, 0.8) : c1;
      else if (y >= 13) {
        // v30 (MANITA): a football shirt, as on the players of the logo: sleeves set apart by the armhole seam and
        // trimmed in the second colour, the light from the top left
        if (x === 1 || x === 14) c = c2;
        else if (x === 3 || x === 12) c = shade(c, 0.78);
        else if (x >= 10 || y === 15) c = shade(c, 0.9);
      }
      set(x, y, c, 3);
    }
  }
  // collar and neck
  if (a.kit === 5) {
    rect(5, 12, 2, 1, c2, 3);
    rect(9, 12, 2, 1, c2, 3);
    set(6, 13, c2, 3);
    set(9, 13, c2, 3);
    rect(7, 11, 2, 2, skinDark, 3);
  } else if (a.kit === 6) {
    rect(5, 11, 2, 2, shade(c1, 0.8), 4);
    rect(9, 11, 2, 2, shade(c1, 0.8), 4);
    rect(7, 11, 2, 2, skinDark, 3);
  } else {
    set(6, 12, c2, 3);
    set(9, 12, c2, 3);
    rect(7, 11, 2, 2, skinDark, 3);
    set(7, 13, c2, 3);
    set(8, 13, c2, 3);
  }

  // head
  if (a.face === 2) {
    rect(5, 2, 6, 9, skin);
    rect(4, 4, 1, 5, skin);
    rect(11, 4, 1, 5, skin);
  } else {
    rect(4, 3, 8, 8, skin);
    if (a.face === 0) {
      clear(4, 3);
      clear(11, 3);
    }
  }
  set(3, 6, skinDark, 3);
  set(12, 6, skinDark, 3);
  set(3, 7, skinDark, 3);
  set(12, 7, skinDark, 3);
  for (let x = 5; x <= 10; x++) set(x, 10, skinDark);
  clear(4, 10);
  clear(11, 10);
  // the nose sticks out of the face in 3D
  set(7, 7, skinDark, 1, -1);
  set(8, 7, skinDark, 1, -1);

  // eyes (v30, MANITA): the arcade eyes of the players of the logo, a white and a pupil that looks inwards; the five
  // shapes stay apart (plain, tall, wide open, narrow, heavy brows)
  const eye = (x: number, left: boolean) => {
    const out = left ? x - 1 : x + 1;
    if (a.eyes === 0) {
      set(out, 6, WHITE);
      set(x, 6, INK);
    }
    if (a.eyes === 1) {
      set(out, 6, WHITE);
      set(x, 5, INK);
      set(x, 6, INK);
    }
    if (a.eyes === 2) {
      set(out, 5, WHITE);
      set(out, 6, WHITE);
      set(x, 5, WHITE);
      set(x, 6, INK);
    }
    if (a.eyes === 3) {
      set(out, 6, INK);
      set(x, 6, INK);
    }
    if (a.eyes === 4) {
      set(out, 6, WHITE);
      set(x, 6, INK);
      set(x, 5, hairDark);
      set(out, 5, hairDark);
      set(x, 4, hairDark);
    }
  };
  eye(6, true);
  eye(9, false);
  // v30 (MANITA): the determined brows of the two players of the logo, lower at the inner end (flat over the tall and
  // the wide eyes, which reach the brow line); raised when happy
  const tallEyes = a.eyes === 1 || a.eyes === 2;
  if (mood === "neutral" && a.eyes !== 4) {
    if (tallEyes) {
      rect(5, 4, 2, 1, hairDark);
      rect(9, 4, 2, 1, hairDark);
    } else {
      set(5, 4, hairDark);
      set(6, 5, hairDark);
      set(10, 4, hairDark);
      set(9, 5, hairDark);
    }
  } else if (mood === "happy" && a.eyes !== 4) {
    rect(5, tallEyes ? 3 : 4, 2, 1, hairDark);
    rect(9, tallEyes ? 3 : 4, 2, 1, hairDark);
  }
  if (mood === "sad") {
    // worried: the brows rise at the inner end
    set(5, 5, INK);
    set(6, 4, INK);
    set(10, 5, INK);
    set(9, 4, INK);
  }
  if (mood === "cheer") {
    // eyes shut tight: ^ ^
    for (const x of [5, 6, 7, 8, 9, 10]) {
      set(x, 5, skin);
      set(x, 6, skin);
    }
    set(5, 6, INK);
    set(6, 5, INK);
    set(7, 6, INK);
    set(8, 6, INK);
    set(9, 5, INK);
    set(10, 6, INK);
  }

  // mouth
  if (mood === "neutral") {
    set(7, 9, MOUTH);
    set(8, 9, MOUTH);
  } else if (mood === "happy") {
    set(6, 8, MOUTH);
    set(9, 8, MOUTH);
    set(7, 9, MOUTH);
    set(8, 9, MOUTH);
  } else if (mood === "sad") {
    set(7, 8, MOUTH);
    set(8, 8, MOUTH);
    set(6, 9, MOUTH);
    set(9, 9, MOUTH);
  } else if (mood === "cheer") {
    rect(6, 8, 4, 2, MOUTH);
    set(7, 8, WHITE);
    set(8, 8, WHITE);
  } else {
    set(7, 9, MOUTH);
    set(8, 9, MOUTH);
    set(9, 9, MOUTH);
    set(12, 4, "#7fd8ff");
    set(12, 5, "#7fd8ff");
    set(13, 5, "#7fd8ff");
  }

  // beard
  if (a.beard === 1) {
    rect(6, 8, 4, 1, hair);
    if (mood === "happy") {
      set(6, 8, MOUTH);
      set(9, 8, MOUTH);
    }
  }
  if (a.beard === 2) {
    set(7, 10, hair);
    set(8, 10, hair);
    set(7, 11, hairDark, 3);
    set(8, 11, hairDark, 3);
  }
  if (a.beard === 3) {
    for (let x = 5; x <= 10; x++) set(x, 10, hair);
    for (const [x, y] of [[4, 8], [4, 9], [11, 8], [11, 9]] as const) set(x, y, hair);
  }
  if (a.beard === 4) {
    for (let x = 4; x <= 11; x++) {
      if (x !== 7 && x !== 8) set(x, 9, hair);
      set(x, 10, hair);
    }
    rect(5, 11, 6, 1, hairDark);
    for (const x of [4, 6, 9, 11]) set(x, 8, hair);
  }

  // hair
  const H = (x: number, y: number, w = 1, h = 1) => rect(x, y, w, h, hair, 5);
  const Hd = (x: number, y: number, w = 1, h = 1) => rect(x, y, w, h, hairDark, 5);
  switch (a.hair) {
    case 0: // buzz cut
      H(4, 3, 8, 1);
      Hd(4, 4);
      Hd(11, 4);
      break;
    case 1: // short, with a tuft swept to the side
      H(4, 2, 8, 2);
      H(5, 1, 6, 1);
      H(8, 0, 3, 1);
      H(3, 3);
      Hd(4, 4, 1, 2);
      Hd(11, 4, 1, 2);
      break;
    case 2: // mohawk
      H(7, 0, 2, 4);
      Hd(6, 2, 1, 2);
      Hd(9, 2, 1, 2);
      Hd(4, 3, 2, 1);
      Hd(10, 3, 2, 1);
      break;
    case 3: // curls
      H(3, 2, 10, 2);
      for (let x = 3; x <= 12; x += 2) H(x, 1);
      H(4, 0, 2, 1);
      H(8, 0, 2, 1);
      Hd(3, 4, 1, 3);
      Hd(12, 4, 1, 3);
      H(4, 4);
      H(11, 4);
      break;
    case 4: // top knot
      H(4, 2, 8, 2);
      H(5, 1, 6, 1);
      Hd(4, 4);
      Hd(11, 4);
      rect(6, 0, 4, 1, hairDark, 5);
      break;
    case 5: // mullet (the back is drawn above)
    case 7: // long (the back is drawn above)
      H(4, 2, 8, 2);
      H(5, 1, 6, 1);
      if (a.hair === 7) {
        H(4, 4, 1, 2);
        H(11, 4, 1, 2);
      } else {
        Hd(4, 4);
        Hd(11, 4);
      }
      break;
    case 6: // afro
      H(3, 0, 10, 4);
      H(2, 1, 12, 3);
      Hd(2, 4, 2, 5);
      Hd(12, 4, 2, 5);
      H(4, 4);
      H(11, 4);
      clear(3, 0);
      clear(12, 0);
      break;
    case 8: // side parting with a fringe
      H(4, 2, 8, 2);
      H(5, 1, 6, 1);
      H(4, 4, 4, 1);
      Hd(11, 4);
      set(6, 2, hairDark, 5);
      H(3, 3, 1, 2);
      H(9, 1, 3, 1);
      break;
    case 9: // bald, with a shine
      set(5, 3, shade(skin, 1.12));
      set(6, 3, shade(skin, 1.12));
      for (const [x, y] of [[4, 5], [11, 5], [4, 6], [11, 6]] as const) set(x, y, hairDark);
      break;
    case 10: // spikes
      H(4, 2, 8, 2);
      for (const x of [4, 6, 8, 10]) H(x, 1);
      H(5, 0);
      H(9, 0);
      H(3, 2);
      H(12, 2);
      H(7, 0);
      Hd(4, 4);
      Hd(11, 4);
      break;
    default: // quiff
      H(4, 2, 8, 2);
      H(4, 0, 6, 2);
      H(3, 1, 2, 2);
      Hd(11, 4);
      Hd(4, 4);
  }

  // v30 (MANITA): the shading of the logo's figures, light from the top left. Hair: a lighter crown where it meets the
  // sky; face: the far cheek and the strip under the fringe in shade
  const hairLight = mix(hair, WHITE, a.hairColor === 6 ? 0 : 0.3);
  const isHair = (x: number, y: number) => {
    const c = g[y]?.[x]?.c;
    return c === hair || c === hairDark || c === hairLight;
  };
  for (let y = 0; y <= 4; y++)
    for (let x = 0; x < 15; x++) {
      const p = g[y]![x];
      if (p && p.c === hair && !isHair(x, y - 1) && x <= 9) g[y]![x] = { ...p, c: hairLight };
    }
  if (a.hair !== 9)
    for (let y = 3; y <= 5; y++)
      for (let x = 4; x <= 11; x++) {
        const p = g[y]![x];
        if (p && p.c === skin && isHair(x, y - 1)) g[y]![x] = { ...p, c: skinMid };
      }
  for (let y = 5; y <= 9; y++) {
    const p = g[y]![11];
    if (p && p.c === skin) g[y]![11] = { ...p, c: skinMid };
  }

  // head accessory
  switch (a.head) {
    case 1: // cap
      rect(4, 1, 8, 3, c1, 5);
      rect(5, 0, 6, 1, c1, 5);
      rect(3, 4, 6, 1, shade(c1, 0.6), 2, -1);
      set(7, 1, c2, 5);
      break;
    case 2: // beanie with a pompom
      rect(4, 0, 8, 4, c1, 5);
      rect(3, 3, 10, 1, c2, 5);
      rect(7, 0, 2, 1, c2, 5);
      rect(5, 1, 1, 2, c2, 5);
      rect(10, 1, 1, 2, c2, 5);
      break;
    case 3: // headband
      rect(3, 4, 10, 1, c1, 5);
      break;
    case 4: // sport glasses
      rect(4, 6, 8, 1, "#16162a", 5);
      set(6, 6, "#7fd8ff", 5);
      set(9, 6, "#7fd8ff", 5);
      break;
    case 5: {
      // face paint: three bands on each cheek
      const p = a.paint.map((i) => KIT_COLORS[i]!);
      for (const [x, y, k] of [[4, 7, 0], [5, 7, 1], [6, 7, 2], [4, 8, 0], [5, 8, 1], [9, 7, 0], [10, 7, 1], [11, 7, 2], [10, 8, 1], [11, 8, 2]] as const) set(x, y, p[k]!);
      break;
    }
    case 6: // crown (trophy)
      rect(4, 1, 8, 1, GOLD_DARK, 5);
      for (const x of [4, 6, 9, 11]) set(x, 0, GOLD, 5);
      set(7, 1, "#ff2bd6", 5);
      set(8, 1, "#00e5ff", 5);
      rect(4, 2, 8, 1, GOLD, 5);
      break;
    case 7: // halo (trophy)
      rect(4, 0, 8, 1, "#fff7a8", 1, 2);
      clear(5, 0);
      clear(10, 0);
      break;
  }
  // body accessory
  switch (a.body) {
    case 1: // captain's armband
      rect(1, 13, 2, 2, "#ffe600", 4);
      set(1, 13, "#c9a400", 4);
      break;
    case 2: // keeper's gloves
    case 6: {
      // golden gloves (trophy)
      const c = a.body === 6 ? GOLD : "#a6ff3a";
      rect(0, 10, 2, 4, c, 5);
      rect(14, 10, 2, 4, c, 5);
      set(0, 10, a.body === 6 ? GOLD_DARK : "#16162a", 5);
      set(15, 10, a.body === 6 ? GOLD_DARK : "#16162a", 5);
      break;
    }
    case 3: // scarf
      for (let x = 4; x <= 11; x++) set(x, 11, x % 2 ? c1 : c2, 5);
      for (let y = 12; y <= 15; y++) {
        set(9, y, y % 2 ? c1 : c2, 4, -1);
        set(10, y, y % 2 ? c2 : c1, 4, -1);
      }
      break;
    case 4: // whistle on a string
      set(6, 12, "#d8d8e8", 4);
      set(5, 13, "#d8d8e8", 4);
      set(5, 14, "#d8d8e8", 4);
      rect(4, 14, 2, 1, "#bfc3d6", 4, -1);
      set(4, 14, "#8a8fa8", 4, -1);
      break;
    case 5: // golden armband (trophy)
      rect(1, 13, 2, 2, GOLD, 4);
      set(1, 13, "#fff7a8", 4);
      break;
    case 7: // golden boot badge (trophy)
      rect(11, 13, 3, 2, GOLD, 4, -1);
      set(13, 14, GOLD_DARK, 4, -1);
      set(11, 15, GOLD_DARK, 4, -1);
      break;
  }
  return g;
}

/** Horizontal runs of the same colour (fewer SVG rects). */
/**
 * v30 (MANITA): the dark pixel outline of the flat avatar, like the figures of the logo: the empty cells that touch the
 * bust on a side (the bottom edge of the shirt is the frame's, it gets none).
 */
export function outline(g: Grid): { x: number; y: number }[] {
  const out: { x: number; y: number }[] = [];
  const on = (x: number, y: number) => x >= 0 && x < 16 && y >= 0 && y < 16 && !!g[y]![x];
  for (let y = 0; y < 16; y++)
    for (let x = 0; x < 16; x++) if (!on(x, y) && (on(x - 1, y) || on(x + 1, y) || on(x, y - 1) || on(x, y + 1))) out.push({ x, y });
  return out;
}

export function runs(g: Grid): { x: number; y: number; w: number; c: string }[] {
  const out: { x: number; y: number; w: number; c: string }[] = [];
  g.forEach((row, y) => {
    let x = 0;
    while (x < 16) {
      const p = row[x];
      if (!p) {
        x++;
        continue;
      }
      let w = 1;
      while (x + w < 16 && row[x + w]?.c === p.c) w++;
      out.push({ x, y, w, c: p.c });
      x += w;
    }
  });
  return out;
}

/** The same bust as a voxel model, centred on the origin (y up), for the 3D views (SPEC §14.2). */
export function avatarModel(av: Avatar, mood: Mood = "neutral"): VoxelModel {
  const g = compose(av, mood);
  const palette: [number, number, number][] = [];
  const index = new Map<string, number>();
  const voxels: VoxelModel["voxels"] = [];
  g.forEach((row, y) =>
    row.forEach((p, x) => {
      if (!p) return;
      let ci = index.get(p.c);
      if (ci === undefined) {
        ci = palette.length;
        index.set(p.c, ci);
        const n = parseInt(p.c.slice(1), 16);
        palette.push([n >> 16, (n >> 8) & 255, n & 255]);
      }
      // the bust is a few voxels deep; z grows towards the back
      for (let z = p.z; z < p.z + p.d; z++) voxels.push([x - 8, 8 - y, 2 - z, ci]);
    }),
  );
  const shiny = [GOLD, GOLD_DARK, "#fff7a8"].map((c) => index.get(c)).filter((i): i is number => i !== undefined);
  return { voxels, palette, shiny };
}

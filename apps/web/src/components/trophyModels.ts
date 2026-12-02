/**
 * The trophies as voxel models (v23, SPEC §14.4): the six of the person and the six of the teams, each a small object
 * drawn as pixel art and extruded in depth, rendered by the voxel engine (components/voxel.ts) big enough to be seen.
 * Original shapes, no real cup or award.
 */
import { trophyModel, type Rgb, type VoxelModel } from "./voxel";
import type { Trophy } from "./avatar";
import type { TeamTrophy } from "../runtime/stats";

/** Colours of the pixel art: gold, darker gold, wood, white, net grey, red, blue, black. */
const PAL: Record<string, Rgb> = {
  G: [255, 200, 40],
  H: [214, 150, 24],
  K: [92, 52, 24],
  W: [240, 240, 255],
  N: [150, 150, 190],
  R: [215, 40, 70],
  B: [60, 120, 255],
  D: [28, 28, 40],
};
const SHINY = ["G", "H"];

/**
 * A model from rows of characters (one per voxel column, «.» empty), extruded in depth: `depth` says how thick each
 * colour is (a protruding digit, a thin net), centred on the origin.
 */
function extrude(rows: string[], depth: Partial<Record<string, number>> = {}, dflt = 3): VoxelModel {
  const keys = [...new Set(rows.join("").replace(/\./g, ""))];
  const palette = keys.map((k) => PAL[k] ?? PAL.G!);
  const voxels: VoxelModel["voxels"] = [];
  const h = rows.length;
  const w = Math.max(...rows.map((r) => r.length));
  rows.forEach((row, ry) => {
    [...row].forEach((ch, rx) => {
      if (ch === ".") return;
      const d = depth[ch] ?? dflt;
      const c = keys.indexOf(ch);
      for (let z = -Math.floor(d / 2); z < d - Math.floor(d / 2); z++) voxels.push([rx - Math.floor(w / 2), h - 1 - ry - Math.floor(h / 2), z, c]);
    });
  });
  return { voxels, palette, shiny: keys.map((k, i) => (SHINY.includes(k) ? i : -1)).filter((i) => i >= 0) };
}

/** A ring standing upright (the armband) or lying down (the halo). */
function ring(r: number, thick: number, height: number, lying: boolean, color: Rgb): VoxelModel {
  const voxels: VoxelModel["voxels"] = [];
  for (let a = -r - 1; a <= r + 1; a++)
    for (let b = -r - 1; b <= r + 1; b++) {
      const d = Math.hypot(a, b);
      if (d > r + 0.4 || d < r - thick + 0.4) continue;
      for (let y = 0; y < height; y++) voxels.push(lying ? [a, y - Math.floor(height / 2), b, 0] : [a, b, y - Math.floor(height / 2), 0]);
    }
  return { voxels, palette: [color], shiny: [0] };
}

const STAR = ["......G......", ".....GGG.....", ".....GGG.....", "....GGGGG....", "GGGGGGGGGGGGG", ".GGGGGGGGGGG.", "..GGGGGGGGG..", "...GGGGGGG...", "...GGGGGGG...", "..GGGG.GGGG..", "..GGG...GGG..", ".GG.......GG."];
const MEDAL = ["..RRR...BBB..", "...RRR.BBB...", "....RRRBB....", ".....RBB.....", ".....GGG.....", "...GGGGGGG...", "..GGHHHHHGG..", ".GGHGGGGGHGG.", ".GGHGGGGGHGG.", ".GGHGGGGGHGG.", "..GGHHHHHGG..", "...GGGGGGG...", ".....GGG....."];
const BOLT = [".......GGGG", "......GGGG.", ".....GGGG..", "....GGGG...", "...GGGGGGGG", "..GGGGGGGG.", ".......GGG.", "......GGG..", ".....GGG...", "....GG.....", "...G......."];
const GOAL = ["GGGGGGGGGGGGGGG", "GNNNNNNNNNNNNNG", "GN.N.N.N.N.N.NG", "GNNNNNNNNNNNNNG", "GN.N.N.N.N.N.NG", "GNNNNNWWWNNNNNG", "GN.N.WDWDW.N.NG", "GNNNNWWDWWNNNNG", "GN.N..WWW..N.NG", "G.............G"];
const PLAQUE = ["GGGGGGGGGGGGG", "GHHHHHHHHHHHG", "GHHKKHHKKKHHG", "GHHHKHHKHKHHG", "GHHHKHHKHKHHG", "GHHHKHHKHKHHG", "GHHKKKHKKKHHG", "GHHHHHHHHHHHG", "GGGGGGGGGGGGG", "....GGGGG....", "...GGGGGGG..."];
const CROWN = ["G.....G.....G", "GG...GGG...GG", "GGG.GGGGG.GGG", "GGGGGGGGGGGGG", "GRGGGBGBGGGRG", "GGGGGGGGGGGGG"];
const BOOT = ["....GGGG.....", "....GGGG.....", "....GGGG.....", "....GGGGG....", "...GGGGGGG...", "...GGGGGGGGG.", "..GGGGGGGGGGG", "..GGGGGGGGGGG", "..KK.K.K.KK.."];
const GLOVE = ["..G.G.G......", ".GG.GG.GG....", ".GG.GG.GG.G..", ".GGGGGGGG.GG.", ".GGGGGGGGGGG.", ".GGGGGGGGGG..", "..GGGGGGGG...", "...GGGGGG....", "...WWWWWW....", "...GGGGGG...."];
const CAPE = [".GGGGGGGGGGG.", "GGGRRRRRRRGGG", ".GRRRRRRRRRG.", ".RRRRRRRRRRR.", ".RRRRRRRRRRR.", "RRRRRRRRRRRRR", "RRRRRRRRRRRRR", "RRRRRRRRRRRRR", "RRR.RRRRR.RRR", "RR...RRR...RR"];

const silverCup = (): VoxelModel => ({ ...trophyModel(), palette: [[214, 222, 240], [160, 170, 196], [92, 52, 24], [255, 255, 255]] });

const MODELS: Record<Trophy | TeamTrophy, () => VoxelModel> = {
  // the person's (solo matches)
  corona: () => extrude(CROWN, { R: 4, B: 4 }),
  fascia_oro: () => ring(5, 2, 4, false, PAL.G!),
  scarpa_oro: () => extrude(BOOT, { K: 2 }, 4),
  guanti_oro: () => extrude(GLOVE, { W: 4 }),
  aureola: () => ring(6, 2, 1, true, [255, 236, 140]),
  mantello: () => extrude(CAPE, { G: 3 }, 2),
  // the teams'
  prima_stella: () => extrude(STAR),
  tripletta: () => extrude(MEDAL, { R: 1, B: 1 }, 2),
  cappotto: silverCup,
  rimonta: () => extrude(BOLT),
  tris_coppia: () => extrude(GOAL, { N: 1, W: 4, D: 4 }),
  veterani: () => extrude(PLAQUE, { K: 4, H: 2 }),
};

const cache = new Map<string, VoxelModel>();

/** The voxel model of a trophy; locked, the same shape in dull grey. */
export function trophyVoxel(id: Trophy | TeamTrophy, locked = false): VoxelModel {
  const k = `${id}${locked ? ":off" : ""}`;
  let m = cache.get(k);
  if (!m) {
    const base = MODELS[id]();
    m = locked ? { ...base, palette: base.palette.map(() => [70, 66, 96] as Rgb), shiny: [] } : base;
    cache.set(k, m);
  }
  return m;
}

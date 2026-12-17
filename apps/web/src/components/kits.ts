/**
 * The colours of the sides (v23, SPEC §3.10): each side picks a main colour and a second one from a fixed palette.
 * Every main colour is bright enough for dark text on it and for itself on the dark background of the game, so the
 * whole match (score bar, frames, cells of L'Incrocio, squares of the lists) works with any choice. The two sides never
 * share the main colour.
 */
import { useEffect } from "react";

export interface Kit {
  id: string;
  name: string;
  /** The colour of the side. */
  main: string;
}

/**
 * v30 (MANITA): the ids are exactly those of v23, because they travel in the rooms (`RoomCore` checks a `style` message
 * against this list, and an older device does not know a new id): the blue of the logo is `azzurro` with its new
 * shade, and blue and red, the two players of the logo, come first. `kits.test.ts` keeps the list frozen.
 */
export const KITS: Kit[] = [
  { id: "azzurro", name: "BLU", main: "#24b2fd" },
  { id: "rosso", name: "ROSSO", main: "#ff5a5a" },
  { id: "ciano", name: "CIANO", main: "#00e5ff" },
  { id: "magenta", name: "MAGENTA", main: "#ff2bd6" },
  { id: "oro", name: "ORO", main: "#ffd23f" },
  { id: "verde", name: "VERDE", main: "#5ee06a" },
  { id: "arancio", name: "ARANCIO", main: "#ff8a3d" },
  { id: "viola", name: "VIOLA", main: "#b58cff" },
  { id: "bianco", name: "BIANCO", main: "#fcf2dd" },
  { id: "lime", name: "LIME", main: "#c6f432" },
];

/** A side's colours: the main one and the second (the stripes, the borders). */
export type SideColors = [string, string];

export const DEFAULT_COLORS: [SideColors, SideColors] = [
  ["azzurro", "bianco"],
  ["rosso", "bianco"],
];

/** The look of a side (v23): its colours, and its name when two people play on it (alone, the name is the person's). */
export interface SideStyle {
  colors: SideColors;
  name: string;
}
export const defaultStyles = (): [SideStyle, SideStyle] => [
  { colors: DEFAULT_COLORS[0], name: "" },
  { colors: DEFAULT_COLORS[1], name: "" },
];

export const kit = (id: string | undefined): Kit => KITS.find((k) => k.id === id) ?? KITS[0]!;

/** Valid colours for a side; the main colour of the other side is never repeated. */
export function sideColors(c: unknown, side: 0 | 1, other?: SideColors): SideColors {
  const pair = Array.isArray(c) && typeof c[0] === "string" && typeof c[1] === "string" ? ([c[0], c[1]] as SideColors) : DEFAULT_COLORS[side];
  const main = KITS.some((k) => k.id === pair[0]) ? pair[0] : DEFAULT_COLORS[side][0];
  const alt = KITS.some((k) => k.id === pair[1]) ? pair[1] : DEFAULT_COLORS[side][1];
  if (other && other[0] === main) {
    const free = KITS.find((k) => k.id !== other[0] && k.id !== alt) ?? KITS[side]!;
    return [free.id, alt];
  }
  return [main, alt];
}

/** The CSS variables of the two sides (`--p1`, `--p2` and their second colours). */
export function colorVars(colors: [SideColors, SideColors] | undefined): Record<string, string> {
  const c = colors ?? DEFAULT_COLORS;
  return { "--p1": kit(c[0][0]).main, "--p1b": kit(c[0][1]).main, "--p2": kit(c[1][0]).main, "--p2b": kit(c[1][1]).main };
}

/**
 * The colours of a match on the whole document while it is on screen (the keyboard and the dialogs live outside the
 * stage), back to the blue and red of the brand when it is over.
 */
export function useSideColors(colors: [SideColors, SideColors] | undefined): void {
  const key = colors ? colors.flat().join(",") : "";
  useEffect(() => {
    if (!key) return;
    const root = document.documentElement;
    const vars = colorVars(colors);
    for (const [k, v] of Object.entries(vars)) root.style.setProperty(k, v);
    return () => {
      for (const k of Object.keys(vars)) root.style.removeProperty(k);
    };
    // the key says everything about the colours
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
}

import { defaultStyles, sideColors, type SideStyle } from "../components/kits";

/**
 * Settings of this device, chosen on the home screen and remembered (SPEC §3.8). Per-viewer conveniences: the app
 * works the same if the storage is not available.
 */

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* ignore */
  }
}

/** Countdowns on (default) or off. */
export const timerOn = (): boolean => read("trivela.timer") !== "off";
export const setTimerOn = (on: boolean): void => write("trivela.timer", on ? "on" : "off");

/** Years offered by the "from year" filter on the home screen: the data start with the 2012/13 season. */
export const YEAR_CHOICES = [null, 2014, 2016, 2018, 2020, 2022, 2024] as const;

/** "Only questions from this year on"; null: every season. */
export function savedYear(): number | null {
  const y = Number(read("trivela.year"));
  return Number.isInteger(y) && y >= 1900 && y <= 2100 ? y : null;
}
export const saveYear = (y: number | null): void => write("trivela.year", y === null ? "" : String(y));

/**
 * The avatars of the players without an account, by name, on this device (v21): «Luca» finds his avatar again at
 * the next match on the same screen. A per-viewer convenience: without storage the avatar comes from the name.
 */
const GUEST_AVATARS = "trivela.guestAvatars";

export function guestAvatar(name: string): string | null {
  try {
    const m = JSON.parse(read(GUEST_AVATARS) ?? "{}") as Record<string, string>;
    return m[name.trim().toLowerCase()] ?? null;
  } catch {
    return null;
  }
}

export function saveGuestAvatar(name: string, code: string): void {
  const key = name.trim().toLowerCase();
  if (!key) return;
  try {
    const m = JSON.parse(read(GUEST_AVATARS) ?? "{}") as Record<string, string>;
    m[key] = code;
    const keys = Object.keys(m);
    if (keys.length > 40) delete m[keys[0]!];
    write(GUEST_AVATARS, JSON.stringify(m));
  } catch {
    /* ignore */
  }
}

/* ------------------------------------------------------------ colours and names of the sides (v23) */

const STYLES_KEY = "trivela.sideStyles";

/** The colours and team names last chosen on this device (the next match starts from them). */
export function savedStyles(): [SideStyle, SideStyle] {
  try {
    const raw = JSON.parse(localStorage.getItem(STYLES_KEY) ?? "null") as unknown;
    if (Array.isArray(raw) && raw.length === 2) {
      const a = raw[0] as Partial<SideStyle>;
      const b = raw[1] as Partial<SideStyle>;
      const c0 = sideColors(a?.colors, 0);
      return [
        { colors: c0, name: typeof a?.name === "string" ? a.name.slice(0, 16) : "" },
        { colors: sideColors(b?.colors, 1, c0), name: typeof b?.name === "string" ? b.name.slice(0, 16) : "" },
      ];
    }
  } catch {
    /* storage unavailable */
  }
  return defaultStyles();
}

export function saveStyles(s: [SideStyle, SideStyle]): void {
  try {
    localStorage.setItem(STYLES_KEY, JSON.stringify(s));
  } catch {
    /* storage unavailable */
  }
}

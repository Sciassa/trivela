/**
 * The statistics of a player (SPEC §16, v21): what a profile keeps and how a finished match changes it. Pure
 * functions, the same for the online account and the local one: the record, the answers of each game, the rivalries
 * and the six trophies (SPEC §14.4). Every number has its definition on the profile page.
 */
import { GAME_IDS, type GameId, type PlayerIdx } from "@trivela/protocol";
import type { MatchState } from "@trivela/engine";
import { encode, fromName, TROPHIES, type Trophy } from "../components/avatar";

export interface GameStats {
  /** Matches in which this game was played. */
  played: number;
  right: number;
  wrong: number;
  points: number;
}

export interface Stats {
  /** Finished matches against someone (training and abandoned matches are not counted). */
  matches: number;
  wins: number;
  draws: number;
  losses: number;
  /** Wins in a row now, and the longest run. */
  streak: number;
  bestStreak: number;
  /** Answers judged right / wrong, in every finished match (training included). */
  right: number;
  wrong: number;
  /** Finished training runs. */
  training: number;
  tournaments: number;
  tris: number;
  perfectQuick: number;
  games: Partial<Record<GameId, GameStats>>;
}

export interface Rival {
  name: string;
  w: number;
  d: number;
  l: number;
  last: "w" | "d" | "l";
  at: number;
}

export interface Profile {
  uid: string;
  username: string;
  /** Avatar code (components/avatar.ts). */
  avatar: string;
  trophies: Trophy[];
  stats: Stats;
  /** Keyed by the opponent's name in lower case. */
  rivals: Record<string, Rival>;
  /** Questions this player has already seen, on any device (most recent last, capped). */
  seen: string[];
  createdAt: number;
  updatedAt: number;
}

/** Seen questions kept in a profile: enough for months of play, small enough for one document. */
export const PROFILE_SEEN_CAP = 3000;
const MAX_RIVALS = 60;

export function emptyStats(): Stats {
  return { matches: 0, wins: 0, draws: 0, losses: 0, streak: 0, bestStreak: 0, right: 0, wrong: 0, training: 0, tournaments: 0, tris: 0, perfectQuick: 0, games: {} };
}

export function emptyProfile(uid: string, username: string, now: number): Profile {
  return { uid, username, avatar: encode(fromName(username)), trophies: [], stats: emptyStats(), rivals: {}, seen: [], createdAt: now, updatedAt: now };
}

const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) && v >= 0 ? Math.floor(v) : 0);
const isGame = (g: string): g is GameId => (GAME_IDS as readonly string[]).includes(g);

/** Whatever comes back from storage or the network, as a valid profile (missing or broken fields become zeros). */
export function sanitizeProfile(raw: unknown, uid: string, username: string): Profile {
  const base = emptyProfile(uid, username, 0);
  if (!raw || typeof raw !== "object") return base;
  const r = raw as Partial<Profile> & { stats?: Partial<Stats> };
  const st = (r.stats ?? {}) as Partial<Stats>;
  const stats: Stats = { ...emptyStats() };
  for (const k of ["matches", "wins", "draws", "losses", "streak", "bestStreak", "right", "wrong", "training", "tournaments", "tris", "perfectQuick"] as const) stats[k] = num(st[k]);
  for (const [g, v] of Object.entries(st.games ?? {})) {
    if (!isGame(g) || !v || typeof v !== "object") continue;
    const x = v as Partial<GameStats>;
    stats.games[g] = { played: num(x.played), right: num(x.right), wrong: num(x.wrong), points: num(x.points) };
  }
  const rivals: Record<string, Rival> = {};
  for (const [k, v] of Object.entries(r.rivals ?? {})) {
    if (!v || typeof v !== "object") continue;
    const x = v as Partial<Rival>;
    rivals[k.slice(0, 40)] = { name: String(x.name ?? k).slice(0, 24), w: num(x.w), d: num(x.d), l: num(x.l), last: x.last === "w" || x.last === "l" ? x.last : "d", at: num(x.at) };
  }
  return {
    uid,
    username: typeof r.username === "string" && r.username ? r.username : username,
    avatar: typeof r.avatar === "string" ? r.avatar : base.avatar,
    trophies: Array.isArray(r.trophies) ? TROPHIES.filter((t) => (r.trophies as unknown[]).includes(t)) : [],
    stats,
    rivals,
    seen: Array.isArray(r.seen) ? r.seen.filter((x): x is string => typeof x === "string").slice(-PROFILE_SEEN_CAP) : [],
    createdAt: num(r.createdAt),
    updatedAt: num(r.updatedAt),
  };
}

/** The trophies a profile has earned by now (SPEC §14.4): nothing is bought, everything comes from playing. */
export function earnedTrophies(p: Profile): Trophy[] {
  const s = p.stats;
  const allGames = GAME_IDS.every((g) => (s.games[g]?.played ?? 0) > 0);
  const earned: Record<Trophy, boolean> = {
    corona: s.tournaments > 0,
    fascia_oro: s.wins >= 10,
    scarpa_oro: s.right >= 50,
    guanti_oro: s.tris > 0,
    aureola: allGames,
    mantello: s.perfectQuick > 0,
  };
  return TROPHIES.filter((t) => earned[t] || p.trophies.includes(t));
}

export interface Applied {
  profile: Profile;
  /** Trophies earned by this match (for the «trophy unlocked» toast). */
  fresh: Trophy[];
}

const add = <T>(list: T[], items: T[], cap: number) => [...list.filter((x) => !items.includes(x)), ...items].slice(-cap);

/**
 * A finished match seen from one side (`side`): the record, the answers of every game played, the rivalries with the
 * players on the other side, the seen questions; then the trophies.
 */
export function applyMatch(p0: Profile, s: MatchState, side: PlayerIdx, opponents: string[], seenIds: string[], now: number): Applied {
  const p: Profile = structuredClone(p0);
  const st = p.stats;
  const solo = s.config.solo === true;
  const other = (1 - side) as PlayerIdx;
  const mine = s.scores[side];
  const theirs = s.scores[other];
  const result: "w" | "d" | "l" = mine > theirs ? "w" : mine < theirs ? "l" : "d";
  let wrongHere = 0;
  s.order.forEach((g, i) => {
    if (i > s.gameIdx) return;
    const t = s.tally?.[i];
    const gs = (st.games[g] ??= { played: 0, right: 0, wrong: 0, points: 0 });
    gs.played += 1;
    gs.points += Math.max(0, s.gamePoints[i]?.[side] ?? 0);
    if (t) {
      gs.right += t.right[side];
      gs.wrong += t.wrong[side];
      st.right += t.right[side];
      st.wrong += t.wrong[side];
      st.tris += t.tris[side];
      wrongHere += t.wrong[side];
    }
  });
  if (solo) st.training += 1;
  else {
    st.matches += 1;
    if (result === "w") {
      st.wins += 1;
      st.streak += 1;
      st.bestStreak = Math.max(st.bestStreak, st.streak);
    } else {
      st.streak = 0;
      if (result === "d") st.draws += 1;
      else st.losses += 1;
    }
    if (s.config.rounds && result === "w" && wrongHere === 0) st.perfectQuick += 1;
    for (const name of opponents) {
      const key = name.trim().toLowerCase().slice(0, 40);
      if (!key || key === p.username.toLowerCase()) continue;
      const r = (p.rivals[key] ??= { name: name.trim().slice(0, 24), w: 0, d: 0, l: 0, last: "d", at: 0 });
      r[result] += 1;
      r.last = result;
      r.at = now;
    }
    const keys = Object.keys(p.rivals);
    if (keys.length > MAX_RIVALS) keys.sort((a, b) => p.rivals[a]!.at - p.rivals[b]!.at).slice(0, keys.length - MAX_RIVALS).forEach((k) => delete p.rivals[k]);
  }
  p.seen = add(p.seen, seenIds, PROFILE_SEEN_CAP);
  p.updatedAt = now;
  const before = new Set(p0.trophies);
  p.trophies = earnedTrophies(p);
  return { profile: p, fresh: p.trophies.filter((t) => !before.has(t)) };
}

/** A tournament won: the crown (SPEC §14.4). */
export function applyTournamentWin(p0: Profile, now: number): Applied {
  const p: Profile = structuredClone(p0);
  p.stats.tournaments += 1;
  p.updatedAt = now;
  const before = new Set(p0.trophies);
  p.trophies = earnedTrophies(p);
  return { profile: p, fresh: p.trophies.filter((t) => !before.has(t)) };
}

/** Share of answers judged right, 0–100, or null when there were none. */
export const accuracy = (right: number, wrong: number): number | null => (right + wrong ? Math.round((100 * right) / (right + wrong)) : null);

/** The game with the best share of right answers, among those with at least 5 answers. */
export function bestGame(st: Stats): GameId | null {
  let best: GameId | null = null;
  let top = -1;
  for (const g of GAME_IDS) {
    const x = st.games[g];
    if (!x || x.right + x.wrong < 5) continue;
    const a = x.right / (x.right + x.wrong);
    if (a > top) {
      top = a;
      best = g;
    }
  }
  return best;
}

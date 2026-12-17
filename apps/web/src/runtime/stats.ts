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
  /** v23: matches won taking more points than the opponent in every game (two games at least). */
  sweeps: number;
  /** v23: matches won after being behind at the end of a game before the last one. */
  comebacks: number;
  games: Partial<Record<GameId, GameStats>>;
}

/** One match in a history (v23): who against whom, how it ended, which games. */
export interface MatchEntry {
  at: number;
  /** The other side: a name, or a team. */
  vs: string;
  /** Points of this side and of the other one. */
  us: number;
  them: number;
  r: "w" | "d" | "l";
  kind: "classic" | "quick" | "training";
  games: GameId[];
  /**
   * The identity of the match (v30, `matchId`): the same finished match processed again (a phone that reloads or
   * comes back into the room while the result is still on the Screen) is recognised and written once. Entries saved
   * before v30 have none and are never taken for a repetition.
   */
  id?: string;
}

/** A person of a team, as seen the last time the team played. */
export interface Mate {
  username: string;
  avatar: string;
}

/**
 * A team (v23, SPEC §16): a pair of accounts. Every member keeps a copy in their own document (each account writes
 * only its own), updated by the same match. Name and colours are those used the last time the pair played together.
 */
export interface TeamRecord {
  /** The two usernames, in lower case, sorted and joined by «+». */
  key: string;
  mates: Mate[];
  name: string;
  colors: [string, string] | null;
  stats: Stats;
  trophies: TeamTrophy[];
  /** The last matches of this team, most recent first. */
  history: MatchEntry[];
  at: number;
}

export interface Rival {
  name: string;
  w: number;
  d: number;
  l: number;
  last: "w" | "d" | "l";
  at: number;
}

/**
 * The trophies of a team (v23, SPEC §14.4): earned only playing in a pair, each with its own voxel model. The six
 * trophies of the person are earned only in the matches played alone.
 */
export const TEAM_TROPHIES = ["prima_stella", "tripletta", "cappotto", "rimonta", "tris_coppia", "veterani"] as const;
export type TeamTrophy = (typeof TEAM_TROPHIES)[number];
export const TEAM_TROPHY_INFO: Record<TeamTrophy, { name: string; how: string }> = {
  prima_stella: { name: "Prima stella", how: "La prima vittoria insieme" },
  tripletta: { name: "Tripletta", how: "Tre vittorie di fila insieme" },
  cappotto: { name: "Cappotto", how: "Vinci ogni gioco di una partita" },
  rimonta: { name: "Rimonta", how: "Vinci una partita in cui eravate sotto" },
  tris_coppia: { name: "Porta d'oro", how: "Un tris all'Incrocio in squadra" },
  veterani: { name: "Veterani", how: "Dieci partite giocate insieme" },
};

/** The version of the statistics: a profile saved by an older one starts again from zero (decision of the user, v23). */
export const STATS_VERSION = 23;

export interface Profile {
  uid: string;
  username: string;
  /** Avatar code (components/avatar.ts). */
  avatar: string;
  trophies: Trophy[];
  stats: Stats;
  /** Keyed by the opponent's name in lower case. Only the matches played alone (v23). */
  rivals: Record<string, Rival>;
  /** The last matches played alone (v23), most recent first. */
  history: MatchEntry[];
  /** The teams of this account, keyed by the pair of usernames (v23). */
  teams: Record<string, TeamRecord>;
  /** The version of the statistics (STATS_VERSION). */
  v: number;
  /** Questions this player has already seen, on any device (most recent last, capped). */
  seen: string[];
  createdAt: number;
  updatedAt: number;
}

/** Seen questions kept in a profile: enough for months of play, small enough for one document. */
export const PROFILE_SEEN_CAP = 3000;
const MAX_RIVALS = 60;
/** Matches kept in each history (the person's, every team's). */
export const HISTORY_CAP = 10;
/** Teams kept in a profile, the most recent ones (a document has a size limit). */
const MAX_TEAMS = 40;

export function emptyStats(): Stats {
  return { matches: 0, wins: 0, draws: 0, losses: 0, streak: 0, bestStreak: 0, right: 0, wrong: 0, training: 0, tournaments: 0, tris: 0, perfectQuick: 0, sweeps: 0, comebacks: 0, games: {} };
}

export function emptyProfile(uid: string, username: string, now: number): Profile {
  return { uid, username, avatar: encode(fromName(username)), trophies: [], stats: emptyStats(), rivals: {}, history: [], teams: {}, v: STATS_VERSION, seen: [], createdAt: now, updatedAt: now };
}

const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) && v >= 0 ? Math.floor(v) : 0);
const isGame = (g: string): g is GameId => (GAME_IDS as readonly string[]).includes(g);

function cleanStats(raw: unknown): Stats {
  const st = (raw && typeof raw === "object" ? raw : {}) as Partial<Stats>;
  const stats: Stats = { ...emptyStats() };
  for (const k of ["matches", "wins", "draws", "losses", "streak", "bestStreak", "right", "wrong", "training", "tournaments", "tris", "perfectQuick", "sweeps", "comebacks"] as const) stats[k] = num(st[k]);
  for (const [g, v] of Object.entries(st.games ?? {})) {
    if (!isGame(g) || !v || typeof v !== "object") continue;
    const x = v as Partial<GameStats>;
    stats.games[g] = { played: num(x.played), right: num(x.right), wrong: num(x.wrong), points: num(x.points) };
  }
  return stats;
}

const str = (v: unknown, max: number) => (typeof v === "string" ? v.replace(/[\u0000-\u001f]/g, "").slice(0, max) : "");

function cleanHistory(raw: unknown): MatchEntry[] {
  if (!Array.isArray(raw)) return [];
  return raw
    .filter((x): x is Partial<MatchEntry> => !!x && typeof x === "object")
    .map((x): MatchEntry => ({
      at: num(x.at),
      vs: str(x.vs, 40),
      us: num(x.us),
      them: num(x.them),
      r: x.r === "w" || x.r === "l" ? x.r : "d",
      kind: x.kind === "quick" || x.kind === "training" ? x.kind : "classic",
      games: Array.isArray(x.games) ? x.games.filter((g): g is GameId => typeof g === "string" && isGame(g)).slice(0, 13) : [],
      ...(typeof x.id === "string" && /^[0-9a-z.-]{3,40}$/.test(x.id) ? { id: x.id } : {}),
    }))
    .slice(0, HISTORY_CAP);
}

function cleanTeam(key: string, raw: unknown): TeamRecord | null {
  if (!raw || typeof raw !== "object" || !/^[a-z0-9_]{1,24}\+[a-z0-9_]{1,24}$/.test(key)) return null;
  const t = raw as Partial<TeamRecord>;
  const mates = Array.isArray(t.mates)
    ? t.mates.filter((m): m is Mate => !!m && typeof m === "object").map((m) => ({ username: str(m.username, 24), avatar: /^a[0-9a-z]{16}$/.test(String(m.avatar)) ? String(m.avatar) : "" })).slice(0, 2)
    : [];
  const colors = Array.isArray(t.colors) && typeof t.colors[0] === "string" && typeof t.colors[1] === "string" ? ([str(t.colors[0], 16), str(t.colors[1], 16)] as [string, string]) : null;
  return {
    key,
    mates,
    name: str(t.name, 24),
    colors,
    stats: cleanStats(t.stats),
    trophies: Array.isArray(t.trophies) ? TEAM_TROPHIES.filter((x) => (t.trophies as unknown[]).includes(x)) : [],
    history: cleanHistory(t.history),
    at: num(t.at),
  };
}

/**
 * Whatever comes back from storage or the network, as a valid profile (missing or broken fields become zeros). A
 * profile of an older version of the statistics starts again from zero (v23): stats, rivalries, trophies, history and
 * teams; username, avatar and seen questions stay. Nobody has to do anything: the next save stores it.
 */
export function sanitizeProfile(raw: unknown, uid: string, username: string): Profile {
  const base = emptyProfile(uid, username, 0);
  if (!raw || typeof raw !== "object") return base;
  const r = raw as Partial<Profile> & { stats?: Partial<Stats> };
  const current = num(r.v) >= STATS_VERSION;
  const rivals: Record<string, Rival> = {};
  if (current)
    for (const [k, v] of Object.entries(r.rivals ?? {})) {
      if (!v || typeof v !== "object") continue;
      const x = v as Partial<Rival>;
      rivals[k.slice(0, 40)] = { name: String(x.name ?? k).slice(0, 24), w: num(x.w), d: num(x.d), l: num(x.l), last: x.last === "w" || x.last === "l" ? x.last : "d", at: num(x.at) };
    }
  const teams: Record<string, TeamRecord> = {};
  if (current)
    for (const [k, v] of Object.entries(r.teams ?? {})) {
      const t = cleanTeam(k, v);
      if (t) teams[k] = t;
    }
  return {
    uid,
    username: typeof r.username === "string" && r.username ? r.username : username,
    avatar: typeof r.avatar === "string" ? r.avatar : base.avatar,
    trophies: current && Array.isArray(r.trophies) ? TROPHIES.filter((t) => (r.trophies as unknown[]).includes(t)) : [],
    stats: current ? cleanStats(r.stats) : emptyStats(),
    rivals,
    history: current ? cleanHistory(r.history) : [],
    teams,
    v: STATS_VERSION,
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

const add = <T>(list: T[], items: T[], cap: number) => [...list.filter((x) => !items.includes(x)), ...items].slice(-cap);

/** The team trophies a team has earned by now (v23). */
export function earnedTeamTrophies(t: TeamRecord): TeamTrophy[] {
  const s = t.stats;
  const earned: Record<TeamTrophy, boolean> = {
    prima_stella: s.wins > 0,
    tripletta: s.bestStreak >= 3,
    cappotto: s.sweeps > 0,
    rimonta: s.comebacks > 0,
    tris_coppia: s.tris > 0,
    veterani: s.matches >= 10,
  };
  return TEAM_TROPHIES.filter((x) => earned[x] || t.trophies.includes(x));
}

/** The pair of accounts of a team, as a key: two usernames in lower case, sorted, joined by «+». */
export const teamKey = (a: string, b: string) => [a.toLowerCase(), b.toLowerCase()].sort().join("+");

/** What a finished match is for one side: the result, the games and the moments that make a trophy. */
function outcome(s: MatchState, side: PlayerIdx) {
  const other = (1 - side) as PlayerIdx;
  const mine = s.scores[side];
  const theirs = s.scores[other];
  const r: "w" | "d" | "l" = mine > theirs ? "w" : mine < theirs ? "l" : "d";
  const played = s.order.filter((_, i) => i <= s.gameIdx);
  const points = played.map((_, i) => s.gamePoints[i] ?? [0, 0]);
  const sweep = r === "w" && played.length >= 2 && points.every((p) => (p[side] ?? 0) > (p[other] ?? 0));
  let a = 0;
  let b = 0;
  let behind = false;
  points.slice(0, -1).forEach((p) => {
    a += p[side] ?? 0;
    b += p[other] ?? 0;
    if (a < b) behind = true;
  });
  return { r, mine, theirs, played, sweep, comeback: r === "w" && behind };
}

/** The record, the answers of every game, the sweeps and comebacks of a finished match, on the given stats. */
function count(st: Stats, s: MatchState, side: PlayerIdx, o: ReturnType<typeof outcome>): number {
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
  if (s.config.solo) {
    st.training += 1;
    return wrongHere;
  }
  st.matches += 1;
  if (o.r === "w") {
    st.wins += 1;
    st.streak += 1;
    st.bestStreak = Math.max(st.bestStreak, st.streak);
  } else {
    st.streak = 0;
    if (o.r === "d") st.draws += 1;
    else st.losses += 1;
  }
  if (o.sweep) st.sweeps += 1;
  if (o.comeback) st.comebacks += 1;
  return wrongHere;
}

export interface Applied {
  profile: Profile;
  /** Trophies earned by this match (for the «trophy unlocked» toast). */
  fresh: Trophy[];
  /** Team trophies earned by this match, with the name of the team (v23). */
  freshTeam: { team: string; trophy: TeamTrophy }[];
}

/**
 * The identity of a finished match (v30, SPEC §16): its seed (drawn once when the match is created and the same on
 * every device of a room), with the games played and the final score. Never the names, the day or the result alone:
 * two different matches between the same people with the same score have different seeds and both stay.
 */
export function matchId(s: MatchState): string {
  return `${(s.config.seed >>> 0).toString(36)}.${s.order.length}.${s.scores[0]}-${s.scores[1]}`;
}

/**
 * A finished match seen by one account on `side` (v23, SPEC §16):
 *  - alone on its side (1 against 1, the one of 1 against 2, training): the personal statistics, rivalries,
 *    history and the six personal trophies;
 *  - in a pair with another account: the statistics, history and trophies of that team, never the personal ones;
 *  - in a pair with a guest: nothing (decision of the user).
 * The seen questions are remembered in any case.
 * Idempotent (v30): a match already in the history it belongs to (same `matchId`) changes nothing but the seen
 * questions: no second entry, no second count in statistics, rivalries or trophies.
 */
export function applyMatch(p0: Profile, s: MatchState, side: PlayerIdx, seenIds: string[], now: number): Applied {
  const p: Profile = structuredClone(p0);
  const other = (1 - side) as PlayerIdx;
  const team = s.config.teams?.[side] ?? [];
  const o = outcome(s, side);
  const entry: MatchEntry = {
    at: now,
    vs: s.config.solo ? "ALLENAMENTO" : s.config.players[other],
    us: o.mine,
    them: o.theirs,
    r: o.r,
    kind: s.config.solo ? "training" : s.config.rounds ? "quick" : "classic",
    games: o.played,
    id: matchId(s),
  };
  const freshTeam: Applied["freshTeam"] = [];
  const pair = team.length === 2 && team.every((m) => m.account) ? teamKey(team[0]!.account!, team[1]!.account!) : null;
  const written = team.length <= 1 ? p.history : pair ? (p.teams[pair]?.history ?? []) : [];
  if (written.some((e) => e.id === entry.id)) {
    p.seen = add(p.seen, seenIds, PROFILE_SEEN_CAP);
    return { profile: p, fresh: [], freshTeam };
  }
  if (team.length <= 1) {
    const wrongHere = count(p.stats, s, side, o);
    if (!s.config.solo) {
      if (s.config.rounds && o.r === "w" && wrongHere === 0) p.stats.perfectQuick += 1;
      // the rivalry is with the other side as a whole: a name, or a team («MARIO + JACOPO»)
      const label = s.config.players[other].trim();
      const key = label.toLowerCase().slice(0, 40);
      if (key && key !== p.username.toLowerCase()) {
        const rv = (p.rivals[key] ??= { name: label.slice(0, 24), w: 0, d: 0, l: 0, last: "d", at: 0 });
        rv[o.r] += 1;
        rv.last = o.r;
        rv.at = now;
      }
      const keys = Object.keys(p.rivals);
      if (keys.length > MAX_RIVALS) keys.sort((a, b) => p.rivals[a]!.at - p.rivals[b]!.at).slice(0, keys.length - MAX_RIVALS).forEach((k) => delete p.rivals[k]);
    }
    p.history = [entry, ...p.history].slice(0, HISTORY_CAP);
  } else if (team.length === 2 && team.every((m) => m.account)) {
    const key = teamKey(team[0]!.account!, team[1]!.account!);
    const t: TeamRecord = (p.teams[key] ??= { key, mates: [], name: "", colors: null, stats: emptyStats(), trophies: [], history: [], at: 0 });
    count(t.stats, s, side, o);
    t.mates = team.map((m) => ({ username: m.account!, avatar: m.avatar && /^a[0-9a-z]{16}$/.test(m.avatar) ? m.avatar : "" }));
    t.name = s.config.players[side].slice(0, 24);
    t.colors = s.config.colors?.[side] ?? null;
    t.history = [entry, ...t.history].slice(0, HISTORY_CAP);
    t.at = now;
    const before = new Set(t.trophies);
    t.trophies = earnedTeamTrophies(t);
    t.trophies.filter((x) => !before.has(x)).forEach((trophy) => freshTeam.push({ team: t.name, trophy }));
    const keys = Object.keys(p.teams);
    if (keys.length > MAX_TEAMS) keys.sort((a, b) => p.teams[a]!.at - p.teams[b]!.at).slice(0, keys.length - MAX_TEAMS).forEach((k) => delete p.teams[k]);
  }
  p.seen = add(p.seen, seenIds, PROFILE_SEEN_CAP);
  p.updatedAt = now;
  p.v = STATS_VERSION;
  const before = new Set(p0.trophies);
  p.trophies = earnedTrophies(p);
  return { profile: p, fresh: p.trophies.filter((t) => !before.has(t)), freshTeam };
}

/** A tournament won: the crown (SPEC §14.4). */
export function applyTournamentWin(p0: Profile, now: number): Applied {
  const p: Profile = structuredClone(p0);
  p.stats.tournaments += 1;
  p.updatedAt = now;
  const before = new Set(p0.trophies);
  p.trophies = earnedTrophies(p);
  return { profile: p, fresh: p.trophies.filter((t) => !before.has(t)), freshTeam: [] };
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

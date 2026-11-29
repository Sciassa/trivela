import { emptyPackItems, LEAGUES, type GameId, type Packs } from "@trivela/protocol";
import { buildIndex, type MatchIndex } from "@trivela/matcher";
import { timerOn } from "./settings";
import { createMatch, drawGames, GAMES_PER_MATCH, itemsNeeded, POOL, Rng, usedGenerators, usedIds, usedPeople, type EngineCtx, type MatchConfig, type MatchState } from "@trivela/engine";

/**
 * Lazy data loading (SPEC §0.4):
 *  - the core (manifest + people index) is loaded only by the device that runs the match;
 *  - each game pack (data/games/<id>.json) is fetched only when that game is drawn;
 *  - Regia and controllers never download game data.
 */

const BASE = "./data";

async function getJson<T>(path: string, fallback: T): Promise<T> {
  try {
    const res = await fetch(`${BASE}/${path}`);
    if (!res.ok) return fallback;
    return (await res.json()) as T;
  } catch {
    return fallback;
  }
}

export interface Core {
  packs: Packs;
  ctx: EngineCtx;
}

let core: Promise<Core> | null = null;
const gameCache = new Map<GameId, Promise<unknown[]>>();

export function loadCore(): Promise<Core> {
  if (!core) {
    core = (async () => {
      const [manifest, entities] = await Promise.all([
        getJson<Packs["manifest"]>("manifest.json", { version: "empty", generatedAt: "", snapshot: "", counts: {}, sources: [] }),
        getJson<Packs["entities"]>("entities.json", []),
      ]);
      const packs: Packs = { manifest, items: emptyPackItems(), entities };
      return { packs, ctx: { index: buildIndex(entities) } };
    })();
  }
  return core;
}

/** Empty index, used until the names index of a phone has been downloaded. */
export const emptyCtx: EngineCtx = { index: buildIndex([]) };

/**
 * Names index for the spelling helper on the phones that type answers. It holds
 * only the names of people (no questions, no solutions): the helper needs it to
 * correct what is typed, on every device (SPEC §10.3).
 */
export async function loadNamesIndex(): Promise<MatchIndex> {
  return (await loadCore()).ctx.index;
}

/* ------------------------------------------------------------ leagues */

export const ALL_LEAGUES: string[] = LEAGUES.map((l) => l.id);

/** Leagues chosen on this device (per-viewer convenience: all of them by default). */
export function savedLeagues(): string[] {
  try {
    const v = JSON.parse(localStorage.getItem("trivela.leagues") ?? "null") as unknown;
    const ok = Array.isArray(v) ? v.filter((x): x is string => typeof x === "string" && ALL_LEAGUES.includes(x)) : [];
    return ok.length ? ok : ALL_LEAGUES;
  } catch {
    return ALL_LEAGUES;
  }
}

export function saveLeagues(v: string[]): void {
  try {
    localStorage.setItem("trivela.leagues", JSON.stringify(v));
  } catch {
    /* ignore */
  }
}

/** All leagues selected means "no filter". */
export const leaguesForMatch = (v: string[]): string[] | null => (v.length >= ALL_LEAGUES.length ? null : v);

function loadGame(g: GameId): Promise<unknown[]> {
  if (!gameCache.has(g)) gameCache.set(g, getJson<unknown[]>(`games/${g}.json`, []));
  return gameCache.get(g)!;
}

export type PrepareResult = { ok: true; state: MatchState; ctx: EngineCtx } | { ok: false; reason: string };

/** Draw the games from the manifest, download only those packs, then create the match. */
export async function prepareMatch(config: MatchConfig): Promise<PrepareResult> {
  const c = await loadCore();
  const counts = c.packs.manifest.counts;
  let available = POOL.filter((g) => (counts[g] ?? 0) >= itemsNeeded(g));
  const rng = new Rng(config.seed ^ 0x5eed);
  let lastReason = "Contenuti insufficienti.";
  for (let attempt = 0; attempt < 8; attempt++) {
    const games = config.forcedGames ?? drawGames(rng, available);
    if (games.length < GAMES_PER_MATCH && !config.forcedGames) break;
    await Promise.all(
      games.map(async (g) => {
        (c.packs.items as Record<GameId, unknown[]>)[g] = await loadGame(g);
      }),
    );
    const r = createMatch({ ...config, forcedGames: games }, c.packs);
    if (r.ok) return { ok: true, state: r.state, ctx: c.ctx };
    lastReason = r.reason;
    if (config.forcedGames) break;
    // e.g. the year filter leaves too few questions for one game: draw again without it
    const bad = games.find((g) => r.reason.includes(g));
    available = available.filter((g) => g !== (bad ?? games[games.length - 1]));
  }
  return { ok: false, reason: lastReason };
}

/** Debug aid: ?games=a,b,c,d,e forces the drawn games (used by visual checks). */
export function forcedGamesFromUrl(): GameId[] | undefined {
  const raw = new URLSearchParams(location.search).get("games");
  const list = raw?.split(",").filter((g): g is GameId => (POOL as string[]).includes(g));
  return list?.length ? list : undefined;
}

export function newSeed(): number {
  return (Date.now() ^ Math.floor(performance.now() * 1000)) >>> 0;
}

/** Device history of seen instances (per-viewer convenience, safe if storage fails). */
export function seenIds(): string[] {
  try {
    return JSON.parse(localStorage.getItem("trivela.seen") ?? "[]") as string[];
  } catch {
    return [];
  }
}

export function rememberSeen(ids: string[]): void {
  try {
    const all = Array.from(new Set([...seenIds(), ...ids])).slice(-10000);
    localStorage.setItem("trivela.seen", JSON.stringify(all));
  } catch {
    /* ignore */
  }
}

/** How many matches a person rests after a question about them. */
const PEOPLE_REST = 6;

/** People the last matches on this device were about (one list per match, newest last). */
function recentPeople(): string[][] {
  try {
    const v = JSON.parse(localStorage.getItem("trivela.people") ?? "[]") as unknown;
    return Array.isArray(v) ? v.filter((x): x is string[] => Array.isArray(x)) : [];
  } catch {
    return [];
  }
}

/** How many matches a kind of question (generator) weighs less in the draw after it came out (SPEC §5.3, v17). */
const GENERATOR_REST = 3;

/** Kinds of question of the last matches on this device (one list per match, newest last). */
function recentGenerators(): string[][] {
  try {
    const v = JSON.parse(localStorage.getItem("trivela.generators") ?? "[]") as unknown;
    return Array.isArray(v) ? v.filter((x): x is string[] => Array.isArray(x)) : [];
  } catch {
    return [];
  }
}

/** Remember a match as soon as it is created: questions and people of an abandoned match count as seen too. */
export function rememberMatch(s: MatchState): void {
  rememberSeen(usedIds(s));
  try {
    localStorage.setItem("trivela.people", JSON.stringify([...recentPeople(), usedPeople(s)].slice(-PEOPLE_REST)));
    localStorage.setItem("trivela.generators", JSON.stringify([...recentGenerators(), usedGenerators(s)].slice(-GENERATOR_REST)));
  } catch {
    /* ignore */
  }
}

/** Create a match avoiding questions already seen on this device, when possible. */
export async function prepareFreshMatch(base: MatchConfig): Promise<PrepareResult> {
  // the timer switch of the home screen applies to every match started on this device (SPEC §3.8)
  const config: MatchConfig = base.timer === undefined && !timerOn() ? { ...base, timer: false } : base;
  const avoidPeople = [...new Set(recentPeople().flat())];
  const restGenerators = [...new Set(recentGenerators().flat())];
  // the questions seen on this device are left out game by game (the engine falls back per game, SPEC §5.3)
  const r = await prepareMatch({ ...config, avoidPeople, restGenerators, seenIds: seenIds() });
  const out = r.ok ? r : await prepareMatch({ ...config, avoidPeople });
  if (out.ok) rememberMatch(out.state);
  return out;
}

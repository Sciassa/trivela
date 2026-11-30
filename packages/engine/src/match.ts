import { GAME_IDS, leaguesOf, type GameId, type IncrocioUniverse, type InstanceMeta, type Packs, type PlayerIdx, type Role } from "@trivela/protocol";
import { MODULES, TIMERS } from "./games";
import { incrocioContent } from "./incrocio";
import { Rng } from "./rng";
import { other, type EngineCtx, type EngineEvent, type Env, type Intent, type MatchConfig, type MatchState } from "./types";

export const POOL: GameId[] = [...GAME_IDS];
/** Games drawn for every match. */
export const GAMES_PER_MATCH = 5;

/* ------------------------------------------------------------------ */
/* Year filter (SPEC §3.3)                                              */
/* ------------------------------------------------------------------ */

const EVENT_GAMES: GameId[] = ["tiro_secco", "mercato", "formazione", "maglia", "bandiere"];
const PERSON_GAMES: GameId[] = ["giramondo", "figurina"];

export function passesYearFilter(game: GameId, item: InstanceMeta, yearFrom: number | null): boolean {
  if (yearFrom === null) return true;
  if (EVENT_GAMES.includes(game)) return item.yearMin >= yearFrom;
  if (PERSON_GAMES.includes(game)) return (item.activeYears ?? [item.yearMax]).every((y) => y >= yearFrom);
  return true; // lists, rankings and Testa a Testa chains (decina, dischetto, asta, testa_a_testa) ignore the filter
}

/**
 * League filter (SPEC §3.4): an instance tied to domestic leagues needs at
 * least one of them to be selected; national teams and big tournaments carry no
 * league and are always eligible.
 */
export function passesLeagueFilter(item: InstanceMeta, leagues: string[] | null | undefined): boolean {
  if (!leagues) return true;
  const own = leaguesOf(item);
  return own.length === 0 || own.some((l) => leagues.includes(l));
}

export function eligibleItems(game: GameId, packs: Packs, config: MatchConfig): InstanceMeta[] {
  const exclude = new Set(config.excludeIds ?? []);
  return (packs.items[game] as InstanceMeta[]).filter(
    (it) => !exclude.has(it.id) && passesYearFilter(game, it, config.yearFrom) && passesLeagueFilter(it, config.leagues),
  );
}

/** How many instances a game consumes in one match. */
export function itemsNeeded(game: GameId): number {
  const m = MODULES[game];
  return m.perPlayer ? m.count * 2 : m.count;
}

/** Games made of one list: a longer format plays them again, with a new list, instead of asking more questions. */
const LIST_GAMES: GameId[] = ["decina", "dischetto", "formazione", "testa_a_testa", "incrocio"];

/** Questions of a solo session (Allenamento) when the game is made of questions or profiles. */
const SOLO_ITEMS: Partial<Record<GameId, number>> = { mercato: 4, giramondo: 4, figurina: 4, asta: 3 };

/**
 * Slots of a single-game format: which game is played, how many times, with how many instances each time.
 * Sfida Rapida: `rounds` rounds each (two instances per round, or one list per round); Allenamento: one session.
 */
export function singleGamePlan(game: GameId, config: Pick<MatchConfig, "rounds" | "solo">): { order: GameId[]; need: number } {
  const rounds = Math.max(1, Math.floor(config.rounds ?? 3));
  if (LIST_GAMES.includes(game)) return { order: Array<GameId>(config.solo ? 1 : rounds).fill(game), need: 1 };
  return { order: [game], need: config.solo ? SOLO_ITEMS[game] ?? 6 : rounds * 2 };
}

const isSingleGame = (c: Pick<MatchConfig, "rounds" | "solo">) => c.rounds !== undefined || c.solo === true;

/* ------------------------------------------------------------------ */
/* Draw                                                                 */
/* ------------------------------------------------------------------ */

/** «Who is it?» games with clues and a buzzer: at most one per match. */
const BUZZER_GROUP: GameId[] = ["mercato", "giramondo", "figurina"];
const LIST_GROUP: GameId[] = ["decina", "dischetto", "asta"];
const OPENERS: GameId[] = ["tiro_secco", "maglia"];
/** Decina and Asta are played on the same kind of set: never both in one match. */
const SET_GAMES: GameId[] = ["decina", "asta"];
const MAX_LIST_GAMES = 2;

/**
 * Games in a random order where a game with weight w comes earlier with the odds of its weight (SPEC §5.3, v18): a game
 * whose questions this device has almost all seen is drawn less often. No weights: a plain shuffle.
 */
function weightedOrder(rng: Rng, games: GameId[], weights?: Partial<Record<GameId, number>>): GameId[] {
  if (!weights) return rng.shuffle(games);
  const key = new Map(games.map((g) => [g, -Math.log(1 - rng.next()) / Math.max(0.01, weights[g] ?? 1)]));
  return [...games].sort((a, b) => key.get(a)! - key.get(b)!);
}

export function drawGames(rng: Rng, available: GameId[], n = GAMES_PER_MATCH, weights?: Partial<Record<GameId, number>>): GameId[] {
  const avail = new Set(available);
  const openers = weightedOrder(rng, OPENERS.filter((g) => avail.has(g)), weights);
  const out: GameId[] = [];
  const ok = (g: GameId) => {
    if (out.includes(g)) return false;
    if (BUZZER_GROUP.includes(g) && out.some((x) => BUZZER_GROUP.includes(x))) return false;
    if (LIST_GROUP.includes(g) && out.filter((x) => LIST_GROUP.includes(x)).length >= MAX_LIST_GAMES) return false;
    if (SET_GAMES.includes(g) && out.some((x) => SET_GAMES.includes(x))) return false;
    return true;
  };
  if (openers.length) out.push(weights ? openers[0]! : rng.pick(openers));
  for (const g of weightedOrder(rng, [...avail], weights)) {
    if (out.length >= n) break;
    if (ok(g)) out.push(g);
  }
  // If the constraints left us short, relax them (never repeat a game).
  for (const g of rng.shuffle([...avail])) {
    if (out.length >= n) break;
    if (!out.includes(g)) out.push(g);
  }
  return out;
}

/**
 * Generators drawn with a weight instead of in turn (SPEC §4.3): in Il Mercato about four transfers in five are worth
 * 20 million or more, the cheaper ones (of well-known players) are rarer. Keys are generator ids without "@…".
 */
export const GENERATOR_WEIGHTS: Record<string, number> = {
  mercato: 0.78,
  mercato_minore: 0.22,
};

/**
 * Families of questions (SPEC §4.1, v15): the Tiro Secco mixes kinds that have little in common (records, word games
 * on names, true or false, season cards, champions, comparisons, curiosities). Its questions are drawn one family at
 * a time, so the four questions of a match come from four different families; inside a family the generators take
 * turns. Games that are not listed here are drawn by generator only.
 */
export const FAMILY_OF: Partial<Record<GameId, (item: InstanceMeta) => string>> = {
  tiro_secco: (item) => (item as InstanceMeta & { tag?: string }).tag ?? "curiosita",
  // Indovina lo Stemma is not drawn by variant any more (v16): the few silhouettes came back every dozen matches
};
/**
 * Instances drawn with a weight instead of all alike (SPEC §4.15, v16): in Indovina lo Stemma the clubs nobody has
 * heard of (most of the foreign leagues) come out less often than the known ones, but they do come out.
 */
export const ITEM_WEIGHT: Partial<Record<GameId, (item: InstanceMeta) => number>> = {
  stemma: (item) => (item.fame >= 55 ? 5 : item.fame >= 45 ? 3 : 1),
};
const weightOf = (generator: string): number | null => GENERATOR_WEIGHTS[generator.split("@")[0]!] ?? null;

/** The Italian national team (Transfermarkt id). */
export const ITALY = "tm:c:3376";
/**
 * Serie A first (SPEC §5.3, v18): Serie A (with its cups) is the main focus of TRIVELA, with the national teams. A
 * question of Serie A or of Italy weighs `FOCUS_WEIGHT` in the draw, the others 1. With «only Serie A» in the filter
 * every question weighs the same again.
 */
export const FOCUS_WEIGHT = 2;
export function focusWeight(item: InstanceMeta): number {
  return leaguesOf(item).includes("IT1") || item.entities.includes(ITALY) ? FOCUS_WEIGHT : 1;
}

/**
 * The people a question is about: its player entities, when there are at most two of them (a list or a ranking
 * names many people and is not "about" any of them).
 */
export function subjectsOf(item: InstanceMeta): string[] {
  // a crest is about its club, a line-up about its teams: the same club never comes back twice in a match, and it rests
  // for a few matches like a player (Indovina lo Stemma, La Formazione, Le Bandiere: SPEC §4.6, §4.14, §4.15)
  if (/^(stemma_|formazione_|bandiere)/.test(item.generator)) return item.entities.filter((e) => e.startsWith("tm:c:"));
  const people = item.entities.filter((e) => e.startsWith("tm:p:"));
  return people.length <= 2 ? people : [];
}

/**
 * Pick n items, every instance with the same chance (SPEC §5.3, v16): a generator is drawn with a probability
 * proportional to the instances it still has. Drawing the generator first and then an instance made the few
 * instances of a small generator come back all the time (the same «defender's hat-trick» match after match).
 * Families (Tiro Secco, Indovina lo Stemma) still come one after the other, and the weights of GENERATOR_WEIGHTS
 * still hold. Two picked items are never about the same person (or club), nor about one in `people` (the people
 * already met in this match); the people of the picked items are added to it.
 */
/** How much a kind of question used in the last matches on the device still weighs in the draw (SPEC §5.3, v17). */
export const REST_WEIGHT = 0.25;

export function sampleVaried<T extends InstanceMeta>(
  items: T[],
  n: number,
  rng: Rng,
  used: Set<string>,
  people: Set<string> = new Set(),
  family?: (item: T) => string,
  itemWeight?: (item: T) => number,
  rest: Set<string> = new Set(),
): T[] | null {
  const groups = new Map<string, T[]>();
  for (const it of rng.shuffle(items)) {
    if (used.has(it.id)) continue;
    const g = groups.get(it.generator) ?? [];
    g.push(it);
    groups.set(it.generator, g);
  }
  const order = rng.shuffle([...groups.keys()]);
  const picked: T[] = [];
  const taken = new Set(people);
  const free = (it: T) => !subjectsOf(it).some((p) => taken.has(p));
  const w = (it: T) => (itemWeight ? itemWeight(it) : 1);
  // a kind of question of the last matches weighs less: it comes back, but not match after match
  const rested = (k: string) => (rest.has(k) ? REST_WEIGHT : 1);
  const size = (k: string) => rested(k) * groups.get(k)!.reduce((sum, it) => sum + (free(it) ? w(it) : 0), 0);
  /** A generator with a probability proportional to its instances still free. */
  const bySize = (keys: string[]): string | null => {
    const sizes = keys.map(size);
    const total = sizes.reduce((a, b) => a + b, 0);
    if (!total) return null;
    let x = rng.next() * total;
    for (let i = 0; i < keys.length; i++) if ((x -= sizes[i]!) < 0) return keys[i]!;
    return keys[keys.length - 1]!;
  };
  const take = (g: T[]) => {
    if (itemWeight) {
      // a weighted instance: moved to the end of its (shuffled) group, then taken as usual
      const total = g.reduce((sum, it) => sum + (free(it) ? w(it) : 0), 0);
      let x = rng.next() * total;
      const at = g.findIndex((it) => free(it) && (x -= w(it)) < 0);
      if (at >= 0) g.push(g.splice(at, 1)[0]!);
    }
    while (g.length && !free(g[g.length - 1]!)) g.pop();
    const it = g.pop();
    if (it) {
      picked.push(it);
      subjectsOf(it).forEach((p) => taken.add(p));
    }
  };
  if (family) {
    // one family after the other, in a random order: n distinct families whenever there are n of them
    const fams = new Map<string, string[]>();
    for (const k of order) {
      const f = family(groups.get(k)![0]!);
      fams.set(f, [...(fams.get(f) ?? []), k]);
    }
    const famOrder = rng.shuffle([...fams.keys()]);
    while (picked.length < n) {
      const before = picked.length;
      for (const f of famOrder) {
        if (picked.length >= n) break;
        const k = bySize(fams.get(f)!);
        if (k) take(groups.get(k)!);
      }
      if (picked.length === before) break;
    }
  } else if (order.some((k) => weightOf(k) !== null)) {
    // weighted generators: each question is drawn from a generator with the probability of its weight
    while (picked.length < n) {
      const live = order.filter((k) => groups.get(k)!.some(free));
      if (!live.length) break;
      // a weight belongs to the generator: its variants ("…@estero") share it
      const base = (k: string) => k.split("@")[0]!;
      const share = (k: string) => (rested(k) * (weightOf(k) ?? 1)) / live.filter((x) => base(x) === base(k)).length;
      const total = live.reduce((sum, k) => sum + share(k), 0);
      let x = rng.next() * total;
      const k = live.find((key) => (x -= share(key)) < 0) ?? live[live.length - 1]!;
      take(groups.get(k)!);
    }
  }
  while (picked.length < n) {
    const k = bySize(order);
    if (!k) break;
    take(groups.get(k)!);
  }
  if (picked.length < n) return null;
  picked.forEach((it) => used.add(it.id));
  taken.forEach((p) => people.add(p));
  return rng.shuffle(picked);
}

/* ------------------------------------------------------------------ */
/* Match creation                                                       */
/* ------------------------------------------------------------------ */

/** How much of the device history may come back, oldest first, when a game has run out of unseen questions (v18). */
const RECYCLE = [0, 0.5, 0.8, 1];

/**
 * Turn games of four questions, two each, the first to the starter (SPEC §5.3, v18): the questions are put in the
 * order easy, less easy, hardest, hard, so that each player gets one easier and one harder question and the two pairs
 * weigh about the same. Difficulty: the fame of the question (well-known players are easier).
 */
const BALANCED: GameId[] = ["tiro_secco", "maglia", "stemma", "bandiere"];
export function balance<T extends InstanceMeta>(items: T[]): T[] {
  if (items.length !== 4) return items;
  const s = [...items].sort((a, b) => b.fame - a.fame || (a.id < b.id ? -1 : 1));
  return [s[0]!, s[1]!, s[3]!, s[2]!];
}

export type CreateResult = { ok: true; state: MatchState } | { ok: false; reason: string };

export function createMatch(config: MatchConfig, packs: Packs, _ctx?: EngineCtx): CreateResult {
  const rng = new Rng(config.seed);
  const used = new Set<string>();
  let order: GameId[];
  let needs: number[];
  if (isSingleGame(config)) {
    const game = config.forcedGames?.[0];
    if (!game) return { ok: false, reason: "Scegli un gioco." };
    const plan = singleGamePlan(game, config);
    order = plan.order;
    needs = order.map(() => plan.need);
  } else {
    const available = POOL.filter((g) => eligibleItems(g, packs, config).length >= itemsNeeded(g));
    order = config.forcedGames ?? drawGames(rng, available, GAMES_PER_MATCH, config.gameWeights);
    // games chosen by the players (SPEC §5.4): each one once, and only games with enough questions for the filters
    const lacking = config.forcedGames?.find((g) => !available.includes(g));
    if (config.pick && config.pick !== "draw" && (new Set(order).size !== order.length || lacking)) {
      return { ok: false, reason: lacking ? `Contenuti insufficienti per ${lacking}.` : "Ogni gioco si sceglie una volta sola." };
    }
    if (order.length < GAMES_PER_MATCH && !config.forcedGames) {
      return { ok: false, reason: `Contenuti insufficienti per sorteggiare ${GAMES_PER_MATCH} giochi.` };
    }
    needs = order.map(itemsNeeded);
  }
  const content: unknown[][] = [];
  const recent = new Set(config.avoidPeople ?? []);
  const seenOrder = config.seenIds ?? []; // oldest first
  const seen = new Set(seenOrder);
  const seenAge = new Map(seenOrder.map((id, i) => [id, i]));
  const rest = new Set(config.restGenerators ?? []);
  const people = new Set<string>();
  for (let k = 0; k < order.length; k++) {
    const g = order[k]!;
    // questions already seen on this device, then people met in the last matches, come back only when this game has
    // nothing else left (one game running out does not bring back the seen questions of the others)
    const pool = eligibleItems(g, packs, config);
    const noRecent = (xs: InstanceMeta[]) => xs.filter((it) => !subjectsOf(it).some((p) => recent.has(p)));
    const fam = FAMILY_OF[g];
    const gw = ITEM_WEIGHT[g];
    const iw = (it: InstanceMeta) => focusWeight(it) * (gw ? gw(it) : 1);
    // seen questions come back oldest first (v18): the unseen ones, then the half seen longest ago, then more
    let items: InstanceMeta[] | null = null;
    if (g === "incrocio") {
      // L'Incrocio draws a new grid from the universe of its pack (SPEC §4.18)
      items = incrocioContent(pool[0] as IncrocioUniverse | undefined, rng, config.leagues, seen);
      if (!items) return { ok: false, reason: `Contenuti insufficienti per ${g}.` };
      content.push(items);
      continue;
    }
    for (const cut of RECYCLE) {
      const limit = Math.floor(seenOrder.length * cut);
      const cand = pool.filter((it) => !seen.has(it.id) || seenAge.get(it.id)! < limit);
      for (const c of [noRecent(cand), cand]) {
        items = sampleVaried(c, needs[k]!, rng, used, people, fam, iw, rest);
        if (items) break;
      }
      if (items) break;
    }
    if (items && BALANCED.includes(g)) items = balance(items);
    if (!items) return { ok: false, reason: `Contenuti insufficienti per ${g}.` };
    content.push(items);
  }
  const state: MatchState = {
    config,
    scores: [0, 0],
    order,
    gameIdx: 0,
    phase: "draw",
    starters: [],
    gamePoints: order.map(() => [0, 0] as [number, number]),
    game: null,
    content,
    timer: null,
    timerSeq: 0,
    events: [],
    coin: config.solo ? 0 : config.starter ?? (rng.int(2) as PlayerIdx),
    tally: order.map(() => ({ right: [0, 0], wrong: [0, 0], tris: [0, 0] })),
  };
  return { ok: true, state };
}

/* ------------------------------------------------------------------ */
/* Reducer                                                              */
/* ------------------------------------------------------------------ */

function starterFor(s: MatchState): PlayerIdx {
  if (s.config.solo) return 0;
  if (s.gameIdx === 0) return s.coin;
  const [a, b] = s.scores;
  if (a < b) return 0;
  if (b < a) return 1;
  return other(s.starters[s.gameIdx - 1] ?? s.coin);
}

function makeEnv(s: MatchState, ctx: EngineCtx, events: EngineEvent[]): Env {
  return {
    ctx,
    judging: s.config.judging,
    solo: s.config.solo === true,
    timed: isTimed(s.config),
    starter: s.starters[s.gameIdx] ?? s.coin,
    addPoints(player, points) {
      s.scores[player] += points;
      s.gamePoints[s.gameIdx]![player] += points;
    },
    emit(e) {
      events.push(e);
      // the statistics of the players (SPEC §16): a goal is a right answer in Dal Dischetto, a tris in L'Incrocio
      const t = s.tally?.[s.gameIdx];
      if (!t) return;
      if (e.type === "correct") t.right[e.player] += 1;
      else if (e.type === "wrong" || e.type === "miss") t.wrong[e.player] += 1;
      else if (e.type === "goal") (s.order[s.gameIdx] === "incrocio" ? t.tris : t.right)[e.player] += 1;
    },
    setTimer(ms, kind) {
      // without countdowns only the short pauses of the show survive ("PRONTI…", the feedback after an answer)
      if (!isTimed(s.config) && !PAUSE_KINDS.includes(kind)) {
        s.timer = null;
        return;
      }
      s.timerSeq += 1;
      s.timer = { id: s.timerSeq, ms, kind };
    },
    clearTimer() {
      s.timer = null;
    },
    timerId: () => s.timer?.id ?? null,
    timerKind: () => s.timer?.kind ?? null,
  };
}

/** Countdowns are on unless the match was set up without them (SPEC §3.8). */
export const isTimed = (c: Pick<MatchConfig, "timer">): boolean => c.timer !== false;

/** Pauses that run with the countdowns switched off too: «PRONTI…», the feedback, and the 5 seconds of Le Bandiere. */
const PAUSE_KINDS = ["ready", "feedback", "memo"];

/**
 * Countdowns that end with a typed answer: when one runs out the player gets a grace period to finish typing
 * (SPEC §3.8). Multiple choice, the number pad and the wait for a buzz have nothing to finish typing.
 */
const GRACE_KINDS: Partial<Record<GameId, string[]>> = {
  incrocio: ["ask"],
  decina: ["ask"],
  dischetto: ["ask"],
  mercato: ["answer"],
  giramondo: ["answer"],
  figurina: ["answer"],
  formazione: ["play"],
  asta: ["prove"],
};
export const GRACE_MS = TIMERS.grace;

/** Stages in which the player on turn owes an answer and may give it up when there is no countdown. */
const SKIP_STAGES = ["ask", "answering"];

export function reduce(prev: MatchState, intent0: Intent, ctx: EngineCtx): MatchState {
  let intent = intent0;
  if (intent.type === "TIMEOUT" && prev.timer?.id !== intent.timerId) return prev;
  if (intent.type === "SKIP") {
    const g = prev.game;
    if (prev.phase !== "playing" || !g || isTimed(prev.config) || prev.timer || !SKIP_STAGES.includes(g.stage)) return prev;
    if (intent.player !== undefined && intent.player !== g.turn) return prev;
    intent = { type: "TIMEOUT", timerId: -1 }; // the game modules treat it as the time running out
  }
  const s = structuredClone(prev);
  const events: EngineEvent[] = [];
  s.events = events;
  if (intent.type === "TIMEOUT" && intent0.type === "TIMEOUT") {
    const t = prev.timer!;
    const game = prev.order[prev.gameIdx];
    if (prev.phase === "playing" && game && !t.grace && prev.config.judging === "auto" && GRACE_KINDS[game]?.includes(t.kind)) {
      s.timerSeq += 1;
      s.timer = { id: s.timerSeq, ms: GRACE_MS, kind: t.kind, grace: true };
      events.push({ type: "grace" });
      return s;
    }
    s.timer = null;
  }

  switch (s.phase) {
    case "draw":
      if (intent.type === "START") {
        s.phase = "intro";
        s.starters[0] = starterFor(s);
      }
      break;
    case "intro":
      if (intent.type === "BEGIN_GAME") {
        const g = s.order[s.gameIdx]!;
        const env = makeEnv(s, ctx, events);
        s.game = MODULES[g].init(s.content[s.gameIdx] ?? [], env);
        s.phase = "playing";
        events.push({ type: "game_start", game: g });
      }
      break;
    case "playing": {
      const g = s.order[s.gameIdx]!;
      const mod = MODULES[g];
      const env = makeEnv(s, ctx, events);
      mod.reduce(s.game!, intent, env);
      if (mod.done(s.game!)) {
        s.phase = "game_over";
        s.timer = null;
        events.push({ type: "game_end", game: g });
      }
      break;
    }
    case "game_over":
      if (intent.type === "NEXT") {
        s.gameIdx += 1;
        s.game = null;
        if (s.gameIdx >= s.order.length) {
          s.phase = "match_over";
          const [a, b] = s.scores;
          events.push({ type: "match_over", winner: a === b ? null : a > b ? 0 : 1 });
        } else {
          s.phase = "intro";
          s.starters[s.gameIdx] = starterFor(s);
        }
      }
      break;
    case "match_over":
      break;
  }
  return s;
}

/** Role-filtered view: only the host sees answers before they are revealed. */
export function viewFor(s: MatchState, role: Role): MatchState {
  if (role === "host") return s;
  const v: MatchState = { ...s, content: [] };
  if (s.game) v.game = MODULES[s.game.game].redact(s.game, role);
  return v;
}

export function winnerOf(s: MatchState): PlayerIdx | null {
  const [a, b] = s.scores;
  return a === b ? null : a > b ? 0 : 1;
}

/** People the questions of a match were about (device history: they rest for a few matches). */
export function usedPeople(s: MatchState): string[] {
  const out = new Set<string>();
  const walk = (x: unknown) => {
    if (Array.isArray(x)) x.forEach(walk);
    else if (x && typeof x === "object" && "id" in x && "generator" in x) subjectsOf(x as InstanceMeta).forEach((p) => out.add(p));
  };
  s.content.forEach(walk);
  return [...out];
}

/** Kinds of question (generators) of a match: they rest for the next matches on the device (SPEC §5.3, v17). */
export function usedGenerators(s: MatchState): string[] {
  const out = new Set<string>();
  const walk = (x: unknown) => {
    if (Array.isArray(x)) x.forEach(walk);
    else if (x && typeof x === "object" && "id" in x && "generator" in x) out.add((x as InstanceMeta).generator);
  };
  s.content.forEach(walk);
  return [...out];
}

/** Instance ids used in a match (for tournament dedup and device history). */
export function usedIds(s: MatchState): string[] {
  const ids: string[] = [];
  const walk = (x: unknown) => {
    if (Array.isArray(x)) x.forEach(walk);
    else if (x && typeof x === "object" && "id" in x && "generator" in x) ids.push((x as InstanceMeta).id);
  };
  s.content.forEach(walk);
  return ids;
}

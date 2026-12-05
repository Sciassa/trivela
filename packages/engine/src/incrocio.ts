import { LEAGUES, type IncrocioCriterion, type IncrocioItem, type IncrocioUniverse, type PlayerIdx } from "@trivela/protocol";
import { judgeInSet } from "@trivela/matcher";
import { Rng } from "./rng";
import { other, type Env, type GameModule, type GameStateAny, type Intent } from "./types";

/**
 * L'Incrocio (SPEC §4.18, v19): the tic-tac-toe of football on a 3×3 goal. Three criteria on the crossbar, three by
 * the post; in turn, a player picks a cell and names a footballer who satisfies its row and its column. Right: the cell
 * is his. Three in a row wins. The grid is drawn at the start of the match from the «universe» of the pack, with the
 * seeded RNG, so that there are as many grids as there are combinations, and it follows the league filter.
 */

/** Well-known answers each cell needs (the others are accepted all the same). */
export const INCROCIO_MIN_KNOWN = 3;
/** v23: the tris is worth more than the cells it is made of (+1 each, +5 for the line). */
export const INCROCIO_POINTS = { cell: 1, tris: 5 };
/** Turns in a row without a cell taken that end the game (both players stuck twice). */
const MAX_MISSES = 4;
/** v23: the game ends after this many turns in all (five each) even without a tris or a full goal. */
export const INCROCIO_MAX_TURNS = 10;
/** Lines of the board: cells are numbered row × 3 + column. */
export const LINES = [
  [0, 1, 2], [3, 4, 5], [6, 7, 8],
  [0, 3, 6], [1, 4, 7], [2, 5, 8],
  [0, 4, 8], [2, 4, 6],
];

function hash(s: string): string {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619) >>> 0;
  return h.toString(16).padStart(8, "0");
}

/**
 * Draw a grid (SPEC §4.18): three clubs on the rows (Serie A first when it is in the filter), three criteria of any
 * kind on the columns; every cell must have at least INCROCIO_MIN_KNOWN well-known answers among the players of the
 * leagues chosen. `avoid`: grid ids already played on this device. Null when the filter leaves too little.
 */
export function makeGrid(u: IncrocioUniverse, rng: Rng, leagues: string[] | null | undefined, avoid: Set<string> = new Set()): IncrocioItem | null {
  const bits = leagues ? LEAGUES.reduce((m, l, i) => (leagues.includes(l.id) ? m | (1 << i) : m), 0) : (1 << LEAGUES.length) - 1;
  const pool = u.players.filter((p) => (p[2] & bits) !== 0);
  const allowed = u.criteria.map((c) => c.kind !== "club" || !leagues || leagues.includes(c.league ?? ""));
  const members: Map<number, Set<number>> = new Map();
  const known: Map<number, Set<number>> = new Map();
  const soft: Map<number, Set<number>> = new Map(); // v26: accepted, never counted nor shown (SPEC §0.13)
  pool.forEach((p, i) => {
    for (const c of [...p[4], ...(p[5] ?? [])]) {
      if (!allowed[c]) continue;
      if (!members.has(c)) members.set(c, new Set());
      members.get(c)!.add(i);
    }
    for (const c of p[5] ?? []) {
      if (!soft.has(c)) soft.set(c, new Set());
      soft.get(c)!.add(i);
    }
    if (p[3]) {
      for (const c of p[4]) {
        if (!allowed[c]) continue;
        if (!known.has(c)) known.set(c, new Set());
        known.get(c)!.add(i);
      }
    }
  });
  const usable = [...known.keys()].filter((c) => known.get(c)!.size >= INCROCIO_MIN_KNOWN * 3).sort((a, b) => a - b);
  const clubs = usable.filter((c) => u.criteria[c]!.kind === "club");
  if (clubs.length < 3) return null;
  // Serie A first (SPEC §5.3): its clubs weigh double on the rows
  const clubWeight = (c: number) => (u.criteria[c]!.league === "IT1" ? 2 : 1);
  const weighted = (list: number[], w: (c: number) => number, n: number, not: Set<number>): number[] | null => {
    const out: number[] = [];
    const pool2 = list.filter((c) => !not.has(c));
    for (let k = 0; k < n; k++) {
      const live = pool2.filter((c) => !out.includes(c));
      const total = live.reduce((s, c) => s + w(c), 0);
      if (!total) return null;
      let x = rng.next() * total;
      const pick = live.find((c) => (x -= w(c)) < 0) ?? live[live.length - 1]!;
      out.push(pick);
    }
    return out;
  };
  // the columns: clubs about half the time, then nationalities, coaches and achievements
  const kindWeight: Record<IncrocioCriterion["kind"], number> = { club: 0.45, nat: 0.25, coach: 0.15, flag: 0.15 };
  const counts = { club: 0, nat: 0, coach: 0, flag: 0 } as Record<IncrocioCriterion["kind"], number>;
  for (const c of usable) counts[u.criteria[c]!.kind] += 1;
  const colWeight = (c: number) => kindWeight[u.criteria[c]!.kind] / Math.max(1, counts[u.criteria[c]!.kind]);
  const both = (a: number, b: number, min: number) => {
    const A = known.get(a)!;
    const B = known.get(b)!;
    let n = 0;
    for (const x of A.size < B.size ? A : B) if ((A.size < B.size ? B : A).has(x) && ++n >= min) return true;
    return false;
  };
  for (const min of [INCROCIO_MIN_KNOWN, INCROCIO_MIN_KNOWN - 1]) {
    for (let tries = 0; tries < 400; tries++) {
      const rows = weighted(clubs, clubWeight, 3, new Set());
      if (!rows) return null;
      const cols = weighted(usable, colWeight, 3, new Set(rows));
      if (!cols) continue;
      if (cols.filter((c) => u.criteria[c]!.kind === "nat").length > 1) continue; // one nationality per player: two would leave cells empty
      if (!rows.every((r) => cols.every((c) => both(r, c, min)))) continue;
      const id = "inc-" + hash([...rows].sort().join(",") + "|" + [...cols].sort().join(","));
      if (avoid.has(id)) continue;
      const cells = rows.flatMap((r) =>
        cols.map((c) => {
          const R = members.get(r)!;
          const isSoft = (x: number) => !!(soft.get(r)?.has(x) || soft.get(c)?.has(x));
          const valid = [...members.get(c)!].filter((x) => R.has(x));
          return [...valid.filter((x) => !isSoft(x)), ...valid.filter(isSoft)].map((x) =>
            isSoft(x) ? { id: pool[x]![0], name: pool[x]![1], soft: true as const } : { id: pool[x]![0], name: pool[x]![1] },
          );
        }),
      );
      return {
        id,
        generator: "incrocio",
        yearMin: u.yearMin,
        yearMax: u.yearMax,
        difficulty: 2,
        fame: u.fame,
        entities: [],
        sources: u.sources,
        script: "",
        rows: rows.map((r) => u.criteria[r]!),
        cols: cols.map((c) => u.criteria[c]!),
        cells,
      };
    }
  }
  return null;
}

function line(board: (unknown | null)[], owner: (cell: number) => PlayerIdx | null): number[] | null {
  return LINES.find((l) => l.every((c) => board[c] !== null) && new Set(l.map(owner)).size === 1) ?? null;
}

function typed(intent: Intent): string | undefined {
  return intent.type === "ANSWER" ? intent.payload.text : undefined;
}

function finish(s: GameStateAny, env: Env) {
  s.stage = "final";
  s.cell = null;
  env.clearTimer();
  env.emit({ type: "reveal" });
}

function nextTurn(s: GameStateAny, env: Env) {
  if (!env.solo) s.turn = other(s.turn as PlayerIdx); // Allenamento: the only player keeps the turn
  s.stage = "ask";
  s.cell = null;
  env.setTimer(INCROCIO_TIMER, "ask");
}

/** The time of a turn: choose a cell and write a name. */
export const INCROCIO_TIMER = 25_000;

export const incrocio: GameModule = {
  id: "incrocio",
  count: 1,
  init(items, env) {
    env.setTimer(INCROCIO_TIMER, "ask");
    return {
      game: "incrocio",
      stage: "ask",
      turn: env.starter,
      starter: env.starter,
      items,
      item: items[0],
      board: Array<null>(9).fill(null),
      cell: null,
      used: [],
      misses: 0,
      turns: 0,
      line: null,
      winner: null,
      last: null,
      script: null,
    };
  },
  reduce(s, intent, env) {
    const item = s.item as IncrocioItem;
    const board = s.board as ({ player: PlayerIdx; id: string; name: string } | null)[];
    if (s.stage === "ask") {
      const p = s.turn as PlayerIdx;
      if (intent.type === "CHOOSE") {
        if (env.judging === "auto" && intent.player !== undefined && intent.player !== p) return;
        if (intent.value >= 0 && intent.value < 9 && !board[intent.value]) s.cell = intent.value;
        return;
      }
      let hit: { id: string; name: string } | null = null;
      let said: string | undefined;
      if (intent.type === "ANSWER" && intent.payload.text !== undefined) {
        if (env.judging === "auto" && intent.player !== undefined && intent.player !== p) return;
        if (s.cell === null) return;
        said = intent.payload.text;
        const valid = item.cells[s.cell as number]!.filter((m) => !(s.used as string[]).includes(m.id));
        hit = judgeInSet(said, valid, env.ctx.index);
      } else if (intent.type === "VERDICT") {
        if (s.cell === null) return;
        const id = intent.payload.id;
        hit = id ? item.cells[s.cell as number]!.find((m) => m.id === id && !(s.used as string[]).includes(m.id)) ?? null : null;
      } else if (intent.type !== "TIMEOUT" && intent.type !== "SKIP") {
        return;
      }
      if (hit && s.cell !== null) {
        board[s.cell as number] = { player: p, id: hit.id, name: hit.name };
        (s.used as string[]).push(hit.id);
        s.misses = 0;
        env.addPoints(p, INCROCIO_POINTS.cell);
        env.emit({ type: "correct", player: p, points: INCROCIO_POINTS.cell });
        s.last = { player: p, points: INCROCIO_POINTS.cell, ok: true, detail: hit.name };
        const l = line(board, (c) => board[c]?.player ?? null);
        if (l) {
          s.line = l;
          s.winner = p;
          env.addPoints(p, INCROCIO_POINTS.tris);
          env.emit({ type: "goal", player: p, points: INCROCIO_POINTS.tris });
          return finish(s, env);
        }
        if (board.every((c) => c !== null)) return finish(s, env);
      } else {
        s.misses = (s.misses as number) + 1;
        env.emit({ type: "wrong", player: p, points: 0 });
        if (intent.type === "TIMEOUT") env.emit({ type: "timeout" });
        s.last = { player: p, points: 0, ok: false, said: said ?? typed(intent) };
        if ((s.misses as number) >= MAX_MISSES) return finish(s, env);
      }
      // every turn played counts, a cell taken or not: the game does not go on for ever (v23)
      s.turns = ((s.turns as number | undefined) ?? 0) + 1;
      if ((s.turns as number) >= INCROCIO_MAX_TURNS) return finish(s, env);
      s.stage = "feedback";
      env.setTimer(1_500, "feedback");
      return;
    }
    if (s.stage === "feedback" && (intent.type === "TIMEOUT" || intent.type === "NEXT")) return nextTurn(s, env);
    if (s.stage === "final" && intent.type === "NEXT") s.stage = "done";
  },
  done: (s) => s.stage === "done",
  redact(s, role) {
    if (role === "host" || s.stage === "final" || s.stage === "done") return s;
    // the valid answers never reach the Screen nor the phones before the reveal (invariant 5)
    const r = JSON.parse(JSON.stringify(s)) as GameStateAny;
    const it = r.item as IncrocioItem;
    r.item = { ...it, sources: [], entities: [], cells: [] };
    r.items = [];
    return r;
  },
};

/** The content of a match: one grid (a new one, if the device has not played them all). */
export function incrocioContent(u: IncrocioUniverse | undefined, rng: Rng, leagues: string[] | null | undefined, seen: Set<string>): IncrocioItem[] | null {
  if (!u) return null;
  const g = makeGrid(u, rng, leagues, seen) ?? makeGrid(u, rng, leagues);
  return g ? [g] : null;
}

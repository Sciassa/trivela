import type { GameId, PlayerIdx, PoolGameId, Role } from "@trivela/protocol";
import type { MatchIndex } from "@trivela/matcher";

export type Judging = "auto" | "host";

/** One person on a side (v21): the name shown and the avatar code (components/avatar.ts in the web app). */
export interface TeamMember {
  name: string;
  avatar?: string;
  /**
   * The account of this person (its username, lower case), when logged in (v23): the statistics of a team are kept
   * for the pair of accounts, never for a guest.
   */
  account?: string;
}

export interface MatchConfig {
  /** "host": a human host validates spoken answers (Mode A). "auto": the app judges (Mode B). */
  judging: Judging;
  /** The label of each side: a name, or the team («ANNA + BRUNO»). */
  players: [string, string];
  /**
   * The people on each side (v21, SPEC §3.10): one or two each (1v1, 1v2, 2v2), with their avatars. The engine never
   * reads it (it scores sides): it is for the screens. Absent: one person per side, named as the side.
   */
  teams?: [TeamMember[], TeamMember[]];
  /** The colours of each side (v23): ids of the palette of the app (main and second colour), cyan and magenta if absent. */
  colors?: [[string, string], [string, string]];
  /** "Domande a partire dall'anno"; null = no filter. */
  yearFrom: number | null;
  /** Domestic leagues the questions may come from (SPEC §3.4); undefined or null = all of them. */
  leagues?: string[] | null;
  seed: number;
  /**
   * Single-game formats (forcedGames holds that one game). `rounds`: Sfida Rapida, both players play that many
   * rounds each. `solo`: Allenamento, one player and no opponent.
   */
  rounds?: number;
  solo?: boolean;
  /**
   * Countdowns (SPEC §3.8). Absent or true: every answer has its time, plus a 10-second grace period to finish typing.
   * False: no countdown at all; clues are uncovered by hand and a player may pass.
   */
  timer?: boolean;
  /** Instance ids that must not be used (tournament history). */
  excludeIds?: string[];
  /**
   * Instance ids already seen on this device (SPEC §5.3, v17): left out game by game while each game has enough
   * others, used again only in the game that ran out (before, one game short dropped the whole history).
   */
  seenIds?: string[];
  /**
   * Generators (kinds of question) of the last matches on this device (SPEC §5.3, v17): they are drawn less often,
   * so that the same kind of question does not come back match after match.
   */
  restGenerators?: string[];
  /**
   * Weight of each game in the draw of a classic match (SPEC §5.3, v18): the share of its questions this device has
   * not seen yet, so that a game almost used up comes out less often. Absent: all alike.
   */
  gameWeights?: Partial<Record<PoolGameId, number>>;
  /**
   * People the last matches on this device were about: their questions are picked only when nobody else is left,
   * so that the same player does not come back match after match.
   */
  avoidPeople?: string[];
  /**
   * The five games of a classic match, in play order, when the players chose them (SPEC §5.4): `pick` says how
   * («manual»: chosen together; «draft»: one each, in turn), `pickedBy` who chose each one in a draft. Absent: drawn.
   */
  forcedGames?: PoolGameId[];
  pick?: "draw" | "manual" | "draft";
  pickedBy?: PlayerIdx[];
  /** Who starts the match instead of the coin toss: in a draft, the player who chose second (SPEC §5.4). */
  starter?: PlayerIdx;
}

export interface EngineCtx {
  index: MatchIndex;
}

export interface Timer {
  id: number;
  ms: number;
  kind: string;
  /** Extra time after the countdown ran out: only to finish typing the answer. */
  grace?: boolean;
}

export type EngineEvent =
  | { type: "correct"; player: PlayerIdx; points: number }
  | { type: "wrong"; player: PlayerIdx; points: number }
  | { type: "goal"; player: PlayerIdx; points: number }
  | { type: "miss"; player: PlayerIdx }
  | { type: "malus"; player: PlayerIdx; points: number }
  | { type: "clue"; index: number }
  | { type: "buzz"; player: PlayerIdx }
  | { type: "false_start"; player: PlayerIdx }
  | { type: "timeout" }
  | { type: "grace" }
  | { type: "reveal" }
  | { type: "game_start"; game: GameId }
  | { type: "game_end"; game: GameId }
  | { type: "match_over"; winner: PlayerIdx | null }
  | { type: "notice"; text: string }
  /** More time on the running countdown (Asta, Formazione: every right name, SPEC §4.6, §4.9); the runtime extends it. */
  /** More (or, negative, less) time on the running countdown: the runtime never takes it beyond its full length. */
  | { type: "time_bonus"; ms: number };

export type Intent =
  | { type: "START" }
  | { type: "BEGIN_GAME" }
  | { type: "NEXT" }
  | { type: "TIMEOUT"; timerId: number }
  | { type: "BUZZ"; player: PlayerIdx }
  | { type: "REVEAL_CLUE" }
  /** Without countdowns: the player on turn gives up the answer (it counts as the time running out). */
  | { type: "SKIP"; player?: PlayerIdx }
  | { type: "CHOOSE"; player?: PlayerIdx; value: number }
  | { type: "ANSWER"; player?: PlayerIdx; payload: AnswerPayload }
  | { type: "VERDICT"; payload: VerdictPayload }
  | { type: "BID"; player: PlayerIdx; amount: number }
  | { type: "PASS"; player: PlayerIdx }
  | { type: "FINISH" };

export interface AnswerPayload {
  text?: string;
  texts?: string[];
  choice?: number;
  score?: [number, number];
  scorer?: string;
  scorerCorrect?: boolean;
}

export interface VerdictPayload {
  correct?: boolean;
  slots?: boolean[];
  id?: string | null;
  ids?: string[];
}

export type Phase = "draw" | "intro" | "playing" | "game_over" | "match_over";

export interface MatchState {
  config: MatchConfig;
  scores: [number, number];
  order: GameId[];
  gameIdx: number;
  phase: Phase;
  /** Who starts each game (index aligned with order). */
  starters: PlayerIdx[];
  /** Per-game points [game][player]. */
  gamePoints: [number, number][];
  /** Game-specific state of the current game. */
  game: GameStateAny | null;
  /** Items selected for every game slot (aligned with `order`) at creation (deterministic). */
  content: unknown[][];
  timer: Timer | null;
  timerSeq: number;
  events: EngineEvent[];
  coin: PlayerIdx;
  /**
   * Right and wrong answers and tris of each side, per game slot (v21): what the players' statistics are made of
   * (SPEC §16). Optional: states created before it have none.
   */
  tally?: Tally[];
}

/** Per side [0, 1]: answers judged right, answers judged wrong, tris (L'Incrocio). */
export interface Tally {
  right: [number, number];
  wrong: [number, number];
  tris: [number, number];
}

export interface GameStateBase {
  game: GameId;
  stage: string;
  /** Player whose turn it is (if any). */
  turn: PlayerIdx | null;
  /** Points of the last resolved answer, for UI feedback. */
  last: { player: PlayerIdx | null; points: number; ok: boolean; detail?: string; /** What a wrong answer said. */ said?: string } | null;
  /** Narrative to show after an answer. */
  script: string | null;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type GameStateAny = { game: GameId } & Record<string, any>;

export interface Env {
  ctx: EngineCtx;
  judging: Judging;
  /** Allenamento: a single player, the opponent never plays. */
  solo: boolean;
  /** False when the match is played without countdowns. */
  timed: boolean;
  starter: PlayerIdx;
  addPoints(player: PlayerIdx, points: number): void;
  emit(e: EngineEvent): void;
  setTimer(ms: number, kind: string): void;
  clearTimer(): void;
  timerId(): number | null;
  timerKind(): string | null;
}

export interface GameModule {
  id: GameId;
  /** Number of items needed for one game, per player when perPlayer is true. */
  count: number;
  perPlayer?: boolean;
  init(items: unknown[], env: Env): GameStateAny;
  reduce(s: GameStateAny, intent: Intent, env: Env): void;
  done(s: GameStateAny): boolean;
  /** Remove information the given role must not see yet. */
  redact(s: GameStateAny, role: Role): GameStateAny;
}

export const other = (p: PlayerIdx): PlayerIdx => (p === 0 ? 1 : 0);

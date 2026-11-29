/**
 * Room authority, independent from the transport: engine state, role-filtered
 * views, permissions, timers, presence and clock-corrected buzzer arbitration.
 * It runs inside the Screen device: no server is involved (SPEC §12).
 */
import { reduce, usedIds, viewFor, type EngineCtx, type Intent, type MatchState } from "@trivela/engine";
import type { PlayerIdx } from "@trivela/protocol";

export type ClientRole = "host" | "p1" | "p2";
export type AnyRole = ClientRole | "screen";

export interface Roster {
  host: boolean;
  p1: boolean;
  p2: boolean;
}

/** Messages from a phone to the Screen. */
export type UpMsg =
  | { t: "hello"; role: ClientRole; rev: number }
  | { t: "bye" }
  | { t: "ping"; c: number }
  | { t: "intent"; intent: Intent }
  /** `at` is already expressed in the Screen clock. */
  | { t: "buzz"; at: number }
  /** Timer controls of the host: pause, resume, or move the remaining time by `ms` (negative to shorten). */
  | { t: "timer"; op: "pause" | "resume" | "add"; ms?: number }
  /** The host ends the match for good: everybody goes back to the lobby. */
  | { t: "end" }
  /**
   * The questions this phone's owner has already played (ids only, SPEC §5.3, v18): the Screen leaves them out of the
   * next match too. Sent once on joining.
   */
  | { t: "seen"; ids: string[] };

/**
 * Consensus of the two controllers (SPEC §12.8): with two phones and no Regia, "next clue" and the flow buttons
 * (SI PARTE, VIA, AVANTI) move the game on only when every player still in play has pressed them.
 */
export interface Votes {
  action: "clue" | "next";
  /** The game moment the votes belong to: when it changes (an answer, a buzz…) the votes are dropped. */
  key: string;
  who: [boolean, boolean];
  need: [boolean, boolean];
}

/** Messages from the Screen to the phones. */
export type DownMsg =
  | { t: "view"; rev: number; state: MatchState | null; timerStart: number; timerMs: number; pausedLeft: number | null; now: number; roster: Roster; votes: Votes | null }
  | { t: "pong"; c: number; s: number; rev: number }
  /** The ids of the questions of a new match (no question, no solution): the phones add them to their own history. */
  | { t: "used"; ids: string[] };

/** "pub": controllers (never receives solutions). "host": the Regia. */
export type Channel = "pub" | "host" | { to: string };

export const BUZZ_WINDOW_MS = 250;
export const CLIENT_TTL_MS = 12_000;
/** How many seen questions a phone sends on joining (the most recent ones: a message must stay small for the relays). */
export const SEEN_FROM_PHONE = 1500;

export class RoomCore {
  state: MatchState | null = null;
  /** The running timer ends at timerStart + timerMs; paused: pausedLeft holds the time still to go. */
  timerStart = 0;
  timerMs = 0;
  pausedLeft: number | null = null;
  rev = 0;
  votes: Votes | null = null;
  private voteIntent: Intent | null = null;
  private clients = new Map<string, { role: ClientRole; seen: number }>();
  /** Questions the phones in the room have already played (v18), oldest first. */
  peerSeen = new Set<string>();
  private timer: ReturnType<typeof setTimeout> | null = null;
  private buzzWindow: { entries: { player: PlayerIdx; at: number }[] } | null = null;
  /** Local listener (the Screen UI). */
  onChange: () => void = () => undefined;

  constructor(
    private ctx: EngineCtx,
    private out: (ch: Channel, msg: DownMsg) => void,
    private now: () => number = () => Date.now(),
  ) {}

  hasRole(role: ClientRole): boolean {
    for (const c of this.clients.values()) if (c.role === role) return true;
    return false;
  }

  roster(): Roster {
    return { host: this.hasRole("host"), p1: this.hasRole("p1"), p2: this.hasRole("p2") };
  }

  /** A human host validates the answers when a Regia is connected. */
  judging(): "host" | "auto" {
    return this.hasRole("host") ? "host" : "auto";
  }

  /** Start (or clear, with null) the match prepared by the Screen. */
  start(state: MatchState | null, ctx: EngineCtx = this.ctx): void {
    this.ctx = ctx;
    this.state = state;
    this.votes = null;
    this.armTimer();
    this.broadcast();
    if (state) {
      const ids = usedIds(state);
      this.out("pub", { t: "used", ids });
      this.out("host", { t: "used", ids });
    }
  }

  onMessage(clientId: string, msg: UpMsg): void {
    const known = this.clients.get(clientId);
    switch (msg.t) {
      case "hello": {
        const changed = !known || known.role !== msg.role;
        this.clients.set(clientId, { role: msg.role, seen: this.now() });
        if (changed) this.broadcast();
        else if (msg.rev !== this.rev) this.sendView(msg.role === "host" ? "host" : "pub");
        return;
      }
      case "bye":
        if (this.clients.delete(clientId)) this.settleVotes();
        return;
      case "ping":
        this.out({ to: clientId }, { t: "pong", c: msg.c, s: this.now(), rev: this.rev });
        return;
      case "intent":
        if (known) this.intent(known.role, msg.intent);
        return;
      case "buzz":
        if (known && known.role !== "host") this.queueBuzz(known.role === "p1" ? 0 : 1, msg.at);
        return;
      case "timer":
        if (known?.role === "host") this.timerControl(msg.op, msg.ms ?? 0);
        return;
      case "end":
        if (known?.role === "host" && this.state) this.start(null);
        return;
      case "seen":
        if (known && Array.isArray(msg.ids)) for (const id of msg.ids.slice(-SEEN_FROM_PHONE)) if (typeof id === "string" && this.peerSeen.size < 8000) this.peerSeen.add(id);
        return;
    }
  }

  /** Forget the phones that stopped sending heartbeats. */
  sweep(): void {
    const limit = this.now() - CLIENT_TTL_MS;
    let changed = false;
    for (const [id, c] of this.clients) {
      if (c.seen < limit) {
        this.clients.delete(id);
        changed = true;
      }
    }
    if (changed) this.settleVotes();
  }

  /** A phone went away: the votes still missing may now be enough. */
  private settleVotes(): void {
    const v = this.votes;
    if (v && this.voteIntent) {
      const need = [this.hasRole("p1"), this.hasRole("p2")];
      if (v.who.every((w, p) => w || !need[p] || !v.need[p])) {
        this.votes = null;
        this.apply(this.voteIntent);
        return;
      }
    }
    this.broadcast();
  }

  /** Two controllers and no Regia: the moments that move the game on are decided together (SPEC §12.8). */
  consensus(): boolean {
    return !this.hasRole("host") && this.hasRole("p1") && this.hasRole("p2");
  }

  /** A fingerprint of the game moment: votes cast for an earlier moment never count. */
  private momentKey(): string {
    const s = this.state;
    if (!s) return "";
    const g = s.game;
    return [s.phase, s.gameIdx, g?.stage, g?.i, g?.k, g?.round, g?.revealed, g?.turn, g?.buzzer, s.scores.join("-")].join("|");
  }

  private vote(player: PlayerIdx, action: Votes["action"], intent: Intent): void {
    const g = this.state?.game;
    const key = this.momentKey();
    // who has a say: the connected players, and for a clue only those still in the profile
    const need = [0, 1].map((p) => this.hasRole(p === 0 ? "p1" : "p2") && !(action === "clue" && g?.out?.[p])) as [boolean, boolean];
    if (!need[player]) return;
    if (!this.votes || this.votes.key !== key || this.votes.action !== action) this.votes = { action, key, who: [false, false], need };
    this.votes.need = need;
    this.votes.who[player] = true;
    this.voteIntent = intent;
    if (this.votes.who.every((v, p) => v || !need[p])) {
      this.votes = null;
      this.apply(intent);
      return;
    }
    this.broadcast();
  }

  /** Permission rules per role (SPEC §12.1). */
  allowed(role: AnyRole, intent: Intent): Intent | null {
    if (!this.state) return null;
    if (role === "host") return intent;
    const flow = intent.type === "START" || intent.type === "BEGIN_GAME" || intent.type === "NEXT";
    if (role === "screen") {
      if (flow && !this.hasRole("host") && !this.consensus()) return intent;
      if (!this.hasRole("host") && !this.hasRole("p1") && !this.hasRole("p2")) return intent;
      return null;
    }
    const me: PlayerIdx = role === "p1" ? 0 : 1;
    const g = this.state.game;
    if (flow) return this.hasRole("host") ? null : intent;
    switch (intent.type) {
      case "BUZZ":
      case "BID":
      case "PASS":
      case "ANSWER":
      case "CHOOSE":
        return { ...intent, player: me };
      case "FINISH":
        return g && g.turn === me ? intent : null;
      case "REVEAL_CLUE":
        // after a wrong answer of the opponent; with no countdowns, whoever is still in may ask for the next clue
        return g && (g.free || this.state.config.timer === false) && !g.out?.[me] ? intent : null;
      case "SKIP":
        return g && g.turn === me ? { ...intent, player: me } : null;
      default:
        return null;
    }
  }

  intent(role: AnyRole, intent: Intent): void {
    if (intent.type === "TIMEOUT") return; // only the authority fires timeouts
    const ok = this.allowed(role, intent);
    if (!ok) return;
    if ((role === "p1" || role === "p2") && this.consensus()) {
      const me: PlayerIdx = role === "p1" ? 0 : 1;
      if (ok.type === "REVEAL_CLUE") return this.vote(me, "clue", ok);
      if (ok.type === "START" || ok.type === "BEGIN_GAME" || ok.type === "NEXT") return this.vote(me, "next", ok);
    }
    if (ok.type === "BUZZ") {
      this.queueBuzz(ok.player, this.now());
      return;
    }
    this.apply(ok);
  }

  /** Collect presses for BUZZ_WINDOW_MS after the first arrival: the earliest corrected time wins. */
  queueBuzz(player: PlayerIdx, at: number): void {
    if (!this.buzzWindow) {
      this.buzzWindow = { entries: [] };
      setTimeout(() => this.flushBuzz(), BUZZ_WINDOW_MS);
    }
    this.buzzWindow.entries.push({ player, at });
  }

  flushBuzz(): void {
    const w = this.buzzWindow;
    this.buzzWindow = null;
    if (!w || !w.entries.length) return;
    const first = [...w.entries].sort((a, b) => a.at - b.at)[0]!;
    this.apply({ type: "BUZZ", player: first.player });
  }

  apply(intent: Intent): void {
    if (!this.state) return;
    const prevTimer = this.state.timer?.id;
    const next = reduce(this.state, intent, this.ctx);
    if (next === this.state) return;
    this.state = next;
    if (this.votes && this.votes.key !== this.momentKey()) this.votes = null; // the game moved on by itself
    if (next.timer?.id !== prevTimer) this.armTimer();
    else {
      // a right name in the Asta or the Formazione: more time on the same countdown
      const bonus = next.events.reduce((n, e) => n + (e.type === "time_bonus" ? e.ms : 0), 0);
      if (bonus) this.extend(bonus);
    }
    this.broadcast();
  }

  private armTimer() {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    this.pausedLeft = null;
    const t = this.state?.timer;
    if (!t) return;
    this.timerStart = this.now();
    this.timerMs = t.ms;
    this.schedule(t.id, t.ms);
  }

  private schedule(id: number, ms: number) {
    if (this.timer) clearTimeout(this.timer);
    this.timer = setTimeout(() => this.apply({ type: "TIMEOUT", timerId: id }), Math.max(0, ms));
  }

  /** Time left on the current countdown, or null when there is none worth controlling (pauses between questions). */
  timeLeft(): number | null {
    const t = this.state?.timer;
    if (!t || t.kind === "feedback" || t.kind === "ready") return null;
    return this.pausedLeft ?? Math.max(0, this.timerStart + this.timerMs - this.now());
  }

  private extend(ms: number) {
    const t = this.state?.timer;
    const left = this.timeLeft();
    if (!t || left === null) return;
    if (this.pausedLeft !== null) this.pausedLeft = left + ms;
    else {
      this.timerStart = this.now();
      this.timerMs = left + ms;
      this.schedule(t.id, left + ms);
    }
  }

  /** Host controls: pause, resume, or add/remove time. The Screen follows at once through the new view. */
  timerControl(op: "pause" | "resume" | "add", ms: number): void {
    const t = this.state?.timer;
    const left = this.timeLeft();
    if (!t || left === null) return;
    if (op === "pause") {
      if (this.pausedLeft !== null) return;
      if (this.timer) clearTimeout(this.timer);
      this.timer = null;
      this.pausedLeft = left;
    } else if (op === "resume") {
      if (this.pausedLeft === null) return;
      this.pausedLeft = null;
      this.timerStart = this.now();
      this.timerMs = left;
      this.schedule(t.id, left);
    } else {
      const next = Math.max(0, left + Math.round(ms));
      if (this.pausedLeft !== null) this.pausedLeft = next;
      else {
        this.timerStart = this.now();
        this.timerMs = next;
        this.schedule(t.id, next);
      }
    }
    this.broadcast();
  }

  /** The Regia sees the solutions of the current game; everybody else the redacted view. */
  viewFor(role: AnyRole): MatchState | null {
    if (!this.state) return null;
    if (role === "host") return { ...this.state, content: [] };
    return viewFor(this.state, "screen");
  }

  private sendView(ch: "pub" | "host") {
    this.out(ch, { t: "view", rev: this.rev, state: this.viewFor(ch === "host" ? "host" : "p1"), timerStart: this.timerStart, timerMs: this.timerMs, pausedLeft: this.pausedLeft, now: this.now(), roster: this.roster(), votes: this.votes });
  }

  broadcast(): void {
    this.rev += 1;
    this.sendView("pub");
    if (this.hasRole("host")) this.sendView("host");
    this.onChange();
  }

  dispose(): void {
    if (this.timer) clearTimeout(this.timer);
  }
}

const ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ"; // no I/O to avoid ambiguity
export const CODE_LENGTH = 5;
export function roomCode(rand: () => number = Math.random): string {
  return Array.from({ length: CODE_LENGTH }, () => ALPHABET[Math.floor(rand() * ALPHABET.length)]).join("");
}
export const isRoomCode = (s: string) => new RegExp(`^[${ALPHABET}]{${CODE_LENGTH}}$`).test(s);

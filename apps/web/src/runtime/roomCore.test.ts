import { describe, expect, it, vi } from "vitest";
import { createMatch } from "@trivela/engine";
import { isRoomCode, RoomCore, roomCode, type Channel, type DownMsg } from "./roomCore";
import { makeCtx, makePacks } from "../../../../packages/engine/src/fixtures.test-helpers";

function setupRoom(withHost: boolean) {
  const packs = makePacks();
  const sent: { ch: Channel; msg: DownMsg }[] = [];
  const room = new RoomCore(makeCtx(packs), (ch, msg) => sent.push({ ch, msg }));
  if (withHost) room.onMessage("h", { t: "hello", role: "host", rev: 0 });
  room.onMessage("a", { t: "hello", role: "p1", rev: 0 });
  room.onMessage("b", { t: "hello", role: "p2", rev: 0 });
  const r = createMatch({ judging: room.judging(), players: ["A", "B"], yearFrom: null, seed: 3, forcedGames: ["tiro_secco", "maglia", "formazione", "mercato", "decina"] }, packs);
  if (!r.ok) throw new Error(r.reason);
  room.start(r.state);
  const last = (ch: "pub" | "host") => [...sent].reverse().find((x) => x.ch === ch && x.msg.t === "view")!.msg as Extract<DownMsg, { t: "view" }>;
  return { room, sent, last };
}

describe("room authority", () => {
  it("never sends answers to the controllers, only to the Regia", () => {
    const { room, last } = setupRoom(true);
    room.onMessage("h", { t: "intent", intent: { type: "START" } });
    room.onMessage("h", { t: "intent", intent: { type: "BEGIN_GAME" } });
    const pub = last("pub").state!;
    expect(pub.content).toEqual([]);
    expect(JSON.stringify(pub.game!.items[pub.game!.i])).toContain('"correct":-1');
    const host = last("host").state!;
    expect(host.content).toEqual([]); // the Regia gets the current game only, not the whole match
    expect(host.game!.items[host.game!.i].correct).toBe(1);
    room.dispose();
  });

  it("uses host judging when a Regia is connected", () => {
    expect(setupRoom(true).room.state!.config.judging).toBe("host");
    expect(setupRoom(false).room.state!.config.judging).toBe("auto");
  });

  it("forces the player field for controllers and blocks flow intents when a host exists", () => {
    const { room } = setupRoom(true);
    room.onMessage("a", { t: "intent", intent: { type: "START" } });
    expect(room.state!.phase).toBe("draw");
    room.intent("screen", { type: "START" });
    expect(room.state!.phase).toBe("draw");
    room.onMessage("h", { t: "intent", intent: { type: "START" } });
    expect(room.state!.phase).toBe("intro");
    expect(room.allowed("p1", { type: "ANSWER", player: 1, payload: { choice: 0 } })).toMatchObject({ player: 0 });
    room.dispose();
  });

  it("ignores intents from unknown devices and timeouts from anybody", () => {
    const { room } = setupRoom(false);
    room.onMessage("stranger", { t: "intent", intent: { type: "START" } });
    expect(room.state!.phase).toBe("draw");
    room.onMessage("a", { t: "intent", intent: { type: "START" } });
    room.onMessage("b", { t: "intent", intent: { type: "START" } });
    expect(room.state!.phase).toBe("intro");
    room.onMessage("a", { t: "intent", intent: { type: "TIMEOUT", timerId: 1 } });
    expect(room.state!.phase).toBe("intro");
    room.dispose();
  });

  it("arbitrates buzzes by corrected time inside the window", () => {
    vi.useFakeTimers();
    const { room } = setupRoom(false);
    const applied: unknown[] = [];
    room.apply = (i) => applied.push(i);
    room.onMessage("a", { t: "buzz", at: 1000 });
    room.onMessage("b", { t: "buzz", at: 950 }); // arrived later but pressed earlier
    vi.advanceTimersByTime(300);
    expect(applied).toEqual([{ type: "BUZZ", player: 1 }]);
    vi.useRealTimers();
    room.dispose();
  });

  it("drops the phones that stop sending heartbeats", () => {
    let t = 0;
    const room = new RoomCore(makeCtx(makePacks()), () => undefined, () => t);
    room.onMessage("a", { t: "hello", role: "p1", rev: 0 });
    expect(room.roster().p1).toBe(true);
    t = 20_000;
    room.sweep();
    expect(room.roster().p1).toBe(false);
  });

  it("answers a stale heartbeat with the current view", () => {
    const { room, sent } = setupRoom(false);
    const before = sent.length;
    room.onMessage("a", { t: "hello", role: "p1", rev: room.rev });
    expect(sent.length).toBe(before);
    room.onMessage("a", { t: "hello", role: "p1", rev: room.rev - 1 });
    expect(sent.length).toBe(before + 1);
    room.dispose();
  });

  describe("timer controls of the host", () => {
    const started = (withHost = true) => {
      vi.useFakeTimers();
      const r = setupRoom(withHost);
      r.room.start(r.room.state!); // re-arm the timers under fake time
      for (const type of ["START", "BEGIN_GAME"] as const) for (const id of withHost ? ["h"] : ["a", "b"]) r.room.onMessage(id, { t: "intent", intent: { type } });
      return r;
    };
    const id = (r: ReturnType<typeof setupRoom>) => r.room.state!.timer?.id ?? -1; // -1: the countdown ended (answer revealed)

    it("pause stops the countdown, resume continues from where it was", () => {
      const r = started();
      const ms = r.room.state!.timer!.ms;
      vi.advanceTimersByTime(5000);
      r.room.onMessage("h", { t: "timer", op: "pause" });
      expect(r.room.pausedLeft).toBe(ms - 5000);
      const t0 = id(r);
      vi.advanceTimersByTime(ms * 2);
      expect(id(r)).toBe(t0); // no timeout while paused
      expect(r.last("pub").pausedLeft).toBe(ms - 5000);
      r.room.onMessage("h", { t: "timer", op: "resume" });
      expect(r.room.pausedLeft).toBeNull();
      vi.advanceTimersByTime(ms - 5001);
      expect(id(r)).toBe(t0);
      vi.advanceTimersByTime(2);
      expect(id(r)).not.toBe(t0); // the question timed out
      r.room.dispose();
      vi.useRealTimers();
    });

    it("+10 and -10 move the remaining time, and a countdown cut to zero ends at once", () => {
      const r = started();
      const ms = r.room.state!.timer!.ms;
      r.room.onMessage("h", { t: "timer", op: "add", ms: 10_000 });
      expect(r.room.timeLeft()).toBe(ms + 10_000);
      r.room.onMessage("h", { t: "timer", op: "add", ms: -10_000 });
      expect(r.room.timeLeft()).toBe(ms);
      vi.advanceTimersByTime(ms - 1000);
      const t0 = id(r);
      r.room.onMessage("h", { t: "timer", op: "add", ms: 10_000 });
      vi.advanceTimersByTime(9000);
      expect(id(r)).toBe(t0); // the extra time was granted
      r.room.onMessage("h", { t: "timer", op: "add", ms: -60_000 });
      vi.advanceTimersByTime(1);
      expect(id(r)).not.toBe(t0); // shortened below zero: time is up
      r.room.dispose();
      vi.useRealTimers();
    });

    it("adding time while paused keeps it paused", () => {
      const r = started();
      r.room.onMessage("h", { t: "timer", op: "pause" });
      const before = r.room.pausedLeft!;
      r.room.onMessage("h", { t: "timer", op: "add", ms: 10_000 });
      expect(r.room.pausedLeft).toBe(before + 10_000);
      r.room.onMessage("h", { t: "timer", op: "add", ms: -999_000 });
      expect(r.room.pausedLeft).toBe(0);
      r.room.dispose();
      vi.useRealTimers();
    });

    it("only the host can touch the timer", () => {
      const r = started();
      r.room.onMessage("a", { t: "timer", op: "pause" });
      r.room.onMessage("stranger", { t: "timer", op: "pause" });
      expect(r.room.pausedLeft).toBeNull();
      r.room.dispose();
      vi.useRealTimers();
    });

    it("only the host can end the match, and everybody gets the empty view", () => {
      const r = started();
      r.room.onMessage("a", { t: "end" });
      expect(r.room.state).not.toBeNull();
      r.room.onMessage("h", { t: "end" });
      expect(r.room.state).toBeNull();
      expect(r.last("pub").state).toBeNull();
      expect(r.room.timeLeft()).toBeNull();
      r.room.dispose();
      vi.useRealTimers();
    });

    it("a new question starts a fresh timer even if the previous one was paused", () => {
      const r = started();
      r.room.onMessage("h", { t: "timer", op: "pause" });
      r.room.onMessage("h", { t: "intent", intent: { type: "ANSWER", payload: { choice: 0 } } });
      expect(r.room.pausedLeft).toBeNull();
      r.room.dispose();
      vi.useRealTimers();
    });
  });

  describe("grace period and timer off", () => {
    const withGames = (games: ("tiro_secco" | "decina" | "mercato")[], timer?: boolean) => {
      const packs = makePacks();
      const sent: { ch: Channel; msg: DownMsg }[] = [];
      const room = new RoomCore(makeCtx(packs), (ch, msg) => sent.push({ ch, msg }));
      room.onMessage("a", { t: "hello", role: "p1", rev: 0 });
      room.onMessage("b", { t: "hello", role: "p2", rev: 0 });
      const r = createMatch({ judging: "auto", players: ["A", "B"], yearFrom: null, seed: 3, forcedGames: games, rounds: 3, ...(timer === false ? { timer: false } : {}) }, packs);
      if (!r.ok) throw new Error(r.reason);
      room.start(r.state);
      for (const type of ["START", "BEGIN_GAME"] as const) for (const id of ["a", "b"]) room.onMessage(id, { t: "intent", intent: { type } });
      const last = () => [...sent].reverse().find((x) => x.ch === "pub" && x.msg.t === "view")!.msg as Extract<DownMsg, { t: "view" }>;
      return { room, last };
    };

    it("when a typed answer runs out of time the Screen starts a ten-second grace countdown and tells the phones", () => {
      vi.useFakeTimers();
      const { room, last } = withGames(["decina"]);
      const ms = room.state!.timer!.ms;
      const turn = room.state!.game!.turn as 0 | 1;
      vi.advanceTimersByTime(ms + 1);
      expect(room.state!.timer).toMatchObject({ grace: true, ms: 10_000 });
      expect(room.state!.game!.stage).toBe("ask");
      expect(last().state!.timer).toMatchObject({ grace: true });
      expect(last().timerMs).toBe(10_000);
      // the answer typed during the grace period still counts
      room.onMessage(turn === 0 ? "a" : "b", { t: "intent", intent: { type: "ANSWER", payload: { text: "Mario Abete" } } });
      expect(room.state!.scores[turn]).toBe(2);
      room.dispose();
      vi.useRealTimers();
    });

    it("the grace period ends by itself after ten seconds", () => {
      vi.useFakeTimers();
      const { room } = withGames(["decina"]);
      const turn = room.state!.game!.turn as 0 | 1;
      vi.advanceTimersByTime(room.state!.timer!.ms + 9_990);
      expect(room.state!.game!.errors[turn]).toBe(0);
      vi.advanceTimersByTime(20);
      expect(room.state!.game!.errors[turn]).toBe(1);
      room.dispose();
      vi.useRealTimers();
    });

    it("timer off: no countdown is armed, the controllers ask for the clues and may pass", () => {
      vi.useFakeTimers();
      const { room } = withGames(["mercato"], false);
      vi.advanceTimersByTime(2_100); // "PRONTI…"
      expect(room.state!.game!.revealed).toBe(1);
      vi.advanceTimersByTime(120_000);
      expect(room.state!.game!.revealed).toBe(1); // nothing happens by itself
      expect(room.state!.timer).toBeNull();
      room.onMessage("b", { t: "intent", intent: { type: "REVEAL_CLUE" } });
      expect(room.state!.game!.revealed).toBe(1); // one phone is not enough (SPEC §12.8)
      room.onMessage("a", { t: "intent", intent: { type: "REVEAL_CLUE" } });
      expect(room.state!.game!.revealed).toBe(2);
      room.onMessage("a", { t: "buzz", at: Date.now() });
      vi.advanceTimersByTime(300);
      expect(room.state!.game!.buzzer).toBe(0);
      room.onMessage("b", { t: "intent", intent: { type: "SKIP" } }); // not his answer to give up
      expect(room.state!.game!.buzzer).toBe(0);
      room.onMessage("a", { t: "intent", intent: { type: "SKIP" } });
      expect(room.state!.game!.out[0]).toBe(true);
      room.dispose();
      vi.useRealTimers();
    });

    it("timer on: a controller cannot uncover clues by hand", () => {
      vi.useFakeTimers();
      const { room } = withGames(["mercato"]);
      vi.advanceTimersByTime(2_100);
      room.onMessage("b", { t: "intent", intent: { type: "REVEAL_CLUE" } });
      expect(room.state!.game!.revealed).toBe(1);
      room.dispose();
      vi.useRealTimers();
    });
  });

  describe("consensus of the two controllers (SPEC §12.8)", () => {
    const pads = (timer?: boolean) => {
      const packs = makePacks();
      const sent: { ch: Channel; msg: DownMsg }[] = [];
      const room = new RoomCore(makeCtx(packs), (ch, msg) => sent.push({ ch, msg }));
      room.onMessage("a", { t: "hello", role: "p1", rev: 0 });
      room.onMessage("b", { t: "hello", role: "p2", rev: 0 });
      const r = createMatch({ judging: "auto", players: ["A", "B"], yearFrom: null, seed: 3, forcedGames: ["mercato"], rounds: 3, ...(timer === false ? { timer: false } : {}) }, packs);
      if (!r.ok) throw new Error(r.reason);
      room.start(r.state);
      const last = () => [...sent].reverse().find((x) => x.ch === "pub" && x.msg.t === "view")!.msg as Extract<DownMsg, { t: "view" }>;
      return { room, last };
    };
    const say = (room: RoomCore, id: string, type: "START" | "BEGIN_GAME" | "NEXT" | "REVEAL_CLUE") => room.onMessage(id, { t: "intent", intent: { type } });

    it("SI PARTE, VIA and AVANTI need both phones: the first press only shows 1/2", () => {
      const { room, last } = pads();
      say(room, "a", "START");
      expect(room.state!.phase).toBe("draw");
      expect(last().votes).toMatchObject({ action: "next", who: [true, false], need: [true, true] });
      say(room, "a", "START"); // pressing twice does not count twice
      expect(room.state!.phase).toBe("draw");
      say(room, "b", "START");
      expect(room.state!.phase).toBe("intro");
      expect(last().votes).toBeNull();
      room.dispose();
    });

    it("timer off: PROSSIMO INDIZIO comes out only when both players asked for it", () => {
      vi.useFakeTimers();
      const { room, last } = pads(false);
      for (const type of ["START", "BEGIN_GAME"] as const) for (const id of ["a", "b"]) say(room, id, type);
      vi.advanceTimersByTime(2_100); // "PRONTI…"
      expect(room.state!.game!.revealed).toBe(1);
      say(room, "a", "REVEAL_CLUE");
      expect(room.state!.game!.revealed).toBe(1);
      expect(last().votes).toMatchObject({ action: "clue", who: [true, false] });
      expect(last().state!.game!.revealed).toBe(1);
      say(room, "b", "REVEAL_CLUE");
      expect(room.state!.game!.revealed).toBe(2);
      expect(last().votes).toBeNull();
      room.dispose();
      vi.useRealTimers();
    });

    it("a vote is dropped when the game moves on by itself (a buzz), and a player who is out has no say", () => {
      vi.useFakeTimers();
      const { room, last } = pads(false);
      for (const type of ["START", "BEGIN_GAME"] as const) for (const id of ["a", "b"]) say(room, id, type);
      vi.advanceTimersByTime(2_100);
      say(room, "a", "REVEAL_CLUE");
      room.onMessage("b", { t: "buzz", at: Date.now() });
      vi.advanceTimersByTime(300);
      expect(room.state!.game!.buzzer).toBe(1);
      expect(room.votes).toBeNull(); // the half-cast vote does not survive the buzz
      room.onMessage("b", { t: "intent", intent: { type: "ANSWER", payload: { text: "Mario Fantasma" } } });
      expect(room.state!.game!.out[1]).toBe(true);
      // player 2 is out of this profile: player 1 alone decides the next clue
      say(room, "a", "REVEAL_CLUE");
      expect(room.state!.game!.revealed).toBe(2);
      expect(last().votes).toBeNull();
      room.dispose();
      vi.useRealTimers();
    });

    it("a phone that leaves does not block the other one", () => {
      const { room } = pads();
      say(room, "a", "START");
      room.onMessage("b", { t: "bye" });
      expect(room.state!.phase).toBe("intro");
      room.dispose();
    });

    it("with both phones connected the Screen cannot skip on its own; without phones it can", () => {
      const { room } = pads();
      room.intent("screen", { type: "START" });
      expect(room.state!.phase).toBe("draw");
      room.onMessage("a", { t: "bye" });
      room.onMessage("b", { t: "bye" });
      room.intent("screen", { type: "START" });
      expect(room.state!.phase).toBe("intro");
      room.dispose();
    });
  });

  describe("lobby with up to four phones and teams (v21, SPEC §3.10)", () => {
    const blank = () => new RoomCore(makeCtx(makePacks()), () => undefined);
    it("seats at most two phones per side, with their names and avatars", () => {
      const room = blank();
      ["a", "b", "c", "d", "e"].forEach((id, k) => room.onMessage(id, { t: "hello", role: "pad", rev: 0, pid: `pid-${id}`, name: ` Anna${k} `, avatar: "a1100000300300a0a502" }));
      room.onMessage("a", { t: "seat", side: 0 });
      room.onMessage("b", { t: "seat", side: 0 });
      room.onMessage("c", { t: "seat", side: 0 }); // full
      room.onMessage("d", { t: "seat", side: 1 });
      const m = room.roster().members!;
      expect(m.filter((x) => x.side === 0).map((x) => x.pid)).toEqual(["pid-a", "pid-b"]);
      expect(m.filter((x) => x.side === 1).map((x) => x.pid)).toEqual(["pid-d"]);
      expect(m.find((x) => x.pid === "pid-c")!.side).toBeNull();
      expect(m[0]!.name).toBe("Anna0");
      expect(m[0]!.avatar).toBeNull(); // not a valid avatar code: dropped
      expect(room.roster()).toMatchObject({ p1: true, p2: true });
      room.dispose();
    });

    it("keeps the seat of a phone that reloads (same pid, new transport id), and no seat change during a match", () => {
      const packs = makePacks();
      const room = new RoomCore(makeCtx(packs), () => undefined);
      room.onMessage("a", { t: "hello", role: "pad", rev: 0, pid: "P1" });
      room.onMessage("a", { t: "seat", side: 1 });
      room.onMessage("a2", { t: "hello", role: "p2", rev: 0, pid: "P1" });
      expect(room.roster().members).toEqual([{ pid: "P1", name: "", avatar: null, side: 1 }]);
      room.onMessage("x", { t: "hello", role: "p1", rev: 0, pid: "X" });
      const r = createMatch({ judging: "auto", players: ["A", "B"], yearFrom: null, seed: 3, forcedGames: ["tiro_secco", "maglia", "formazione", "mercato", "decina"] }, packs);
      if (!r.ok) throw new Error(r.reason);
      room.start(r.state);
      room.onMessage("a2", { t: "seat", side: 0 });
      expect(room.roster().members!.find((x) => x.pid === "P1")!.side).toBe(1);
      room.dispose();
    });

    it("in a team, only the teammate who buzzed answers; the other side's phones never can", () => {
      vi.useFakeTimers();
      const packs = makePacks();
      const room = new RoomCore(makeCtx(packs), () => undefined);
      room.onMessage("a", { t: "hello", role: "p1", rev: 0, pid: "A" });
      room.onMessage("c", { t: "hello", role: "p1", rev: 0, pid: "C" });
      room.onMessage("b", { t: "hello", role: "p2", rev: 0, pid: "B" });
      const r = createMatch({ judging: "auto", players: ["A + C", "B"], yearFrom: null, seed: 3, forcedGames: ["mercato", "tiro_secco", "maglia", "formazione", "decina"] }, packs);
      if (!r.ok) throw new Error(r.reason);
      room.start(r.state);
      room.apply({ type: "START" });
      room.apply({ type: "BEGIN_GAME" });
      if (room.state!.game!.stage === "ready") room.apply({ type: "TIMEOUT", timerId: room.state!.timer!.id });
      expect(room.state!.game!.stage).toBe("clues");
      room.onMessage("c", { t: "buzz", at: 1 });
      vi.advanceTimersByTime(300);
      expect(room.state!.game!.buzzer).toBe(0);
      room.onMessage("a", { t: "intent", intent: { type: "ANSWER", payload: { text: "Nessuno" } } });
      room.onMessage("b", { t: "intent", intent: { type: "ANSWER", payload: { text: "Nessuno" } } });
      expect(room.state!.game!.stage).toBe("answering");
      expect(room.state!.game!.last).toBeNull();
      room.onMessage("c", { t: "intent", intent: { type: "ANSWER", payload: { text: "Nessuno" } } });
      expect(room.state!.game!.last).toMatchObject({ player: 0, ok: false, said: "Nessuno" });
      vi.useRealTimers();
      room.dispose();
    });

    it("accepts the host role only on the Regia's own channel (its key)", () => {
      const room = blank();
      room.onMessage("h", { t: "hello", role: "host", rev: 0 }, false);
      expect(room.roster().host).toBe(false);
      room.onMessage("h", { t: "hello", role: "host", rev: 0 }, true);
      expect(room.roster().host).toBe(true);
      // somebody with the room code forging the Regia's id on the shared channel is ignored
      room.onMessage("h", { t: "end" }, false);
      room.onMessage("h", { t: "bye" }, false);
      expect(room.roster().host).toBe(true);
      room.dispose();
    });
  });

  it("creates readable room codes", () => {
    const code = roomCode(() => 0.5);
    expect(code).toMatch(/^[A-HJ-NP-Z]{5}$/);
    expect(isRoomCode(code)).toBe(true);
    expect(isRoomCode("ABIOX")).toBe(false);
  });
});

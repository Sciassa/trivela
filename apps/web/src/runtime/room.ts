import { useEffect, useMemo, useRef, useState } from "react";
import type { EngineCtx, Intent, MatchState } from "@trivela/engine";
import { playEvents } from "./useMatch";
import type { TimerClock } from "../components/ui";
import { openRoom, relayParam, type RoomLink } from "./transport";
import { rememberSeen, seenIds } from "./packs";
import { mainSeat } from "./account";
import { RoomCore, roomCode, SEEN_FROM_PHONE, type ClientRole, type DownMsg, type Member, type Roster, type UpMsg, type Votes } from "./roomCore";
import type { PlayerIdx } from "@trivela/protocol";

export type { ClientRole, Member, Roster };

const NOBODY: Roster = { host: false, p1: false, p2: false };

/** Link opened by the phones; it keeps the relay override, if any. The Regia's link carries its own key (`k`). */
export function joinUrl(code: string, role: ClientRole, hostKey = ""): string {
  const relay = relayParam();
  return `${location.origin}${location.pathname}${relay ? `?relay=${encodeURIComponent(relay)}` : ""}#/join/${code}?r=${role}${role === "host" && hostKey ? `&k=${hostKey}` : ""}`;
}

const randomKey = () => {
  const a = new Uint8Array(9);
  globalThis.crypto?.getRandomValues?.(a);
  const k = Array.from(a, (x) => x.toString(36).padStart(2, "0")).join("").slice(0, 16);
  return /^[0-9a-z]{8,}$/.test(k) && !/^0+$/.test(k) ? k : Math.random().toString(36).slice(2, 14);
};

function savedRoom(): { code: string; hostKey: string } {
  try {
    const old = sessionStorage.getItem("trivela.room");
    const key = sessionStorage.getItem("trivela.roomKey");
    if (old && key) return { code: old, hostKey: key };
    const room = { code: old ?? roomCode(), hostKey: randomKey() };
    sessionStorage.setItem("trivela.room", room.code);
    sessionStorage.setItem("trivela.roomKey", room.hostKey);
    return room;
  } catch {
    return { code: roomCode(), hostKey: randomKey() };
  }
}

/** The same phone across reloads (its seat in the lobby survives): a random id kept on the device. */
export function devicePid(): string {
  try {
    let p = localStorage.getItem("trivela.pid");
    if (!p) {
      p = randomKey();
      localStorage.setItem("trivela.pid", p);
    }
    return p;
  } catch {
    return randomKey();
  }
}

/**
 * The Screen device hosts the room: it runs the engine and is the only one
 * holding questions and solutions. Phones connect through the relay.
 */
export function useHostedRoom(ctx: EngineCtx, { remote = false }: { remote?: boolean } = {}) {
  const { code, hostKey } = useMemo(savedRoom, []);
  const [connected, setConnected] = useState(false);
  const [, setTick] = useState(0);
  const core = useRef<RoomCore | null>(null);

  useEffect(() => {
    let link: RoomLink | null = null;
    const room = new RoomCore(ctx, (ch, msg) => link?.send(typeof ch === "string" ? ch : `to/${ch.to}`, msg));
    // at a distance (v23) this device only referees: it plays through its own player view, which makes the sounds
    room.remote = remote;
    // the Regia talks on its own channel, with its own key: only there the host role is accepted (SPEC §12.1)
    link = openRoom(code, (channel, from, msg) => (channel === "up" || channel === "up-h") && room.onMessage(from, msg as UpMsg, channel === "up-h"), setConnected, hostKey);
    link.listen("up");
    link.listen("up-h");
    core.current = room;
    let lastRev = -1;
    room.onChange = () => {
      if (!remote && room.state && room.rev !== lastRev) playEvents(room.state.events);
      lastRev = room.rev;
      setTick((t) => t + 1);
    };
    const sweep = window.setInterval(() => room.sweep(), 3000);
    return () => {
      window.clearInterval(sweep);
      room.dispose();
      link?.close();
      core.current = null;
    };
  }, [code, ctx, hostKey, remote]);

  const room = core.current;
  // one object per change, not per render: every timer on the Screen re-rendered at each broadcast
  const timerMs = room?.timerMs ?? null;
  const pausedLeft = room?.pausedLeft ?? null;
  const timer = useMemo<TimerClock>(() => ({ ms: timerMs, pausedLeft }), [timerMs, pausedLeft]);
  return {
    code,
    hostKey,
    connected,
    state: room?.state ?? null,
    roster: room?.roster() ?? NOBODY,
    votes: room?.votes ?? null,
    timerStart: room?.timerStart ?? 0,
    timer,
    judging: () => core.current?.judging() ?? "auto",
    dispatch: (intent: Intent) => core.current?.intent("screen", intent),
    start: (state: MatchState | null, matchCtx?: EngineCtx) => core.current?.start(state, matchCtx),
    /** What the phones in the room have already played (SPEC §5.3, v18). */
    peerSeen: () => [...(core.current?.peerSeen ?? [])],
  };
}

/** What a phone tells the Screen about its owner (v21): a name and an avatar code. */
export interface PadProfile {
  name: string;
  avatar: string;
  /** The username of the account logged in on this phone (v23: team statistics). */
  account?: string;
}

/**
 * Phone side (Regia or controller): renders the views sent by the Screen. A controller may join without a team
 * (`role` "pad") and choose it in the lobby (`seat`); its profile travels with every hello.
 */
export function useRoom(role: ClientRole, code: string, opts: { hostKey?: string; profile?: PadProfile | null } = {}) {
  const hostKey = opts.hostKey ?? "";
  const pid = useMemo(devicePid, []);
  const roleRef = useRef<ClientRole>(role);
  const profileRef = useRef<PadProfile | null>(opts.profile ?? null);
  profileRef.current = opts.profile ?? null;
  const [usedIds, setUsedIds] = useState<string[]>([]);
  const [state, setState] = useState<MatchState | null>(null);
  /** Revision of the last view: the same view may arrive twice (two relays), its events must count once. */
  const [viewRev, setViewRev] = useState(0);
  const [roster, setRoster] = useState<Roster>(NOBODY);
  const [votes, setVotes] = useState<Votes | null>(null);
  const [connected, setConnected] = useState(false);
  const [live, setLive] = useState(false);
  const [timerStart, setTimerStart] = useState(Date.now());
  const [timer, setTimer] = useState<TimerClock>({ ms: null, pausedLeft: null });
  const link = useRef<RoomLink | null>(null);
  const upRef = useRef("up");
  const helloRef = useRef<(() => void) | null>(null);
  const offset = useRef(0);

  useEffect(() => {
    let rev = 0;
    let lastHeard = 0;
    const samples: number[] = [];
    const l = openRoom(
      code,
      (_channel, _from, raw) => {
        const m = raw as DownMsg;
        lastHeard = Date.now();
        setLive(true);
        if (m.t === "pong") {
          const now = Date.now();
          samples.push(m.s - (m.c + (now - m.c) / 2));
          offset.current = samples.slice(-9).sort((a, b) => a - b)[Math.floor(Math.min(samples.length, 9) / 2)]!;
          if (m.rev !== rev) hello();
        } else if (m.t === "used") {
          rememberSeen(m.ids); // this phone's owner has now played these questions too
          setUsedIds(m.ids);
        } else if (m.t === "view") {
          if (m.rev < rev && m.rev > rev - 1000) return; // late duplicate from another relay
          rev = m.rev;
          setState(m.state);
          setViewRev(m.rev);
          setRoster(m.roster);
          // the seat the Screen gave this phone (a full team sends it back to the lobby)
          const mine = m.roster.members?.find((x) => x.pid === pid);
          if (mine && roleRef.current !== "host") roleRef.current = mine.side === 0 ? "p1" : mine.side === 1 ? "p2" : "pad";
          setVotes(m.votes ?? null);
          setTimerStart(samples.length ? m.timerStart - offset.current : Date.now() - (m.now - m.timerStart));
          setTimer({ ms: m.timerMs, pausedLeft: m.pausedLeft });
        }
      },
      (ok) => {
        setConnected(ok);
        if (ok) {
          hello();
          // what this phone's owner has already played: the Screen leaves it out of the next match (v18)
          window.setTimeout(() => l.send(role === "host" ? "up-h" : "up", { t: "seen", ids: [...new Set([...(mainSeat()?.profile.seen ?? []), ...seenIds()])].slice(-SEEN_FROM_PHONE) } satisfies UpMsg), 400);
          for (let i = 0; i < 5; i++) window.setTimeout(ping, 150 + i * 250);
        }
      },
      hostKey,
    );
    link.current = l;
    upRef.current = role === "host" ? "up-h" : "up";
    const up = role === "host" ? "up-h" : "up";
    const hello = () => {
      const p = profileRef.current;
      l.send(up, { t: "hello", role: roleRef.current, rev, pid, ...(p ? { name: p.name, avatar: p.avatar, ...(p.account ? { account: p.account } : {}) } : {}) } satisfies UpMsg);
    };
    helloRef.current = hello;
    const ping = () => l.send(up, { t: "ping", c: Date.now() } satisfies UpMsg);
    l.listen(role === "host" ? "host" : "pub");
    l.listen(`to/${l.id}`);
    const beat = window.setInterval(() => {
      hello();
      ping();
      if (Date.now() - lastHeard > 9000) setLive(false);
    }, 3000);
    const bye = () => l.send(up, { t: "bye" } satisfies UpMsg);
    window.addEventListener("pagehide", bye);
    return () => {
      window.clearInterval(beat);
      window.removeEventListener("pagehide", bye);
      bye();
      window.setTimeout(() => l.close(), 200);
      link.current = null;
    };
  }, [role, code, hostKey, pid]);
  // a new name or avatar: tell the Screen at once
  const profileKey = opts.profile ? `${opts.profile.name}|${opts.profile.avatar}|${opts.profile.account ?? ""}` : "";
  useEffect(() => {
    helloRef.current?.();
  }, [profileKey]);
  const send = (msg: UpMsg) => link.current?.send(upRef.current, msg);
  const mySide: PlayerIdx | null = (() => {
    const m = roster.members?.find((x) => x.pid === pid);
    if (m) return m.side;
    return role === "p1" ? 0 : role === "p2" ? 1 : null;
  })();

  return {
    pid,
    /** The side this phone plays for, as the Screen sees it (null: not seated, or the Regia). */
    mySide,
    /** The ids of the questions of the match being played (for the account's memory). */
    usedIds,
    /** Lobby only: the colours and the team name of this phone's side (v23). */
    style: (st: { colors?: [string, string]; name?: string }) => send({ t: "style", ...st }),
    /** Lobby only: sit on a side (null: stand up). */
    seat: (side: PlayerIdx | null) => {
      roleRef.current = side === 0 ? "p1" : side === 1 ? "p2" : "pad";
      send({ t: "seat", side });
    },
    state,
    viewRev,
    roster,
    votes,
    code,
    connected,
    live,
    timerStart,
    timer,
    /** Host only: end the match for everybody. */
    endMatch: () => send({ t: "end" }),
    /** Host only: pause or resume the countdown, or move it by `ms`. */
    timerOp: (op: "pause" | "resume" | "add", ms?: number) => send({ t: "timer", op, ms }),
    dispatch: (intent: Intent) => send({ t: "intent", intent }),
    buzz: () => send({ t: "buzz", at: Date.now() + offset.current }),
  };
}

export type RoomClient = ReturnType<typeof useRoom>;

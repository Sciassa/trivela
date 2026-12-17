import { createContext, memo, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore, type CSSProperties, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { suggest, type MatchIndex } from "@trivela/matcher";
import type { PlayerIdx, SourceRef } from "@trivela/protocol";
import type { MatchState } from "@trivela/engine";
import { audio } from "@trivela/audio";
import { GAME_SHORT } from "../rules";
import { GAME_COLORS, GameIcon, Sprite } from "./sprites";
import { Backdrop } from "./scenery";
import { moodOf, sideMembers, TeamAvatars } from "./Avatar";
import type { Votes } from "../runtime/roomCore";
import { HAPTIC, vibrate } from "../runtime/haptics";
import { useReducedMotion } from "../runtime/motion";
import { fitPlan } from "./fitline";

/* ------------------------------------------------------------ contexts */

/** True inside the scaled stage (text inputs open the typing bar on touch devices). */
const StageCtx = createContext(false);
/** A narrow board (a match on a phone held upright, a phone used as a controller): lists become rows of squares. */
export const CompactCtx = createContext(false);
export const useCompact = () => useContext(CompactCtx);

/**
 * The host can pause the countdown or move it: `ms` is the effective duration of the running timer (null: the
 * nominal one), `pausedLeft` the time still to go while it is paused.
 */
export interface TimerClock {
  ms: number | null;
  pausedLeft: number | null;
}
export const TimerClockCtx = createContext<TimerClock>({ ms: null, pausedLeft: null });

export interface PlayMode {
  /** Screen of a room with phones connected: inputs live on the phones. */
  readonly: boolean;
  /** This device may press AVANTI / VIA. */
  flow: boolean;
  /** Controller layout (phone of a player). */
  pad: boolean;
  /**
   * A player's own device in a match at a distance (v23, SPEC §12.13): the side it plays for. The board is the
   * Screen's, the controls are only those of this side (its buzzer, its answers when it is on turn).
   */
  side?: PlayerIdx;
  /** At a distance: this device may answer the buzz of its side (in a team, only who pressed). */
  answerer?: boolean;
}
export const PlayCtx = createContext<PlayMode>({ readonly: false, flow: true, pad: false });

/**
 * Screen of a room with two controllers and no Regia (SPEC §12.8): the game moves on when both phones agree, and the
 * Screen shows who has already pressed. null everywhere else.
 */
/**
 * The verdict on the last answer (SPEC §10.4): a phone held sideways shows only the keys and the typing line, so
 * the keyboard itself must say whether the name just sent was right or wrong.
 */
export interface Verdict {
  ok: boolean;
  /** Counter, a new one for each verdict. */
  id: number;
  /** What was sent, when it was typed on this device. */
  said: string | null;
}
export const VerdictCtx = createContext<Verdict | null>(null);

/** The text sent by the last answer box of this device, to be named in the verdict. */
let lastSent: { text: string; at: number } | null = null;
let verdictSeq = 0;

type MatchEvents = MatchState["events"];

/** Right or wrong in a batch of match events (only those of `player`, when given). */
export function verdictOf(events: MatchEvents | undefined, player?: PlayerIdx): boolean | null {
  const mine = (events ?? []).filter((e) => player === undefined || !("player" in e) || e.player === player);
  // a name found in La Formazione or L'Asta is announced by a notice (the name, no player)
  if (mine.some((e) => e.type === "correct" || e.type === "goal" || e.type === "notice")) return true;
  if (mine.some((e) => e.type === "wrong" || e.type === "miss")) return false;
  return null;
}

/**
 * The verdict to show for 1.6 seconds after each judged answer. `stamp` (the room revision on a phone) makes a view
 * received twice count once.
 */
export function useVerdict(events: MatchEvents | undefined, player?: PlayerIdx, stamp?: number): Verdict | null {
  const [v, setV] = useState<Verdict | null>(null);
  const last = useRef<unknown>(null);
  useEffect(() => {
    const key = stamp ?? events;
    if (key === last.current) return;
    last.current = key;
    const ok = verdictOf(events, player);
    if (ok === null) return;
    const said = lastSent && Date.now() - lastSent.at < 15_000 ? lastSent.text : null;
    lastSent = null;
    // the phone buzzes right or wrong for an answer typed on it (v28: here, not in the keyboard, which may already be
    // closed when the verdict comes, the turn having passed)
    if (said !== null && isCoarse()) vibrate(ok ? HAPTIC.right : HAPTIC.wrong);
    setV({ ok, id: ++verdictSeq, said });
    const t = window.setTimeout(() => setV(null), 1600);
    return () => window.clearTimeout(t);
  }, [events, player, stamp]);
  return v;
}

/** The verdict strip of the game keyboard: green with a tick, red with a cross. */
function VerdictStrip({ v }: { v: Verdict }) {
  return (
    <div key={v.id} className={`vk-verdict ${v.ok ? "ok" : "ko"}`} role="status" aria-live="assertive">
      {v.ok ? "✓ GIUSTO" : "✗ SBAGLIATO"}
      {v.said && <span className="said">«{v.said}»</span>}
    </div>
  );
}

export const VotesCtx = createContext<{ votes: Votes | null; players: [string, string] } | null>(null);

/** «AVANTI» or «PROSSIMO INDIZIO» on the Screen: a green check for each player who has pressed it on the phone. */
export function VoteBadge({ action }: { action: Votes["action"] }) {
  const ctx = useContext(VotesCtx);
  if (!ctx) return null;
  const v = ctx.votes?.action === action ? ctx.votes : null;
  const done = v ? v.who.filter(Boolean).length : 0;
  const need = v ? v.need.filter(Boolean).length : 2;
  return (
    <span className={`vote-badge ${v ? "live" : ""}`} data-votes={done} role="status">
      <span className="vote-what">{action === "clue" ? "PROSSIMO INDIZIO" : "AVANTI"} DAI TELEFONI</span>
      {([0, 1] as const)
        .filter((p) => !v || v.need[p])
        .map((p) => (
          <span key={p} className={`vote-who ${p === 0 ? "c-p1" : "c-p2"} ${v?.who[p] ? "on" : ""}`}>
            <i aria-hidden>{v?.who[p] ? "✓" : "·"}</i>
            {ctx.players[p]}
          </span>
        ))}
      <span className="vote-count">
        {done}/{need}
      </span>
    </span>
  );
}
export const usePlay = () => useContext(PlayCtx);

/* ------------------------------------------------------------ Stage */

const BASE_W = 1600;
const BASE_H = 900;

/**
 * The stage always fills the viewport: a virtual canvas of at least 1600×900
 * (smaller on phones, so that text and buttons stay big) scaled to the device.
 */
/** Width of the upright canvas: the menus are read like a page, the matches need room for a board (SPEC §12.11, v20). */
// v27: a match upright is laid out on 640 units (was 720): on a 393 px iPhone the text is ~12% larger
const PORTRAIT_W = { menu: 560, match: 640 };

function stageMetrics(vw = window.innerWidth, vh = window.innerHeight, portraitOk: false | "menu" | "match" = false) {
  // held upright (SPEC §12.10, §12.11): a canvas a few hundred units wide, taller than the screen is wide
  if (portraitOk && vh > vw) {
    const base = PORTRAIT_W[portraitOk];
    const scale = Math.min(1.25, Math.max(0.45, vw / base));
    return { scale, w: Math.ceil(vw / scale), h: Math.ceil(vh / scale), portrait: true };
  }
  // a phone held sideways (v20): a little larger than before (0.66 instead of 0.6), the layouts below are compacted
  const scale = Math.max(Math.min(vw / BASE_W, vh / BASE_H), Math.min(0.66, vh / 590, vw / 1100));
  return { scale, w: Math.ceil(vw / scale), h: Math.ceil(vh / scale), portrait: false };
}

const PHONE_PORTRAIT = "(orientation: portrait) and (max-width: 700px)";

/**
 * Screens that fill the window (the stage, the phone controllers) never scroll the document. On iPhone the page could
 * stay scrolled up (after the focus of a field, the keyboard of the system, a rotation): the content moved up, an empty
 * band appeared at the bottom and the taps landed a row above the key that was touched. Any scroll is undone at once.
 */
export function useLockedDocument(on = true) {
  useEffect(() => {
    if (!on) return;
    const root = document.documentElement;
    root.classList.add("doc-locked");
    const back = () => {
      if (window.scrollX || window.scrollY) window.scrollTo(0, 0);
    };
    back();
    window.addEventListener("scroll", back, { passive: true });
    window.visualViewport?.addEventListener("resize", back);
    window.addEventListener("orientationchange", back);
    return () => {
      root.classList.remove("doc-locked");
      window.removeEventListener("scroll", back);
      window.visualViewport?.removeEventListener("resize", back);
      window.removeEventListener("orientationchange", back);
    };
  }, [on]);
}

/**
 * `portrait`: the screen also works with the phone held upright (start screen, menu); without it a phone held upright
 * shows the «rotate» notice (the matches on a single screen).
 */
export function Stage({ children, variant = "dusk", portrait = false }: { children: ReactNode; variant?: "dusk" | "sunset"; portrait?: boolean | "match" }) {
  const mode = portrait === true ? "menu" : portrait === "match" ? "match" : false;
  const wrap = useRef<HTMLDivElement>(null);
  useLockedDocument();
  const [m, setM] = useState(() => stageMetrics(undefined, undefined, mode));
  useLayoutEffect(() => {
    const el = wrap.current!;
    // the stage follows its own box: the window, minus the on-screen keyboard when it is docked below (SPEC §10.4).
    // While the phone is held upright the "rotate" notice covers everything and the stage keeps its size: nothing is
    // remounted, so scores, timers and typed text are still there when the phone is turned back.
    const fit = () => {
      if (el.clientWidth < 1 || el.clientHeight < 1) return;
      if (!mode && matchMedia(PHONE_PORTRAIT).matches) return;
      setM(stageMetrics(el.clientWidth, el.clientHeight, mode));
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    window.addEventListener("orientationchange", fit);
    return () => {
      ro.disconnect();
      window.removeEventListener("orientationchange", fit);
    };
  }, [mode]);
  return (
    <StageCtx.Provider value={true}>
      <CompactCtx.Provider value={m.portrait && mode === "match"}>
      <div ref={wrap} className={`stage-wrap ${portrait ? "" : "need-landscape"}`}>
        {!portrait && <RotateOverlay />}
        {/* --inv turns the safe-area insets of the device into units of the scaled canvas */}
        <div className={`stage ${m.h < 760 && !m.portrait ? "short" : ""} ${m.portrait ? `portrait ${mode === "match" ? "portrait-match" : ""}` : ""}`} style={{ width: m.w, height: m.h, transform: `scale(${m.scale})`, "--inv": 1 / m.scale } as CSSProperties}>
          <Backdrop variant={variant} />
          <div className="stage-body">{children}</div>
          <div className="scanlines" />
        </div>
      </div>
      </CompactCtx.Provider>
    </StageCtx.Provider>
  );
}

export function RotateOverlay() {
  return (
    <div className="rotate-overlay">
      <div>
        <div className="phone" />
        <p className="px" style={{ fontSize: 14, lineHeight: 1.8 }}>
          Per favore, ruota il dispositivo
          <br />
          in orizzontale
        </p>
        <p className="rotate-note">La partita ti aspetta: punteggi, tempo e risposta scritta restano dove li hai lasciati.</p>
      </div>
    </div>
  );
}

/** Keep the screen awake during play when supported. */
export function useWakeLock(active: boolean) {
  useEffect(() => {
    if (!active || !("wakeLock" in navigator)) return;
    let lock: WakeLockSentinel | null = null;
    const req = async () => {
      try {
        lock = await navigator.wakeLock.request("screen");
      } catch {
        /* not allowed */
      }
    };
    void req();
    const onVis = () => document.visibilityState === "visible" && void req();
    document.addEventListener("visibilitychange", onVis);
    return () => {
      document.removeEventListener("visibilitychange", onVis);
      void lock?.release();
    };
  }, [active]);
}

/* ------------------------------------------------------------ Fit */

/**
 * Auto-fit: when the content is taller than the available area it is scaled
 * down (and given proportionally more width), so nothing is ever cut off.
 */
/** Below this, a board held upright (SPEC §12.11) scrolls instead of shrinking: text must stay readable on a phone. */
export const PORTRAIT_MIN_FIT = 0.9;

export function Fit({ children, center = false, className = "" }: { children: ReactNode; center?: boolean; className?: string }) {
  const outer = useRef<HTMLDivElement>(null);
  const inner = useRef<HTMLDivElement>(null);
  const compact = useCompact();
  const kb = useKbOpen();
  useLayoutEffect(() => {
    const o = outer.current!;
    const i = inner.current!;
    // measured at most once a frame, and only when something changed (each fit forces ~9 layouts); after the first fit
    // a change of scale is animated (.smooth), so the board does not jump when the reveal makes it taller
    let raf = 0;
    let last = "";
    let scrolls = false;
    const fit = () => {
      const W = o.clientWidth;
      const H = o.clientHeight;
      if (!W || !H) return;
      const sig = `${W}x${H}:${i.offsetWidth}x${i.offsetHeight}`;
      if (sig === last) return;
      // with a keyboard up the board keeps its width and only shrinks (square cells, pitches: a wider board would be
      // taller too), centred in the room left
      const narrow = compact && kb;
      const measure = (k: number) => {
        i.style.width = `${narrow ? W : W / k}px`;
        return i.offsetHeight * k;
      };
      // while a keyboard is up (v28) the board shrinks to stay whole above it: each game hides what is not needed to
      // type (SPEC §10.4), and nothing scrolls
      // the room the board may grow into, in its own units (a game can stretch its main element instead of leaving a
      // gap). Set before measuring (v30): a board stretched to the room of a moment ago would be measured too tall
      i.style.setProperty("--fit-h", `${Math.floor(H)}px`);
      const floor = compact && !kb ? PORTRAIT_MIN_FIT : 0.3;
      let k = 1;
      if (measure(1) > H) {
        let lo = floor;
        let hi = 1;
        if (measure(floor) > H) hi = floor;
        else
          for (let n = 0; n < 7; n++) {
            const mid = (lo + hi) / 2;
            if (measure(mid) <= H) lo = mid;
            else hi = mid;
          }
        k = lo;
      }
      const h = measure(k);
      // upright, a board taller than the screen (e.g. with the keyboard up) scrolls: the scaled-away height and width
      // are taken back with negative margins, so the scroll ends where the board does
      scrolls = h > H + 1;
      o.classList.toggle("scroll", scrolls);
      i.style.marginBottom = scrolls ? `${h - i.offsetHeight}px` : "";
      const t = `translate(${narrow ? (W - W * k) / 2 : 0}px, ${center && !scrolls ? Math.max(0, (H - h) / 2) : 0}px) scale(${k})`;
      if (last && i.style.transform !== t) i.classList.add("smooth");
      i.style.transform = t;
      last = `${W}x${H}:${i.offsetWidth}x${i.offsetHeight}`;
    };
    fit();
    const ro = new ResizeObserver(() => {
      if (!raf) raf = requestAnimationFrame(() => {
        raf = 0;
        fit();
      });
    });
    ro.observe(o);
    ro.observe(i);
    // focusing an input must never scroll the clipped area (a board that scrolls on purpose is left alone)
    const unscroll = () => {
      if (scrolls) return;
      o.scrollTop = 0;
      o.scrollLeft = 0;
    };
    o.addEventListener("scroll", unscroll);
    return () => {
      ro.disconnect();
      cancelAnimationFrame(raf);
      o.removeEventListener("scroll", unscroll);
    };
  }, [center, compact, kb]);
  return (
    <div ref={outer} className={`fit ${className}`}>
      <div ref={inner} className="fit-inner">
        {children}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------ FitLine */

/**
 * A text that never wraps (v28, SPEC §12.11): it shrinks down to `min` of its size to stay on one line, then switches
 * to `short`, and only as a last resort ends with an ellipsis. Labels, headers and buttons use it instead of letting
 * a word break in two.
 */
export function FitLine({ text, short, min = 0.6, className = "", title }: { text: string; short?: string; min?: number; className?: string; title?: string }) {
  const outer = useRef<HTMLSpanElement>(null);
  const inner = useRef<HTMLSpanElement>(null);
  useLayoutEffect(() => {
    const o = outer.current!;
    const i = inner.current!;
    let raf = 0;
    let lastW = -1;
    const fit = (force = false) => {
      const avail = o.clientWidth;
      if (!force && avail === lastW) return;
      lastW = avail;
      i.style.fontSize = "";
      i.textContent = text;
      const full = i.scrollWidth;
      let sw: number | null = null;
      if (short && short !== text && full > avail) {
        i.textContent = short;
        sw = i.scrollWidth;
      }
      const plan = fitPlan(full, sw, avail, min);
      i.textContent = plan.useShort && short ? short : text;
      let k = plan.k;
      if (k < 1) i.style.fontSize = `${k}em`;
      // the spacing between letters does not scale with the font: shave a little more until it really fits
      for (let n = 0; n < 6 && k > min && i.scrollWidth > avail; n++) {
        k = Math.max(min, k * 0.97);
        i.style.fontSize = `${k}em`;
      }
      const cut = i.scrollWidth > avail;
      o.dataset.fit = cut ? "cut" : plan.useShort ? "short" : k < 1 ? "scaled" : "ok";
    };
    fit(true);
    const ro = new ResizeObserver(() => {
      if (!raf) raf = requestAnimationFrame(() => {
        raf = 0;
        fit();
      });
    });
    ro.observe(o);
    void document.fonts?.ready.then(() => fit(true));
    return () => {
      ro.disconnect();
      cancelAnimationFrame(raf);
    };
  }, [text, short, min]);
  return (
    <span ref={outer} className={`one-line ${className}`} title={title ?? (short && short !== text ? text : undefined)}>
      <span ref={inner} className="one-line-in" />
    </span>
  );
}

/* ------------------------------------------------------------ Scoreboard */

function useCountUp(value: number): number {
  const [shown, setShown] = useState(value);
  useEffect(() => {
    if (shown === value) return;
    const t = window.setTimeout(() => setShown((s) => s + Math.sign(value - s) * Math.max(1, Math.round(Math.abs(value - s) / 4))), 45);
    return () => window.clearTimeout(t);
  }, [shown, value]);
  return shown;
}

function PlayerCard({ state, p }: { state: MatchState; p: PlayerIdx }) {
  // at a distance (v23) the bar is seen on the device of one side: «tocca a te» only there
  const { side } = usePlay();
  const score = state.scores[p];
  const shown = useCountUp(score);
  const [coin, setCoin] = useState(0);
  const prev = useRef(score);
  const seq = useRef(0);
  useEffect(() => {
    if (score !== prev.current) {
      // the "+N" that rises over the board is drawn by PointsPops; here only the score box flashes (a counter, not a
      // timestamp: two equal keys made React keep duplicated score boxes in the top bar)
      seq.current += 1;
      setCoin(score > prev.current ? seq.current : 0);
      prev.current = score;
    }
  }, [score]);
  const turn = state.phase === "playing" && state.game?.turn === p;
  // the avatars of the side (v21), with the face of the last answer: happy, sad, sweating at the timeout
  const members = useMemo(() => sideMembers(state.config, p), [state.config, p]);
  const mood = moodOf(state.events, p);
  return (
    <div className={`hud-player p${p + 1} ${turn ? "turn" : ""}`}>
      <span key={mood === "neutral" ? "n" : `${mood}${state.timerSeq}`} className={`hud-face ${mood !== "neutral" ? `m-${mood}` : ""}`}>
        <TeamAvatars members={members} size={64} side={p} mood={mood} />
      </span>
      <div className="hud-id">
        <span className={`hud-name ${state.config.players[p].length > 10 ? "long" : ""}`}>{state.config.players[p]}</span>
        {/* upright the card is narrow: a short tag (data-short), and none for the side that waits */}
        <span className="hud-tag" data-short={state.config.solo ? "SOLO" : turn ? "★ TOCCA" : side === p ? "SEI TU" : ""}>
          {state.config.solo ? "ALLENAMENTO" : turn ? (side === undefined || side === p ? "★ TOCCA A TE" : "★ DI TURNO") : side === p ? "SEI TU" : `GIOCATORE ${p + 1}`}
        </span>
      </div>
      <span key={`score${coin}`} className={`hud-score ${shown !== score ? "rolling" : ""} ${coin ? "coin" : ""}`}>{shown}</span>
    </div>
  );
}

/** The player on turn while a game is being played, or null (buzzer games, pauses between games, training). */
export function turnOf(state: MatchState): PlayerIdx | null {
  if (state.config.solo || state.phase !== "playing") return null;
  const t = state.game?.turn;
  return t === 0 || t === 1 ? t : null;
}

export const Scoreboard = memo(function Scoreboard({ state }: { state: MatchState }) {
  const g = state.order[state.gameIdx];
  const solo = state.config.solo === true;
  const turn = turnOf(state);
  return (
    <header className={`hud ${solo ? "solo" : ""} ${turn !== null ? `turn-p${turn + 1}` : ""}`}>
      <PlayerCard state={state} p={0} />
      <div className="hud-mid" style={{ "--game": g ? GAME_COLORS[g] : "var(--accent)" } as CSSProperties}>
        <div className="hud-game">
          {g ? <GameIcon game={g} size={40} /> : <Sprite name="ball" size={40} />}
          <span>{g ? GAME_SHORT[g] : "MANITA"}</span>
        </div>
        <div className="hud-pips">
          {state.order.map((x, k) => (
            <i key={`${x}${k}`} className={k < state.gameIdx ? "done" : k === state.gameIdx ? "now" : ""} />
          ))}
        </div>
      </div>
      {solo ? <div /> : <PlayerCard state={state} p={1} />}
    </header>
  );
});

/* ------------------------------------------------------------ Timer */

/** Seconds left on a countdown, ticking every 100 ms (a paused one stays where it is). */
export function useTimeLeft(ms: number, start: number, pausedLeft: number | null): number {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (pausedLeft !== null) return;
    const t = window.setInterval(() => setNow(Date.now()), 100);
    return () => window.clearInterval(t);
  }, [pausedLeft]);
  return pausedLeft ?? Math.max(0, ms - (now - start));
}

export function TimerBar({ ms, start, id, nominal, grace = false }: { ms: number; start: number; id: number; nominal?: number; grace?: boolean }) {
  const { pausedLeft } = useContext(TimerClockCtx);
  const lastTick = useRef(-1);
  const left = useTimeLeft(ms, start, pausedLeft);
  const sec = Math.ceil(left / 1000);
  useEffect(() => {
    if (pausedLeft === null && sec <= 5 && sec > 0 && sec !== lastTick.current) {
      lastTick.current = sec;
      audio.play("tick");
    }
  }, [sec, pausedLeft, id]);
  const total = Math.max(nominal ?? ms, 1);
  // the bar drains with one CSS animation (smooth, on the compositor) restarted only when the countdown changes; the
  // 100 ms tick above only moves the number (it used to move the bar too, in ten steps a second)
  const reduced = useReducedMotion();
  const drain = useMemo(() => {
    const l = pausedLeft ?? Math.max(0, ms - (Date.now() - start));
    return { from: Math.min(1, l / total), dur: Math.round(l), key: `${id}:${ms}:${start}:${pausedLeft ?? "run"}` };
  }, [id, ms, start, pausedLeft, total]);
  return (
    <div className={`timer ${left < 5000 ? "hurry" : ""} ${pausedLeft !== null ? "paused" : ""} ${grace ? "grace" : ""}`} data-grace={grace || undefined}>
      {grace && (
        <span className="timer-grace">
          <b>TEMPO SCADUTO · </b>FINISCI DI SCRIVERE!
        </span>
      )}
      <div className="timer-track">
        <div
          key={drain.key}
          className={`timer-fill ${pausedLeft === null && !reduced ? "draining" : ""}`}
          style={reduced ? { transform: `scaleX(${Math.min(1, left / total)})` } : ({ transform: `scaleX(${drain.from})`, "--from": drain.from, "--dur": `${drain.dur}ms` } as CSSProperties)}
        />
      </div>
      <span className="timer-num">{pausedLeft !== null ? "II" : sec}</span>
      {pausedLeft !== null && <span className="timer-pause">PAUSA · {sec}</span>}
    </div>
  );
}

export function StateTimer({ state, start }: { state: MatchState; start: number }) {
  const clock = useContext(TimerClockCtx);
  if (!state.timer || state.timer.kind === "feedback" || state.timer.kind === "ready") return <div className="timer idle" />;
  return <TimerBar key={state.timer.id} ms={clock.ms ?? state.timer.ms} nominal={state.timer.ms} start={start} id={state.timer.id} grace={state.timer.grace === true} />;
}

/* ------------------------------------------------------------ Copione */

export function Copione({ text, sources }: { text: string | null | undefined; sources?: SourceRef[] }) {
  const reduced = useReducedMotion();
  const [n, setN] = useState(0);
  useEffect(() => {
    setN(reduced && text ? text.length : 0);
    if (!text || reduced) return;
    const t = window.setInterval(() => setN((x) => (x >= text.length ? x : x + 3)), 18);
    return () => window.clearInterval(t);
  }, [text, reduced]);
  if (!text) return null;
  return (
    <div className="copione" onClick={() => setN(text.length)}>
      {/* the full text keeps the box at its final size while the typewriter runs */}
      <span className="copione-ghost">{text}</span>
      <span className="copione-text">
        {text.slice(0, n)}
        {n < text.length && <span className="blink">▌</span>}
      </span>
      {sources && <Sources sources={sources} />}
    </div>
  );
}

export function Sources({ sources }: { sources: SourceRef[] }) {
  return (
    <div className="sources">
      Fonte:{" "}
      {sources.map((s, i) => (
        <span key={i}>
          {i > 0 && " · "}
          <a href={s.url} target="_blank" rel="noreferrer">
            {s.label}
          </a>
        </span>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------ Text entry */

const isCoarse = () => typeof matchMedia === "function" && matchMedia("(pointer: coarse)").matches;

/** The spelling helper can be switched off from the options page. */
export function spellerOn(): boolean {
  try {
    return localStorage.getItem("trivela.speller") !== "off";
  } catch {
    return true;
  }
}
export function setSpeller(on: boolean): void {
  try {
    localStorage.setItem("trivela.speller", on ? "on" : "off");
  } catch {
    /* ignore */
  }
}

/** v28 (SPEC §10.4): on a touch screen the answers are written with the phone's own keyboard, or the game's 8-bit one. */
export type KeyboardKind = "native" | "pixel";
export function keyboardKind(): KeyboardKind {
  try {
    return localStorage.getItem("trivela.keyboard") === "pixel" ? "pixel" : "native";
  } catch {
    return "native";
  }
}
export function setKeyboardKind(k: KeyboardKind): void {
  try {
    localStorage.setItem("trivela.keyboard", k);
  } catch {
    /* ignore */
  }
}

/**
 * Whether a keyboard covers the lower part of a phone held upright (v28): the boards then shrink below the readable
 * floor of `Fit` to stay whole above it, and each game hides what is not needed to type (`html.kb-open`).
 */
let kbOpen = false;
const kbSubs = new Set<() => void>();
function setKbOpen(v: boolean) {
  if (kbOpen === v) return;
  kbOpen = v;
  document.documentElement.classList.toggle("kb-open", v);
  kbSubs.forEach((f) => f());
}
export function useKbOpen(): boolean {
  return useSyncExternalStore(
    (f) => {
      kbSubs.add(f);
      return () => kbSubs.delete(f);
    },
    () => kbOpen,
    () => false,
  );
}

const KEY_ROWS = ["QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM'-"];

/** What a key adds: the first letter of every word is a capital, like in a name. */
function typed(value: string, key: string): string {
  const ch = /[a-z]/i.test(key) ? (value === "" || /[\s'\-]$/.test(value) ? key.toUpperCase() : key.toLowerCase()) : key;
  return (value + ch).replace(/^\s+/, "").replace(/\s{2,}/g, " ").slice(0, 40);
}

/**
 * The game's own 8-bit keyboard (SPEC §10.4). On touch devices the answer fields never open the keyboard of the
 * system, which used to cover the spelling suggestions: this one sits at the bottom of the screen, inside the safe
 * areas, and the suggestions stay in sight just above the field.
 *  - `over`: on short screens (a phone held sideways) it comes with its own strip showing the prompt, the countdown,
 *    what is being typed and the suggestions, because the board behind would not fit above the keys;
 *  - otherwise it is docked: the page (or the stage) shrinks and stays visible above it.
 */
function PixelKeyboard({
  value,
  onChange,
  onEnter,
  onClose,
  over,
  inStage,
  prompt,
  timer,
  actions,
  placeholder,
  chips,
  numeric,
}: {
  value: string;
  onChange: (v: string) => void;
  onEnter?: () => void;
  onClose: () => void;
  over: boolean;
  inStage: boolean;
  prompt?: string;
  timer?: ReactNode;
  actions?: ReactNode;
  placeholder: string;
  chips: ReactNode;
  numeric: boolean;
}) {
  const keys = useRef<HTMLDivElement>(null);
  const live = useRef({ value, onChange, onEnter, onClose });
  live.current = { value, onChange, onEnter, onClose };
  const press = (k: string) => {
    const { value: v, onChange: set, onEnter: enter, onClose: close } = live.current;
    navigator.vibrate?.(8);
    if (k === "HIDE") close();
    else if (k === "DEL") set(v.slice(0, -1));
    else if (k === "OK") enter?.();
    else if (numeric ? /\d/.test(k) : true) set(numeric ? (v + k).slice(0, 4) : typed(v, k));
  };
  // a keyboard plugged into the tablet keeps working
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === "Backspace") press("DEL");
      else if (e.key === "Enter") press("OK");
      else if (e.key.length === 1 && /[\p{L}\d '\-]/u.test(e.key)) press(e.key);
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);
  // docked: tell the layout how much room the keys take
  useLayoutEffect(() => {
    const root = document.documentElement;
    if (over) return;
    const el = keys.current!;
    const set = () => root.style.setProperty("--vk-h", `${el.offsetHeight}px`);
    set();
    setKbOpen(true);
    const ro = new ResizeObserver(set);
    ro.observe(el);
    return () => {
      ro.disconnect();
      root.style.removeProperty("--vk-h");
      setKbOpen(false);
    };
  }, [over]);
  const key = (k: string, label: ReactNode = k, cls = "") => (
    <button
      key={k}
      type="button"
      className={`vk-key ${cls}`}
      data-key={k}
      aria-label={k === "DEL" ? "Cancella" : k === "OK" ? "Invia" : k === " " ? "Spazio" : k === "HIDE" ? "Nascondi la tastiera" : k}
      onPointerDown={(e) => {
        e.preventDefault();
        press(k);
      }}
    >
      {label}
    </button>
  );
  const verdict = useContext(VerdictCtx);
  return (
    <div className={`vk-layer ${over ? "over" : "dock"} ${inStage ? "of-stage" : ""}`}>

      {over && (
        <div className="vk-top">
          {verdict && <VerdictStrip v={verdict} />}
          <div className="vk-ctx">
            <span className="vk-prompt">{prompt}</span>
            {timer}
          </div>
          <div className="vk-line">
            <div className={`vk-mirror ${value ? "" : "empty"}`}>
              {value || placeholder}
              <i className="vk-caret" />
            </div>
            {actions}
            <button type="button" className="vk-hide" onPointerDown={(e) => (e.preventDefault(), onClose())}>
              ▲ TABELLONE
            </button>
          </div>
          {chips}
        </div>
      )}
      <div ref={keys} className="vk-base">
      {/* docked: the suggestions ride on the keyboard, under the thumb, in a strip of their own that is always there (the
          page above does not jump when they come and go) */}
      {/* the verdict covers the suggestions for a moment instead of the board (where it hid the answer field) */}
      {!over && (
        <div className={`vk-sugg ${numeric ? "num" : ""}`}>
          {!numeric && (chips || <span className="vk-sugg-empty">scrivi: qui compaiono i nomi scritti giusti</span>)}
          {/* once new names are suggested the last verdict has been read: they are not covered */}
          {verdict && !chips && <VerdictStrip v={verdict} />}
        </div>
      )}
      <div className="vk" role="group" aria-label="Tastiera">
        {(numeric ? ["12345", "67890"] : KEY_ROWS).map((row, r, all) => (
          <div key={r} className="vk-row">
            {r === all.length - 1 && !over && key("HIDE", "▼", "wide hide")}
            {row.split("").map((k) => key(k))}
            {r === 1 && key("DEL", "CANC", "wide del")}
          </div>
        ))}
        <div className="vk-row">
          {!numeric && key(" ", "SPAZIO", "space")}
          {key("OK", "INVIA ▶", "ok")}
        </div>
      </div>
      </div>
    </div>
  );
}

/**
 * Text field. With `index` it shows the zero-information spelling helper, which only sees the typed text and the
 * global index (never the question). On touch devices nothing opens by itself (v28): a tap on the field opens the
 * phone's own keyboard (or the game's 8-bit one, from the options), and the board shrinks to stay whole above it.
 */
export function TextEntry({
  value,
  onChange,
  onEnter,
  index,
  placeholder = "Scrivi la risposta",
  autoFocus = false,
  numeric = false,
  color,
  prompt,
  timer,
  actions,
}: {
  value: string;
  onChange: (v: string) => void;
  onEnter?: () => void;
  index?: MatchIndex;
  placeholder?: string;
  /** On a computer only: the field takes the focus at once. On a touch screen the keyboard waits for a tap. */
  autoFocus?: boolean;
  numeric?: boolean;
  color?: string;
  /** What is being asked, shown above the keyboard when it covers the board. */
  prompt?: string;
  /** The running countdown, shown next to the prompt. */
  timer?: ReactNode;
  /** Buttons that must stay in reach while the keyboard covers the board (e.g. "passo"). */
  actions?: ReactNode;
}) {
  const inStage = useContext(StageCtx);
  const touch = useMemo(isCoarse, []);
  const native = useMemo(() => touch && keyboardKind() === "native", [touch]);
  const [open, setOpen] = useState(false);
  const helper = useMemo(spellerOn, []);
  const sugg = useMemo(() => (index && helper ? suggest(value, index) : []), [value, index, helper]);
  const verdict = useContext(VerdictCtx);
  const field = useRef<HTMLInputElement>(null);
  // a phone held sideways has no room for the board above the keys: the keyboard brings its own strip
  const [over, setOver] = useState(() => inStage && window.innerHeight < 560);
  useEffect(() => {
    if (!touch) return;
    const h = () => setOver(inStage && window.innerHeight < 560);
    window.addEventListener("resize", h);
    return () => window.removeEventListener("resize", h);
  }, [touch, inStage]);

  // the phone's keyboard (v28): its height comes from the visual viewport; the stage (or the controller page) shrinks
  // by as much, through the same --vk-h the 8-bit keyboard sets. Sideways, the strip fills what is left above it.
  useLayoutEffect(() => {
    if (!native || !open) return;
    const root = document.documentElement;
    const vv = window.visualViewport;
    const set = () => {
      const h = vv ? vv.height : window.innerHeight;
      const kb = vv ? Math.max(0, Math.round(window.innerHeight - vv.height - vv.offsetTop)) : 0;
      root.style.setProperty("--vv-h", `${Math.round(h)}px`);
      if (!over) root.style.setProperty("--vk-h", `${kb}px`);
    };
    set();
    if (!over) setKbOpen(true);
    vv?.addEventListener("resize", set);
    vv?.addEventListener("scroll", set);
    return () => {
      vv?.removeEventListener("resize", set);
      vv?.removeEventListener("scroll", set);
      root.style.removeProperty("--vk-h");
      root.style.removeProperty("--vv-h");
      setKbOpen(false);
    };
  }, [native, open, over]);
  // while the phone's keyboard is up, a press on a button does not take the focus away: the keyboard would close and the
  // board grow back under the finger before the tap ends, and the tap would be lost. A tap elsewhere closes it.
  useEffect(() => {
    if (!native || !open) return;
    const keep = (e: PointerEvent) => {
      const t = e.target as Element | null;
      if (t?.closest?.("button, [role=button], .vk-field")) e.preventDefault();
    };
    document.addEventListener("pointerdown", keep, true);
    return () => document.removeEventListener("pointerdown", keep, true);
  }, [native, open]);

  // a tap writes the name in the field (it does not send it: a slip of the thumb must not cost an answer)
  const chips = index && sugg.length > 0 && (
    <div className="suggest" aria-label="Correttore ortografico">
      {sugg.map((s) => (
        <button key={s.name} type="button" className={s.name === value ? "on" : ""} onPointerDown={(e) => e.preventDefault()} onClick={() => (navigator.vibrate?.(8), onChange(s.name))}>
          {s.name === value ? `✓ ${s.name}` : s.name}
        </button>
      ))}
    </div>
  );
  const common = {
    value,
    placeholder,
    autoComplete: "off",
    autoCorrect: "off",
    autoCapitalize: "off",
    spellCheck: false,
    enterKeyHint: "done" as const,
  };
  if (!touch) {
    return (
      <div className="entry">
        <input
          className="input"
          style={{ borderColor: color }}
          autoFocus={autoFocus}
          inputMode={numeric ? "numeric" : "text"}
          onKeyDown={(e) => e.key === "Enter" && onEnter?.()}
          onChange={(e) => onChange(numeric ? e.target.value.replace(/\D/g, "") : e.target.value)}
          {...common}
        />
        {chips}
      </div>
    );
  }
  // on a phone controller, or a board held upright, the board scrolls: once the 8-bit keyboard is up, bring the answer
  // just above it (again once the board has settled to its new height)
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open || over || native) return;
    const bring = () => {
      const el = box.current;
      const scroller = el?.closest(".phone-scroll, .fit.scroll");
      if (!el || !scroller) return;
      const r = el.closest(".answer")?.getBoundingClientRect() ?? el.getBoundingClientRect();
      const s = scroller.getBoundingClientRect();
      // the rectangles are in screen pixels, the scroll in the units of the (scaled) stage
      const z = s.height / (scroller.clientHeight || s.height) || 1;
      if (r.bottom > s.bottom - 8) scroller.scrollTop += (r.bottom - s.bottom + 12) / z;
      else if (r.top < s.top) scroller.scrollTop -= (s.top - r.top + 12) / z;
    };
    let raf = requestAnimationFrame(() => {
      raf = requestAnimationFrame(bring);
    });
    const late = window.setTimeout(bring, 320);
    return () => {
      cancelAnimationFrame(raf);
      window.clearTimeout(late);
    };
  }, [open, over, native]);
  const close = () => (native ? field.current?.blur() : setOpen(false));
  return (
    <div ref={box} className={`entry ${open ? "typing" : ""} ${native ? "native" : ""}`}>
      {/* what is shown is never the field itself: a field inside the scaled stage made iPhone scroll the page to it, and
          the page then stayed shifted up. With the phone's keyboard the real field is out of sight at the top of the
          window (`.native-in`, where iPhone never needs to scroll), and this box mirrors it. */}
      <div
        className={`input vk-field ${open ? "on" : ""} ${value ? "" : "empty"}`}
        style={{ borderColor: color }}
        role="textbox"
        aria-label={placeholder}
        aria-readonly={!native}
        data-native={native ? "1" : undefined}
        onPointerDown={(e) => {
          e.preventDefault();
          if (!native) setOpen(true);
        }}
        // the phone opens its keyboard only for a focus given inside the tap itself
        onClick={() => native && field.current?.focus()}
      >
        {value || placeholder}
        {open && native && <i className="vk-caret" />}
      </div>
      {/* with the phone's keyboard up the strip under the field is always there (suggestions, or the verdict, or empty):
          the board above does not jump when they come and go */}
      {native ? (open && !over ? (chips || (verdict ? <VerdictStrip v={verdict} /> : <div className="suggest" aria-hidden />)) : !(open && over) && chips) : !open && chips}
      {native &&
        createPortal(
          <input
            ref={field}
            className="native-in"
            aria-label={placeholder}
            inputMode={numeric ? "numeric" : "text"}
            enterKeyHint="send"
            autoComplete="off"
            autoCorrect="off"
            autoCapitalize={numeric ? "off" : "words"}
            spellCheck={false}
            value={value}
            onFocus={() => setOpen(true)}
            onBlur={() => setOpen(false)}
            onKeyDown={(e) => {
              if (e.key !== "Enter") return;
              e.preventDefault();
              onEnter?.();
            }}
            onChange={(e) => onChange(numeric ? e.target.value.replace(/\D/g, "").slice(0, 4) : e.target.value.replace(/^\s+/, "").replace(/\s{2,}/g, " ").slice(0, 40))}
          />,
          document.body,
        )}
      {/* sideways the phone's keyboard leaves a strip: the prompt, the time, what is typed and the suggestions */}
      {native &&
        open &&
        over &&
        createPortal(
          <div className="vk-layer over native">
            <div className="vk-top">
              {verdict && <VerdictStrip v={verdict} />}
              <div className="vk-ctx">
                <span className="vk-prompt">{prompt}</span>
                {timer}
              </div>
              <div className="vk-line">
                <div className={`vk-mirror ${value ? "" : "empty"}`}>
                  {value || placeholder}
                  <i className="vk-caret" />
                </div>
                {actions}
                <button type="button" className="vk-hide" onPointerDown={(e) => (e.preventDefault(), close())}>
                  ▲ TABELLONE
                </button>
              </div>
              {chips}
            </div>
          </div>,
          document.body,
        )}
      {!native &&
        open &&
        createPortal(
          <PixelKeyboard
            value={value}
            onChange={onChange}
            onEnter={onEnter}
            onClose={close}
            over={over}
            inStage={inStage}
            prompt={prompt}
            timer={timer}
            actions={actions}
            placeholder={placeholder}
            chips={chips}
            numeric={numeric}
          />,
          document.body,
        )}
    </div>
  );
}

/** Single text answer with submit button. */
export function AnswerBox({
  index,
  onSubmit,
  placeholder,
  submitLabel = "INVIA",
  autoFocus = true,
  prompt,
  timer,
  actions,
}: {
  index: MatchIndex;
  onSubmit: (text: string) => void;
  placeholder?: string;
  submitLabel?: string;
  autoFocus?: boolean;
  prompt?: string;
  timer?: ReactNode;
  actions?: ReactNode;
}) {
  const [text, setText] = useState("");
  const submit = () => {
    if (!text.trim()) return;
    lastSent = { text: text.trim(), at: Date.now() };
    onSubmit(text.trim());
    setText("");
  };
  return (
    <div className="answer">
      <TextEntry value={text} onChange={setText} onEnter={submit} index={index} placeholder={placeholder} autoFocus={autoFocus} prompt={prompt} timer={timer} actions={actions} />
      {/* the press does not take the focus: the phone's keyboard stays up for the next name */}
      <button className="btn" onPointerDown={(e) => e.preventDefault()} onClick={submit}>
        {submitLabel}
      </button>
    </div>
  );
}

/** Shown on the big screen in place of the inputs when the players use their phones. */
export function PhoneHint({ text = "Si risponde dal telefono" }: { text?: string }) {
  // a player's own device at a distance: there is no other phone to point at, the turn bar says who is answering
  if (usePlay().side !== undefined) return null;
  return (
    <div className="phone-hint">
      <Sprite name="phone" size={44} /> {text}
    </div>
  );
}

/* ------------------------------------------------------------ Pickers */

/** Numeric keypad for shirt numbers (also driven by the physical keyboard). */
export function NumberPad({ onSubmit }: { onSubmit: (n: string) => void }) {
  const [v, setV] = useState("");
  const ref = useRef(v);
  ref.current = v;
  const key = (k: string) => {
    audio.play("blip");
    if (k === "⌫") setV((x) => x.slice(0, -1));
    else if (k === "OK") ref.current && onSubmit(ref.current);
    else setV((x) => (x + k).replace(/^0+(?=\d)/, "").slice(0, 2));
  };
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (/^\d$/.test(e.key)) key(e.key);
      else if (e.key === "Backspace") key("⌫");
      else if (e.key === "Enter") key("OK");
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);
  return (
    <div className="numpad">
      <div className="numpad-display led big">{v || "–"}</div>
      <div className="numpad-keys">
        {["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "OK"].map((k) => (
          <button key={k} className={`btn ${k === "OK" ? "ok" : "ghost"} sq`} disabled={k === "OK" && !v} onClick={() => key(k)}>
            {k}
          </button>
        ))}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------ Flow */

export function NextButton({ onClick, label = "AVANTI ▶", always = false }: { onClick: () => void; label?: string; /** Leaving the screen is never a vote. */ always?: boolean }) {
  const play = usePlay();
  const votes = useContext(VotesCtx);
  const flow = play.flow || always;
  useEffect(() => {
    if (!flow) return;
    const h = (e: KeyboardEvent) => e.key === "Enter" && !(e.target instanceof HTMLInputElement) && onClick();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClick, flow]);
  if (!flow) return votes ? <VoteBadge action="next" /> : <span className="px dim wait-host">LA REGIA PROSEGUE…</span>;
  // a player's own device at a distance (v23): both sides press, this one waits for the other once it has
  const v = !always && play.side !== undefined && votes?.votes?.action === "next" ? votes.votes : null;
  if (v?.who[play.side!]) {
    return (
      <button className="btn next voted" disabled data-vote="next">
        {v.who.filter(Boolean).length}/{v.need.filter(Boolean).length} · ASPETTO L'AVVERSARIO…
      </button>
    );
  }
  return (
    <button className="btn next" onClick={onClick} data-vote={play.side !== undefined ? "next" : undefined}>
      {v ? `${label} · ${v.who.filter(Boolean).length}/${v.need.filter(Boolean).length}` : label}
    </button>
  );
}

type Last = { player: 0 | 1 | null; points: number; ok: boolean; detail?: string; said?: string } | null;

/** What a wrong answer said, in red, so that everybody in the room can read it. */
export function WrongSaid({ text, who }: { text: string | null | undefined; who?: string }) {
  if (!text) return null;
  return (
    <div className="said-wrong" role="status">
      <span className="said-label">{who ? `${who} ha risposto:` : "Hai risposto:"}</span>
      <b>{text}</b>
    </div>
  );
}

export function Result({ last, players }: { last: Last; players: [string, string] }) {
  if (!last) return null;
  const who = last.player === null ? "" : players[last.player];
  // "3/5" (La Formazione) is a count, not a verdict: only a fully right answer says ESATTO
  const count = /^\d\/\d$/.test(last.detail ?? "") ? last.detail : null;
  const word = count ? `${count} TROVATI` : last.ok ? "ESATTO!" : "NO!";
  return (
    <>
      <div className={`result ${last.ok ? "ok" : "ko"}`}>
        <span className="result-word">{word}</span>
        {last.points !== 0 && (
          <span className="result-pts">
            {who} {last.points > 0 ? `+${last.points}` : last.points}
          </span>
        )}
      </div>
      {!last.ok && !count && <WrongSaid text={last.said} who={who} />}
    </>
  );
}

/* ------------------------------------------------------------ Effects */

const CONFETTI = ["var(--accent)", "var(--p1)", "var(--p2)", "var(--ok)", "#ffffff"];

export function Confetti({ count = 36, rain = false }: { count?: number; rain?: boolean }) {
  const reduced = useReducedMotion();
  const bits = useMemo(
    () =>
      Array.from({ length: count }, (_, k) => ({
        left: Math.random() * 100,
        delay: Math.random() * (rain ? 3 : 0.25),
        dur: (rain ? 2.6 : 0.9) + Math.random() * 1.2,
        dx: (Math.random() - 0.5) * 240,
        size: 10 + Math.floor(Math.random() * 3) * 6,
        color: CONFETTI[k % CONFETTI.length]!,
      })),
    [count, rain],
  );
  // with reduced motion the pieces would stay frozen on the screen: none at all
  if (reduced) return null;
  return (
    <div className={`confetti ${rain ? "rain" : "burst"}`} aria-hidden>
      {bits.map((b, k) => (
        <i key={k} style={{ left: `${b.left}%`, width: b.size, height: b.size, background: b.color, animationDelay: `${b.delay}s`, animationDuration: `${b.dur}s`, "--dx": `${b.dx}px` } as CSSProperties} />
      ))}
    </div>
  );
}

/* ------------------------------------------------------------ Pages (forms outside the stage) */

/**
 * A page of forms and lists, laid out like a native app screen (SPEC §12.10): a bar on top that stays while the page
 * scrolls (back button and title), the content, and the main action (`cta`) in a bar fixed at the bottom, where the
 * thumb is, above the home indicator.
 */
export function Page({ title, onBack, children, wide = false, cta, className = "" }: { title: string; onBack?: () => void; children: ReactNode; wide?: boolean; cta?: ReactNode; className?: string }) {
  return (
    <div className={`page ${cta ? "has-cta" : ""} ${className}`}>
      <div className="page-bg" aria-hidden />
      <div className="page-bar">
        <div className={`page-head ${wide ? "wide" : ""}`}>
          {onBack && (
            <button className="btn ghost sq" onClick={onBack} aria-label="Indietro">
              ◀
            </button>
          )}
          <h1 className="px">{title}</h1>
        </div>
      </div>
      <div className={`page-body ${wide ? "wide" : ""}`}>{children}</div>
      {cta && (
        <div className="page-cta">
          <div className={`page-cta-in ${wide ? "wide" : ""}`}>{cta}</div>
        </div>
      )}
    </div>
  );
}

/**
 * Share a link with the system share sheet (WhatsApp, Messages, AirDrop…), where the browser has one; otherwise copy it.
 * Returns what happened, for a short confirmation.
 */
export async function shareLink(url: string, title: string): Promise<"shared" | "copied" | "none"> {
  try {
    if (navigator.share) {
      await navigator.share({ title, url });
      return "shared";
    }
    await navigator.clipboard.writeText(url);
    return "copied";
  } catch {
    return "none";
  }
}

/* ------------------------------------------------------------ Exit controls */

const ICON_X = ["xx...xx", "xxx.xxx", ".xxxxx.", "..xxx..", ".xxxxx.", "xxx.xxx", "xx...xx"];
const ICON_HOME = ["...x...", "..xxx..", ".xxxxx.", "xxxxxxx", ".xx.xx.", ".xx.xx.", ".xxxxx."];

function PixelIcon({ rows, size }: { rows: string[]; size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 7 7" shapeRendering="crispEdges" aria-hidden fill="currentColor">
      {rows.flatMap((r, y) => r.split("").map((c, x) => (c === "x" ? <rect key={`${x}-${y}`} x={x} y={y} width={1.02} height={1.02} /> : null)))}
    </svg>
  );
}

/** A discreet corner button (a pixel icon, half transparent) that lights up on hover; its label shows on hover or focus. */
export function ExitButton({ kind, label, onClick }: { kind: "end" | "home"; label: string; onClick: () => void }) {
  return (
    <button className={`exit-btn ${kind}`} onClick={onClick} aria-label={label} title={label}>
      <span className="exit-label">{label}</span>
      <PixelIcon rows={kind === "end" ? ICON_X : ICON_HOME} size={22} />
    </button>
  );
}

/** A small 8-bit dialog over the stage. Escape cancels; every other key is kept away from the game behind it. */
export function ConfirmModal({ title, text, confirm, cancel = "CONTINUA", danger = true, fixed = false, onConfirm, onCancel }: { title: string; text?: string; confirm: string; cancel?: string; danger?: boolean; fixed?: boolean; onConfirm: () => void; onCancel: () => void }) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
      e.stopImmediatePropagation();
      if (e.key !== "Tab") e.preventDefault();
    };
    window.addEventListener("keydown", h, true);
    return () => window.removeEventListener("keydown", h, true);
  }, [onCancel]);
  return (
    <div className={`modal-back ${fixed ? "fixed" : ""}`} role="dialog" aria-modal="true" aria-label={title} onPointerDown={(e) => e.target === e.currentTarget && onCancel()}>
      <div className="modal">
        <div className="modal-title">{title}</div>
        {text && <div className="modal-text">{text}</div>}
        <div className="modal-actions">
          <button className="btn ghost" autoFocus onClick={onCancel}>
            {cancel}
          </button>
          <button className={`btn ${danger ? "ko" : ""}`} onClick={onConfirm}>
            {confirm}
          </button>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------ Juice */

const WIPE_COLS = 12;

/**
 * The curtain between screens: twelve pixel-edged columns that fold up one after the other (re-keyed on every
 * transition). It removes itself when the last column is gone, and it is never drawn with reduced motion: there the
 * columns could not move and would cover the match (the old 144-square checkerboard did, for the whole match).
 */
export function PixelWipe({ id }: { id: number }) {
  const reduced = useReducedMotion();
  const [gone, setGone] = useState(0);
  if (!id || reduced || gone === id) return null;
  return (
    <div className="pixel-wipe" key={id} aria-hidden onAnimationEnd={(e) => (e.target as HTMLElement).dataset.last && setGone(id)}>
      {Array.from({ length: WIPE_COLS }, (_, k) => (
        <i key={k} data-last={k === WIPE_COLS - 1 ? "1" : undefined} className={k % 2 ? "b" : "a"} style={{ animationDelay: `${k * 26}ms` }} />
      ))}
    </div>
  );
}

export interface Pop {
  id: number;
  value: number;
  player: PlayerIdx;
}

/** Floating "+3" that climbs and fades, with a few sparks, above the player who scored. */
export function PointsPops({ pops }: { pops: Pop[] }) {
  // reduced motion: the score box already changes, a "+3" that cannot rise would only cover the board
  if (useReducedMotion()) return null;
  return (
    <>
      {pops.map((p) => (
        <div key={p.id} className={`pop-plus p${p.player + 1} ${p.value > 0 ? "up" : "down"}`} aria-hidden>
          <span>{p.value > 0 ? `+${p.value}` : p.value}</span>
          {p.value > 0 &&
            Array.from({ length: 6 }, (_, k) => (
              <i key={k} className="spark" style={{ "--a": `${k * 60 + 15}deg`, animationDelay: `${k * 25}ms` } as CSSProperties} />
            ))}
        </div>
      ))}
    </>
  );
}

/* ------------------------------------------------------------ Squares (v22) */

export interface Dot {
  /** What the square shows: the place in the ranking, the number of the answer. */
  label: string;
  /** The name behind it, once known (shown while the square is held down). */
  name?: string;
  /** A small value under the label (e.g. «44»). */
  sub?: string;
  owner?: PlayerIdx;
}

/**
 * A list as a row of squares (SPEC §12.11, v22): on a narrow board the ten places of La Decina or Dal Dischetto take
 * little room. A square takes the colour of who found it; holding it down shows the name.
 */
export function Dots({ dots, hint = "tieni premuto un quadrato per vedere il nome" }: { dots: Dot[]; hint?: string }) {
  const [held, setHeld] = useState<number | null>(null);
  const cur = held === null ? null : dots[held];
  const off = () => setHeld(null);
  return (
    <div className="dots-wrap">
      {/* always five columns: one or two squares stay the size of a square, not the width of the board */}
      <div className="dots" style={{ gridTemplateColumns: dots.length >= 5 ? "repeat(5, minmax(0, 1fr))" : `repeat(${dots.length}, calc((100% - 40px) / 5))`, justifyContent: "center" }}>
        {dots.map((d, k) => (
          <button
            key={k}
            type="button"
            className={`dot ${d.owner === 0 ? "p1" : d.owner === 1 ? "p2" : d.name ? "shown" : ""} ${held === k ? "held" : ""}`}
            aria-label={d.name ? `${d.label}: ${d.name}` : `${d.label}: da trovare`}
            onPointerDown={(e) => {
              e.preventDefault();
              setHeld(k);
            }}
            onPointerUp={off}
            onPointerLeave={off}
            onPointerCancel={off}
            onContextMenu={(e) => e.preventDefault()}
          >
            <b>{d.label}</b>
            {d.sub && <small>{d.sub}</small>}
          </button>
        ))}
      </div>
      <div className={`dots-caption ${cur ? (cur.owner === 0 ? "c-p1" : cur.owner === 1 ? "c-p2" : "") : "dim"}`}>
        {cur ? `${cur.label} · ${cur.name || "? ? ?"}${cur.sub ? ` · ${cur.sub}` : ""}` : hint}
      </div>
    </div>
  );
}

import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { usedIds, viewFor, type EngineCtx, type Intent, type MatchState } from "@trivela/engine";
import { audio } from "@trivela/audio";
import { VoxelTrophy } from "../components/Voxel3D";
import { HAPTIC, vibrate } from "../runtime/haptics";
import { useBackGuard } from "../runtime/nav";
import { useLocalMatch } from "../runtime/useMatch";
import { rememberSeen } from "../runtime/packs";
import { useSideColors } from "../components/kits";
import { announceTrophies, recordMatch, type MatchAccounts } from "../runtime/account";
import { AvatarBust, sideMembers, TeamAvatars } from "../components/Avatar";
import { ConfirmModal, Confetti, ExitButton, Fit, FitLine, NextButton, PixelWipe, PlayCtx, PointsPops, Scoreboard, Stage, TimerClockCtx, turnOf, useVerdict, useWakeLock, VerdictCtx, type PlayMode, type Pop, type TimerClock } from "../components/ui";
import { GAME_COLORS, GameIcon, Sprite } from "../components/sprites";
import { ClueBuzzer, GameView, isBuzzerGame } from "../games/GameView";
import { GAME_NAMES, GAME_RULES, GAME_SHORT } from "../rules";

const LOCAL: PlayMode = { readonly: false, flow: true, pad: false };
const NO_CLOCK: TimerClock = { ms: null, pausedLeft: null };

/**
 * A number that changes only when the state brings events that have not been shown yet. The same view can arrive
 * twice (a match at a distance re-sends it, a reconnection, a vote): the events it carries were already played, and
 * a «+3» shown again a few seconds later looked like points scored twice.
 */
function useEventBatch(state: MatchState): number {
  const last = useRef("");
  const n = useRef(0);
  const sig = state.events.length ? `${JSON.stringify(state.events)}|${state.scores.join()}|${state.timerSeq}|${state.gameIdx}|${state.phase}` : "";
  if (sig && sig !== last.current) {
    last.current = sig;
    n.current += 1;
  }
  return n.current;
}

/** Green/red flash (and confetti) after every judged answer. */
function useFx(state: MatchState, batch: number) {
  const [fx, setFx] = useState<{ kind: "ok" | "ko"; id: number; party: boolean } | null>(null);
  const seq = useRef(0);
  useEffect(() => {
    const ev = state.events;
    const scored = ev.some((e) => (e.type === "correct" && e.points > 0) || e.type === "goal");
    const kind = scored || ev.some((e) => e.type === "notice") ? "ok" : ev.some((e) => e.type === "wrong" || e.type === "miss" || e.type === "false_start") ? "ko" : null;
    if (!kind) return;
    // a counter, never a timestamp (React keys, CLAUDE.md)
    setFx({ kind, id: ++seq.current, party: scored });
    const t = window.setTimeout(() => setFx(null), 1100);
    return () => window.clearTimeout(t);
  }, [batch]);
  return fx;
}

/** Floating point gains: one per scoring event, gone after a second and a half. */
function usePops(state: MatchState, batch: number): Pop[] {
  const [pops, setPops] = useState<Pop[]>([]);
  const seq = useRef(0);
  const timers = useRef<number[]>([]);
  useEffect(() => () => timers.current.forEach((t) => window.clearTimeout(t)), []);
  // the end of a game shows its own total: a «+3» still rising over it read as the same points given twice
  useEffect(() => {
    if (state.phase !== "playing") setPops([]);
  }, [state.phase, state.gameIdx]);
  useEffect(() => {
    if (state.phase !== "playing") return;
    const fresh: Pop[] = [];
    state.events.forEach((e) => {
      if ((e.type === "correct" || e.type === "goal") && e.points !== 0) fresh.push({ id: ++seq.current, value: e.points, player: e.player });
    });
    if (!fresh.length) return;
    setPops((p) => [...p, ...fresh]);
    // not cleared when the next event arrives: every pop must go away on its own, or earlier ones would pile up
    timers.current.push(window.setTimeout(() => setPops((p) => p.filter((x) => !fresh.includes(x))), 1500));
  }, [batch]);
  return pops;
}

/** A new curtain of squares at every change of game and at the intro, game-over and final screens. */
function useWipe(state: MatchState): number {
  const [id, setId] = useState(0);
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    if (state.phase === "intro" || state.phase === "game_over" || state.phase === "match_over") setId((n) => n + 1);
  }, [state.phase, state.gameIdx]);
  return id;
}

export function MatchShell({
  state,
  dispatch,
  ctx,
  start,
  onExit,
  tableMode,
  mode = LOCAL,
  clock = NO_CLOCK,
  onAgain,
  onAbort,
}: {
  state: MatchState;
  dispatch: (i: Intent) => void;
  ctx: EngineCtx;
  start: number;
  onExit: (s: MatchState) => void;
  tableMode?: boolean;
  mode?: PlayMode;
  /** Timer adjustments made by the host (pause, +10, -10). */
  clock?: TimerClock;
  /** Play the same format again (rematch / another training run). */
  onAgain?: (s: MatchState) => void;
  /** Stop the match for good, without a result (the discreet corner button, after a confirmation). */
  onAbort?: () => void;
}) {
  const [asking, setAsking] = useState(false);
  // the colours chosen for the two sides (v23) on the whole page while the match is on
  useSideColors(state.config.colors);
  const view = useMemo(() => viewFor(state, "screen"), [state]);
  // the system «back» never drops a match: it asks first, as the corner button does; at the end it goes home (SPEC §12.10)
  useBackGuard(!!onAbort, () => (state.phase === "match_over" ? onExit(state) : setAsking((a) => !a)));
  // on the device in the players' hands (not on a Screen with phones): the countdown ran out, ten more seconds (SPEC §12.9)
  const graceId = !mode.readonly && state.timer?.grace ? state.timer.id : null;
  useEffect(() => {
    if (graceId !== null) vibrate(HAPTIC.grace);
  }, [graceId]);
  const g = state.order[state.gameIdx];
  const batch = useEventBatch(state);
  const fx = useFx(state, batch);
  const verdict = useVerdict(state.events, undefined, batch);
  const pops = usePops(state, batch);
  const wipe = useWipe(state);
  const buzzer = state.phase === "playing" && !!view.game && isBuzzerGame(view.game.game);
  const turn = buzzer ? null : turnOf(state);
  const swap = useTurnSwap(turn);
  return (
    // v20: the match is played with the phone upright too (SPEC §12.11), on a canvas laid out for it
    <Stage portrait="match">
      <PlayCtx.Provider value={mode}>
        <TimerClockCtx.Provider value={clock}>
        <VerdictCtx.Provider value={verdict}>
        <div className={`shake-root ${fx?.kind === "ko" ? "shake" : ""}`}>
        <Scoreboard state={state} />
        {onAbort && state.phase !== "match_over" && (
          <ExitButton kind={state.config.solo ? "home" : "end"} label={state.config.solo ? "TORNA ALLA HOME" : "TERMINA PARTITA"} onClick={() => setAsking(true)} />
        )}
        {onAbort && state.phase === "match_over" && <ExitButton kind="home" label="TORNA ALLA HOME" onClick={() => onExit(state)} />}
        <main className={`arena ${fx ? `fx-${fx.kind}` : ""} ${turn !== null ? `turn-p${turn + 1}` : ""}`}>
          {fx?.party && <Confetti key={fx.id} />}
          {swap > 0 && turn !== null && (
            <div key={swap} className={`turn-banner p${turn + 1}`} aria-hidden>
              <span>{turn === 0 ? "◀ " : ""}{mode.side === turn ? "TOCCA A TE!" : `TOCCA A ${state.config.players[turn]}`}{turn === 1 ? " ▶" : ""}</span>
            </div>
          )}
          <PointsPops pops={pops} />
          {state.phase === "draw" && (
            <Fit center>
              <Draw state={state} onStart={() => dispatch({ type: "START" })} />
            </Fit>
          )}
          {state.phase === "intro" && g && (
            <Fit center key={`intro${state.gameIdx}`}>
              <div className="splash enter" style={{ "--game": GAME_COLORS[g] } as CSSProperties}>
                <div className="px dim">
                  GIOCO {state.gameIdx + 1} DI {state.order.length}
                </div>
                <div className="game-card">
                  <GameIcon game={g} size={150} />
                  <h2>
                    <FitLine text={GAME_NAMES[g]} short={GAME_SHORT[g]} min={0.7} />
                  </h2>
                </div>
                <div className="rules">
                  {GAME_RULES[g].map((r, k) => (
                    <div key={r} style={{ "--i": k } as CSSProperties}>
                      {r}
                    </div>
                  ))}
                </div>
                <div className={`px ${state.starters[state.gameIdx] === 0 ? "c-p1" : "c-p2"}`}>
                  {isBuzzerGame(g) ? "MANO AI PULSANTI!" : `INIZIA ${state.config.players[state.starters[state.gameIdx]!]}`}
                </div>
                <NextButton label="VIA! ▶" onClick={() => dispatch({ type: "BEGIN_GAME" })} />
              </div>
            </Fit>
          )}
          {state.phase === "playing" &&
            view.game &&
            (buzzer ? (
              <ClueBuzzer state={state} g={view.game} dispatch={dispatch} ctx={ctx} start={start} tableMode={tableMode} />
            ) : (
              <Fit key={`game${state.gameIdx}`}>
                <div className="view enter">
                  <GameView state={state} g={view.game} dispatch={dispatch} ctx={ctx} start={start} />
                </div>
              </Fit>
            ))}
          {state.phase === "game_over" && g && (
            <Fit center key={`over${state.gameIdx}`}>
              <div className="splash enter" style={{ "--game": GAME_COLORS[g] } as CSSProperties}>
                <div className="px c-accent" style={{ fontSize: 30 }}>
                  FINE · {GAME_NAMES[g]}
                </div>
                <div className="vs">
                  {([0, 1] as const).map((p) => (
                    <div key={p} className={`col center ${p === 0 ? "c-p1" : "c-p2"}`} style={{ gap: 12 }}>
                      <TeamAvatars members={sideMembers(state.config, p)} size={110} side={p} mood={state.gamePoints[state.gameIdx]![p] > state.gamePoints[state.gameIdx]![1 - p]! ? "happy" : state.gamePoints[state.gameIdx]![p] < state.gamePoints[state.gameIdx]![1 - p]! ? "sad" : "neutral"} />
                      <span>{state.config.players[p]}</span>
                      <span className="led big land" style={{ color: "inherit", "--i": p } as CSSProperties}>
                        +{state.gamePoints[state.gameIdx]![p]}
                      </span>
                    </div>
                  ))}
                </div>
                {state.order[state.gameIdx + 1] && (
                  <div className="row dim">
                    Prossimo gioco: <GameIcon game={state.order[state.gameIdx + 1]!} size={44} /> {GAME_NAMES[state.order[state.gameIdx + 1]!]}
                  </div>
                )}
                <NextButton label={state.order[state.gameIdx + 1] ? "AVANTI ▶" : "RISULTATO FINALE ▶"} onClick={() => dispatch({ type: "NEXT" })} />
              </div>
            </Fit>
          )}
          {state.phase === "match_over" && <MatchOver state={state} onExit={() => onExit(state)} onAgain={onAgain ? () => onAgain(state) : undefined} />}
        </main>
        </div>
        <PixelWipe id={wipe} />
        {asking && onAbort && (
          <ConfirmModal
            title={state.config.solo ? "TORNARE ALLA HOME?" : "SEI SICURO DI VOLER TERMINARE LA SFIDA?"}
            text={state.config.solo ? "L'allenamento in corso andrà perso." : "La partita si chiude subito e il punteggio non viene salvato."}
            confirm={state.config.solo ? "SÌ, ESCI" : "SÌ, TERMINA"}
            onConfirm={() => {
              setAsking(false);
              onAbort();
            }}
            onCancel={() => setAsking(false)}
          />
        )}
        </VerdictCtx.Provider>
        </TimerClockCtx.Provider>
      </PlayCtx.Provider>
    </Stage>
  );
}

/**
 * A counter that goes up each time the turn passes to the other player (0 = no change seen yet): the key of the band
 * «TOCCA A …» that crosses the arena. A counter, never a timestamp, as React key.
 */
function useTurnSwap(turn: number | null): number {
  const [n, setN] = useState(0);
  const prev = useRef<number | null>(null);
  useEffect(() => {
    if (turn !== null && prev.current !== null && turn !== prev.current) setN((k) => k + 1);
    prev.current = turn;
  }, [turn]);
  return n;
}

function Draw({ state, onStart }: { state: MatchState; onStart: () => void }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (shown >= state.order.length) return;
    const t = window.setTimeout(() => {
      audio.play("slot");
      setShown((s) => s + 1);
    }, 650);
    return () => window.clearTimeout(t);
  }, [shown, state.order.length]);
  const done = shown >= state.order.length;
  return (
    <div className="splash enter">
      <div className="px c-accent" style={{ fontSize: 34 }}>
        {state.config.solo
          ? "ALLENAMENTO"
          : state.config.rounds !== undefined
            ? `SFIDA RAPIDA · ${state.config.rounds} ROUND A TESTA`
            : state.config.pick === "draft"
              ? "IL DRAFT"
              : state.config.pick === "manual"
                ? "I GIOCHI SCELTI"
                : "IL SORTEGGIO"}
      </div>
      <div className="draw-grid">
        {state.order.map((g, k) =>
          k < shown ? (
            <div key={`${g}${k}`} className="draw-card open" style={{ "--game": GAME_COLORS[g] } as CSSProperties}>
              <span className="n">{state.config.rounds !== undefined && state.order.length > 1 ? `ROUND ${k + 1}` : `GIOCO ${k + 1}`}</span>
              <GameIcon game={g} size={96} />
              {GAME_NAMES[g]}
              {state.config.pickedBy?.[k] !== undefined && (
                <span className={`picked-by ${state.config.pickedBy[k] === 0 ? "c-p1" : "c-p2"}`}>{state.config.players[state.config.pickedBy[k]!]}</span>
              )}
            </div>
          ) : (
            <div key={`${g}${k}`} className="draw-card closed">
              ?
            </div>
          ),
        )}
      </div>
      {state.config.yearFrom !== null && <div className="dim">Domande dal {state.config.yearFrom} in poi (elenchi e classifiche usano tutte le stagioni).</div>}
      {!state.config.solo &&
        (!done ? (
          <div className="coin-toss" aria-hidden />
        ) : state.config.pick === "draft" ? (
          <div className="draft-start px">
            <span>
              PRIMA SCELTA: <span className={state.coin === 0 ? "c-p2" : "c-p1"}>{state.config.players[1 - state.coin]}</span> · INIZIA{" "}
              <span className={state.coin === 0 ? "c-p1" : "c-p2"}>{state.config.players[state.coin]}</span>
            </span>
          </div>
        ) : (
          <CoinToss players={state.config.players} coin={state.coin} config={state.config} />
        ))}
      <div className={state.config.solo ? "" : "after-coin"} style={{ visibility: done ? "visible" : "hidden" }}>
        <NextButton label="SI PARTE ▶" onClick={onStart} />
      </div>
    </div>
  );
}

/**
 * Who starts (SPEC §3.2): a pixel coin with one face per player is tossed, spins in the air and lands on the face of
 * the starter. Transform and opacity only; with reduced motion it simply lies on the right face.
 */
function CoinToss({ players, coin, config }: { players: string[]; coin: number; config?: MatchState["config"] }) {
  useEffect(() => {
    const t = window.setTimeout(() => audio.play("coin"), 1450);
    return () => window.clearTimeout(t);
  }, []);
  const initial = (name: string | undefined) => (name ?? "?").trim().charAt(0).toUpperCase() || "?";
  return (
    <div className="coin-toss" role="img" aria-label={`Lancio della moneta: inizia ${players[coin]}`}>
      <div className="coin-stage">
        <div className="coin-shadow" />
        <div className="coin-arc">
          <div className={`coin land-${coin}`}>
            <span className="coin-face p1">{config ? <TeamAvatars members={sideMembers(config, 0)} size={64} side={0} /> : initial(players[0])}</span>
            <span className="coin-face p2">{config ? <TeamAvatars members={sideMembers(config, 1)} size={64} side={1} /> : initial(players[1])}</span>
          </div>
        </div>
      </div>
      <div className="px coin-result">
        MONETA: INIZIA <span className={coin === 0 ? "c-p1" : "c-p2"}>{players[coin]}</span>
      </div>
    </div>
  );
}

function MatchOver({ state, onExit, onAgain }: { state: MatchState; onExit: () => void; onAgain?: () => void }) {
  const [a, b] = state.scores;
  const winner = a === b ? null : a > b ? 0 : 1;
  if (state.config.solo) {
    const game = state.order[0]!;
    return (
      <>
        <Confetti count={40} />
        <Fit center>
          <div className="splash enter">
            <GameIcon game={game} size={130} />
            <div className="px c-accent" style={{ fontSize: 30 }}>
              ALLENAMENTO CONCLUSO
            </div>
            <div className="px dim">{GAME_NAMES[game]}</div>
            <div className="final-score">
              <span className="px">PUNTI</span>
              <span className="led big">{a}</span>
            </div>
            <div className="row">
              {onAgain && (
                <button className="btn ghost" onClick={onAgain}>
                  ANCORA ▶
                </button>
              )}
              <NextButton always label="TORNA ALLA HOME" onClick={onExit} />
            </div>
          </div>
        </Fit>
      </>
    );
  }
  return (
    <>
      <Confetti rain count={60} />
      <Fit center>
        <div className="splash enter">
          {winner === null ? (
            <div className="podium draw">
              <TeamAvatars members={sideMembers(state.config, 0)} size={110} side={0} mood="happy" />
              <Sprite name="trophy" size={150} className="blink-slow" />
              <TeamAvatars members={sideMembers(state.config, 1)} size={110} side={1} mood="happy" />
            </div>
          ) : (
            <div className="podium">
              <div className="podium-busts">
                {sideMembers(state.config, winner).map((m, k) => (
                  <AvatarBust key={k} avatar={m.avatar} size={sideMembers(state.config, winner).length > 1 ? 170 : 220} mood="cheer" label={`${m.name}, vincitore`} />
                ))}
              </div>
              <VoxelTrophy size={200} />
              <TeamAvatars members={sideMembers(state.config, (1 - winner) as 0 | 1)} size={84} side={(1 - winner) as 0 | 1} mood="sad" className="podium-loser" />
            </div>
          )}
          {/* who won, in one block: never two names stacked around the score (SPEC §3.7) */}
          <div className="mo-title">
            <span className="mo-kicker">{winner === null ? "FINE PARTITA" : "VINCE"}</span>
            {winner === null ? <span className="winner-name c-accent">PAREGGIO!</span> : <span className={`winner-name ${winner === 0 ? "c-p1" : "c-p2"}`}>{state.config.players[winner]}</span>}
          </div>
          <div className="mo-score">
            <span className={`mo-name c-p1 ${winner === 0 ? "won" : ""}`}>{state.config.players[0]}</span>
            <span className="led big">
              {a}–{b}
            </span>
            <span className={`mo-name c-p2 ${winner === 1 ? "won" : ""}`}>{state.config.players[1]}</span>
          </div>
          <div className="mo-table" role="table" aria-label="Punti per gioco">
            <span className="mo-h c-p1" role="columnheader">
              {state.config.players[0]}
            </span>
            <span className="mo-h" role="columnheader">
              GIOCO
            </span>
            <span className="mo-h c-p2" role="columnheader">
              {state.config.players[1]}
            </span>
            {state.order.map((g, k) => {
              const [x, y] = state.gamePoints[k]!;
              return (
                <div key={`${g}${k}`} role="row" style={{ display: "contents" }}>
                  <span className={`mo-pt c-p1 ${x > y ? "won" : ""}`}>+{x}</span>
                  <span className="mo-game">{GAME_NAMES[g]}</span>
                  <span className={`mo-pt c-p2 ${y > x ? "won" : ""}`}>+{y}</span>
                </div>
              );
            })}
          </div>
          <div className="row">
            {onAgain && (
              <button className="btn ghost" onClick={onAgain}>
                RIVINCITA ▶
              </button>
            )}
            <NextButton always label="TORNA ALLA HOME" onClick={onExit} />
          </div>
        </div>
      </Fit>
    </>
  );
}

export function LocalMatch({
  initial,
  ctx,
  onExit,
  onAgain,
  onAbort,
  tableMode,
  accounts,
}: {
  initial: MatchState;
  ctx: EngineCtx;
  onExit: (s: MatchState) => void;
  onAgain?: (s: MatchState) => void;
  onAbort?: () => void;
  tableMode?: boolean;
  /** The accounts playing (SPEC §16): statistics, rivalries and trophies are saved when the match is over. */
  accounts?: MatchAccounts;
}) {
  const { state, dispatch, timerStart } = useLocalMatch(initial, ctx);
  useWakeLock(true);
  const recorded = useRef(false);
  useEffect(() => {
    if (state.phase !== "match_over" || recorded.current) return;
    recorded.current = true;
    rememberSeen(usedIds(state));
    if (accounts && (accounts[0].length || accounts[1].length))
      void recordMatch(state, accounts, usedIds(state)).then((done) => announceTrophies(done));
  }, [state.phase, state, accounts]);
  return <MatchShell state={state} dispatch={dispatch} ctx={ctx} start={timerStart} onExit={onExit} onAgain={onAgain} onAbort={onAbort} tableMode={tableMode} />;
}

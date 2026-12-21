import { memo, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { createPortal } from "react-dom";
import type { BandiereItem, DischettoItem, FigurinaItem, FormazioneItem, IncrocioCriterion, IncrocioItem, MagliaItem, PlayerIdx, SetItem, SourceRef, StemmaItem, TestaItem, TiroSeccoItem } from "@trivela/protocol";
import { INCROCIO_MAX_TURNS, INCROCIO_POINTS, isTimed, type EngineCtx, type GameStateAny, type Intent, type MatchState } from "@trivela/engine";
import { AnswerBox, ConfirmModal, Copione, Dots, Fit, FitLine, NextButton, NumberPad, PhoneHint, Result, StateTimer, useCompact, usePlay, VoteBadge, WrongSaid } from "../components/ui";
import { Sprite } from "../components/sprites";
import { PlayerCard } from "../components/PlayerCard";
import { sideMembers, TeamAvatars } from "../components/Avatar";
import { HAPTIC, vibrate } from "../runtime/haptics";
import { useBackLayer } from "../runtime/nav";
import { surnameOf } from "@trivela/matcher";
import { teamLabel } from "./lineupLabel";

export interface GameProps {
  state: MatchState;
  /** Redacted game state (what the screen may show). */
  g: GameStateAny;
  dispatch: (i: Intent) => void;
  ctx: EngineCtx;
  start: number;
  tableMode?: boolean;
}

/** Names to print next to results: nobody's name in Allenamento, where there is no opponent to tell apart. */
const namesOf = (state: MatchState): [string, string] => (state.config.solo ? ["", ""] : state.config.players);

const pc = (p: PlayerIdx | null | undefined) => (p === 0 ? "c-p1" : p === 1 ? "c-p2" : "");

function TurnBar({ state, p, text = "TOCCA A", info, children }: { state: MatchState; p: PlayerIdx | null | undefined; text?: string; info?: string; children?: ReactNode }) {
  return (
    // the label stands on the side of the player on turn (left for the first, right for the second), like the HUD
    <div className={`turnbar ${p === 1 ? "side-p2" : ""}`}>
      {p !== null && p !== undefined && (
        <span key={p} className={`who ${pc(p)}`}>
          <span>
            {p === 0 && !state.config.solo ? "◀ " : ""}
            {text} {state.config.players[p]}
            {p === 1 ? " ▶" : ""}
          </span>
        </span>
      )}
      <span className="grow" />
      {children}
      {info && <span className="info">{info}</span>}
    </div>
  );
}

function RevealFooter({ g, state, dispatch, sources, solution }: { g: GameStateAny; state: MatchState; dispatch: (i: Intent) => void; sources?: SourceRef[]; solution?: ReactNode }) {
  return (
    <div className="reveal">
      <div className="reveal-row">
        <Result last={g.last} players={namesOf(state)} />
        {solution && <span className="solution">{solution}</span>}
        <span className="grow" />
        <NextButton onClick={() => dispatch({ type: "NEXT" })} />
      </div>
      <Copione text={g.script} sources={sources} />
    </div>
  );
}

/**
 * A button that ends something for good (HO FINITO, MI ARRENDO): it asks first, and it stays up in the turn bar, far
 * from the keyboard and from INVIA, so a slip of the thumb does not end the turn (v22).
 */
function ConfirmButton({ label, title, text, confirm, onConfirm }: { label: string; title: string; text: string; confirm: string; onConfirm: () => void }) {
  const { pad } = usePlay();
  const [asking, setAsking] = useState(false);
  const modal = asking && (
    <ConfirmModal
      fixed={pad}
      title={title}
      text={text}
      confirm={confirm}
      cancel="NO, CONTINUO"
      onConfirm={() => {
        setAsking(false);
        onConfirm();
      }}
      onCancel={() => setAsking(false)}
    />
  );
  return (
    <>
      <button className="btn small ko end-turn" onClick={() => setAsking(true)}>
        {label}
      </button>
      {/* on a controller the board is scaled: the question goes over the whole phone */}
      {modal && (pad ? createPortal(modal, document.body) : modal)}
    </>
  );
}

/** Without countdowns the player on turn can give up an answer (it counts as the time running out). */
function PassButton({ state, dispatch, player, label = "PASSO" }: { state: MatchState; dispatch: (i: Intent) => void; player: PlayerIdx | null; label?: string }) {
  if (isTimed(state.config) || player === null) return null;
  return (
    <button className="btn small ghost pass-btn" onClick={() => dispatch({ type: "SKIP", player })}>
      {label}
    </button>
  );
}

/* ------------------------------------------------------------ Tiro Secco */

/** The four options with the keyboard shortcuts, the reveal colours and the answers disabled on a read-only Screen. */
function FourOptions({ item, g, dispatch }: { item: { options: string[]; correct: number }; g: GameStateAny; dispatch: (i: Intent) => void }) {
  const { readonly } = usePlay();
  const reveal = g.stage === "reveal";
  const picked = Number(String(g.last?.detail ?? "").split(":")[1] ?? -1);
  useEffect(() => {
    if (reveal || readonly) return;
    const h = (e: KeyboardEvent) => {
      const k = "abcd1234".indexOf(e.key.toLowerCase());
      if (k >= 0 && !(e.target instanceof HTMLInputElement)) dispatch({ type: "ANSWER", payload: { choice: k % 4 } });
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [reveal, readonly, dispatch]);
  return (
    <div className="options">
      {item.options.map((o, k) => (
        <button
          key={k}
          style={{ "--i": k } as CSSProperties}
          className={`option ${reveal && k === item.correct ? "right" : ""} ${reveal && k === picked && k !== item.correct ? "wrongpick" : ""}`}
          disabled={reveal || readonly}
          onClick={() => dispatch({ type: "ANSWER", payload: { choice: k } })}
        >
          <span className="key">{"ABCD"[k]}</span>
          {o}
        </button>
      ))}
    </div>
  );
}

function TiroSecco({ state, g, dispatch, start }: GameProps) {
  const item = g.items[g.i] as TiroSeccoItem;
  return (
    <>
      <TurnBar state={state} p={g.turn} info={`DOMANDA ${g.i + 1}/${g.items.length}`} />
      <StateTimer state={state} start={start} />
      {item.tag === "scheda" && item.card ? (
        <SeasonCard key={g.i} c={item.card} />
      ) : (
        <div className="q-card" key={g.i}>
          {item.tag && TAG_LABEL[item.tag] && <div className={`q-tag ${item.tag}`}>{TAG_LABEL[item.tag]}</div>}
          <div className="q">{item.question}</div>
        </div>
      )}
      <FourOptions key={`o${g.i}`} item={item} g={g} dispatch={dispatch} />
      {g.stage === "reveal" && <RevealFooter g={g} state={state} dispatch={dispatch} sources={item.sources} />}
    </>
  );
}

/** The small label over a Tiro Secco question, by family (SPEC §4.1); the curiosities have none. */
const TAG_LABEL: Partial<Record<NonNullable<TiroSeccoItem["tag"]>, string>> = {
  record: "⚠ RECORD RARISSIMO",
  valore: "€ VALORE DELLA ROSA",
  campioni: "★ STAGIONE DEI CAMPIONI",
  confronto: "▲ CHI NE HA FATTI DI PIÙ?",
  nazionali: "◆ NAZIONALI E GRANDI PREMI",
};

/** Tiro Secco, «di chi è questa stagione?» (SPEC §4.1, v15): a league season of a player as an arcade scoreboard. */
function SeasonCard({ c }: { c: NonNullable<TiroSeccoItem["card"]> }) {
  const tiles: [string, number][] = [
    ["PARTITE", c.stats.presenze],
    ["GOL", c.stats.gol],
    ["ASSIST", c.stats.assist],
  ];
  return (
    <div className="stat-board">
      <div className="q-tag scheda">◆ DI CHI È QUESTA STAGIONE?</div>
      <div className="sb-head">
        <span className="sb-season">STAGIONE {c.season}</span>
        <span className="sb-comp">{c.competition.toUpperCase()}</span>
        <span className="sb-scope">{c.scope.toUpperCase()}</span>
      </div>
      <div className="sb-tiles">
        {tiles.map(([label, n]) => (
          <div key={label} className="sb-tile">
            <span className="sb-label">{label}</span>
            <span className="sb-num">{n}</span>
          </div>
        ))}
      </div>
      <div className="sb-role">
        RUOLO: <b>{c.role.toUpperCase()}</b>
        {c.nat && (
          <>
            {" "}
            · NAZIONALITÀ: <b>{c.nat.toUpperCase()}</b>
          </>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------ Indovina lo Stemma */

const VARIANT_LABEL: Record<StemmaItem["variant"], string> = {
  notext: "✂ SENZA SCRITTE",
  blur: "◌ SFOCATO",
  silhouette: "■ SILHOUETTE",
};

/**
 * Indovina lo Stemma (SPEC §4.15): the crest transformed offline on a pixel board, four clubs on the side. At the
 * reveal the real crest pops in, with the credit of its Commons file. Images are drawn `pixelated`.
 */
function Stemma({ state, g, dispatch, start }: GameProps) {
  const item = g.items[g.i] as StemmaItem;
  const reveal = g.stage === "reveal" && !!item.original;
  return (
    <>
      <TurnBar state={state} p={g.turn} info={`STEMMA ${g.i + 1}/${g.items.length}`} />
      <StateTimer state={state} start={start} />
      <div className="crest-layout" key={g.i}>
        <div className={`crest-board ${reveal ? "revealed" : ""}`}>
          <div className={`q-tag crest-tag ${item.variant}`}>{VARIANT_LABEL[item.variant]}</div>
          <div className="crest-stage">
            {reveal ? (
              <img className="crest-img original" src={`./${item.original}`} alt={`Stemma: ${item.team}`} />
            ) : (
              <img className={`crest-img ${item.variant}`} src={`./${item.image}`} alt="Stemma trasformato" />
            )}
          </div>
          {reveal && <div className="crest-team">{item.team}</div>}
        </div>
        <div className="crest-side">
          <div className="q">{item.question}</div>
          <FourOptions key={`o${g.i}`} item={item} g={g} dispatch={dispatch} />
        </div>
      </div>
      {reveal && <div className="crest-credit">Stemma: {item.credit}</div>}
      {g.stage === "reveal" && <RevealFooter g={g} state={state} dispatch={dispatch} sources={item.sources} />}
    </>
  );
}

/* ------------------------------------------------------------ Le Bandiere */

/**
 * Le Bandiere (SPEC §4.14): the eleven flags of a real line-up on the pitch for 5 seconds, then hidden; which team was
 * it? At the reveal the flags come back with the names. The flags are the `flag-icons` SVGs, loaded only by this game.
 */
function Bandiere({ state, g, dispatch, start }: GameProps) {
  const { readonly, pad } = usePlay();
  const item = g.items[g.i] as BandiereItem;
  const memo = g.stage === "memo";
  const reveal = g.stage === "reveal";
  const pts = spread(item.players);
  return (
    <div className="duo">
      {!pad && (
        <div className={`pitch flags-pitch ${memo ? "memo" : ""}`} key={g.i}>
          {item.players.map((p, k) => (
            <div key={k} className="pl" style={{ left: `${8 + pts[k]!.x * 84}%`, top: `${95 - pts[k]!.y * 92}%` }}>
              {p.flag ? <img className="flag" src={`./flags/${p.flag}.svg`} alt={p.nat || "bandiera"} draggable={false} /> : <span className="flag-q">?</span>}
              {reveal && <span className="pl-name">{p.name.split(" ").slice(-1)[0]}</span>}
            </div>
          ))}
        </div>
      )}
      <div className="side">
        <div className="q-card">
          {reveal ? (
            <>
              <div className="q">{item.team}</div>
              <div className="sub">
                {item.title} · {item.competition} · {item.date}
              </div>
              {item.formation && <div className="sub c-accent">Modulo {item.formation}</div>}
            </>
          ) : (
            <>
              <div className="q small">{memo ? "MEMORIZZA LE BANDIERE!" : "QUALE SQUADRA ERA IN CAMPO?"}</div>
              <div className="sub">
                Una formazione titolare {item.league} {item.season}
              </div>
            </>
          )}
        </div>
        <TurnBar state={state} p={g.turn} info={`FORMAZIONE ${g.i + 1}/${g.items.length}`} />
        <StateTimer state={state} start={start} />
        {memo && <div className="memo-note px blink">5 SECONDI…</div>}
        {!memo && (readonly && !reveal ? <PhoneHint /> : <FourOptions key={`o${g.i}`} item={item} g={g} dispatch={dispatch} />)}
        {reveal && <RevealFooter g={g} state={state} dispatch={dispatch} sources={item.sources} />}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------ Buzzer games */

/**
 * Indovina la Figurina (SPEC §4.16): the covered card. The photo is the last frame the clues have uncovered (a few big
 * pixels first, a portrait at the end); every clue fills one line of the card. The name plate stays «? ? ?».
 */
function MysteryCard({ item, shown, total, points, current }: { item: FigurinaItem; shown: number; total: number; points: number[]; current: boolean }) {
  const frame = item.frames[Math.min(shown, item.frames.length) - 1];
  return (
    <div className="fig-card">
      <div className="fig-photo">
        {frame ? <img key={frame} src={`./${frame}`} alt="" /> : <span className="px">?</span>}
      </div>
      <div className="fig-lines">
        <div className="fig-name px">? ? ?</div>
        {Array.from({ length: total }, (_, k) => {
          const text = k < shown ? item.clues[k] : undefined;
          const [label, value] = text ? [text.slice(0, text.indexOf(": ")), text.slice(text.indexOf(": ") + 2)] : ["", ""];
          return (
            <div key={k} className={`fig-line ${text ? "shown" : "hidden"} ${current && k === shown - 1 ? "current" : ""}`}>
              <span className="pts">{points[k]} PT</span>
              {text ? (
                <span className="fig-text">
                  <span className="fig-label">{label}</span>
                  <span className="fig-value">
                    {k === 1 && item.flag && <img className="pc-flag" src={`./flags/${item.flag}.svg`} alt="" />}
                    <FitLine text={value} min={0.55} />
                  </span>
                </span>
              ) : (
                <span>? ? ?</span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

/** A clue is plain text, or career steps "2018 Club; 2019 Club": each step becomes a badge with the year. */
function ClueText({ text }: { text: string }) {
  const steps = text.split("; ").map((x) => x.match(/^(\d{4}) (.+)$/));
  if (!steps.every(Boolean)) return <span>{text}</span>;
  return (
    <span className="steps">
      {steps.map((m, k) => (
        <span key={k} className="step">
          <b>{m![1]}</b>
          {m![2]}
        </span>
      ))}
    </span>
  );
}

export function ClueBuzzer({ state, g, dispatch, ctx, start, tableMode }: GameProps) {
  const { readonly, side: me, answerer } = usePlay();
  // a player's own device at a distance (v23): only its own button presses, only who buzzed answers
  const remote = me !== undefined;
  const mine = (p: PlayerIdx) => !remote || p === me;
  const item = g.items[g.i] as { clues: string[]; answer: { display: string }; sources: SourceRef[] };
  const points: number[] = g.points;
  const total = points.length;
  const canBuzz = (p: PlayerIdx) => (g.stage === "clues" || g.stage === "ready") && !g.out[p];
  const buzz = (p: PlayerIdx) => {
    if (!readonly && mine(p) && canBuzz(p)) {
      vibrate(HAPTIC.buzz);
      dispatch({ type: "BUZZ", player: p });
    }
  };
  // the listener is added once; it reads the latest `buzz` through a ref (it was re-added on every render)
  const buzzRef = useRef(buzz);
  buzzRef.current = buzz;
  useEffect(() => {
    if (readonly) return;
    const h = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement) return;
      if (me !== undefined) {
        // on its own device a player buzzes with any of the keys
        if (e.key === " " || e.key.toLowerCase() === "a" || e.key.toLowerCase() === "l") {
          e.preventDefault();
          buzzRef.current(me);
        }
        return;
      }
      if (e.key.toLowerCase() === "a") buzzRef.current(0);
      if (e.key.toLowerCase() === "l") buzzRef.current(1);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [readonly, me]);
  const side = (p: PlayerIdx) => {
    const hit = g.stage === "answering" && g.buzzer === p;
    const label = g.out[p] ? "FUORI" : hit ? "RISPONDE!" : g.winner === p ? "PRESO!" : g.locked?.[p] ? "FALSA PARTENZA" : "PREMI!";
    return (
      <button
        className={`buzz-btn ${p === 0 ? "p1" : "p2"} ${hit ? "hit" : ""} ${canBuzz(p) && g.stage === "clues" && mine(p) ? "live" : ""} ${readonly || !mine(p) ? "status" : ""} ${remote ? (p === me ? "mine" : "theirs") : ""}`}
        disabled={(!canBuzz(p) && !hit && g.winner !== p) || !mine(p)}
        onPointerDown={(e) => {
          e.preventDefault();
          buzz(p);
        }}
      >
        <span>
          {state.config.players[p]}
          <span className="big">{label}</span>
          {/* the keys of a computer keyboard: nothing to say on a touch screen */}
          <span className="buzz-key">{remote ? (p === me ? "tasto SPAZIO" : "") : readonly ? "dal telefono" : `tasto ${p === 0 ? "A" : "L"}`}</span>
        </span>
      </button>
    );
  };
  const solo = state.config.solo === true;
  const timed = isTimed(state.config);
  return (
    <div className={`buzz-layout ${tableMode ? "table-mode" : ""} ${solo ? "solo" : ""}`}>
      {side(0)}
      <Fit>
        <div className="view">
          <div className="turnbar">
            <span className="who c-accent">
              <span>
                {g.game === "mercato" ? "TRASFERIMENTO" : g.game === "figurina" ? "FIGURINA" : "CARRIERA"} {g.i + 1}/{g.items.length}
              </span>
            </span>
            <span className="grow" />
            {g.stage === "ready" && <span className="px blink c-accent">PRONTI…</span>}
            {g.stage === "clues" && readonly && (g.free || !timed) && <VoteBadge action="clue" />}
            {g.stage === "clues" && !readonly && (g.free || !timed) && (
              <button className={`btn small ${timed ? "ghost" : "next-clue"}`} onClick={() => dispatch({ type: "REVEAL_CLUE" })} disabled={timed && g.revealed >= total}>
                {g.revealed >= total ? "NESSUNO LO SA ▶" : timed ? "SCOPRI INDIZIO" : "PROSSIMO INDIZIO ▶"}
              </button>
            )}
          </div>
          <StateTimer state={state} start={start} />
          {g.game === "giramondo" && <div className="sub">Le squadre in ordine di primo arrivo, con l'anno.</div>}
          {g.game === "figurina" ? (
            g.stage === "reveal" && (item as FigurinaItem).card ? (
              <PlayerCard key={`r${g.i}`} card={(item as FigurinaItem).card!} wide />
            ) : (
              <MysteryCard key={g.i} item={item as FigurinaItem} shown={g.revealed} total={total} points={points} current={g.stage !== "reveal"} />
            )
          ) : (
          <div className="clues" key={g.i}>
            {Array.from({ length: total }, (_, k) => (
              <div key={k} className={`clue ${k < g.revealed ? "shown" : "hidden"} ${k === g.revealed - 1 && g.stage !== "reveal" ? "current" : ""}`}>
                <span className="pts">{points[k]} PT</span>
                {k < g.revealed || g.stage === "reveal" ? <ClueText text={item.clues[k]!} /> : <span>? ? ?</span>}
              </div>
            ))}
          </div>
          )}
          {g.stage === "clues" && g.last && !g.last.ok && (
            <WrongSaid text={g.last.said} who={namesOf(state)[g.last.player as PlayerIdx]} />
          )}
          {g.stage === "answering" && (
            <div className="col" style={{ gap: 10 }}>
              <TurnBar state={state} p={g.buzzer} text="RISPONDE" />
              {readonly || (remote && !(g.buzzer === me && answerer)) ? <PhoneHint /> : <AnswerBox index={ctx.index} placeholder="Chi è?" prompt={`${state.config.players[g.buzzer as PlayerIdx]}, chi è? · ${item.clues[g.revealed - 1] ?? ""}`} timer={<StateTimer state={state} start={start} />} actions={<PassButton state={state} dispatch={dispatch} player={g.buzzer} label="NON LO SO" />} onSubmit={(text) => dispatch({ type: "ANSWER", player: g.buzzer, payload: { text } })} />}
              {!readonly && (!remote || (g.buzzer === me && answerer)) && <PassButton state={state} dispatch={dispatch} player={g.buzzer} label="NON LO SO" />}
            </div>
          )}
          {g.stage === "reveal" && (
            <>
              {g.game !== "figurina" && <div className="big-answer">{item.answer.display}</div>}
              <RevealFooter g={g} state={state} dispatch={dispatch} sources={item.sources} />
            </>
          )}
        </div>
      </Fit>
      {solo ? <div /> : side(1)}
    </div>
  );
}

/* ------------------------------------------------------------ Testa a Testa */

/** "64,3 mln €" -> [64.3, 1 decimal, " mln €"]: the number of a value label, to roll it up when it comes out. */
function splitLabel(label: string): { n: number; dec: number; rest: string; head: string } | null {
  const m = label.match(/^(\D*?)(\d+(?:,\d+)?)(.*)$/);
  if (!m) return null;
  const dec = m[2]!.includes(",") ? m[2]!.split(",")[1]!.length : 0;
  return { head: m[1]!, n: Number(m[2]!.replace(",", ".")), dec, rest: m[3]! };
}

/** The value of the challenger rolls up from zero when it is revealed, like an arcade counter (off with reduced motion). */
function RollingValue({ label }: { label: string }) {
  const [shown, setShown] = useState(label);
  useEffect(() => {
    const parts = splitLabel(label);
    if (!parts || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      setShown(label);
      return;
    }
    const t0 = performance.now();
    let raf = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - t0) / 650);
      const v = parts.n * (1 - Math.pow(1 - t, 3));
      setShown(`${parts.head}${v.toFixed(parts.dec).replace(".", ",")}${parts.rest}`);
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [label]);
  return <>{shown}</>;
}

function TtCard({ who, role, value, stamp, color }: { who: TestaItem["chain"][0]; role: "champion" | "challenger"; value: ReactNode; stamp?: "ok" | "ko"; color?: string }) {
  return (
    <div className={`tt-card ${role}`} key={`${role}-${who.id}`} style={color ? ({ "--tt-active": color } as CSSProperties) : undefined}>
      <span className="tt-tag">{role === "champion" ? "IN CAMPO" : "SFIDANTE"}</span>
      <Sprite name="face" size={72} className="tt-face" />
      <span className="tt-name">{who.name}</span>
      <span className={`tt-value ${who.label === null ? "q" : ""}`}>{value}</span>
      {stamp && <span className={`tt-stamp ${stamp}`}>{stamp === "ok" ? "✓" : "✗"}</span>}
    </div>
  );
}

/**
 * Testa a Testa (SPEC §4.11): the arena of a duel. The player IN CAMPO holds his value, the SFIDANTE hides his; the one
 * on turn says MORE or LESS. Below, the eight steps of the chain, closer and closer, coloured by who answered them.
 */
function TestaATesta({ state, g, dispatch, start }: GameProps) {
  const { readonly } = usePlay();
  const item = g.items[0] as TestaItem;
  const k: number = g.k;
  const steps = item.chain.length - 1;
  const results = g.results as { player: PlayerIdx; ok: boolean; up: boolean }[];
  const guessing = g.stage === "guess";
  const lastResult = results[results.length - 1];
  const champion = item.chain[k - 1]!;
  const challenger = item.chain[k]!;
  const turn = g.turn as PlayerIdx;
  const color = turn === 0 ? "var(--p1)" : "var(--p2)";
  const names = namesOf(state);
  const choose = (choice: 0 | 1) => dispatch({ type: "ANSWER", payload: { choice } });
  const chooseRef = useRef(choose);
  chooseRef.current = choose;
  useEffect(() => {
    if (readonly || !guessing) return;
    const h = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement) return;
      if (e.key === "ArrowUp" || e.key === "+") chooseRef.current(1);
      else if (e.key === "ArrowDown" || e.key === "-") chooseRef.current(0);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [readonly, guessing]);
  const stamp = guessing ? undefined : lastResult?.ok ? "ok" : "ko";
  return (
    <div className="tt-arena" style={{ "--tt-active": color } as CSSProperties}>
      <div className="tt-marquee">
        <span className="tt-title">{item.title}</span>
        <span className="tt-def">{item.definition}</span>
      </div>
      <TurnBar state={state} p={g.stage === "reveal" ? null : turn} info={`LIVELLO ${Math.min(k, steps)}/${steps}`} />
      <StateTimer state={state} start={start} />
      <div className="tt-ring">
        <TtCard who={champion} role="champion" value={champion.label} />
        <div className="tt-vs" aria-hidden>
          <i className="spark a" />
          <span>VS</span>
          <i className="spark b" />
        </div>
        <TtCard
          who={challenger}
          role="challenger"
          color={g.stage === "reveal" ? undefined : color}
          value={challenger.label === null ? "???" : <RollingValue label={challenger.label} />}
          stamp={stamp}
        />
      </div>
      <div className="tt-track" aria-label="La catena">
        {Array.from({ length: steps }, (_, j) => {
          const r = results[j];
          const now = guessing && j === k - 1;
          return (
            <span
              key={j}
              className={`tt-bead ${r ? `done ${r.player === 0 ? "p1" : "p2"} ${r.ok ? "" : "ko"}` : ""} ${now ? "now" : ""}`}
              style={{ "--heat": `hsl(${130 - j * 17} 90% 55%)` } as CSSProperties}
            >
              {r ? (r.ok ? (r.up ? "▲" : "▼") : "✗") : j + 1}
            </span>
          );
        })}
      </div>
      {guessing &&
        (readonly ? (
          <PhoneHint />
        ) : (
          <div className="tt-buttons">
            <button className="btn tt-more" onClick={() => choose(1)}>
              ▲ PIÙ
            </button>
            <button className="btn tt-less" onClick={() => choose(0)}>
              ▼ MENO
            </button>
          </div>
        ))}
      {g.stage === "feedback" && (
        <div className="tt-banner ok">
          GIUSTO! +1 · ORA TOCCA A {state.config.solo ? names[0] || "TE" : names[turn === 0 ? 1 : 0]}
        </div>
      )}
      {g.stage === "reveal" && (
        <>
          <div className={`tt-banner ${g.last?.ok ? "draw" : "win"}`}>
            {g.last?.complete
              ? "CATENA COMPLETA! NESSUNO SBAGLIA"
              : g.last?.winner !== undefined
                ? `${names[g.last.winner as PlayerIdx] || "L'AVVERSARIO"} VINCE IL DUELLO +3`
                : `${results.filter((r) => r.ok).length} DI FILA`}
          </div>
          <div className="tt-ladder">
            {item.chain.map((c, j) => (
              <span key={j} className={j <= k ? "played" : ""}>
                <b>{c.name}</b> {c.label}
              </span>
            ))}
          </div>
          <RevealFooter g={g} state={state} dispatch={dispatch} sources={item.sources} />
        </>
      )}
    </div>
  );
}

/* ------------------------------------------------------------ La Decina */

function Members({ item, said }: { item: SetItem; said: { id: string }[] }) {
  const ids = new Set(said.map((s) => s.id));
  return (
    <div className="members">
      {item.members.map((m) => (
        <span key={m.id} className={ids.has(m.id) ? "said" : ""}>
          {m.name}
        </span>
      ))}
    </div>
  );
}

function Decina({ state, g, dispatch, ctx, start }: GameProps) {
  const { readonly } = usePlay();
  const compact = useCompact();
  const item = g.item as SetItem;
  const final = g.stage === "final";
  const said = g.said as { id: string; name: string; player: PlayerIdx }[];
  return (
    <>
      <div className="q-card">
        <div className="q small">{item.title}</div>
        {item.description && <div className="sub">{item.description}</div>}
      </div>
      <TurnBar state={state} p={final ? null : g.turn} info={`${said.length}/10`}>
        {([0, 1] as const).filter((p) => !state.config.solo || p === 0).map((p) => (
          <span key={p} className={`lives ${pc(p)}`} title="errori rimasti">
            {g.out[p] ? "FUORI" : "♥".repeat(2 - g.errors[p]) + "♡".repeat(g.errors[p])}
          </span>
        ))}
      </TurnBar>
      <StateTimer state={state} start={start} />
      {compact && !final ? (
        <Dots dots={Array.from({ length: 10 }, (_, k) => ({ label: String(k + 1), name: said[k]?.name, owner: said[k]?.player }))} hint={said.length ? `ULTIMO: ${said[said.length - 1]!.name}` : undefined} />
      ) : (
        <div className="slots">
          {Array.from({ length: 10 }, (_, k) => (
            <div key={k} className={`chip ${said[k] ? pc(said[k]!.player) : "empty"}`}>
              {said[k]?.name ?? k + 1}
            </div>
          ))}
        </div>
      )}
      {g.stage === "ask" && (readonly ? <PhoneHint /> : <AnswerBox key={`${g.turn}-${said.length}-${g.errors.join()}`} index={ctx.index} prompt={item.title} timer={<StateTimer state={state} start={start} />} actions={<PassButton state={state} dispatch={dispatch} player={g.turn} />} onSubmit={(text) => dispatch({ type: "ANSWER", payload: { text } })} />)}
      {g.stage === "ask" && !readonly && <PassButton state={state} dispatch={dispatch} player={g.turn} />}
      {g.stage === "feedback" && <Result last={g.last} players={namesOf(state)} />}
      {final && (
        <>
          <Members item={item} said={said} />
          <RevealFooter g={g} state={state} dispatch={dispatch} sources={item.sources} />
        </>
      )}
    </>
  );
}

/* ------------------------------------------------------------ L'Asta */

function Asta({ state, g, dispatch, ctx, start }: GameProps) {
  const { readonly } = usePlay();
  const compact = useCompact();
  const item = g.item as SetItem;
  const [amount, setAmount] = useState(1);
  const current = g.bid?.amount ?? 0;
  useEffect(() => setAmount(Math.min(g.max, current + 1)), [current, g.max, g.k]);
  return (
    <>
      <div className="q-card">
        <div className="q small">{item.title}</div>
        {item.description && <div className="sub">{item.description}</div>}
      </div>
      {g.stage === "bidding" && (
        <>
          <TurnBar state={state} p={g.turn} text="RILANCIA" info={`CATEGORIA ${g.k + 1}/${g.items.length}`} />
          <div className="row">
            <span className="px">PUNTATA ATTUALE</span>
            <span className={`led big ${current ? pc(g.bid.player) : ""}`}>{current || "–"}</span>
            {current > 0 && <span className={`px ${pc(g.bid.player)}`}>{state.config.players[g.bid.player as PlayerIdx]}</span>}
          </div>
          {readonly ? (
            <PhoneHint text="Si rilancia dal telefono" />
          ) : (
            <div className="bid">
              <button className="btn ghost sq" onClick={() => setAmount((a) => Math.max(current + 1, a - 1))}>
                −
              </button>
              <span className="led big">{amount}</span>
              <button className="btn ghost sq" onClick={() => setAmount((a) => Math.min(g.max, a + 1))}>
                +
              </button>
              <button className="btn" onClick={() => dispatch({ type: "BID", player: g.turn, amount })}>
                NE DICO {amount}
              </button>
              {!state.config.solo && (
                <button className="btn ko" onClick={() => dispatch({ type: "PASS", player: g.turn })}>
                  PASSO
                </button>
              )}
            </div>
          )}
        </>
      )}
      {g.stage === "proving" && (
        <>
          <TurnBar state={state} p={g.turn} text="DEVE DIRNE" info={`${g.said.length}/${g.bid.amount}`}>
            {!readonly && (
              <ConfirmButton
                label="MI ARRENDO"
                title="TI ARRENDI?"
                text={`Ne hai detti ${g.said.length} su ${g.bid.amount}: arrendendoti la puntata va all'avversario.`}
                confirm="SÌ, MI ARRENDO"
                onConfirm={() => dispatch({ type: "FINISH" })}
              />
            )}
          </TurnBar>
          <StateTimer state={state} start={start} />
          {compact ? (
            <Dots dots={Array.from({ length: g.bid.amount as number }, (_, k) => ({ label: String(k + 1), name: g.said[k]?.name, owner: g.said[k] ? (g.turn as PlayerIdx) : undefined }))} hint={g.said.length ? `ULTIMO: ${g.said[g.said.length - 1].name}` : undefined} />
          ) : (
            <div className="slots">
              {Array.from({ length: g.bid.amount }, (_, k) => (
                <div key={k} className={`chip ${g.said[k] ? pc(g.turn) : "empty"}`}>
                  {g.said[k]?.name ?? k + 1}
                </div>
              ))}
            </div>
          )}
          <WrongSaid text={g.wrong?.text} who={namesOf(state)[g.wrong?.player as PlayerIdx]} />
          {readonly ? <PhoneHint /> : <AnswerBox index={ctx.index} prompt={`${g.said.length}/${g.bid.amount} · ${item.title}`} timer={<StateTimer state={state} start={start} />} onSubmit={(text) => dispatch({ type: "ANSWER", payload: { text } })} />}
        </>
      )}
      {g.stage === "reveal" && (
        <>
          <Members item={item} said={g.said} />
          <RevealFooter g={g} state={state} dispatch={dispatch} sources={item.sources} />
        </>
      )}
    </>
  );
}

/* ------------------------------------------------------------ Dal Dischetto */

function Dischetto({ state, g, dispatch, ctx, start }: GameProps) {
  const { readonly } = usePlay();
  const compact = useCompact();
  const item = g.item as DischettoItem;
  const final = g.stage === "final";
  const top = item.ranking.filter((r) => r.rank <= 10);
  const owners = new Map((g.said as { id: string; player: PlayerIdx }[]).map((s) => [s.id, s.player]));
  // Players tied at the last useful place share the places left in the top 10.
  const sure = top.filter((r) => r.rank < 10);
  const tied = top.filter((r) => r.rank === 10);
  const tiedSaid = (g.said as { id: string; name: string; player: PlayerIdx }[]).filter((x) => !sure.some((r) => r.id === x.id));
  const tiedRest = tied.filter((r) => !tiedSaid.some((x) => x.id === r.id));
  const places = Math.max(0, 10 - sure.length);
  const rows = [
    ...sure.map((r) => ({ pos: r.rank, value: r.value, label: r.label, name: owners.has(r.id) || final ? r.name : "", owner: r.id ? owners.get(r.id) : undefined })),
    ...Array.from({ length: Math.min(places, tied.length) }, (_, k) => {
      const hit = tiedSaid[k];
      const shown = hit ? tied.find((r) => r.id === hit.id) : final ? tiedRest[k - tiedSaid.length] : undefined;
      return { pos: sure.length + 1, value: tied[0]!.value, label: shown?.label ?? (tied.length === 1 ? tied[0]!.label : undefined), name: hit?.name ?? shown?.name ?? "", owner: hit?.player };
    }),
  ];
  const spare = final ? tiedRest.slice(Math.max(0, places - tiedSaid.length)) : [];
  return (
    <>
      <div className="q-card">
        <div className="q small">{item.title}</div>
        <div className="sub">
          {item.hint} {tied.length > places && `In ${tied.length} a pari merito per ${places === 1 ? "l'ultimo posto" : `gli ultimi ${places} posti`}. `}
          <span style={{ opacity: 0.7 }}>· {item.definition}</span>
        </div>
      </div>
      <TurnBar state={state} p={final ? null : g.turn} text="TIRA">
        {([0, 1] as const).filter((p) => !state.config.solo || p === 0).map((p) => (
          <span key={p} className={`kicks ${pc(p)}`}>
            {state.config.players[p]}
            {Array.from({ length: 5 }, (_, k) => (
              <i key={k} className={g.kicks[p][k] === undefined ? "" : g.kicks[p][k] ? "in" : "out"} />
            ))}
          </span>
        ))}
      </TurnBar>
      <StateTimer state={state} start={start} />
      {compact && !final ? (
        <Dots dots={rows.map((r) => ({ label: `${r.pos}°`, name: r.name, owner: r.owner, sub: r.value >= 0 && (r.label || r.owner !== undefined) ? shortValue(r.label ?? String(r.value)) : undefined }))} />
      ) : (
      <div className="ranking" style={{ gridTemplateRows: `repeat(${Math.ceil(rows.length / 2)}, auto)` }}>
        {rows.map((r, k) => (
          <div key={k} className={`rank ${r.owner !== undefined ? pc(r.owner) : r.name ? "shown" : "mystery"}`}>
            <span className="pos">{r.pos}</span>
            <span className="name">{r.name || "? ? ? ? ?"}</span>
            <span className="val">{r.value >= 0 ? r.label ?? `${r.value} ${item.unit}` : ""}</span>
          </div>
        ))}
      </div>
      )}
      {spare.length > 0 && <div className="sub">A pari merito, valevano anche: {spare.map((r) => r.name).join(", ")}.</div>}
      {g.stage === "ask" && (readonly ? <PhoneHint /> : <AnswerBox key={g.shots.join()} index={ctx.index} prompt={item.title} timer={<StateTimer state={state} start={start} />} actions={<PassButton state={state} dispatch={dispatch} player={g.turn} label="NON TIRO" />} onSubmit={(text) => dispatch({ type: "ANSWER", payload: { text } })} submitLabel="TIRA!" />)}
      {g.stage === "ask" && !readonly && <PassButton state={state} dispatch={dispatch} player={g.turn} label="NON TIRO" />}
      {g.stage === "feedback" && (
        <>
          <div className={`shout ${g.last?.ok ? "c-ok" : "c-ko"}`}>{g.last?.ok ? "GOOOL!" : "PARATA!"}</div>
          {!g.last?.ok && <WrongSaid text={g.last?.said} who={namesOf(state)[g.last?.player as PlayerIdx]} />}
        </>
      )}
      {final && <RevealFooter g={g} state={state} dispatch={dispatch} sources={item.sources} />}
    </>
  );
}

/** The number of a value label, for a square («44 partite» → «44»). */
function shortValue(label: string): string {
  const m = label.match(/[\d.,]+/);
  return m ? m[0] : label.slice(0, 4);
}

/* ------------------------------------------------------------ La Formazione */

/** Nudge apart the players whose roles sit on the same spot, so names never overlap. */
function spread(players: { x: number; y: number }[]): { x: number; y: number }[] {
  const pts = players.map((p) => ({ x: p.x, y: p.y }));
  const clamp = (v: number) => Math.min(0.97, Math.max(0.03, v));
  for (let n = 0; n < 12; n++) {
    for (let a = 0; a < pts.length; a++) {
      for (let b = a + 1; b < pts.length; b++) {
        const A = pts[a]!;
        const B = pts[b]!;
        const dx = Math.abs(A.x - B.x);
        if (Math.abs(A.y - B.y) >= 0.11 || dx >= 0.24) continue;
        const push = (0.24 - dx) / 2 + 0.004;
        const dir = A.x <= B.x ? -1 : 1;
        A.x = clamp(A.x + dir * push);
        B.x = clamp(B.x - dir * push);
      }
    }
  }
  return pts;
}

function Formazione({ state, g, dispatch, ctx, start }: GameProps) {
  const { readonly, pad } = usePlay();
  const item = g.item as FormazioneItem;
  if (g.stage === "choose") {
    return (
      <div className="splash">
        <div className="q-card">
          <div className="q">{item.title}</div>
          <div className="sub">
            {item.competition} · {item.date}
          </div>
        </div>
        <TurnBar state={state} p={g.starter} text="SCEGLIE LA SQUADRA:" />
        {readonly ? (
          <PhoneHint text="Si sceglie dal telefono" />
        ) : (
          <div className="row">
            {item.teams.map((t, k) => (
              <button key={k} className={`btn ${k === 0 ? "p1" : "p2"}`} onClick={() => dispatch({ type: "CHOOSE", value: k })}>
                {t.name}
              </button>
            ))}
          </div>
        )}
      </div>
    );
  }
  const team = item.teams[g.teamOf[g.turn] as 0 | 1];
  const reveal = g.stage === "reveal";
  const pts = spread(team.players);
  return (
    <div className="duo">
      {!pad && (
        <div className="pitch" key={g.round}>
          {team.players.map((p, k) => (
            <div key={k} className={`pl ${p.hidden ? (g.found.includes(p.id) ? "found" : reveal ? "" : "hidden") : ""}`} style={{ left: `${8 + pts[k]!.x * 84}%`, top: `${95 - pts[k]!.y * 92}%` }}>
              <div className="shirt">{p.number ?? ""}</div>
              {p.name ? p.name.split(" ").slice(-1)[0] : "???"}
            </div>
          ))}
        </div>
      )}
      <div className="side">
        <div className="q-card">
          <div className="q small">{item.title}</div>
          <div className="sub">
            {item.competition} · {item.date}
          </div>
          <div className="sub c-accent">
            {teamLabel(team.name, team.formation)}
          </div>
        </div>
        <TurnBar state={state} p={g.turn} info={`TROVATI ${g.found.length}/5`}>
          {g.stage === "play" && !readonly && (
            <ConfirmButton
              label="HO FINITO"
              title="HAI FINITO?"
              text={`Hai trovato ${g.found.length} titolari su 5. Il turno finisce qui e passa all'avversario.`}
              confirm="SÌ, HO FINITO"
              onConfirm={() => dispatch({ type: "FINISH" })}
            />
          )}
        </TurnBar>
        <StateTimer state={state} start={start} />
        {g.stage === "play" &&
          (readonly ? (
            <PhoneHint />
          ) : (
            <>
              <WrongSaid text={g.wrong?.text} who={namesOf(state)[g.wrong?.player as PlayerIdx]} />
              <AnswerBox index={ctx.index} placeholder="Un titolare oscurato" prompt={`${teamLabel(team.name, team.formation)} · trovati ${g.found.length}/5 · ${item.title}`} timer={<StateTimer state={state} start={start} />} onSubmit={(text) => dispatch({ type: "ANSWER", payload: { text } })} />
            </>
          ))}
        {reveal && <RevealFooter g={g} state={state} dispatch={dispatch} sources={item.sources} />}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------ La Maglia */

function Maglia({ state, g, dispatch, start }: GameProps) {
  const { readonly, pad } = usePlay();
  const item = g.items[g.i] as MagliaItem;
  const reveal = g.stage === "reveal";
  const surname = item.player.split(" ").slice(1).join(" ") || item.player;
  return (
    <div className="duo">
      {!pad && (
        <div className={`shirt-big ${pc(g.turn)}`} key={g.i}>
          <svg viewBox="0 0 43 47" shapeRendering="crispEdges" aria-hidden>
            <path fill="currentColor" d="M10 0h8v3h7V0h8l10 9-6 8-5-3v33H11V14l-5 3-6-8z" />
            <path fill="rgba(0,0,0,.25)" d="M11 43h21v4H11z" />
            <path fill="#fcf2dd" d="M18 0h7v3h-7z" />
          </svg>
          <div className="back">
            <FitLine className="surname" text={surname.toUpperCase()} min={0.5} />
            <span className={`num ${reveal ? "pop" : "q"}`}>{reveal ? item.answer.display : "?"}</span>
          </div>
        </div>
      )}
      <div className="side">
        <TurnBar state={state} p={g.turn} info={`MAGLIA ${g.i + 1}/${g.items.length}`} />
        <StateTimer state={state} start={start} />
        <div className="q-card">
          <div className="q small">{item.question}</div>
        </div>
        {!reveal && (readonly ? <PhoneHint /> : <NumberPad key={g.i} onSubmit={(text) => dispatch({ type: "ANSWER", payload: { text } })} />)}
        {reveal && <RevealFooter g={g} state={state} dispatch={dispatch} sources={item.sources} solution={<>NUMERO {item.answer.display}</>} />}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------ L'Incrocio */

type IncrocioCell = { player: PlayerIdx; id: string; name: string } | null;

/** The icon of a criterion: a shirt for a club, the flag of a country, a whistle for a coach, a ball or a coin for a fact. */
function CritIcon({ c }: { c: IncrocioCriterion }) {
  if (c.flag) return <img className="inc-flag" src={`./flags/${c.flag}.svg`} alt="" />;
  const fact = c.id.split(":").pop() ?? "";
  const name = c.kind === "club" ? "maglia" : c.kind === "coach" ? "whistle" : fact.startsWith("mv") ? "mercato" : fact.endsWith("_play") ? "formazione" : "ball";
  return <Sprite name={name} size={30} className="inc-ico" />;
}

/**
 * A header of the grid (v28, SPEC §4.18): the icon, the short name and the caption, each on one line, shrinking to fit
 * and never wrapping. The full label stays for screen readers, the prompt of the answer and the reveal.
 */
function CritHead({ c, dir }: { c: IncrocioCriterion; dir: "row" | "col" }) {
  return (
    <div className={`inc-plaque ${dir} ${c.kind}`} aria-label={c.label} title={c.label}>
      <CritIcon c={c} />
      <FitLine className="inc-short" text={c.short ?? c.label} min={0.55} />
      {c.cap && <FitLine className="inc-cap" text={c.cap} min={0.55} />}
    </div>
  );
}

/** The surname of a full name as it is written («Eusebio Di Francesco» → «Di Francesco»), the matcher's own rule. */
function surnameOfName(name: string): string {
  const parts = name.trim().split(/\s+/);
  const n = surnameOf(parts.map((x) => x.toLowerCase())).split(" ").length;
  return parts.slice(-n).join(" ");
}

/**
 * L'Incrocio (SPEC §4.18, v28): a square 4×4 grid in pixel art. The corner holds the state of the game, the top row and
 * the left column the criteria, and the nine cells stand in the goal; a cell taken shows the player's colour, the
 * avatar and the surname he wrote; three in a row light up as a goal. No text ever wraps (`FitLine`).
 */
function Incrocio({ state, g, dispatch, ctx, start }: GameProps) {
  const { readonly, pad } = usePlay();
  const [info, setInfo] = useState(false);
  useBackLayer(info, () => setInfo(false));
  const item = g.item as IncrocioItem;
  const board = g.board as IncrocioCell[];
  const final = g.stage === "final";
  const cell = g.cell as number | null;
  const line = (g.line as number[] | null) ?? [];
  const taken = board.filter(Boolean).length;
  const canPick = !readonly && g.stage === "ask" && !final;
  const turnNo = Math.min(INCROCIO_MAX_TURNS, ((g.turns as number | undefined) ?? 0) + 1);
  const infoModal = info && (
    <div className={`modal-back ${pad ? "fixed" : ""}`} role="dialog" aria-modal="true" aria-label="Le finestre dei dati" onPointerDown={(e) => e.target === e.currentTarget && setInfo(false)}>
      <div className="modal">
        <div className="modal-title">LE FINESTRE DEI DATI</div>
        <div className="modal-text">
          ALLENATORI: dalla stagione 2012/13. SQUADRE: anche prima, dai trasferimenti e dalle carriere note. NAZIONALI E TORNEI: la finestra è scritta sotto il nome.
        </div>
        <div className="modal-actions">
          <button className="btn" autoFocus onClick={() => setInfo(false)}>
            HO CAPITO
          </button>
        </div>
      </div>
    </div>
  );
  return (
    <div className={`incrocio ${pad ? "on-pad" : ""}`}>
      <TurnBar state={state} p={final ? null : g.turn} />
      <StateTimer state={state} start={start} />
      <div className="inc-board">
        <div className="inc-corner" aria-label={`Turno ${turnNo} di ${INCROCIO_MAX_TURNS}, ${taken} caselle su 9`}>
          <FitLine className="inc-corner-turn" text={`TURNO ${turnNo}/${INCROCIO_MAX_TURNS}`} />
          <FitLine className="inc-corner-n" text={`${taken}/9`} />
          <FitLine className="inc-corner-tris" text={`TRIS +${INCROCIO_POINTS.tris}`} />
        </div>
        <div className="inc-cols">
          {item.cols.map((c) => (
            <CritHead key={c.id} c={c} dir="col" />
          ))}
        </div>
        <div className="inc-rows">
          {item.rows.map((r) => (
            <CritHead key={r.id} c={r} dir="row" />
          ))}
        </div>
        <div className="inc-goal3d">
          <div className="inc-net" role="grid" aria-label="La porta: tre righe per tre colonne">
            {item.rows.flatMap((r, ri) =>
              item.cols.map((col, ci) => {
                const k = ri * 3 + ci;
                const b = board[k];
                // at the end, one known answer per empty cell (never a soft one, SPEC §4.18)
                const example = final && !b ? (item.cells[k] ?? []).find((m) => !m.soft)?.name : undefined;
                return (
                  <button
                    key={k}
                    type="button"
                    role="gridcell"
                    className={`inc-cell ${b ? `taken p${(b.player as number) + 1}` : ""} ${cell === k ? "sel" : ""} ${line.includes(k) ? "tris" : ""}`}
                    disabled={!canPick || !!b}
                    aria-label={`${r.label} e ${col.label}${b ? `: ${b.name}` : example ? `: per esempio ${example}` : ""}`}
                    onClick={() => dispatch({ type: "CHOOSE", value: k, player: g.turn })}
                  >
                    {b ? (
                      <>
                        <TeamAvatars members={sideMembers(state.config, b.player as 0 | 1).slice(0, 1)} size={34} side={b.player as 0 | 1} className="inc-ava" />
                        <FitLine className="inc-name" text={surnameOfName(b.name)} min={0.55} />
                      </>
                    ) : example ? (
                      <FitLine className="inc-hint" text={surnameOfName(example)} min={0.55} />
                    ) : cell === k ? (
                      <span className="inc-aim">◎</span>
                    ) : null}
                  </button>
                );
              }),
            )}
          </div>
        </div>
        <div className="inc-grass" aria-hidden />
      </div>
      {/* the window of the clubs and coaches, always in sight on one line; the whole text in a dialog (SPEC §4.18) */}
      <div className="inc-window">
        <FitLine text="ALLENATORI DAL 2012/13 · SQUADRE ANCHE PRIMA" short="ALLENATORI DAL 2012/13" min={0.6} />
        <button type="button" className="inc-info" aria-label="Le finestre dei dati" onClick={() => setInfo(true)}>
          i
        </button>
      </div>
      {infoModal && (pad ? createPortal(infoModal, document.body) : infoModal)}
      {g.stage === "ask" && readonly && <PhoneHint />}
      {canPick && cell === null && <FitLine className="inc-pick" text={`${state.config.players[g.turn as PlayerIdx]}, TOCCA UNA CASELLA DELLA PORTA`} short="TOCCA UNA CASELLA" />}
      {canPick && cell !== null && (
        <AnswerBox
          key={`${g.turn}-${cell}-${taken}-${g.misses}`}
          index={ctx.index}
          placeholder="Un calciatore"
          prompt={`${item.rows[Math.floor(cell / 3)]!.label} × ${item.cols[cell % 3]!.label}`}
          timer={<StateTimer state={state} start={start} />}
          actions={<PassButton state={state} dispatch={dispatch} player={g.turn} />}
          onSubmit={(text) => dispatch({ type: "ANSWER", payload: { text } })}
        />
      )}
      {canPick && cell === null && <PassButton state={state} dispatch={dispatch} player={g.turn} />}
      {g.stage === "feedback" && <Result last={g.last} players={namesOf(state)} />}
      {final && (
        <RevealFooter
          g={g}
          state={state}
          dispatch={dispatch}
          sources={item.sources}
          solution={g.winner !== null && g.winner !== undefined ? <>TRIS DI {state.config.players[g.winner as PlayerIdx]}!</> : <>NESSUN TRIS</>}
        />
      )}
    </div>
  );
}

/* ------------------------------------------------------------ switch */

// memo: the match shell re-renders for its own effects (flash, pops, wipe, turn banner); the board only when its props change
export const GameView = memo(function GameView(props: GameProps) {
  switch (props.g.game) {
    case "tiro_secco":
      return <TiroSecco {...props} />;
    case "decina":
      return <Decina {...props} />;
    case "asta":
      return <Asta {...props} />;
    case "dischetto":
      return <Dischetto {...props} />;
    case "formazione":
      return <Formazione {...props} />;
    case "maglia":
      return <Maglia {...props} />;
    case "testa_a_testa":
      return <TestaATesta {...props} />;
    case "stemma":
      return <Stemma {...props} />;
    case "bandiere":
      return <Bandiere {...props} />;
    case "incrocio":
      return <Incrocio {...props} />;
    default:
      return null;
  }
});

export const isBuzzerGame = (g: string) => g === "mercato" || g === "giramondo" || g === "figurina";

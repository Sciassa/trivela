import { createContext, useContext, useEffect, useMemo, useState, type CSSProperties, type ReactNode } from "react";
import {
  createTournament,
  lastRecorded,
  leagueProgress,
  podium,
  recordResult,
  standings,
  usedIds,
  winnerOfMatch,
  type EngineCtx,
  type MatchState,
  type Standing,
  type TournamentMatch,
  type TournamentState,
} from "@trivela/engine";
import { audio } from "@trivela/audio";
import { LocalMatch } from "./LocalMatch";
import { FilterWarning, friendlyReason, LeaguesField } from "./Setup";
import { leaguesForMatch, newSeed, prepareFreshMatch, savedLeagues } from "../runtime/packs";
import { savedYear, YEAR_CHOICES } from "../runtime/settings";
import { useBackLayer } from "../runtime/nav";
import { HAPTIC, vibrate } from "../runtime/haptics";
import { ConfirmModal, Confetti, Fit, Page, Stage } from "../components/ui";
import { Sprite } from "../components/sprites";
import { VoxelTrophy } from "../components/Voxel3D";
import { Avatar as AvatarArt, avatarOf } from "../components/Avatar";
import { guestAvatar } from "../runtime/settings";
import { mainSeat, recordTournamentWin } from "../runtime/account";
import { toast } from "../runtime/toast";
import { TROPHY_INFO } from "../components/avatar";

const KEY = "trivela.tournament";
const MAX_NAME = 14;

function load(): TournamentState | null {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as TournamentState) : null;
  } catch {
    return null;
  }
}
function save(t: TournamentState | null) {
  try {
    if (t) localStorage.setItem(KEY, JSON.stringify(t));
    else localStorage.removeItem(KEY);
  } catch {
    /* ignore */
  }
}

/** For the menu card: a tournament under way on this device, and how far it got. */
export function savedTournamentSummary(): string | null {
  const t = load();
  if (!t || t.phase === "done") return null;
  if (t.phase !== "league") return t.phase === "semi" ? "Riprendi: semifinali" : "Riprendi: la finale";
  const p = leagueProgress(t);
  return `Riprendi: ${p.played}/${p.total} sfide giocate`;
}

/** Every player keeps a colour for the whole tournament: avatar, name, row of the table. */
const COLORS = ["#4adfff", "#ff4fd8", "#ffd23f", "#5ee06a", "#ff8a3d", "#b58cff", "#ff5a5a", "#7bdff2", "#a3e635", "#f2f2ff", "#ffb347", "#6f8cff"];
const colorOf = (i: number) => COLORS[i % COLORS.length]!;

/** The names of the entrants, for their avatars (v21): the one chosen on this device for that name, or the name's own. */
const NamesCtx = createContext<string[]>([]);

function Avatar({ i, size = 40 }: { i: number; size?: number }) {
  const name = useContext(NamesCtx)[i] ?? "";
  return (
    <span className="t-ava" style={{ color: colorOf(i), "--s": `${size}px` } as CSSProperties}>
      <AvatarArt avatar={avatarOf(guestAvatar(name), name)} size={size} frame={false} label={name} />
    </span>
  );
}

const stageName = (m: TournamentMatch) => (m.stage === "league" ? `TURNO ${m.round}` : m.stage === "semi" ? "SEMIFINALE" : "FINALE");

type View =
  | { kind: "hub" }
  | { kind: "vs"; matchId: string }
  | { kind: "play"; matchId: string; state: MatchState; ctx: EngineCtx; tableMode: boolean }
  | { kind: "result"; matchId: string; before: Standing[] }
  | { kind: "champion"; fresh: boolean };

/**
 * Torneo tra amici (SPEC §6): sign-up, a hub with the table, the fixtures and the bracket, a face-off screen before
 * every match, the result with the table moving, and the award ceremony. Every step is a screen of its own, and the
 * system «back» goes back one step (SPEC §12.10).
 */
export function Tournament({ onBack }: { onBack: () => void }) {
  const [t, setT] = useState<TournamentState | null>(load);
  return (
    <NamesCtx.Provider value={t?.players ?? []}>
      <TournamentInner t={t} setT={setT} onBack={onBack} />
    </NamesCtx.Provider>
  );
}

function TournamentInner({ t, setT, onBack }: { t: TournamentState | null; setT: (t: TournamentState | null) => void; onBack: () => void }) {
  const [view, setView] = useState<View>({ kind: "hub" });
  useEffect(() => save(t), [t]);
  const hub = () => setView({ kind: "hub" });
  useBackLayer(view.kind === "vs" || view.kind === "result" || (view.kind === "champion" && view.fresh), hub);

  if (!t) return <CreateTournament onBack={onBack} onCreate={(nt) => setT(nt)} />;

  const match = (id: string) => t.matches.find((m) => m.id === id)!;
  switch (view.kind) {
    case "vs":
      return (
        <FaceOff
          t={t}
          m={match(view.matchId)}
          onBack={hub}
          onStart={(state, ctx, tableMode) => setView({ kind: "play", matchId: view.matchId, state, ctx, tableMode })}
        />
      );
    case "play":
      return (
        <LocalMatch
          initial={view.state}
          ctx={view.ctx}
          tableMode={view.tableMode}
          onAbort={hub}
          onExit={(s) => {
            const m = match(view.matchId);
            const flip = s.config.players[0] !== t.players[m.a];
            const before = standings(t);
            setT(recordResult(t, m.id, flip ? s.scores[1] : s.scores[0], flip ? s.scores[0] : s.scores[1], { usedIds: usedIds(s) }));
            setView({ kind: "result", matchId: m.id, before });
          }}
        />
      );
    case "result":
      return (
        <Result
          t={t}
          m={match(view.matchId)}
          before={view.before}
          onHub={hub}
          onNext={(id) => setView({ kind: "vs", matchId: id })}
          onChampion={() => setView({ kind: "champion", fresh: true })}
        />
      );
    case "champion":
      return <Champion t={t} onHub={hub} onNew={() => (setT(null), hub())} />;
    default:
      return <Hub t={t} onBack={onBack} onPlay={(id) => setView({ kind: "vs", matchId: id })} onChampion={() => setView({ kind: "champion", fresh: false })} onReset={() => setT(null)} onImport={setT} onOpen={(id) => setView({ kind: "result", matchId: id, before: standings(t, id) })} />;
  }
}

/* ------------------------------------------------------------ sign-up */

function formatLine(n: number, rounds: number): string[] {
  if (n < 4) return [`Servono almeno 4 giocatori: ne ${4 - n === 1 ? "manca 1" : `mancano ${4 - n}`}.`];
  if (n <= 6) {
    const r = n % 2 === 0 ? n - 1 : n;
    return [
      `Girone all'italiana: tutti contro tutti, ${(n * (n - 1)) / 2} sfide in ${r} turni${n % 2 ? " (a ogni turno uno riposa)" : ""}.`,
      "Poi i primi 4 giocano le semifinali (1ª–4ª, 2ª–3ª) e la finale.",
    ];
  }
  return [
    `Sistema svizzero: ${rounds} turni, a ogni turno si sfida chi ha una classifica vicina, mai due volte gli stessi. ${rounds * Math.floor(n / 2)} sfide${n % 2 ? ", a ogni turno uno riposa" : ""}.`,
    "Poi i primi 4 giocano le semifinali (1ª–4ª, 2ª–3ª) e la finale.",
  ];
}

function CreateTournament({ onBack, onCreate }: { onBack: () => void; onCreate: (t: TournamentState) => void }) {
  const [players, setPlayers] = useState<string[]>([]);
  const [name, setName] = useState("");
  const [rounds, setRounds] = useState(3);
  const [year, setYear] = useState<number | null>(savedYear);
  const [leagues, setLeagues] = useState(savedLeagues);
  const [msg, setMsg] = useState("");
  const add = () => {
    const n = name.trim().slice(0, MAX_NAME);
    if (!n) return;
    if (players.some((p) => p.toLowerCase() === n.toLowerCase())) return setMsg(`«${n}» c'è già: due nomi uguali si confondono.`);
    if (players.length >= 12) return setMsg("Al massimo 12 giocatori.");
    audio.play("blip");
    setPlayers([...players, n]);
    setName("");
    setMsg("");
  };
  const shuffle = () => {
    audio.play("select");
    const p = [...players];
    for (let i = p.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [p[i], p[j]] = [p[j]!, p[i]!];
    }
    setPlayers(p);
  };
  const yIdx = Math.max(0, YEAR_CHOICES.indexOf(year as (typeof YEAR_CHOICES)[number]));
  const ok = players.length >= 4 && players.length <= 12;
  return (
    <Page
      title="NUOVO TORNEO"
      onBack={onBack}
      cta={
        <button className="btn big" disabled={!ok} onClick={() => (audio.play("coin"), onCreate(createTournament(players, { rounds, yearFrom: year, leagues: leaguesForMatch(leagues) })))}>
          {ok ? `CREA IL TORNEO · ${players.length} GIOCATORI ▶` : `AGGIUNGI I GIOCATORI (${players.length}/4)`}
        </button>
      }
    >
      <div className="t-hero">
        <Sprite name="trophy" size={72} />
        <div>
          <b className="px">TORNEO TRA AMICI</b>
          <span>Da 4 a 12 giocatori, uno schermo solo: ci si passa il telefono o si gioca sulla TV.</span>
        </div>
      </div>
      <div className="field">
        <label>GIOCATORI · {players.length}/12</label>
        <form
          className="t-add"
          onSubmit={(e) => {
            e.preventDefault();
            add();
          }}
        >
          <input className="input" value={name} maxLength={MAX_NAME} placeholder={`Nome del giocatore ${players.length + 1}`} enterKeyHint="next" autoCapitalize="words" autoComplete="off" onChange={(e) => setName(e.target.value)} />
          <button className="btn sq" type="submit" aria-label="Aggiungi" disabled={!name.trim() || players.length >= 12}>
            +
          </button>
        </form>
        {msg && <span className="note err-note">{msg}</span>}
        {players.length > 0 && (
          <div className="t-chips">
            {players.map((p, i) => (
              <span key={p} className="t-chip" style={{ "--c": colorOf(i) } as CSSProperties}>
                <Avatar i={i} size={26} />
                <span className="t-chip-name">{p}</span>
                <button aria-label={`Togli ${p}`} onClick={() => setPlayers(players.filter((x) => x !== p))}>
                  ✕
                </button>
              </span>
            ))}
          </div>
        )}
        {players.length >= 2 && (
          <button className="btn ghost small" onClick={shuffle}>
            ⇄ MESCOLA L'ORDINE
          </button>
        )}
      </div>
      <div className="panel t-format">
        <span className="label c-accent">COME SI GIOCA</span>
        {formatLine(players.length, rounds).map((l) => (
          <span key={l}>{l}</span>
        ))}
        {players.length > 6 && (
          <div className="set-step t-rounds" role="group" aria-label="Turni">
            <button aria-label="Un turno in meno" onClick={() => setRounds(Math.max(3, rounds - 1))}>
              ◂
            </button>
            <span className="set-value">{rounds} TURNI</span>
            <button aria-label="Un turno in più" onClick={() => setRounds(Math.min(5, rounds + 1))}>
              ▸
            </button>
          </div>
        )}
      </div>
      <div className="field">
        <label>DOMANDE</label>
        <div className="set-step" role="group" aria-label="Filtro anno">
          <button aria-label="Anno precedente" onClick={() => setYear(YEAR_CHOICES[(yIdx - 1 + YEAR_CHOICES.length) % YEAR_CHOICES.length]!)}>
            ◂
          </button>
          <span className="set-value">{year === null ? "TUTTE LE STAGIONI" : `DAL ${year} IN POI`}</span>
          <button aria-label="Anno successivo" onClick={() => setYear(YEAR_CHOICES[(yIdx + 1) % YEAR_CHOICES.length]!)}>
            ▸
          </button>
        </div>
      </div>
      <LeaguesField value={leagues} onChange={setLeagues} />
      <FilterWarning leagues={leagues} yearFrom={year} />
      <Rules />
    </Page>
  );
}

function Rules() {
  return (
    <div className="panel t-rules">
      <span className="label c-accent">REGOLE</span>
      <span>Ogni sfida è una partita classica: 5 giochi sorteggiati. Nessuna domanda si ripete in tutto il torneo.</span>
      <span>
        In classifica contano <b>i punti fatti</b> in tutte le sfide, non solo le vittorie. Se non tutti hanno giocato lo stesso numero di sfide conta la media.
      </span>
      <span>A pari punti: vittorie, poi scontro diretto, poi la sfida migliore, poi l'ordine di iscrizione.</span>
      <span>Semifinali e finale ripartono da zero. Un pareggio in semifinale o in finale va a chi era più in alto nel girone.</span>
    </div>
  );
}

/* ------------------------------------------------------------ hub */

function PhaseBar({ t }: { t: TournamentState }) {
  const p = leagueProgress(t);
  const steps = [
    { id: "league", label: "GIRONE", sub: `${p.played}/${p.total}` },
    { id: "semi", label: "SEMIFINALI", sub: "" },
    { id: "final", label: "FINALE", sub: "" },
  ];
  const at = t.phase === "done" ? 3 : steps.findIndex((s) => s.id === t.phase);
  return (
    <div className="t-phase" role="list">
      {steps.map((s, i) => (
        <div key={s.id} role="listitem" className={`t-step ${i < at ? "done" : i === at ? "now" : ""}`}>
          <span className="t-dot px">{i < at ? "✓" : i + 1}</span>
          <span className="px t-step-name">{s.label}</span>
          {s.sub && <small>{s.sub}</small>}
          {s.id === "league" && <i className="t-fill" style={{ transform: `scaleX(${p.total ? p.played / p.total : 0})` }} />}
        </div>
      ))}
    </div>
  );
}

function NextCard({ t, m }: { t: TournamentState; m: TournamentMatch }) {
  return (
    <div className="t-next">
      <span className="t-next-label px">PROSSIMA SFIDA · {stageName(m)}</span>
      <div className="t-next-row">
        <span className="t-side">
          <Avatar i={m.a} size={40} />
          <b style={{ color: colorOf(m.a) }}>{t.players[m.a]}</b>
        </span>
        <span className="t-vs px">VS</span>
        <span className="t-side r">
          <Avatar i={m.b} size={40} />
          <b style={{ color: colorOf(m.b) }}>{t.players[m.b]}</b>
        </span>
      </div>
    </div>
  );
}

const ord = (n: number) => `${n}°`;

function Table({ t, rows, before, highlight }: { t: TournamentState; rows: Standing[]; before?: Standing[]; highlight?: number[] }) {
  const prev = useMemo(() => new Map(before?.map((r, i) => [r.player, i]) ?? []), [before]);
  // not everybody has played the same number of matches: the table is by average points (SPEC §6), shown for all
  const byAverage = new Set(rows.map((r) => r.played)).size > 1;
  return (
    <div className="hiscore" role="table" aria-label="Classifica generale">
      <div className="hs-row hs-head" role="row">
        <span>POS</span>
        <span />
        <span>NOME</span>
        <span>G</span>
        <span>V</span>
        <span>{byAverage ? "MEDIA" : "PUNTI"}</span>
      </div>
      {rows.map((r, i) => {
        const was = prev.get(r.player);
        const delta = was === undefined ? 0 : was - i;
        return (
          <div key={r.player}>
            <div
              role="row"
              className={`hs-row ${i < 4 ? "top" : ""} ${highlight?.includes(r.player) ? "hl" : ""} ${delta ? "moved" : ""}`}
              style={{ "--c": colorOf(r.player), "--from": `${-delta * 100}%`, "--i": i } as CSSProperties}
            >
              <span className="hs-pos px">{i === 0 && r.played ? <Sprite name="trophy" size={22} /> : ord(i + 1)}</span>
              <Avatar i={r.player} size={30} />
              <span className="hs-name">{r.name}</span>
              <span>{r.played}</span>
              <span>{r.wins}</span>
              <span className="hs-pts px">
                {byAverage ? r.average.toFixed(1).replace(".", ",") : r.points}
                {delta !== 0 && <i className={`hs-delta ${delta > 0 ? "up" : "down"}`}>{delta > 0 ? `▲${delta}` : `▼${-delta}`}</i>}
              </span>
            </div>
            {i === 3 && rows.length > 4 && t.phase === "league" && <div className="hs-cut px">— ZONA SEMIFINALE —</div>}
          </div>
        );
      })}
    </div>
  );
}

function MatchLine({ t, m, next, onOpen }: { t: TournamentState; m: TournamentMatch; next?: boolean; onOpen?: (id: string) => void }) {
  const done = m.scoreA !== null;
  const w = done ? winnerOfMatch(m) : -1;
  const open = done && onOpen ? () => onOpen(m.id) : undefined;
  return (
    <div className={`t-match ${done ? "done" : ""} ${next ? "next" : ""} ${open ? "tap" : ""}`} role={open ? "button" : undefined} tabIndex={open ? 0 : undefined} onClick={open}>
      <span className={`t-mp ${w === m.a ? "win" : ""}`}>
        <Avatar i={m.a} size={22} />
        {t.players[m.a]}
      </span>
      <span className="t-score px">{done ? `${m.scoreA}–${m.scoreB}` : next ? "ORA" : "–"}</span>
      <span className={`t-mp r ${w === m.b ? "win" : ""}`}>
        {t.players[m.b]}
        <Avatar i={m.b} size={22} />
      </span>
    </div>
  );
}

function Fixtures({ t, nextId, onOpen }: { t: TournamentState; nextId?: string; onOpen: (id: string) => void }) {
  const rounds = [...new Set(t.matches.filter((m) => m.stage === "league").map((m) => m.round))];
  const p = leagueProgress(t);
  return (
    <div className="t-fixtures">
      {rounds.map((r) => (
        <section key={r}>
          <h3 className="px">TURNO {r}</h3>
          {t.matches
            .filter((m) => m.stage === "league" && m.round === r)
            .map((m) => (
              <MatchLine key={m.id} t={t} m={m} next={m.id === nextId} onOpen={onOpen} />
            ))}
        </section>
      ))}
      {t.format === "swiss" && rounds.length < p.rounds && <div className="note">Gli abbinamenti dei prossimi turni arrivano a fine turno, secondo la classifica.</div>}
    </div>
  );
}

function Bracket({ t }: { t: TournamentState }) {
  const semis = t.matches.filter((m) => m.stage === "semi");
  const final = t.matches.find((m) => m.stage === "final");
  const table = standings(t);
  // before the semi-finals: who would play if the league ended now
  const proj: [number, number][] = table.length >= 4 ? [[table[0]!.player, table[3]!.player], [table[1]!.player, table[2]!.player]] : [];
  const pod = podium(t);
  const Slot = ({ p, label, win }: { p: number | null; label: string; win?: boolean }) => (
    <span className={`br-slot ${win ? "win" : ""} ${p === null ? "empty" : ""}`}>
      {p !== null ? <Avatar i={p} size={22} /> : null}
      <span>{p !== null ? t.players[p] : label}</span>
    </span>
  );
  const Box = ({ m, pair, title, labels }: { m?: TournamentMatch; pair?: [number, number]; title: string; labels: [string, string] }) => {
    const done = m && m.scoreA !== null;
    const w = done ? winnerOfMatch(m!) : null;
    const a = m ? m.a : pair?.[0] ?? null;
    const b = m ? m.b : pair?.[1] ?? null;
    return (
      <div className={`br-box ${m ? "" : "proj"}`}>
        <span className="br-title px">{title}</span>
        <Slot p={a} label={labels[0]} win={w === a && a !== null} />
        {done && <span className="br-score px">{m!.scoreA}–{m!.scoreB}</span>}
        <Slot p={b} label={labels[1]} win={w === b && b !== null} />
      </div>
    );
  };
  return (
    <div className="bracket">
      <div className="br-col">
        <Box m={semis[0]} pair={proj[0]} title={semis[0] ? "SEMIFINALE 1" : "1ª – 4ª"} labels={["1ª", "4ª"]} />
        <Box m={semis[1]} pair={proj[1]} title={semis[1] ? "SEMIFINALE 2" : "2ª – 3ª"} labels={["2ª", "3ª"]} />
      </div>
      <div className="br-lines" aria-hidden />
      <div className="br-col final">
        <Box m={final} title="FINALE" labels={["VINCE LA SF 1", "VINCE LA SF 2"]} />
        <div className={`br-champ ${pod ? "on" : ""}`}>
          <Sprite name="trophy" size={44} />
          <span className="px">{pod ? t.players[pod.champion] : "CAMPIONE"}</span>
        </div>
      </div>
      {!semis.length && <div className="note br-note">Se il girone finisse ora. Semifinali: 1ª contro 4ª, 2ª contro 3ª; in caso di pareggio passa chi era più in alto.</div>}
    </div>
  );
}

function Hub({
  t,
  onBack,
  onPlay,
  onChampion,
  onReset,
  onImport,
  onOpen,
}: {
  t: TournamentState;
  onBack: () => void;
  onPlay: (id: string) => void;
  onChampion: () => void;
  onReset: () => void;
  onImport: (t: TournamentState) => void;
  /** A played match: its result card again (what it changed in the table). */
  onOpen: (id: string) => void;
}) {
  const [tab, setTab] = useState<"table" | "fixtures" | "bracket">(t.phase === "league" ? "table" : "bracket");
  const [sheet, setSheet] = useState<"menu" | "rules" | "reset" | null>(null);
  useBackLayer(sheet !== null, () => setSheet(null));
  const next = t.matches.find((m) => m.scoreA === null);
  const pod = podium(t);
  return (
    <Page
      title="TORNEO"
      onBack={onBack}
      wide
      cta={
        next ? (
          <button className="btn big" onClick={() => (vibrate(HAPTIC.right), onPlay(next.id))}>
            GIOCA LA SFIDA ▶
          </button>
        ) : pod ? (
          <button className="btn big" onClick={onChampion}>
            ♛ LA PREMIAZIONE ▶
          </button>
        ) : undefined
      }
    >
      <PhaseBar t={t} />
      {next && <NextCard t={t} m={next} />}
      {pod && (
        <button className="t-champ-banner" onClick={onChampion}>
          <Sprite name="trophy" size={48} />
          <span>
            <small className="px">CAMPIONE DEL TORNEO</small>
            <b style={{ color: colorOf(pod.champion) }}>{t.players[pod.champion]}</b>
          </span>
        </button>
      )}
      <div className="t-tabs" role="tablist">
        {(
          [
            ["table", "CLASSIFICA"],
            ["fixtures", "CALENDARIO"],
            ["bracket", "TABELLONE"],
          ] as const
        ).map(([id, label]) => (
          <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? "on" : ""} onClick={() => (audio.play("blip"), setTab(id))}>
            {label}
          </button>
        ))}
      </div>
      <div className="t-tab-body" key={tab}>
        {tab === "table" && <Table t={t} rows={standings(t)} before={lastRecorded(t)?.stage === "league" ? standings(t, lastRecorded(t)!.id) : undefined} />}
        {tab === "fixtures" && (
          <>
            <Fixtures t={t} nextId={next?.id} onOpen={onOpen} />
            {t.matches.some((m) => m.stage !== "league") && (
              <section className="t-fixtures">
                <h3 className="px">FASE FINALE</h3>
                {t.matches
                  .filter((m) => m.stage !== "league")
                  .map((m) => (
                    <MatchLine key={m.id} t={t} m={m} next={m.id === next?.id} onOpen={onOpen} />
                  ))}
              </section>
            )}
          </>
        )}
        {tab === "bracket" && <Bracket t={t} />}
      </div>
      <div className="row wrap t-tools">
        <button className="btn ghost small" onClick={() => setSheet("rules")}>
          ? REGOLE
        </button>
        <button className="btn ghost small" onClick={() => setSheet("menu")}>
          ⋯ ALTRO
        </button>
      </div>
      {sheet === "rules" && (
        <div className="modal-back fixed" role="dialog" aria-modal="true" aria-label="Regole del torneo" onPointerDown={(e) => e.target === e.currentTarget && setSheet(null)}>
          <div className="modal t-sheet">
            <Rules />
            <button className="btn" onClick={() => setSheet(null)}>
              OK
            </button>
          </div>
        </div>
      )}
      {sheet === "menu" && (
        <div className="modal-back fixed" role="dialog" aria-modal="true" aria-label="Altre azioni" onPointerDown={(e) => e.target === e.currentTarget && setSheet(null)}>
          <div className="modal t-sheet">
            <div className="modal-title">IL TORNEO</div>
            <button
              className="btn ghost"
              onClick={() => {
                const blob = new Blob([JSON.stringify(t, null, 2)], { type: "application/json" });
                const a = document.createElement("a");
                a.href = URL.createObjectURL(blob);
                a.download = "trivela-torneo.json";
                a.click();
                setSheet(null);
              }}
            >
              ⤓ SALVA SU FILE
            </button>
            <label className="btn ghost">
              ⤒ CARICA DA FILE
              <input
                type="file"
                accept="application/json"
                hidden
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  if (f) onImport(JSON.parse(await f.text()) as TournamentState);
                  setSheet(null);
                }}
              />
            </label>
            <button className="btn ko" onClick={() => setSheet("reset")}>
              ✕ CANCELLA IL TORNEO
            </button>
            <button className="btn ghost" onClick={() => setSheet(null)}>
              CHIUDI
            </button>
          </div>
        </div>
      )}
      {sheet === "reset" && (
        <ConfirmModal
          fixed
          title="CANCELLARE IL TORNEO?"
          text="Classifica e risultati spariscono da questo dispositivo. Se vuoi tenerli, salvali prima su file."
          confirm="SÌ, CANCELLA"
          cancel="NO"
          onConfirm={() => {
            setSheet(null);
            onReset();
          }}
          onCancel={() => setSheet(null)}
        />
      )}
    </Page>
  );
}

/* ------------------------------------------------------------ face-off */

function FaceOff({ t, m, onBack, onStart }: { t: TournamentState; m: TournamentMatch; onBack: () => void; onStart: (s: MatchState, ctx: EngineCtx, tableMode: boolean) => void }) {
  const [tableMode, setTableMode] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const table = standings(t);
  const pos = (p: number) => table.findIndex((r) => r.player === p);
  useEffect(() => {
    audio.play("coin");
    vibrate(HAPTIC.buzz);
  }, []);
  const go = async () => {
    audio.play("select");
    setLoading(true);
    const r = await prepareFreshMatch({ judging: "auto", players: [t.players[m.a]!, t.players[m.b]!], yearFrom: t.yearFrom, leagues: t.leagues, seed: newSeed(), excludeIds: t.usedIds });
    setLoading(false);
    if (!r.ok) return setError(friendlyReason(r.reason, t.yearFrom));
    onStart(r.state, r.ctx, tableMode);
  };
  const Plate = ({ p, side }: { p: number; side: "l" | "r" }) => (
    <div className={`vs-plate ${side}`} style={{ "--c": colorOf(p) } as CSSProperties}>
      <Avatar i={p} size={120} />
      <b>{t.players[p]}</b>
      {m.stage === "league" && table[pos(p)]?.played ? (
        <small>
          {ord(pos(p) + 1)} · {table[pos(p)]!.points} PUNTI
        </small>
      ) : (
        <small>{m.stage === "league" ? "PRIMA SFIDA" : `${ord(pos(p) + 1)} NEL GIRONE`}</small>
      )}
    </div>
  );
  return (
    <Stage variant="sunset" portrait>
      <div className="home vs-screen">
        <Fit center>
          <div className="vs-wrap">
            <div className="vs-label px">{stageName(m)}</div>
            <div className="vs-row">
              <Plate p={m.a} side="l" />
              <div className="vs-badge px">VS</div>
              <Plate p={m.b} side="r" />
            </div>
            <div className="vs-actions">
              <div className="seg">
                <button className={`btn ${tableMode ? "ghost" : ""}`} onClick={() => setTableMode(false)}>
                  SCHERMO DI FRONTE
                </button>
                <button className={`btn ${tableMode ? "" : "ghost"}`} onClick={() => setTableMode(true)}>
                  SUL TAVOLO
                </button>
              </div>
              {error && <div className="err">{error}</div>}
              <button className="btn big" disabled={loading} onClick={() => void go()}>
                {loading ? "CARICO I GIOCHI…" : "INIZIA LA SFIDA ▶"}
              </button>
              <button className="btn ghost" onClick={onBack}>
                ◀ TORNA AL TORNEO
              </button>
            </div>
          </div>
        </Fit>
      </div>
    </Stage>
  );
}

/* ------------------------------------------------------------ result */

function Result({ t, m, before, onHub, onNext, onChampion }: { t: TournamentState; m: TournamentMatch; before: Standing[]; onHub: () => void; onNext: (id: string) => void; onChampion: () => void }) {
  const w = winnerOfMatch(m);
  const tie = m.scoreA === m.scoreB;
  const next = t.matches.find((x) => x.scoreA === null);
  const rows = standings(t);
  const done = t.phase === "done";
  useEffect(() => {
    audio.play(done ? "fanfare" : "coin");
  }, [done]);
  let headline: ReactNode;
  if (m.stage === "league") headline = tie ? "PAREGGIO" : <>VINCE <span style={{ color: colorOf(w) }}>{t.players[w]}</span></>;
  else if (m.stage === "semi") headline = <><span style={{ color: colorOf(w) }}>{t.players[w]}</span> VA IN FINALE{tie ? " (MEGLIO NEL GIRONE)" : ""}</>;
  else headline = <><span style={{ color: colorOf(w) }}>{t.players[w]}</span> È CAMPIONE!</>;
  const newPhase = m.stage === "league" && t.phase !== "league";
  return (
    <Stage variant="sunset" portrait>
      {done && <Confetti rain count={50} />}
      <div className="home t-result">
        <Fit center>
          <div className="res-wrap">
            <div className="vs-label px">{stageName(m)} · RISULTATO</div>
            <div className="res-score">
              <span className={`res-side ${w === m.a && !tie ? "win" : ""}`} style={{ "--c": colorOf(m.a) } as CSSProperties}>
                <Avatar i={m.a} size={72} />
                <b>{t.players[m.a]}</b>
                <span className="res-n px">{m.scoreA}</span>
                {m.stage === "league" && <small>+{m.scoreA} PUNTI</small>}
              </span>
              <span className="res-dash px">–</span>
              <span className={`res-side ${w === m.b && !tie ? "win" : ""}`} style={{ "--c": colorOf(m.b) } as CSSProperties}>
                <Avatar i={m.b} size={72} />
                <b>{t.players[m.b]}</b>
                <span className="res-n px">{m.scoreB}</span>
                {m.stage === "league" && <small>+{m.scoreB} PUNTI</small>}
              </span>
            </div>
            <div className="res-head px">{headline}</div>
            {m.stage === "league" && <Table t={t} rows={rows} before={before} highlight={[m.a, m.b]} />}
            {newPhase && <div className="res-phase px">GIRONE FINITO! SEMIFINALI: {t.players[rows[0]!.player]} – {t.players[rows[3]!.player]} · {t.players[rows[1]!.player]} – {t.players[rows[2]!.player]}</div>}
            <div className="vs-actions">
              {done ? (
                <button className="btn big" onClick={onChampion}>
                  ♛ LA PREMIAZIONE ▶
                </button>
              ) : next ? (
                <button className="btn big" onClick={() => onNext(next.id)}>
                  PROSSIMA: {t.players[next.a]} VS {t.players[next.b]} ▶
                </button>
              ) : null}
              <button className="btn ghost" onClick={onHub}>
                CLASSIFICA E CALENDARIO
              </button>
            </div>
          </div>
        </Fit>
      </div>
    </Stage>
  );
}

/* ------------------------------------------------------------ award ceremony */

function Champion({ t, onHub, onNew }: { t: TournamentState; onHub: () => void; onNew: () => void }) {
  const pod = podium(t)!;
  const [asking, setAsking] = useState(false);
  const final = t.matches.find((m) => m.stage === "final")!;
  useEffect(() => {
    audio.play("fanfare");
  }, []);
  // the champion is the account of this device (same name): the crown (SPEC §14.4), once per tournament
  useEffect(() => {
    const me = mainSeat();
    if (!me || t.players[pod.champion]?.trim().toLowerCase() !== me.session.username) return;
    const key = `trivela.crowned:${t.players.join("|")}:${final.scoreA}-${final.scoreB}`;
    try {
      if (localStorage.getItem(key)) return;
      localStorage.setItem(key, "1");
    } catch {
      /* without storage the crown may be counted again: harmless, it is already earned */
    }
    void recordTournamentWin(me).then((fresh) => fresh.forEach((tr) => toast({ kind: "trophy", trophy: tr, title: `TROFEO SBLOCCATO · ${TROPHY_INFO[tr].name}`, text: TROPHY_INFO[tr].how })));
  }, [t, pod.champion, final]);
  return (
    <Stage variant="sunset" portrait>
      <Confetti rain count={70} />
      <div className="home t-champion">
        <Fit center>
          <div className="champ-wrap">
            <VoxelTrophy size={220} />
            <div className="vs-label px">CAMPIONE DEL TORNEO</div>
            <div className="champ-name" style={{ color: colorOf(pod.champion) }}>
              <Avatar i={pod.champion} size={64} />
              <b className="px">{t.players[pod.champion]}</b>
            </div>
            <div className="champ-final">
              Finale: {t.players[final.a]} {final.scoreA} – {final.scoreB} {t.players[final.b]}
            </div>
            <div className="podium">
              <div className="pd p2" style={{ "--c": colorOf(pod.runnerUp) } as CSSProperties}>
                <Avatar i={pod.runnerUp} size={40} />
                <span>{t.players[pod.runnerUp]}</span>
                <i className="px">2</i>
              </div>
              <div className="pd p1" style={{ "--c": colorOf(pod.champion) } as CSSProperties}>
                <Avatar i={pod.champion} size={48} />
                <span>{t.players[pod.champion]}</span>
                <i className="px">1</i>
              </div>
              <div className="pd p3">
                {pod.thirds.map((p) => (
                  <span key={p} className="pd-third" style={{ color: colorOf(p) }}>
                    <Avatar i={p} size={30} />
                    <span>{t.players[p]}</span>
                  </span>
                ))}
                <i className="px">3</i>
              </div>
            </div>
            <div className="vs-actions">
              <button className="btn big" onClick={onHub}>
                CLASSIFICA E RISULTATI
              </button>
              <button className="btn ghost" onClick={() => setAsking(true)}>
                NUOVO TORNEO
              </button>
            </div>
          </div>
        </Fit>
      </div>
      {asking && (
        <ConfirmModal
          title="UN NUOVO TORNEO?"
          text="Questo torneo sparisce da questo dispositivo. Se vuoi tenerlo, salvalo prima su file dalla classifica."
          confirm="SÌ, NUOVO TORNEO"
          danger={false}
          onConfirm={onNew}
          onCancel={() => setAsking(false)}
        />
      )}
    </Stage>
  );
}

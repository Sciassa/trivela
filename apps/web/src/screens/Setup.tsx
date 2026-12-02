import { useEffect, useState } from "react";
import { eligibleCount, LEAGUES, type GameId, type PackManifest } from "@trivela/protocol";
import { itemsNeeded, POOL } from "@trivela/engine";
import { DRAW_LINE, GAME_NAMES } from "../rules";
import { choiceConfig, choiceReady, emptyChoice, GamesChoice } from "./GamesChoice";
import type { Format } from "./GamePicker";
import type { EngineCtx, MatchState } from "@trivela/engine";
import { audio } from "@trivela/audio";
import { ALL_LEAGUES, forcedGamesFromUrl, leaguesForMatch, loadCore, newSeed, prepareFreshMatch, saveLeagues, savedLeagues } from "../runtime/packs";
import { Page } from "../components/ui";
import { savedYear, timerOn } from "../runtime/settings";
import type { MatchAccounts } from "../runtime/account";
import { initialSeats, SeatsField, seatsConfig, type Seat } from "./Seats";
import { useSideColors, type SideStyle } from "../components/kits";
import { savedStyles, saveStyles } from "../runtime/settings";

export interface SetupResult {
  state: MatchState;
  tableMode: boolean;
  ctx: EngineCtx;
  /** The accounts playing, per side: their statistics are updated at the end (SPEC §16). */
  accounts: MatchAccounts;
}

/** A game that cannot be drawn with the current filters is not a bug: say what to loosen. */
export function friendlyReason(reason: string, yearFrom: number | null): string {
  reason = reason.replace(/ per (\w+)\.$/, (m, g: string) => (g in GAME_NAMES ? ` per ${GAME_NAMES[g as keyof typeof GAME_NAMES]}.` : m));
  if (/insufficienti/i.test(reason)) return `${reason} Con questi filtri non ci sono abbastanza domande: ${yearFrom ? "prova con un anno precedente o " : "prova "}ad attivare altri campionati.`;
  return reason;
}

/** Parse the "from year" field; undefined when it is not a plausible year. */
export function parseYear(text: string): number | null | undefined {
  if (!text.trim()) return null;
  const y = Number(text);
  return Number.isInteger(y) && y >= 1900 && y <= 2100 ? y : undefined;
}

export function PlayersFields({ p1, p2, setP1, setP2, locked }: { p1: string; p2: string; setP1: (v: string) => void; setP2: (v: string) => void; locked?: boolean }) {
  return (
    <div className="grid2">
      <div className="field">
        <label className="c-p1">GIOCATORE 1</label>
        <input className="input" value={p1} maxLength={14} disabled={locked} placeholder="Nome" onChange={(e) => setP1(e.target.value)} style={{ borderColor: "var(--p1)" }} />
      </div>
      <div className="field">
        <label className="c-p2">GIOCATORE 2</label>
        <input className="input" value={p2} maxLength={14} disabled={locked} placeholder="Nome" onChange={(e) => setP2(e.target.value)} style={{ borderColor: "var(--p2)" }} />
      </div>
    </div>
  );
}

export function YearField({ year, setYear, locked }: { year: string; setYear: (v: string) => void; locked?: boolean }) {
  return (
    <div className="field">
      <label>SOLO DOMANDE DALL'ANNO… (VUOTO = TUTTE LE STAGIONI)</label>
      <input className="input" inputMode="numeric" value={year} disabled={locked} onChange={(e) => setYear(e.target.value.replace(/\D/g, "").slice(0, 4))} placeholder="es. 2018" />
      <span className="note">I dati partono dalla stagione 2012/13. Elenchi e classifiche (Decina, Dischetto, Asta) usano sempre tutte le stagioni.</span>
    </div>
  );
}

/** Which championships the questions may come from; national teams and big tournaments are always in. */
/** Below this many questions a game repeats soon on a device that plays every day (a dozen matches). */
const FEW = 60;

/**
 * The filter warning (SPEC §3.4, v18): with the leagues and the year chosen, which games have few questions (they will
 * repeat soon) or none (they will not be drawn). Counted on the manifest, without downloading the packs.
 */
export function FilterWarning({ leagues, yearFrom }: { leagues: string[]; yearFrom: number | null | undefined }) {
  const [manifest, setManifest] = useState<PackManifest | null>(null);
  useEffect(() => {
    let live = true;
    void loadCore().then((c) => live && setManifest(c.packs.manifest));
    return () => {
      live = false;
    };
  }, []);
  if (!manifest || yearFrom === undefined) return null;
  const chosen = leaguesForMatch(leagues);
  const n = (g: GameId) => eligibleCount(manifest, g, chosen, yearFrom);
  const none = POOL.filter((g) => (n(g) ?? FEW) < itemsNeeded(g));
  const few = POOL.filter((g) => !none.includes(g) && (n(g) ?? FEW) < FEW);
  if (!none.length && !few.length) return null;
  const names = (gs: GameId[]) => gs.map((g) => GAME_NAMES[g]).join(", ");
  return (
    <div className="filter-warn" role="status">
      {none.length > 0 && <span className="note warn-line">Con questi filtri non escono: {names(none)}.</span>}
      {few.length > 0 && <span className="note warn-line">Hanno poche domande e si ripeteranno presto: {names(few)}.</span>}
      <span className="note">Attiva altri campionati o scegli un anno precedente per avere più domande.</span>
    </div>
  );
}

export function LeaguesField({ value, onChange, locked }: { value: string[]; onChange: (v: string[]) => void; locked?: boolean }) {
  const toggle = (id: string) => {
    if (locked) return;
    const next = value.includes(id) ? value.filter((x) => x !== id) : [...value, id];
    if (!next.length) return; // at least one league stays on
    saveLeagues(next);
    onChange(next);
  };
  return (
    <div className="field">
      <label>CAMPIONATI INCLUSI NELLE DOMANDE</label>
      <div className="league-pick">
        {LEAGUES.map((l) => (
          <button key={l.id} type="button" className={value.includes(l.id) ? "on" : ""} aria-pressed={value.includes(l.id)} disabled={locked} onClick={() => toggle(l.id)}>
            {value.includes(l.id) ? "✓ " : ""}
            {l.name}
          </button>
        ))}
        {!locked && value.length < ALL_LEAGUES.length && (
          <button type="button" className="all" onClick={() => (saveLeagues(ALL_LEAGUES), onChange(ALL_LEAGUES))}>
            TUTTI
          </button>
        )}
      </div>
      <span className="note">Nazionali, Mondiali, Europei, Champions, Europa e Conference League sono sempre inclusi. Con pochi campionati alcuni giochi hanno meno domande e possono non uscire.</span>
    </div>
  );
}

export function Setup({
  onStart,
  onBack,
  presetPlayers,
  yearFrom: presetYear,
  leagues: presetLeagues,
  excludeIds,
  format,
  teams = false,
}: {
  onStart: (r: SetupResult) => void;
  onBack: () => void;
  presetPlayers?: [string, string];
  yearFrom?: number | null;
  leagues?: string[] | null;
  excludeIds?: string[];
  /** Sfida Rapida or Allenamento on one chosen game; absent: the classic five-game match. */
  format?: Format;
  /** Start with two players per side (the «Squadre» mode of the start screen, SPEC §3.10). */
  teams?: boolean;
}) {
  const [p1, setP1] = useState(presetPlayers?.[0] ?? "");
  const [p2, setP2] = useState(presetPlayers?.[1] ?? "");
  const [year, setYear] = useState(() => (presetYear !== undefined ? (presetYear ? String(presetYear) : "") : String(savedYear() ?? "")));
  const [leagues, setLeagues] = useState<string[]>(() => (presetLeagues === undefined ? savedLeagues() : presetLeagues ?? ALL_LEAGUES));
  const [tableMode, setTableMode] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [choice, setChoice] = useState(emptyChoice);
  const training = format?.kind === "training";
  const [sides, setSides] = useState<Seat[][]>(() => initialSeats(teams && !training, training));
  const [styles, setStyles] = useState(savedStyles);
  // the page shows the colours as they are chosen (v23)
  useSideColors(training ? undefined : [styles[0].colors, styles[1].colors]);
  const keepStyles = (s: [SideStyle, SideStyle]) => {
    setStyles(s);
    saveStyles(s);
  };
  const seats = seatsConfig(training ? [sides[0]!, [{ name: "—", avatar: null, account: null }]] : sides, (side, k) => (training ? "Giocatore" : sides[side]!.length > 1 ? `G${side + 1}${String.fromCharCode(65 + k)}` : `Giocatore ${side + 1}`), styles);
  const names: [string, string] = presetPlayers ? [p1.trim() || "GIOCATORE 1", p2.trim() || "GIOCATORE 2"] : seats.players;

  const start = async () => {
    audio.play("select");
    const yearFrom = parseYear(year);
    if (yearFrom === undefined) {
      setError("Anno non valido.");
      return;
    }
    setLoading(true);
    const r = await prepareFreshMatch({
      judging: "auto",
      players: presetPlayers ? [p1.trim() || "Giocatore 1", p2.trim() || "Giocatore 2"] : seats.players,
      ...(presetPlayers ? {} : { teams: training ? [seats.teams[0], []] : seats.teams }),
      ...(presetPlayers || training ? {} : { colors: seats.colors }),
      yearFrom,
      leagues: leaguesForMatch(leagues),
      seed: newSeed(),
      excludeIds,
      forcedGames: format ? [format.game] : forcedGamesFromUrl(),
      ...(format ? {} : choiceConfig(choice)),
      ...(format?.kind === "quick" ? { rounds: 3 } : {}),
      ...(training ? { solo: true } : {}),
    }, presetPlayers ? [] : seats.accounts.flat().flatMap((a) => a.profile.seen));
    setLoading(false);
    if (!r.ok) {
      setError(friendlyReason(r.reason, yearFrom));
      return;
    }
    onStart({ state: r.state, tableMode, ctx: r.ctx, accounts: presetPlayers ? [[], []] : seats.accounts });
  };

  return (
    <Page
      title={format ? `${format.kind === "quick" ? "SFIDA RAPIDA" : "ALLENAMENTO"} · ${GAME_NAMES[format.game]}` : "NUOVA SFIDA"}
      onBack={onBack}
      wide
      cta={
        <>
          {error && <div className="err">{error}</div>}
          <button className="btn big" onClick={() => void start()} disabled={loading || (!format && !choiceReady(choice))}>
            {loading ? "CARICO I GIOCHI…" : !format && !choiceReady(choice) ? `SCEGLIETE I GIOCHI (${choice.picks.length}/5)` : "GIOCA ▶"}
          </button>
        </>
      }
    >
      {/* who plays: across the whole page (two team columns need the room) */}
      {presetPlayers ? (
        <PlayersFields p1={p1} p2={p2} setP1={setP1} setP2={setP2} locked />
      ) : (
        <div className="field seats-wide">
          <label>{training ? "CHI GIOCA" : "GIOCATORI E SQUADRE"}</label>
          <SeatsField sides={sides} setSides={setSides} styles={styles} setStyles={keepStyles} solo={training} />
        </div>
      )}
      <div className="form-cols">
      <div className="form-col">
      <YearField year={year} setYear={setYear} locked={presetYear !== undefined} />
      {!format && !presetPlayers && <GamesChoice value={choice} onChange={setChoice} players={names} />}
      </div>
      <div className="form-col">
      <LeaguesField value={leagues} onChange={setLeagues} locked={presetLeagues !== undefined} />
      <FilterWarning leagues={leagues} yearFrom={parseYear(year)} />
      {format?.kind !== "training" && (
      <div className="field">
        <label>DOVE STA LO SCHERMO?</label>
        <div className="seg">
          <button className={`btn ${tableMode ? "ghost" : ""}`} onClick={() => setTableMode(false)}>
            DI FRONTE
          </button>
          <button className={`btn ${tableMode ? "" : "ghost"}`} onClick={() => setTableMode(true)}>
            SUL TAVOLO
          </button>
        </div>
        <span className="note">{tableMode ? "Sul tavolo tra i due giocatori: i pulsanti di prenotazione sono girati verso i lati." : "TV, PC o tablet davanti a entrambi i giocatori."}</span>
      </div>
      )}
      </div>
      </div>
      <div className="panel note">
        {!format
          ? `${choice.mode === "draw" ? DRAW_LINE : choice.mode === "manual" ? "5 giochi scelti da voi" : "5 giochi scelti a turno nel draft"} · al massimo 2 domande a testa per gioco · vince chi fa più punti.`
          : format.kind === "quick"
            ? `${GAME_NAMES[format.game]}: solo questo gioco, 3 round a testa · vince chi fa più punti.`
            : `${GAME_NAMES[format.game]}: da solo, senza turni né avversari. Nessuna classifica: serve per allenarsi.`}
      </div>
      <div className="note timer-note">
        TIMER {timerOn() ? "ACCESO: allo scadere del tempo restano 10 secondi per finire di scrivere." : "SPENTO: nessun conto alla rovescia, gli indizi si scoprono a mano."} Si cambia dalla schermata iniziale.
      </div>
    </Page>
  );
}

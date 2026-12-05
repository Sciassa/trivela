import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import QRCode from "qrcode";
import { isTimed, usedIds, type EngineCtx, type GameStateAny, type MatchState } from "@trivela/engine";
import { type BandiereItem, type DischettoItem, type FormazioneItem, type IncrocioItem, type GameId, type MagliaItem, type PlayerIdx, type SetItem, type StemmaItem, type TestaItem, type TiroSeccoItem } from "@trivela/protocol";
import { audio } from "@trivela/audio";
import { joinUrl, useHostedRoom, useRoom, type ClientRole, type RoomClient } from "../runtime/room";
import { CODE_LENGTH, isRoomCode } from "../runtime/roomCore";
import { emptyCtx, forcedGamesFromUrl, leaguesForMatch, loadNamesIndex, newSeed, prepareFreshMatch, rememberSeen, savedLeagues } from "../runtime/packs";
import { MatchShell } from "./LocalMatch";
import { FilterWarning, friendlyReason, LeaguesField, parseYear, PlayersFields, YearField } from "./Setup";
import { choiceConfig, choiceReady, emptyChoice, GamesChoice } from "./GamesChoice";
import { useBackGuard } from "../runtime/nav";
import { AnswerBox, CompactCtx, ConfirmModal, useKbOpen, useLockedDocument, Page, shareLink, PlayCtx, StateTimer, TimerClockCtx, useTimeLeft, useVerdict, useWakeLock, VerdictCtx, VotesCtx } from "../components/ui";
import { GameView, isBuzzerGame } from "../games/GameView";
import { Buzz3D, VoxelBall } from "../components/Voxel3D";
import { RemotePlayer } from "./Online";
import { SideStylePicker, sideLabel } from "./Seats";
import { defaultStyles, useSideColors, type SideColors } from "../components/kits";
import { CATALOG_GAMES, GAME_NAMES, GAME_SHORT } from "../rules";
import { savedYear } from "../runtime/settings";
import { HAPTIC, vibrate } from "../runtime/haptics";
import { GAME_COLORS, GameIcon } from "../components/sprites";
import { Avatar, avatarOf } from "../components/Avatar";
import { decode, encode, fromName } from "../components/avatar";
import type { TeamMember } from "@trivela/engine";
import { guestAvatar } from "../runtime/settings";
import { announceTrophies, mainSeat, recordMatch, useAccount } from "../runtime/account";
import type { Member } from "../runtime/roomCore";

const ROLE_LABEL: Record<ClientRole, string> = { host: "REGIA", p1: "SQUADRA 1", p2: "SQUADRA 2", pad: "IN SALA D'ATTESA" };
const ROLE_COLOR: Record<ClientRole, string> = { host: "var(--accent)", p1: "var(--p1)", p2: "var(--p2)", pad: "var(--ink)" };

function QrCard({ code, role, joined, label, hostKey = "" }: { code: string; role: ClientRole; joined: boolean; label: string; hostKey?: string }) {
  const [src, setSrc] = useState("");
  // the friend sits next to you: scan the code; or not: send the link with the phone's share sheet (SPEC §12.10)
  const [sent, setSent] = useState("");
  useEffect(() => {
    void QRCode.toDataURL(joinUrl(code, role, hostKey), { margin: 1, width: 380, color: { dark: "#0b0b1a", light: "#f2f2ff" } }).then(setSrc);
  }, [code, role, hostKey]);
  return (
    <div className={`qr-card ${joined ? "joined" : ""}`} style={{ color: ROLE_COLOR[role] }} data-role={role} data-link={joinUrl(code, role, hostKey)}>
      {src && <img src={src} alt={`QR ${label}`} />}
      <span className="px">{label}</span>
      {!joined && (
        <button
          className="btn ghost small qr-share"
          onClick={async () => {
            const r = await shareLink(joinUrl(code, role, hostKey), `TRIVELA · ${label}`);
            setSent(r === "copied" ? "LINK COPIATO" : r === "shared" ? "INVIATO" : "");
          }}
        >
          {sent || "↗ INVIA IL LINK"}
        </button>
      )}
    </div>
  );
}

/* ------------------------------------------------------------ Screen: lobby + match */

type Mode = "host" | "pads";

export function RoomScreen({ ctx, onBack }: { ctx: EngineCtx; onBack: () => void }) {
  const room = useHostedRoom(ctx);
  const [mode, setMode] = useState<Mode>("pads");
  const [p1, setP1] = useState("");
  const [p2, setP2] = useState("");
  const [year, setYear] = useState(() => String(savedYear() ?? ""));
  const [leagues, setLeagues] = useState(savedLeagues);
  const [quickGame, setQuickGame] = useState<GameId | null>(null); // null: classic five-game match
  const [formatKind, setFormatKind] = useState<"classic" | "quick">("classic");
  const [choice, setChoice] = useState(emptyChoice);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [matchCtx, setMatchCtx] = useState(ctx);
  useWakeLock(true);
  const { roster } = room;
  // the colours chosen from the phones (v23), on the lobby too
  useSideColors(!room.state && roster.styles ? [roster.styles[0].colors, roster.styles[1].colors] : undefined);
  // a phone that joins as Regia switches the lobby to "con conduttore"
  useEffect(() => {
    if (roster.host) setMode("host");
  }, [roster.host]);

  if (room.state) {
    // two phones and no Regia: they move the game on together (SPEC §12.8), the Screen only shows who has pressed
    const consensus = !roster.host && roster.p1 && roster.p2;
    return (
      <VotesCtx.Provider value={consensus ? { votes: room.votes, players: room.state.config.players } : null}>
        <MatchShell
          state={room.state}
          dispatch={room.dispatch}
          ctx={matchCtx}
          start={room.timerStart}
          clock={room.timer}
          mode={{ readonly: roster.host || roster.p1 || roster.p2, flow: !roster.host && !consensus, pad: false }}
          onExit={(s) => {
            rememberSeen(usedIds(s));
            room.start(null);
          }}
          onAbort={() => room.start(null)}
        />
      </VotesCtx.Provider>
    );
  }

  const ready = mode === "host" ? roster.host : roster.p1 && roster.p2;
  const members = roster.members ?? [];
  const sideOf = (k: 0 | 1) => members.filter((m) => m.side === k);
  const waitingPads = members.filter((m) => m.side === null);
  const memberName = (m: Member, k: number) => m.name || `GIOCATORE ${k + 1}`;
  const teamOf = (k: 0 | 1): TeamMember[] => sideOf(k).map((m) => ({ name: memberName(m, k), ...(m.avatar ? { avatar: m.avatar } : {}), ...(m.account ? { account: m.account } : {}) }));
  const typed = [p1.trim(), p2.trim()];
  const styles = roster.styles ?? defaultStyles();
  const labelOf = (k: 0 | 1) => typed[k] || (mode === "pads" && sideOf(k).length ? sideLabel(teamOf(k).map((m) => m.name), styles[k]) : `Giocatore ${k + 1}`);
  const format = `${Math.max(1, sideOf(0).length)} CONTRO ${Math.max(1, sideOf(1).length)}`;
  const start = async () => {
    audio.play("select");
    const yearFrom = parseYear(year);
    if (yearFrom === undefined) {
      setError("Anno non valido.");
      return;
    }
    setLoading(true);
    setError("");
    const r = await prepareFreshMatch({
      judging: room.judging(),
      players: [labelOf(0), labelOf(1)],
      // the people on each side come from the phones (v21): names and avatars, 1v1, 1v2 or 2v2
      ...(mode === "pads" && sideOf(0).length && sideOf(1).length ? { teams: [teamOf(0), teamOf(1)] as [TeamMember[], TeamMember[]], colors: [styles[0].colors, styles[1].colors] as [SideColors, SideColors] } : {}),
      yearFrom,
      leagues: leaguesForMatch(leagues),
      seed: newSeed(),
      forcedGames: formatKind === "quick" && quickGame ? [quickGame] : forcedGamesFromUrl(),
      ...(formatKind === "quick" && quickGame ? { rounds: 3 } : choiceConfig(choice)),
    }, room.peerSeen());
    setLoading(false);
    if (!r.ok) {
      setError(friendlyReason(r.reason, yearFrom));
      return;
    }
    setMatchCtx(r.ctx);
    room.start(r.state, r.ctx);
  };

  return (
    <Page title="SCHERMO + TELEFONI" onBack={onBack} wide cta={<>
          {error && <div className="err">{error}</div>}
          <button className="btn big" disabled={loading || !ready || (formatKind === "quick" && !quickGame) || (formatKind === "classic" && !choiceReady(choice))} onClick={() => void start()}>
            {loading ? "CARICO I GIOCHI…" : formatKind === "quick" && !quickGame ? "SCEGLI IL GIOCO" : formatKind === "classic" && !choiceReady(choice) ? `SCEGLIETE I GIOCHI (${choice.picks.length}/5)` : ready ? (mode === "pads" && format !== "1 CONTRO 1" ? `INIZIA LA PARTITA ▶ ${format}` : "INIZIA LA PARTITA ▶") : mode === "host" ? "IN ATTESA DELLA REGIA…" : `IN ATTESA DEI TELEFONI (${Number(roster.p1) + Number(roster.p2)}/2)…`}
          </button>
        </>}>
      <div className="row wrap">
        <span className="label">STANZA</span>
        <span className="code">{room.code}</span>
        <span className="grow" />
        {!room.connected && <VoxelBall size={40} className="inline" />}
        <span className={`status-dot ${room.connected ? "on" : ""}`}>{room.connected ? "IN LINEA" : "MI COLLEGO…"}</span>
      </div>
      <div className="mode-pick">
        <button className={mode === "pads" ? "on" : ""} onClick={() => setMode("pads")}>
          <b>SENZA CONDUTTORE · DA 2 A 4 TELEFONI</b>
          Ognuno col proprio telefono, da solo o in squadra (1 contro 1, 1 contro 2, 2 contro 2). L'app corregge da sola.
        </button>
        <button className={mode === "host" ? "on" : ""} onClick={() => setMode("host")}>
          <b>CON CONDUTTORE · 1 TELEFONO</b>
          Il conduttore vede soluzioni e copione sul telefono e convalida le risposte date a voce.
        </button>
      </div>
      <div className="panel col">
        <span className="label">{mode === "host" ? "INQUADRA IL QR CON LA FOTOCAMERA DEL TELEFONO" : "OGNUNO INQUADRA IL QR DELLA SUA SQUADRA (AL MASSIMO 2 PER SQUADRA)"}</span>
        {mode === "host" ? (
          <div className="grid3" style={{ gridTemplateColumns: "minmax(0, 260px)", justifyContent: "center" }}>
            <QrCard code={room.code} role="host" joined={roster.host} label="REGIA (CONDUTTORE)" hostKey={room.hostKey} />
          </div>
        ) : (
          <div className="lobby-teams">
            {([0, 1] as const).map((k) => (
              <section key={k} className={`lobby-team s${k}`}>
                <h3>
                  <span>{labelOf(k).toUpperCase().startsWith("GIOCATORE") ? `SQUADRA ${k + 1}` : labelOf(k).toUpperCase()}</span>
                  <small>{sideOf(k).length}/2</small>
                </h3>
                <QrCard code={room.code} role={k === 0 ? "p1" : "p2"} joined={sideOf(k).length > 0} label={`ENTRA NELLA SQUADRA ${k + 1}`} />
                <div className="lobby-slots">
                  {sideOf(k).map((m) => (
                    <div key={m.pid} className="lobby-slot in">
                      <Avatar avatar={avatarOf(m.avatar, memberName(m, k))} size={56} side={k} />
                      <b>{memberName(m, k)}</b>
                    </div>
                  ))}
                  {Array.from({ length: Math.max(0, 2 - sideOf(k).length) }, (_, i) => (
                    <div key={`e${i}`} className="lobby-slot empty">
                      {i === 0 && !sideOf(k).length ? "IN ATTESA…" : "POSTO LIBERO"}
                    </div>
                  ))}
                </div>
              </section>
            ))}
          </div>
        )}
        {mode === "pads" && waitingPads.length > 0 && <span className="note">In sala senza squadra: {waitingPads.map((m) => m.name || "un telefono").join(", ")}. Scelgono dal loro telefono.</span>}
        {mode === "pads" && roster.p1 && roster.p2 && <span className="note c-accent">Formato: {format}. Nelle squadre risponde chiunque del lato; nei giochi a prenotazione risponde chi ha prenotato.</span>}
        <span className="note">
          Senza fotocamera: sul telefono apri questo stesso sito, tocca «ENTRA CON CODICE» e scrivi <b className="c-accent">{room.code}</b>. Non serve la stessa Wi-Fi: basta una connessione a internet su ogni dispositivo.
        </span>
      </div>
      <div className="field">
        <label>FORMATO DELLA SFIDA</label>
        <div className="seg">
          <button className={`btn ${formatKind === "classic" ? "" : "ghost"}`} onClick={() => setFormatKind("classic")}>
            PARTITA COMPLETA
          </button>
          <button className={`btn ${formatKind === "quick" ? "" : "ghost"}`} onClick={() => setFormatKind("quick")}>
            SFIDA RAPIDA
          </button>
        </div>
        {formatKind === "quick" && <span className="note">Un solo gioco a scelta, 3 round a testa.</span>}
        {formatKind === "quick" && (
          <div className="game-pick">
            {CATALOG_GAMES.map((g) => (
              <button key={g} className={quickGame === g ? "on" : ""} style={{ "--game": GAME_COLORS[g], background: quickGame === g ? "#2a2a10" : undefined } as React.CSSProperties} onClick={() => setQuickGame(g)}>
                <GameIcon game={g} size={40} />
                <span>
                  <b>{GAME_NAMES[g]}</b>
                </span>
              </button>
            ))}
          </div>
        )}
      </div>
      {mode === "host" ? (
        <PlayersFields p1={p1} p2={p2} setP1={setP1} setP2={setP2} />
      ) : (
        <span className="note">Colori e nome di ogni squadra si scelgono dai telefoni, nella sala d'attesa.</span>
      )}
      {formatKind === "classic" && <GamesChoice value={choice} onChange={setChoice} players={[labelOf(0).toUpperCase(), labelOf(1).toUpperCase()]} />}
      <YearField year={year} setYear={setYear} />
      <LeaguesField value={leagues} onChange={setLeagues} />
      <FilterWarning leagues={leagues} yearFrom={parseYear(year)} />

    </Page>
  );
}

export function RoomJoin({ onBack }: { onBack: () => void }) {
  const [code, setCode] = useState("");
  const ok = isRoomCode(code);
  return (
    <Page title="ENTRA CON CODICE" onBack={onBack}>
      <div className="field">
        <label>CODICE DELLA STANZA O DELLA SFIDA A DISTANZA</label>
        <input className="input code" style={{ textAlign: "center", fontSize: 30 }} value={code} autoFocus autoCapitalize="characters" autoComplete="off" autoCorrect="off" spellCheck={false} enterKeyHint="go" inputMode="text" aria-label="Codice della stanza" onChange={(e) => setCode(e.target.value.toUpperCase().replace(/[^A-Z]/g, "").slice(0, CODE_LENGTH))} placeholder={"·".repeat(CODE_LENGTH)} />
      </div>
      <span className="label">ENTRA IN SQUADRA</span>
      {(["p1", "p2"] as const).map((r) => (
        <button key={r} className="btn big" style={{ background: ROLE_COLOR[r] }} disabled={!ok} onClick={() => (location.hash = `#/join/${code}?r=${r}`)}>
          {ROLE_LABEL[r]}
        </button>
      ))}
      <button className="btn ghost big" disabled={!ok} onClick={() => (location.hash = `#/join/${code}?r=pad`)}>
        SCELGO DOPO
      </button>
      <span className="note">La Regia (il conduttore) entra solo dal suo QR sullo Schermo: porta una chiave tutta sua, così nessun altro telefono può vedere le soluzioni.</span>
    </Page>
  );
}

/* ------------------------------------------------------------ Shared phone frame */

/**
 * Full-height phone layout: a compact header, an area that scrolls, and the buttons pinned to the bottom edge, so the
 * main actions are always in the thumb's reach and never need a scroll.
 */
function PhoneFrame({ role, room, children, top, actions, onEnd }: { role: ClientRole; room: RoomClient; children: ReactNode; top?: ReactNode; actions?: ReactNode; onEnd?: () => void }) {
  const s = room.state;
  const g = s?.order[s.gameIdx];
  const [asking, setAsking] = useState(false);
  useLockedDocument();
  // on a phone in the middle of a match the system «back» asks before ending it, instead of leaving the room (SPEC §12.10)
  useBackGuard(!!onEnd && !!s, () => setAsking((a) => !a));
  // a controller hears only about its own answers (the keyboard covers the board on a phone held sideways)
  const verdict = useVerdict(role === "host" ? undefined : s?.events, role === "p1" ? 0 : 1, room.viewRev);
  return (
    <VerdictCtx.Provider value={verdict}>
    <div className="page phone-shell">
      <div className="page-bg" aria-hidden />
      <div className="phone-head">
        <div className="phone-top">
          <span style={{ color: ROLE_COLOR[role] }}>{role === "host" ? "REGIA" : s ? s.config.players[role === "p1" ? 0 : 1] : ROLE_LABEL[role]}</span>
          <span className="dim">· {room.code}</span>
          <span className="grow" />
          <span className={`status-dot ${room.live ? "on" : ""}`}>{room.live ? "COLLEGATO" : room.connected ? "CERCO LO SCHERMO…" : "MI COLLEGO…"}</span>
          {onEnd && s && (
            <button className="phone-end" aria-label="Termina partita" title="Termina partita" onClick={() => setAsking(true)}>
              ✕
            </button>
          )}
        </div>
        {s && (
          <div className="phone-score">
            <span className="c-p1">
              {s.config.players[0]} {s.scores[0]}
            </span>
            <span className="mid">{g ? GAME_SHORT[g] : "FINE"}</span>
            <span className="c-p2 r">
              {s.scores[1]} {s.config.players[1]}
            </span>
          </div>
        )}
        {top}
      </div>
      <div className="phone-scroll">
        {!room.live && !s ? (
          <div className="panel waiting">
            <VoxelBall size={92} />
            <span className="blink">CERCO LA STANZA {room.code}…</span>
            <span className="note">Controlla che lo schermo principale sia acceso sulla pagina della stanza e che il codice sia giusto.</span>
            <button className="btn ghost" onClick={() => (location.hash = "")}>
              CAMBIA CODICE
            </button>
          </div>
        ) : (
          children
        )}
      </div>
      {actions && <div className="phone-actions">{actions}</div>}
      {asking && (
        <ConfirmModal
          fixed
          title="SEI SICURO DI VOLER TERMINARE LA SFIDA?"
          text="La partita si chiude per tutti e si torna alla sala d'attesa."
          confirm="SÌ, TERMINA"
          onConfirm={() => {
            setAsking(false);
            onEnd?.();
          }}
          onCancel={() => setAsking(false)}
        />
      )}
    </div>
    </VerdictCtx.Provider>
  );
}

/**
 * Only the Screen plays sounds (SPEC §13): on the Regia and on the controllers the audio is off, so a phone never keeps
 * its audio running (and never shows it in the Dynamic Island) while it is a remote control.
 */
function useSilent(on = true) {
  useEffect(() => {
    if (!on) return;
    audio.silence(true);
    return () => audio.silence(false);
  }, [on]);
}

/* ------------------------------------------------------------ Regia */

function solutionOf(g: GameStateAny): string[] {
  switch (g.game) {
    case "tiro_secco": {
      const it = g.items[g.i] as TiroSeccoItem;
      return [it.question, `Risposta: ${"ABCD"[it.correct]}) ${it.options[it.correct]}`];
    }
    case "mercato":
    case "giramondo":
    case "figurina": {
      const it = g.items[g.i] as { answer: { display: string }; clues: string[] };
      return [`Risposta: ${it.answer.display}`, ...it.clues.map((c, k) => `${k + 1}. ${c}`)];
    }
    case "decina":
    case "asta":
      return [(g.item as SetItem).title, (g.item as SetItem).description, `${(g.item as SetItem).members.length} risposte valide: tocca il nome detto dal giocatore.`];
    case "dischetto": {
      const it = g.item as DischettoItem;
      return [it.title, it.hint, ...it.ranking.filter((r) => r.rank <= 10).map((r) => `${r.rank}. ${r.name} (${r.label ?? r.value})`)];
    }
    case "formazione": {
      const it = g.item as FormazioneItem;
      return [`${it.title} · ${it.competition}`, ...it.teams.map((t) => `${t.name}: ${t.players.filter((p) => p.hidden).map((p) => p.name).join(", ")}`)];
    }
    case "maglia": {
      const it = g.items[g.i] as MagliaItem;
      return [it.question, `Risposta: numero ${it.answer.display}`];
    }
    case "stemma": {
      const it = g.items[g.i] as StemmaItem;
      return [`Risposta: ${"ABCD"[it.correct]}) ${it.team}`, `Variante: ${{ notext: "senza scritte", blur: "sfocato", silhouette: "silhouette" }[it.variant]}`];
    }
    case "bandiere": {
      const it = g.items[g.i] as BandiereItem;
      return [`Risposta: ${"ABCD"[it.correct]}) ${it.team}`, `${it.title} · ${it.competition}`, g.stage === "memo" ? "Bandiere in campo per 5 secondi…" : ""];
    }
    case "incrocio": {
      const it = g.item as IncrocioItem;
      const c = g.cell as number | null;
      if (c === null) return ["Righe: " + it.rows.map((r) => r.label).join(" · "), "Colonne: " + it.cols.map((x) => x.label).join(" · "), "Il giocatore di turno sceglie un angolo."];
      const valid = it.cells[c] ?? [];
      return [`${it.rows[Math.floor(c / 3)]!.label} × ${it.cols[c % 3]!.label}`, `${valid.length} risposte valide, per esempio: ${valid.slice(0, 8).map((m) => m.name).join(", ")}`];
    }
    case "testa_a_testa": {
      const it = g.items[g.i] as TestaItem;
      const k = g.stage === "feedback" ? g.k + 1 : g.k;
      const now = it.chain[k];
      const before = it.chain[k - 1];
      return [
        it.title,
        now && before ? `Prossimo: ${now.name} ${now.label} → ${(now.value ?? 0) > (before.value ?? 0) ? "PIÙ" : "MENO"} di ${before.name}` : "",
        ...it.chain.map((c, j) => `${j + 1}. ${c.name} ${c.label}`),
      ];
    }
  }
  return [];
}

function scriptOf(g: GameStateAny): string {
  if (g.script) return g.script;
  const it = g.item ?? g.items?.[g.i];
  return it?.script ?? "";
}

/** Clock of the host: pause/play and +10 / -10 seconds; the Screen follows at once. */
function HostTimerPad({ room }: { room: RoomClient }) {
  const s = room.state!;
  const t = s.timer;
  const live = !!t && t.kind !== "feedback" && t.kind !== "ready";
  const ms = room.timer.ms ?? t?.ms ?? 0;
  const left = useTimeLeft(ms, room.timerStart, live ? room.timer.pausedLeft : null);
  if (!live || s.phase !== "playing") return null;
  const paused = room.timer.pausedLeft !== null;
  const tap = (f: () => void) => () => (audio.play("blip"), navigator.vibrate?.(20), f());
  return (
    <div className={`timerpad ${paused ? "paused" : ""}`}>
      <div className="timerpad-top">
        <span className="label">TEMPO · {paused ? "IN PAUSA" : "IN CORSO"}</span>
        <span className="led">{Math.ceil(left / 1000)}</span>
      </div>
      <div className="timerpad-keys">
        <button className={`btn ${paused ? "ok" : ""}`} onClick={tap(() => room.timerOp(paused ? "resume" : "pause"))}>
          {paused ? "PLAY ▶" : "II PAUSA"}
        </button>
        <button className="btn ghost" onClick={tap(() => room.timerOp("add", 10_000))}>
          +10 s
        </button>
        <button className="btn ghost" onClick={tap(() => room.timerOp("add", -10_000))}>
          −10 s
        </button>
      </div>
    </div>
  );
}

export function HostRoom({ code, hostKey = "" }: { code: string; hostKey?: string }) {
  const room = useRoom("host", code, { hostKey });
  useWakeLock(true);
  useSilent();
  const s = room.state;
  const d = room.dispatch;
  const [sel, setSel] = useState<string[]>([]);
  const g = s?.game;
  useEffect(() => {
    setSel([]);
  }, [g?.i, g?.round, g?.k, g?.turn, g?.stage]);
  if (!s) {
    return (
      <PhoneFrame role="host" room={room}>
        <div className="panel waiting">
          <VoxelBall size={92} />
          <span>SEI LA REGIA</span>
          <span className="note">Quando lo schermo principale avvia la partita, qui compaiono soluzioni, copione e pulsanti per convalidare le risposte.</span>
        </div>
      </PhoneFrame>
    );
  }
  const Btn = ({ label, onClick, cls = "" }: { label: string; onClick: () => void; cls?: string }) => (
    <button className={`btn big ${cls}`} onClick={() => (audio.play("blip"), onClick())}>
      {label}
    </button>
  );
  const okKo = (
    <div className="grid2">
      <Btn label="✓ ESATTA" cls="ok" onClick={() => d({ type: "VERDICT", payload: { correct: true } })} />
      <Btn label="✗ SBAGLIATA" cls="ko" onClick={() => d({ type: "VERDICT", payload: { correct: false } })} />
    </div>
  );
  let controls: ReactNode = null;
  let picks: ReactNode = null; // long lists of names: they scroll, the buttons below them stay put
  if (s.phase === "draw") controls = <Btn label="INIZIA ▶" onClick={() => d({ type: "START" })} />;
  else if (s.phase === "intro") controls = <Btn label="VIA AL GIOCO ▶" onClick={() => d({ type: "BEGIN_GAME" })} />;
  else if (s.phase === "game_over") controls = <Btn label="PROSSIMO GIOCO ▶" onClick={() => d({ type: "NEXT" })} />;
  else if (s.phase === "match_over") controls = <div className="panel waiting c-accent">PARTITA FINITA</div>;
  else if (g) {
    if (["reveal", "final"].includes(g.stage)) controls = <Btn label="AVANTI ▶" onClick={() => d({ type: "NEXT" })} />;
    else
      switch (g.game) {
        case "bandiere":
        case "stemma":
        case "tiro_secco": {
          if (g.stage === "memo") break; // Le Bandiere: the 5 seconds of the flags, nothing to press
          const it = g.items[g.i] as TiroSeccoItem;
          controls = it.options.map((o, k) => <Btn key={k} label={`${"ABCD"[k]}) ${o}`} cls={k === it.correct ? "ok" : "ghost"} onClick={() => d({ type: "ANSWER", payload: { choice: k } })} />);
          break;
        }
        case "testa_a_testa":
          controls =
            g.stage === "guess" ? (
              <div className="grid2">
                <Btn label="▲ PIÙ" cls="ok" onClick={() => d({ type: "ANSWER", payload: { choice: 1 } })} />
                <Btn label="▼ MENO" cls="ko" onClick={() => d({ type: "ANSWER", payload: { choice: 0 } })} />
              </div>
            ) : null;
          break;
        case "mercato":
        case "giramondo":
        case "figurina":
          controls =
            g.stage === "answering" ? (
              okKo
            ) : (
              <>
                <Btn label={!isTimed(s.config) && g.revealed >= (g.points as number[]).length ? "NESSUNO LO SA ▶" : "SCOPRI INDIZIO"} onClick={() => d({ type: "REVEAL_CLUE" })} />
                <div className="grid2">
                  {([0, 1] as const).map((p) => (
                    <Btn key={p} label={g.out[p] ? `${s.config.players[p]} FUORI` : `PRENOTA ${s.config.players[p]}`} cls={p === 0 ? "p1" : "p2"} onClick={() => d({ type: "BUZZ", player: p })} />
                  ))}
                </div>
              </>
            );
          break;
        case "decina":
        case "dischetto":
        case "asta": {
          if (g.game === "asta" && g.stage === "bidding") {
            const from = (g.bid?.amount ?? 0) + 1;
            controls = (
              <>
                <span className="label">{s.config.players[g.turn as PlayerIdx]} DICE…</span>
                <div className="grid3" style={{ gridTemplateColumns: "repeat(5, 1fr)" }}>
                  {Array.from({ length: Math.max(0, g.max - from + 1) }, (_, k) => from + k).map((n) => (
                    <button key={n} className="btn ghost" onClick={() => d({ type: "BID", player: g.turn, amount: n })}>
                      {n}
                    </button>
                  ))}
                </div>
                <Btn label="PASSA" cls="ko" onClick={() => d({ type: "PASS", player: g.turn })} />
              </>
            );
            break;
          }
          const said = new Set((g.said as { id: string }[]).map((x) => x.id));
          const pool = g.game === "dischetto" ? (g.item as DischettoItem).ranking.filter((r) => r.rank <= 10) : (g.item as SetItem).members;
          controls =
            g.stage === "feedback" ? (
              <Btn label="CONTINUA ▶" onClick={() => d({ type: "NEXT" })} />
            ) : (
              <div className="grid2">
                <Btn label="✗ ERRATA" cls="ko" onClick={() => d({ type: "VERDICT", payload: { id: null } })} />
                {g.game === "asta" ? <Btn label="SI ARRENDE" cls="ghost" onClick={() => d({ type: "FINISH" })} /> : <span />}
              </div>
            );
          if (g.stage !== "feedback")
            picks = (
              <div className="pick-grid">
                {pool
                  .filter((m) => !said.has(m.id))
                  .map((m) => (
                    <button key={m.id} onClick={() => d({ type: "VERDICT", payload: { id: m.id } })}>
                      {m.name}
                    </button>
                  ))}
              </div>
            );
          break;
        }
        case "incrocio": {
          // the Regia judges aloud: it picks the corner the player named, then the footballer he said (or ✗)
          const it = g.item as IncrocioItem;
          const c = g.cell as number | null;
          if (g.stage === "feedback") {
            controls = <Btn label="CONTINUA ▶" onClick={() => d({ type: "NEXT" })} />;
            break;
          }
          if (g.stage !== "ask") break;
          if (c === null) {
            picks = (
              <div className="pick-grid">
                {Array.from({ length: 9 }, (_, k) =>
                  (g.board as unknown[])[k] ? null : (
                    <button key={k} onClick={() => d({ type: "CHOOSE", value: k })}>
                      {it.rows[Math.floor(k / 3)]!.label} × {it.cols[k % 3]!.label}
                    </button>
                  ),
                )}
              </div>
            );
            break;
          }
          controls = <Btn label="✗ ERRATA" cls="ko" onClick={() => d({ type: "VERDICT", payload: { id: null } })} />;
          picks = (
            <div className="pick-grid">
              {(it.cells[c] ?? []).filter((m) => !(g.used as string[]).includes(m.id)).map((m) => (
                <button key={m.id} onClick={() => d({ type: "VERDICT", payload: { id: m.id } })}>
                  {m.name}
                </button>
              ))}
            </div>
          );
          break;
        }
        case "formazione": {
          const it = g.item as FormazioneItem;
          if (g.stage === "choose") {
            controls = it.teams.map((t, k) => <Btn key={t.id} label={t.name} cls={k ? "p2" : "p1"} onClick={() => d({ type: "CHOOSE", value: k })} />);
            break;
          }
          const team = it.teams[g.teamOf[g.turn] as 0 | 1];
          picks = (
            <>
              <span className="label">TOCCA I TITOLARI INDOVINATI ({team.name})</span>
              <div className="pick-grid">
                {team.players
                  .filter((p) => p.hidden)
                  .map((p) => (
                    <button key={p.id} className={sel.includes(p.id) ? "on" : ""} onClick={() => setSel((x) => (x.includes(p.id) ? x.filter((y) => y !== p.id) : [...x, p.id]))}>
                      {sel.includes(p.id) ? "✓ " : ""}
                      {p.name}
                    </button>
                  ))}
              </div>
            </>
          );
          controls = <Btn label={`CONFERMA ${sel.length}/5`} onClick={() => d({ type: "VERDICT", payload: { ids: sel } })} />;
          break;
        }
        case "maglia":
          controls = okKo;
          break;
      }
  }
  return (
    <PhoneFrame role="host" room={room} top={<HostTimerPad room={room} />} actions={controls} onEnd={() => room.endMatch()}>
      {g && s.phase === "playing" && (
        <>
          {g.turn !== null && g.turn !== undefined && (
            <div className={`px ${g.turn === 0 ? "c-p1" : "c-p2"}`} style={{ fontSize: 12 }}>
              TOCCA A {s.config.players[g.turn as PlayerIdx]}
            </div>
          )}
          <div className="solution-box">
            <span className="label">SOLUZIONE (SOLO PER TE)</span>
            {solutionOf(g)
              .filter(Boolean)
              .map((l, k) => (
                <div key={k}>{l}</div>
              ))}
          </div>
          {scriptOf(g) && <div className="copione">{scriptOf(g)}</div>}
        </>
      )}
      {picks}
    </PhoneFrame>
  );
}

/* ------------------------------------------------------------ Controller */

/** Draws the game controls on a narrow virtual canvas scaled to the phone width. */
/** Virtual width of the controller canvas: narrow enough that text and buttons stay big on a phone. */
const PAD_WIDTH = 720;

function PadCanvas({ children }: { children: ReactNode }) {
  const outer = useRef<HTMLDivElement>(null);
  const inner = useRef<HTMLDivElement>(null);
  // v28: while the phone's keyboard is open the controls also fit the height left above it (the field stays in sight)
  const kb = useKbOpen();
  useLayoutEffect(() => {
    const o = outer.current!;
    const i = inner.current!;
    const fit = () => {
      let k = o.clientWidth / PAD_WIDTH;
      if (kb) {
        const vv = window.visualViewport;
        const avail = (vv ? vv.height + vv.offsetTop : window.innerHeight) - o.getBoundingClientRect().top - 8;
        if (avail > 120 && i.offsetHeight * k > avail) k = Math.max(0.3, avail / i.offsetHeight);
      }
      const dx = Math.max(0, (o.clientWidth - PAD_WIDTH * k) / 2);
      i.style.transform = `translate(${dx}px, 0) scale(${k})`;
      o.style.height = `${i.offsetHeight * k}px`;
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(o);
    ro.observe(i);
    window.visualViewport?.addEventListener("resize", fit);
    return () => {
      ro.disconnect();
      window.visualViewport?.removeEventListener("resize", fit);
    };
  }, [kb]);
  return (
    <div ref={outer} className="pad-scale">
      <div ref={inner} className="pad-canvas">
        {/* the same narrow layout as a match on a phone held upright (SPEC §12.11): squares for the lists */}
        <CompactCtx.Provider value={true}>{children}</CompactCtx.Provider>
      </div>
    </div>
  );
}

export function myTurn(g: GameStateAny, me: PlayerIdx): boolean {
  if (g.game === "formazione" && g.stage === "choose") return g.starter === me;
  if (g.game === "bandiere" && g.stage === "memo") return false; // the 5 seconds of the flags: eyes on the Screen
  return g.turn === me && !["reveal", "final", "feedback", "done"].includes(g.stage);
}

/** Who holds this phone (v21): the account logged in on it, or a guest with a name typed here. */
export function usePadProfile() {
  const acc = useAccount();
  const [guestName, setGuestName] = useState(() => {
    try {
      return localStorage.getItem("trivela.padName") ?? "";
    } catch {
      return "";
    }
  });
  const setName = (v: string) => {
    setGuestName(v);
    try {
      localStorage.setItem("trivela.padName", v);
    } catch {
      /* ignore */
    }
  };
  const profile = acc.status === "in" && acc.profile ? { name: acc.profile.username.toUpperCase(), avatar: acc.profile.avatar, account: acc.profile.username.toLowerCase() } : { name: guestName.trim().toUpperCase(), avatar: encode(decode(guestAvatar("__me__"), fromName(guestName || "ospite"))) };
  return { profile, account: acc.status === "in", guestName, setName };
}

/** The account of this phone gets the match in its statistics (SPEC §16): the phone writes its own profile. */
export function useMatchRecord(room: RoomClient) {
  const s = room.state;
  const seated = room.mySide;
  const recorded = useRef<string>("");
  useEffect(() => {
    const acc = mainSeat();
    if (!s || s.phase !== "match_over" || seated === null || !acc) return;
    const key = `${s.config.seed}`;
    if (recorded.current === key) return;
    recorded.current = key;
    void recordMatch(s, seated === 0 ? [[acc], []] : [[], [acc]], room.usedIds).then((done) => announceTrophies(done, false));
  }, [s, seated, room.usedIds]);
}

/** Who holds this phone and which team (v21): a phone without a team chooses it here. */
export function PadLobby({ room, who }: { room: RoomClient; who: ReturnType<typeof usePadProfile> }) {
  const seated = room.mySide;
  const members = room.roster.members ?? [];
  const styles = room.roster.styles ?? defaultStyles();
  // a side's label in the lobby: its team name, the person alone on it, or its number
  const sideTitle = (k: 0 | 1) => {
    const list = members.filter((m) => m.side === k);
    return list.length > 1 ? styles[k].name.trim().toUpperCase() || `SQUADRA ${k + 1}` : list[0]?.name || `SQUADRA ${k + 1}`;
  };
  return (
    <div className="pad-lobby">
      <div className="pad-me">
        <Avatar avatar={avatarOf(who.profile.avatar, who.profile.name || "ospite")} size={64} side={seated} />
        {who.account ? (
          <div className="pad-me-id">
            <b>{who.profile.name}</b>
            <span className="note">il tuo account: la partita entra nelle tue statistiche</span>
          </div>
        ) : (
          <label className="pad-me-id">
            <span className="note">IL TUO NOME</span>
            <input className="input" value={who.guestName} maxLength={14} placeholder="Il tuo nome" onChange={(e) => who.setName(e.target.value)} />
          </label>
        )}
      </div>
      <div className="pad-teams">
        {([0, 1] as const).map((k) => {
          const list = members.filter((m) => m.side === k);
          const full = list.length >= 2 && seated !== k;
          return (
            <button key={k} className={`pad-team s${k} ${seated === k ? "on" : ""}`} disabled={full} onClick={() => (vibrate(HAPTIC.tap), room.seat(k))}>
              <b>{sideTitle(k)}</b>
              <span className="pad-team-avas">
                {list.map((m) => (
                  <Avatar key={m.pid} avatar={avatarOf(m.avatar, m.name)} size={34} side={k} />
                ))}
              </span>
              <small>{seated === k ? "SEI QUI ✓" : full ? "AL COMPLETO" : `${list.length}/2 · ${seated === null ? "ENTRA" : "PASSA QUI ⇄"}`}</small>
            </button>
          );
        })}
      </div>
      {/* the side of this phone: its colours, and its name when two play on it (v23) */}
      {seated !== null && (
        <SideStylePicker
          style={styles[seated]}
          team={members.filter((m) => m.side === seated).length > 1}
          taken={styles[1 - seated]!.colors[0]}
          onChange={(st) => room.style({ colors: st.colors, name: st.name })}
        />
      )}
    </div>
  );
}

export function PadRoom({ code, role }: { code: string; role: "p1" | "p2" | "pad" }) {
  const who = usePadProfile();
  const room = useRoom(role, code, { profile: who.profile });
  // a controller never plays sounds; at a distance the device is the player's own screen and does (SPEC §13)
  useSilent(!room.roster.remote);
  // the colours chosen for the sides (v23), from the lobby on
  useSideColors(room.state?.config.colors ?? (room.roster.styles ? [room.roster.styles[0].colors, room.roster.styles[1].colors] : undefined));
  // the people index (names only, no questions) feeds the spelling helper on this phone too
  const [index, setIndex] = useState(emptyCtx.index);
  useEffect(() => {
    let live = true;
    void loadNamesIndex().then((i) => live && setIndex(i));
    return () => {
      live = false;
    };
  }, []);
  const padCtx = useMemo(() => ({ index }), [index]);
  // the side as the Screen sees it (a phone may change team in the lobby); hooks below need a number
  const seated = room.mySide;
  const me: PlayerIdx = seated ?? 0;
  const frameRole: ClientRole = seated === 0 ? "p1" : seated === 1 ? "p2" : "pad";
  const s: MatchState | null = room.state;
  useMatchRecord(room);
  const g = s?.game;
  useWakeLock(true);
  const turn = !!g && s?.phase === "playing" && myTurn(g, me);
  useEffect(() => {
    if (turn) navigator.vibrate?.(80);
  }, [turn]);
  // the opponent got to the buzzer first (SPEC §12.9)
  const beatenBy = g && isBuzzerGame(g.game) && g.stage === "answering" && g.buzzer !== null && g.buzzer !== me ? `${g.i}-${g.revealed}` : null;
  useEffect(() => {
    if (beatenBy) vibrate(HAPTIC.beaten);
  }, [beatenBy]);
  // the countdown ran out while it was my answer: ten more seconds to finish typing
  // in a team the answer belongs to the teammate who pressed (SPEC §3.10)
  const myBuzz = !!g && g.buzzer === me && (!room.roster.buzzedBy || room.roster.buzzedBy === room.pid);
  const graceId = s?.timer?.grace && g && (g.turn === me || myBuzz) ? s.timer.id : null;
  useEffect(() => {
    if (graceId !== null) vibrate(HAPTIC.grace);
  }, [graceId]);
  const color = me === 0 ? "var(--p1)" : "var(--p2)";
  const flow = !room.roster.host;
  // two phones and no Regia: these buttons are votes, the game moves on when both players pressed (SPEC §12.8)
  const voteOf = (action: "clue" | "next") => {
    const v = room.votes?.action === action ? room.votes : null;
    return { mine: !!v?.who[me], other: !!v && v.who.some((w, p) => w && p !== me), done: v ? v.who.filter(Boolean).length : 0, need: v ? v.need.filter(Boolean).length : 2 };
  };
  const voteButton = (action: "clue" | "next", label: string, onClick: () => void, cls: string) => {
    const v = voteOf(action);
    return (
      <button className={`btn big ${cls} ${v.mine ? "voted" : ""}`} disabled={v.mine} data-vote={action} onClick={() => (navigator.vibrate?.(20), onClick())}>
        {v.mine ? `${v.done}/${v.need} · IN ATTESA DELL'AVVERSARIO…` : v.other ? `${label} · ${v.done}/${v.need}` : label}
      </button>
    );
  };
  const next =
    s &&
    flow &&
    s.phase !== "match_over" &&
    voteButton("next", s.phase === "draw" ? "SI PARTE ▶" : s.phase === "intro" ? "VIA! ▶" : "AVANTI ▶", () => room.dispatch(s.phase === "draw" ? { type: "START" } : s.phase === "intro" ? { type: "BEGIN_GAME" } : { type: "NEXT" }), "next");
  // the lobby (v21): who holds this phone and which team; a phone without a team chooses it here
  const lobby = <PadLobby room={room} who={who} />;
  // a match at a distance (v23, SPEC §12.13): no Screen, this device shows the whole board and plays on it
  if (room.roster.remote && s && seated !== null) return <RemotePlayer room={room} onLeave={() => room.endMatch()} />;
  if (!s && seated === null) {
    return (
      <PhoneFrame role={frameRole} room={room}>
        <div className="panel waiting">
          <span>SCEGLI LA TUA SQUADRA</span>
          <span className="note">Al massimo due per squadra: 1 contro 1, 1 contro 2 o 2 contro 2.</span>
        </div>
        {lobby}
      </PhoneFrame>
    );
  }
  if (s && seated === null) {
    return (
      <PhoneFrame role={frameRole} room={room}>
        <div className="panel waiting">{room.roster.remote ? "LA SFIDA È GIÀ INIZIATA · questo dispositivo non è in squadra" : "GUARDA LO SCHERMO · questo telefono non è in squadra"}</div>
      </PhoneFrame>
    );
  }
  if (!s || s.phase !== "playing" || !g) {
    return (
      <PhoneFrame role={frameRole} room={room} actions={next}>
        <div className="panel waiting" style={{ color }}>
          {!s ? (
            <>
              <VoxelBall size={92} />
              <span>SEI IN {ROLE_LABEL[frameRole]}</span>
              <span className="note">{room.roster.remote ? "In attesa che chi ha creato la sfida la faccia partire…" : "In attesa che lo schermo principale avvii la partita…"}</span>
            </>
          ) : s.phase === "match_over" ? (
            "PARTITA FINITA!"
          ) : (
            "GUARDA LO SCHERMO"
          )}
        </div>
        {!s && lobby}
      </PhoneFrame>
    );
  }
  if (isBuzzerGame(g.game)) {
    const can = (g.stage === "clues" || g.stage === "ready") && !g.out[me];
    return (
      <PhoneFrame
        role={frameRole}
        room={room}
        actions={
          <>
            {(g.free || !isTimed(s.config)) &&
              !g.out[me] &&
              g.stage === "clues" &&
              s.config.judging !== "host" &&
              voteButton(
                "clue",
                g.revealed >= (g.points as number[]).length ? "NESSUNO LO SA ▶" : isTimed(s.config) ? "SCOPRI UN ALTRO INDIZIO" : "PROSSIMO INDIZIO ▶",
                () => room.dispatch({ type: "REVEAL_CLUE" }),
                "ghost",
              )}
            {!isTimed(s.config) && g.stage === "answering" && myBuzz && s.config.judging !== "host" && (
              <button className="btn big ghost" onClick={() => room.dispatch({ type: "SKIP" })}>
                NON LO SO
              </button>
            )}
            {g.stage === "reveal" && next}
          </>
        }
      >
        {g.stage === "answering" && myBuzz ? (
          s.config.judging === "host" ? (
            <div className="panel waiting" style={{ color }}>
              RISPONDI A VOCE!
            </div>
          ) : (
            <TimerClockCtx.Provider value={room.timer}>
              {/* the countdown (and the grace period, in red) is on the phone that is typing too */}
              <StateTimer state={s} start={room.timerStart} />
              <AnswerBox index={index} placeholder="Chi è?" onSubmit={(text) => room.dispatch({ type: "ANSWER", payload: { text } })} />
            </TimerClockCtx.Provider>
          )
        ) : g.stage === "reveal" ? (
          <div className="panel waiting">GUARDA LO SCHERMO</div>
        ) : (
          <Buzz3D
            color={color}
            disabled={!can}
            onPress={() => {
              vibrate(HAPTIC.buzz);
              room.buzz();
            }}
          >
            {g.out[me] ? "FUORI" : "PRENOTA!"}
          </Buzz3D>
        )}
      </PhoneFrame>
    );
  }
  const closed = g.stage === "reveal" || g.stage === "final";
  if (turn && s.config.judging !== "host" && g.game === "testa_a_testa") {
    // the duel: the two choices under the thumb, the two players above them
    const it = g.items[0] as TestaItem;
    const k: number = g.k;
    const pick = (choice: 0 | 1) => (navigator.vibrate?.(30), room.dispatch({ type: "ANSWER", payload: { choice } }));
    return (
      <PhoneFrame
        role={frameRole}
        room={room}
        actions={
          <>
            <button className="btn big duel-more" onClick={() => pick(1)}>
              ▲ PIÙ
            </button>
            <button className="btn big duel-less" onClick={() => pick(0)}>
              ▼ MENO
            </button>
          </>
        }
      >
        <TimerClockCtx.Provider value={room.timer}>
          <div className="pad-question">
            <div className="px dim" style={{ fontSize: 11 }}>
              {it.title}
            </div>
            <StateTimer state={s} start={room.timerStart} />
            <div className="q-card">
              <div className="q small">
                {it.chain[k - 1]?.name} <b className="c-ok">{it.chain[k - 1]?.label}</b>
                <br />
                {it.chain[k]?.name} ne ha di più o di meno?
              </div>
            </div>
            <div className="px c-accent" style={{ fontSize: 12 }}>
              LIVELLO {k}/{it.chain.length - 1} · SBAGLI E L'AVVERSARIO PRENDE +3
            </div>
          </div>
        </TimerClockCtx.Provider>
      </PhoneFrame>
    );
  }
  if (turn && s.config.judging !== "host" && (g.game === "tiro_secco" || g.game === "stemma" || (g.game === "bandiere" && g.stage === "ask"))) {
    // four options: the question scrolls, the answers stay under the thumb
    const raw = g.items[g.i] as TiroSeccoItem & { team?: string };
    const it = {
      ...raw,
      question:
        g.game === "bandiere"
          ? "Quale squadra era in campo? Le bandiere sono sullo schermo."
          : g.game === "stemma"
            ? "Di quale squadra è lo stemma sullo schermo?"
          : raw.card
              ? `${raw.question} ${raw.card.competition} ${raw.card.season} · ${raw.card.stats.presenze} partite, ${raw.card.stats.gol} gol, ${raw.card.stats.assist} assist · ${raw.card.role}${raw.card.nat ? ` · ${raw.card.nat}` : ""}`
              : raw.question,
    };
    return (
      <PhoneFrame
        role={frameRole}
        room={room}
        actions={it.options.map((o, k) => (
          <button key={k} className="btn big ghost" onClick={() => (navigator.vibrate?.(30), room.dispatch({ type: "ANSWER", payload: { choice: k } }))}>
            {"ABCD"[k]}) {o}
          </button>
        ))}
      >
        <TimerClockCtx.Provider value={room.timer}>
          <div className="pad-question">
            <div className="px dim" style={{ fontSize: 11 }}>
              DOMANDA {g.i + 1}/{g.items.length}
            </div>
            <StateTimer state={s} start={room.timerStart} />
            <div className="q-card">
              <div className="q">{it.question}</div>
            </div>
          </div>
        </TimerClockCtx.Provider>
      </PhoneFrame>
    );
  }
  return (
    <PhoneFrame role={frameRole} room={room} actions={closed ? next : undefined}>
      {turn && s.config.judging === "host" ? (
        <div className="panel waiting" style={{ color }}>
          TOCCA A TE: RISPONDI A VOCE!
        </div>
      ) : turn ? (
        <PlayCtx.Provider value={{ readonly: false, flow, pad: true }}>
          <TimerClockCtx.Provider value={room.timer}>
            <PadCanvas>
              <GameView state={s} g={g} dispatch={room.dispatch} ctx={padCtx} start={room.timerStart} />
            </PadCanvas>
          </TimerClockCtx.Provider>
        </PlayCtx.Provider>
      ) : (
        <div className="panel waiting pad-idle">
          <GameIcon game={g.game} size={72} />
          <span>{closed || g.stage === "feedback" ? "GUARDA LO SCHERMO" : `TOCCA A ${s.config.players[(g.turn ?? g.starter ?? 0) as PlayerIdx]}`}</span>
          {!closed && g.stage !== "feedback" && <span className="note">Quando tocca a te, il telefono vibra e qui compare la tua risposta.</span>}
        </div>
      )}
    </PhoneFrame>
  );
}

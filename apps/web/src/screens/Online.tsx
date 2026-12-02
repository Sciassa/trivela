import { useEffect, useMemo, useRef, useState } from "react";
import QRCode from "qrcode";
import { isBuzzerGame } from "../games/GameView";
import type { EngineCtx, Intent, TeamMember } from "@trivela/engine";
import type { GameId, PlayerIdx } from "@trivela/protocol";
import { audio } from "@trivela/audio";
import { joinUrl, useHostedRoom, useRoom, type Member, type RoomClient } from "../runtime/room";
import { emptyCtx, forcedGamesFromUrl, leaguesForMatch, loadNamesIndex, newSeed, prepareFreshMatch, savedLeagues } from "../runtime/packs";
import { playEvents } from "../runtime/useMatch";
import { savedYear } from "../runtime/settings";
import { HAPTIC, vibrate } from "../runtime/haptics";
import { Page, shareLink, useWakeLock, VotesCtx } from "../components/ui";
import { defaultStyles, useSideColors } from "../components/kits";
import { sideLabel } from "./Seats";
import { VoxelBall } from "../components/Voxel3D";
import { Avatar, avatarOf } from "../components/Avatar";
import { GAME_COLORS, GameIcon } from "../components/sprites";
import { CATALOG_GAMES, GAME_NAMES } from "../rules";
import { MatchShell } from "./LocalMatch";
import { myTurn, PadLobby, useMatchRecord, usePadProfile } from "./Rooms";
import { FilterWarning, friendlyReason, LeaguesField, parseYear, YearField } from "./Setup";
import { choiceConfig, choiceReady, emptyChoice, GamesChoice } from "./GamesChoice";

/**
 * A match at a distance (v23, SPEC §12.13): every player on their own device (phone, tablet or computer), with their own
 * account, 1 against 1, 1 against 2 or 2 against 2, and no Screen. The device that creates the match referees it (it
 * runs the room, like a Screen nobody looks at) and plays through the same view as everybody else: the board without
 * solutions, its own controls when its side is on turn.
 */

/** The board of a match at a distance, on the device of one player. */
export function RemotePlayer({ room, onLeave }: { room: RoomClient; onLeave: () => void }) {
  const s = room.state!;
  const me = room.mySide ?? 0;
  const [index, setIndex] = useState(emptyCtx.index);
  useEffect(() => {
    let live = true;
    void loadNamesIndex().then((i) => live && setIndex(i));
    return () => {
      live = false;
    };
  }, []);
  // the names index only: this device never holds questions nor solutions (invariant 12)
  const ctx = useMemo<EngineCtx>(() => ({ ...emptyCtx, index }), [index]);
  useWakeLock(true);
  useMatchRecord(room);
  // this device is the player's screen: it makes the sounds of the match (the audio wakes at the first touch: a device
  // that came in through a link never went through «PREMI START»)
  useEffect(() => {
    const wake = () => void audio.unlock().catch(() => undefined);
    window.addEventListener("pointerdown", wake, { once: true });
    return () => window.removeEventListener("pointerdown", wake);
  }, []);
  const lastRev = useRef(-1);
  useEffect(() => {
    if (room.viewRev === lastRev.current) return;
    lastRev.current = room.viewRev;
    playEvents(s.events);
  }, [room.viewRev, s.events]);
  const g = s.game;
  const buzzer = s.phase === "playing" && !!g && isBuzzerGame(g.game);
  const onTurn = s.phase === "playing" && !!g && myTurn(g, me);
  useEffect(() => {
    if (onTurn) vibrate(HAPTIC.turn);
  }, [onTurn]);
  // in a team only the teammate who buzzed answers (SPEC §3.10)
  const answerer = !!g && g.buzzer === me && (!room.roster.buzzedBy || room.roster.buzzedBy === room.pid);
  const dispatch = (intent: Intent) => (intent.type === "BUZZ" ? room.buzz() : room.dispatch(intent));
  const mode = useMemo(() => ({ readonly: !buzzer && !onTurn, flow: true, pad: false, side: me, answerer }), [buzzer, onTurn, me, answerer]);
  const votes = useMemo(() => ({ votes: room.votes, players: s.config.players }), [room.votes, s.config.players]);
  return (
    <VotesCtx.Provider value={votes}>
      <MatchShell state={s} dispatch={dispatch} ctx={ctx} start={room.timerStart} clock={room.timer} mode={mode} onExit={onLeave} onAbort={onLeave} />
      {!room.live && <div className="remote-lost blink">CONNESSIONE PERSA · RIPROVO…</div>}
    </VotesCtx.Provider>
  );
}

/** The device that creates the match: lobby and settings, then the same board as the others. */
export function OnlineHost({ ctx, onBack }: { ctx: EngineCtx; onBack: () => void }) {
  const hosted = useHostedRoom(ctx, { remote: true });
  const who = usePadProfile();
  // this device plays too, through the relay like everybody else: same view, same clock, same buzzer
  const mine = useRoom("pad", hosted.code, { profile: who.profile });
  const [year, setYear] = useState(() => String(savedYear() ?? ""));
  const [leagues, setLeagues] = useState(savedLeagues);
  const [formatKind, setFormatKind] = useState<"classic" | "quick">("classic");
  const [quickGame, setQuickGame] = useState<GameId | null>(null);
  const [choice, setChoice] = useState(emptyChoice);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState("");
  const [qr, setQr] = useState("");
  const link = joinUrl(hosted.code, "pad");
  useEffect(() => {
    void QRCode.toDataURL(link, { margin: 1, width: 360, color: { dark: "#0a0a20", light: "#ffffff" } }).then(setQr);
  }, [link]);
  useWakeLock(true);
  // the colours chosen in the lobby (v23)
  useSideColors(!hosted.state && hosted.roster.styles ? [hosted.roster.styles[0].colors, hosted.roster.styles[1].colors] : undefined);

  if (hosted.state && mine.state && mine.mySide !== null) return <RemotePlayer room={mine} onLeave={() => hosted.start(null)} />;

  const members = hosted.roster.members ?? [];
  const sideOf = (k: PlayerIdx) => members.filter((m) => m.side === k);
  // a guest who typed no name: the number of the side (and of the person in a team of two)
  const nameOf = (m: Member, k: PlayerIdx, i: number) => m.name || `GIOCATORE ${k + 1}${sideOf(k).length > 1 ? String.fromCharCode(65 + i) : ""}`;
  const teamOf = (k: PlayerIdx): TeamMember[] => sideOf(k).map((m, i) => ({ name: nameOf(m, k, i), ...(m.avatar ? { avatar: m.avatar } : {}), ...(m.account ? { account: m.account } : {}) }));
  const styles = hosted.roster.styles ?? defaultStyles();
  const labelOf = (k: PlayerIdx) => (sideOf(k).length ? sideLabel(teamOf(k).map((m) => m.name), styles[k]) : `Squadra ${k + 1}`);
  const ready = sideOf(0).length > 0 && sideOf(1).length > 0 && mine.mySide !== null;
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
    const r = await prepareFreshMatch(
      {
        judging: "auto",
        players: [labelOf(0), labelOf(1)],
        teams: [teamOf(0), teamOf(1)],
        colors: [styles[0].colors, styles[1].colors],
        yearFrom,
        leagues: leaguesForMatch(leagues),
        seed: newSeed(),
        forcedGames: formatKind === "quick" && quickGame ? [quickGame] : forcedGamesFromUrl(),
        ...(formatKind === "quick" && quickGame ? { rounds: 3 } : choiceConfig(choice)),
      },
      hosted.peerSeen(),
    );
    setLoading(false);
    if (!r.ok) {
      setError(friendlyReason(r.reason, yearFrom));
      return;
    }
    hosted.start(r.state, r.ctx);
  };
  const share = async () => {
    const how = await shareLink(link, "Sfida a TRIVELA");
    setCopied(how === "copied" ? "LINK COPIATO ✓" : how === "shared" ? "INVIATO ✓" : "");
  };
  const waiting = members.filter((m) => m.side === null);
  return (
    <Page
      title="SFIDA A DISTANZA"
      onBack={onBack}
      wide
      cta={
        <>
          {error && <div className="err">{error}</div>}
          <button className="btn big" disabled={loading || !ready || (formatKind === "quick" && !quickGame) || (formatKind === "classic" && !choiceReady(choice))} onClick={() => void start()}>
            {loading
              ? "CARICO I GIOCHI…"
              : mine.mySide === null
                ? "SCEGLI LA TUA SQUADRA"
                : !ready
                  ? "ASPETTO L'AVVERSARIO…"
                  : formatKind === "quick" && !quickGame
                    ? "SCEGLI IL GIOCO"
                    : formatKind === "classic" && !choiceReady(choice)
                      ? `SCEGLIETE I GIOCHI (${choice.picks.length}/5)`
                      : `INIZIA LA SFIDA ▶ ${format}`}
          </button>
        </>
      }
    >
      <div className="online-invite panel col">
        <div className="row wrap">
          <span className="label">CODICE</span>
          <span className="code" data-code={hosted.code}>
            {hosted.code}
          </span>
          <span className="grow" />
          {!hosted.connected && <VoxelBall size={40} className="inline" />}
          <span className={`status-dot ${hosted.connected ? "on" : ""}`}>{hosted.connected ? "IN LINEA" : "MI COLLEGO…"}</span>
        </div>
        <div className="online-share">
          {qr && <img className="online-qr" src={qr} alt={`QR per entrare nella sfida ${hosted.code}`} width={150} height={150} />}
          <div className="col" style={{ gap: 10 }}>
            <span className="note">Ognuno gioca sul suo dispositivo, anche lontano: manda il link, oppure dall'altro dispositivo apri TRIVELA, STANZE, «ENTRA CON IL CODICE».</span>
            <button className="btn" data-link={link} onClick={() => void share()}>
              {copied || "INVITA · MANDA IL LINK ▶"}
            </button>
          </div>
        </div>
      </div>
      <span className="label">TU</span>
      <PadLobby room={mine} who={who} />
      <div className="lobby-teams">
        {([0, 1] as const).map((k) => (
          <section key={k} className={`lobby-team s${k}`}>
            <h3>
              <span>{labelOf(k).toUpperCase()}</span>
              <small>{sideOf(k).length}/2</small>
            </h3>
            <div className="lobby-slots">
              {sideOf(k).map((m, i) => (
                <div key={m.pid} className="lobby-slot in">
                  <Avatar avatar={avatarOf(m.avatar, nameOf(m, k, i))} size={56} side={k} />
                  <b>
                    {nameOf(m, k, i)}
                    {m.pid === mine.pid ? " (TU)" : ""}
                  </b>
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
      {waiting.length > 0 && <span className="note">Collegati senza squadra: {waiting.map((m) => m.name || "un dispositivo").join(", ")}. Scelgono dal loro dispositivo.</span>}
      <span className="note">Al massimo due per squadra: 1 contro 1, 1 contro 2 o 2 contro 2. Nelle squadre risponde chiunque del lato; nei giochi a prenotazione risponde chi ha prenotato.</span>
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
        {formatKind === "quick" && (
          <div className="game-pick">
            {CATALOG_GAMES.map((g) => (
              <button key={g} className={quickGame === g ? "on" : ""} style={{ "--game": GAME_COLORS[g], background: quickGame === g ? "#2a2a10" : undefined } as React.CSSProperties} onClick={() => (vibrate(HAPTIC.tap), setQuickGame(g))}>
                <GameIcon game={g} size={40} />
                <span>
                  <b>{GAME_NAMES[g]}</b>
                </span>
              </button>
            ))}
          </div>
        )}
      </div>
      {formatKind === "classic" && <GamesChoice value={choice} onChange={setChoice} players={[labelOf(0).toUpperCase(), labelOf(1).toUpperCase()]} />}
      <YearField year={year} setYear={setYear} />
      <LeaguesField value={leagues} onChange={setLeagues} />
      <FilterWarning leagues={leagues} yearFrom={parseYear(year)} />
    </Page>
  );
}

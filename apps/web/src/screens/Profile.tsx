import { useState, type CSSProperties } from "react";
import { GAME_IDS } from "@trivela/protocol";
import { FitLine, Page } from "../components/ui";
import { Avatar, AvatarBust } from "../components/Avatar";
import { decode, fromName, TROPHIES, TROPHY_INFO, type Trophy } from "../components/avatar";
import { GameIcon, GAME_COLORS } from "../components/sprites";
import { TrophyVoxel } from "../components/Voxel3D";
import { kit } from "../components/kits";
import { GAME_NAMES } from "../rules";
import { accuracy, bestGame, HISTORY_CAP, TEAM_TROPHIES, TEAM_TROPHY_INFO, type MatchEntry, type Profile as ProfileData, type Stats, type TeamRecord, type TeamTrophy } from "../runtime/stats";
import { changePassword, signOut } from "../runtime/account";

const date = (t: number) => (t ? new Date(t).toLocaleDateString("it-IT", { day: "numeric", month: "short", year: "numeric" }) : "—");
const time = (t: number) => (t ? new Date(t).toLocaleString("it-IT", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");

/** The labels of a match in a history. */
const KIND: Record<MatchEntry["kind"], string> = { classic: "PARTITA", quick: "SFIDA RAPIDA", training: "ALLENAMENTO" };
const RESULT: Record<MatchEntry["r"], string> = { w: "V", d: "P", l: "S" };
const short = (t: number) => (t ? new Date(t).toLocaleDateString("it-IT", { day: "numeric", month: "short" }) : "");

/** Record, answers and series of a set of statistics (the person's, or a team's). */
function RecordTiles({ st }: { st: Stats }) {
  const acc = accuracy(st.right, st.wrong);
  return (
    <div className="pf-record">
      <div>
        <b>{st.matches}</b>
        <span>partite</span>
      </div>
      <div className="win">
        <b>{st.wins}</b>
        <span>vinte</span>
      </div>
      <div>
        <b>{st.draws}</b>
        <span>pari</span>
      </div>
      <div className="loss">
        <b>{st.losses}</b>
        <span>perse</span>
      </div>
      <div>
        <b>{acc === null ? "—" : `${acc}%`}</b>
        <span>giuste</span>
      </div>
      <div>
        <b>{st.bestStreak}</b>
        <span>serie</span>
      </div>
    </div>
  );
}

/** The last matches, most recent first. */
function History({ list, empty }: { list: MatchEntry[]; empty: string }) {
  if (!list.length) return <span className="note">{empty}</span>;
  return (
    <ol className="pf-history">
      {list.map((m, k) => (
        <li key={`${m.at}${k}`} className={`pf-match r-${m.r}`}>
          <span className="pf-res" aria-label={m.r === "w" ? "vinta" : m.r === "l" ? "persa" : "pari"}>
            {m.kind === "training" ? "·" : RESULT[m.r]}
          </span>
          <span className="pf-vs">
            <b>{m.kind === "training" ? "ALLENAMENTO" : `contro ${m.vs}`}</b>
            <small>
              {KIND[m.kind]} · {short(m.at)}
            </small>
          </span>
          <span className="pf-mgames" aria-hidden>
            {m.games.slice(0, 5).map((g, i) => (
              <GameIcon key={`${g}${i}`} game={g} size={20} />
            ))}
          </span>
          <span className="pf-score">{m.kind === "training" ? `${m.us} PT` : `${m.us}–${m.them}`}</span>
        </li>
      ))}
    </ol>
  );
}

/** Trophies in 3D: the won ones turn, the others are grey shapes with what it takes. */
function TrophyGrid<T extends string>({ ids, won, info }: { ids: readonly T[]; won: T[]; info: Record<T, { name: string; how: string }> }) {
  return (
    <div className="pf-trophies3d">
      {ids.map((t) => {
        const ok = won.includes(t);
        return (
          <div key={t} className={`pf-trophy3d ${ok ? "ok" : "locked"}`}>
            <TrophyVoxel id={t as Trophy | TeamTrophy} size={96} locked={!ok} label={info[t].name} />
            <b>{info[t].name}</b>
            <span>{ok ? "SBLOCCATO" : info[t].how}</span>
          </div>
        );
      })}
    </div>
  );
}

/** The share of right answers in every game. */
function GameBars({ st }: { st: Stats }) {
  const [all, setAll] = useState(false);
  const best = bestGame(st);
  const games = GAME_IDS.map((g) => ({ g, x: st.games[g] })).sort((a, b) => (accuracy(b.x?.right ?? 0, b.x?.wrong ?? 0) ?? -1) - (accuracy(a.x?.right ?? 0, a.x?.wrong ?? 0) ?? -1));
  return (
    <>
      <div className="pf-games">
        {(all ? games : games.slice(0, 6)).map(({ g, x }) => {
          const a = accuracy(x?.right ?? 0, x?.wrong ?? 0);
          return (
            <div key={g} className={`pf-game ${g === best ? "best" : ""}`}>
              <GameIcon game={g} size={28} />
              <span className="pf-gname">
                {GAME_NAMES[g]}
                {g === best ? " ★" : ""}
              </span>
              <span className="pf-bar">
                <i style={{ transform: `scaleX(${(a ?? 0) / 100})`, background: GAME_COLORS[g] }} />
              </span>
              <span className="pf-pct">{a === null ? "—" : `${a}%`}</span>
              <span className="pf-played">{x?.played ?? 0}×</span>
            </div>
          );
        })}
      </div>
      <button className="btn ghost small" onClick={() => setAll((v) => !v)}>
        {all ? "MENO GIOCHI ▲" : `TUTTI I ${GAME_IDS.length} GIOCHI ▼`}
      </button>
    </>
  );
}

/** One team of this account: a pair of accounts, with the name and colours they used last time. */
function TeamCard({ t, me }: { t: TeamRecord; me: string }) {
  const [open, setOpen] = useState(false);
  const c = t.colors ?? ["ciano", "bianco"];
  const mate = t.mates.find((m) => m.username !== me.toLowerCase()) ?? t.mates[0];
  return (
    <div className={`pf-team ${open ? "open" : ""}`} style={{ "--k1": kit(c[0]).main, "--k2": kit(c[1]).main } as CSSProperties}>
      <button className="pf-team-head" onClick={() => setOpen((v) => !v)} aria-expanded={open}>
        <span className="pf-team-avas">
          {t.mates.map((m) => (
            <Avatar key={m.username} avatar={decode(m.avatar, fromName(m.username))} size={40} side={null} />
          ))}
        </span>
        <span className="pf-team-id">
          <b>{t.name || t.mates.map((m) => m.username.toUpperCase()).join(" + ")}</b>
          <FitLine className="pf-team-sub" text={`con ${mate?.username.toUpperCase() ?? "—"} · ultima ${short(t.at)}`} short={`ultima ${short(t.at)}`} />
        </span>
        <span className="pf-team-rec">
          {t.stats.wins}·{t.stats.draws}·{t.stats.losses}
          <small>🏆 {t.trophies.length}/{TEAM_TROPHIES.length}</small>
        </span>
        <span className="pf-team-arrow" aria-hidden>
          {open ? "▲" : "▼"}
        </span>
      </button>
      {open && (
        <div className="pf-team-body">
          <RecordTiles st={t.stats} />
          <h4>ULTIME PARTITE</h4>
          <History list={t.history} empty="Ancora nessuna partita." />
          <h4>TROFEI DI SQUADRA</h4>
          <TrophyGrid ids={TEAM_TROPHIES} won={t.trophies} info={TEAM_TROPHY_INFO} />
          <h4>GIOCHI</h4>
          <GameBars st={t.stats} />
        </div>
      )}
    </div>
  );
}

/**
 * «Il mio profilo» (SPEC §16, v23): two tabs. PERSONALE: the matches played alone (1 against 1, alone against two,
 * training), the last ten, the six trophies in 3D, the games, the rivalries. SQUADRE: every pair this account played
 * in, with the name and colours used last time, its record, its last ten matches and its own trophies. Every number
 * says what it counts and when it was updated (CLAUDE.md: cumulative statistics have a definition).
 */
export function Profile({ profile, online, onBack, onEditAvatar }: { profile: ProfileData; online: boolean; onBack: () => void; onEditAvatar: () => void }) {
  const st = profile.stats;
  const avatar = decode(profile.avatar, fromName(profile.username));
  const [tab, setTab] = useState<"me" | "teams">("me");
  const rivals = Object.values(profile.rivals).sort((a, b) => b.at - a.at);
  const teams = Object.values(profile.teams).sort((a, b) => b.at - a.at);
  const together = teams.reduce((n, t) => ({ m: n.m + t.stats.matches, w: n.w + t.stats.wins }), { m: 0, w: 0 });
  return (
    <Page title="IL MIO PROFILO" onBack={onBack} wide className="profile-page">
      <section className="pf-hero">
        <button className="pf-bust" onClick={onEditAvatar} aria-label="Cambia avatar">
          <AvatarBust avatar={avatar} size={150} />
          <span className="pf-edit">CAMBIA ✎</span>
        </button>
        <div className="pf-id">
          <h2 className="pf-name">{profile.username.toUpperCase()}</h2>
          <span className="note">in campo dal {date(profile.createdAt)} · {online ? "account online" : "account su questo dispositivo"}</span>
        </div>
      </section>
      <div className="pf-tabs" role="tablist">
        <button role="tab" aria-selected={tab === "me"} className={tab === "me" ? "on" : ""} onClick={() => setTab("me")}>
          PERSONALE
          <small>
            {st.wins}·{st.draws}·{st.losses}
          </small>
        </button>
        <button role="tab" aria-selected={tab === "teams"} className={tab === "teams" ? "on" : ""} onClick={() => setTab("teams")}>
          SQUADRE
          <small>{teams.length}</small>
        </button>
      </div>

      {tab === "me" ? (
        <>
          <section className="surface pf-sec">
            <h3>
              DA SOLO <FitLine className="pf-h3-sub" text="1 contro 1, da solo contro due" short="1v1 e 1v2" />
            </h3>
            <RecordTiles st={st} />
          </section>
          <section className="surface pf-sec">
            <h3>
              ULTIME PARTITE <small>le ultime {HISTORY_CAP}</small>
            </h3>
            <History list={profile.history} empty="Le partite giocate da solo compariranno qui." />
          </section>
          <section className="surface pf-sec">
            <h3>
              TROFEI <small>{profile.trophies.length} di {TROPHIES.length}</small>
            </h3>
            <TrophyGrid ids={TROPHIES} won={profile.trophies} info={TROPHY_INFO} />
          </section>
          <section className="surface pf-sec">
            <h3>
              I TUOI GIOCHI <small>% risposte giuste</small>
            </h3>
            <GameBars st={st} />
          </section>
          <section className="surface pf-sec">
            <h3>
              RIVALITÀ <small>vinte · pari · perse</small>
            </h3>
            {rivals.length === 0 && <span className="note">Le partite contro gli amici compariranno qui.</span>}
            {rivals.slice(0, 10).map((r) => (
              <div key={r.name} className="pf-rival">
                <Avatar avatar={fromName(r.name)} size={36} side={1} />
                <span className="pf-rname">{r.name}</span>
                <span className={`pf-rscore ${r.w > r.l ? "up" : r.w < r.l ? "down" : ""}`}>
                  {r.w} · {r.d} · {r.l}
                </span>
              </div>
            ))}
          </section>
        </>
      ) : (
        <>
          <section className="surface pf-sec">
            <h3>
              IN SQUADRA <small>{teams.length === 1 ? "1 squadra" : `${teams.length} squadre`}</small>
            </h3>
            <div className="pf-record">
              <div>
                <b>{together.m}</b>
                <span>partite</span>
              </div>
              <div className="win">
                <b>{together.w}</b>
                <span>vinte</span>
              </div>
              <div>
                <b>{together.m ? `${Math.round((100 * together.w) / together.m)}%` : "—"}</b>
                <span>vittorie</span>
              </div>
            </div>
          </section>
          {teams.length === 0 ? (
            <span className="note pf-empty">Gioca in due con un amico che ha un account: la vostra squadra comparirà qui, con il suo storico e i suoi trofei.</span>
          ) : (
            <div className="pf-teams">
              {teams.map((t) => (
                <TeamCard key={t.key} t={t} me={profile.username} />
              ))}
            </div>
          )}
        </>
      )}

      <section className="pf-defs note">
        Da solo: le partite in cui eri l'unico della tua squadra (1 contro 1, da solo contro due, gli allenamenti). In squadra: le partite in due con un altro account; una
        squadra è la coppia di account, con il nome e i colori usati l'ultima volta. Le partite in squadra con un ospite non contano. Risposte giuste: giuste ÷ (giuste +
        sbagliate). Serie: vittorie di fila, la migliore. Allenamenti finiti: {st.training}. Statistiche azzerate con la versione di dicembre 2026; aggiornate da sole a fine
        di ogni partita (ultimo aggiornamento: {time(profile.updatedAt)}).
      </section>

      <AccountTools />
    </Page>
  );
}

function AccountTools() {
  const [open, setOpen] = useState(false);
  const [old, setOld] = useState("");
  const [pw, setPw] = useState("");
  const [note, setNote] = useState("");
  return (
    <section className="surface pf-sec">
      <h3>ACCOUNT</h3>
      {open ? (
        <form
          className="col"
          style={{ gap: 10 }}
          onSubmit={(e) => {
            e.preventDefault();
            void changePassword(old, pw)
              .then(() => {
                setNote("Password cambiata.");
                setOpen(false);
              })
              .catch((err: Error) => setNote(err.message));
          }}
        >
          <input className="input" type="password" autoComplete="current-password" placeholder="password attuale" value={old} onChange={(e) => setOld(e.target.value)} />
          <input className="input" type="password" autoComplete="new-password" placeholder="nuova password (almeno 6)" value={pw} onChange={(e) => setPw(e.target.value)} />
          <button className="btn small" type="submit">
            CAMBIA PASSWORD
          </button>
        </form>
      ) : (
        <div className="grid2">
          <button className="btn ghost small" onClick={() => setOpen(true)}>
            CAMBIA PASSWORD
          </button>
          <button className="btn ghost small" onClick={() => void signOut()}>
            ESCI
          </button>
        </div>
      )}
      {note && <span className="note">{note}</span>}
    </section>
  );
}

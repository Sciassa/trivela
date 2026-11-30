import { useState } from "react";
import { GAME_IDS } from "@trivela/protocol";
import { Page } from "../components/ui";
import { Avatar, AvatarBust } from "../components/Avatar";
import { decode, fromName, TROPHIES, TROPHY_INFO, DEFAULT_AVATAR } from "../components/avatar";
import { GameIcon, GAME_COLORS } from "../components/sprites";
import { GAME_NAMES } from "../rules";
import { accuracy, bestGame, type Profile as ProfileData } from "../runtime/stats";
import { changePassword, signOut } from "../runtime/account";

const date = (t: number) => (t ? new Date(t).toLocaleDateString("it-IT", { day: "numeric", month: "short", year: "numeric" }) : "—");
const time = (t: number) => (t ? new Date(t).toLocaleString("it-IT", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");

/** The trophy accessory drawn on a plain avatar: what you win. */
const trophyAvatar = (slot: "head" | "body", part: number) => ({ ...DEFAULT_AVATAR, hairColor: 0, [slot]: part });

/**
 * «Il mio profilo» (SPEC §16): record, trophies, the games with the share of right answers, the rivalries. Every
 * number says what it counts and when it was last updated (CLAUDE.md: cumulative statistics have a definition).
 */
export function Profile({ profile, online, onBack, onEditAvatar }: { profile: ProfileData; online: boolean; onBack: () => void; onEditAvatar: () => void }) {
  const st = profile.stats;
  const avatar = decode(profile.avatar, fromName(profile.username));
  const best = bestGame(st);
  const games = GAME_IDS.map((g) => ({ g, x: st.games[g] })).sort((a, b) => (accuracy(b.x?.right ?? 0, b.x?.wrong ?? 0) ?? -1) - (accuracy(a.x?.right ?? 0, a.x?.wrong ?? 0) ?? -1));
  const [all, setAll] = useState(false);
  const rivals = Object.values(profile.rivals).sort((a, b) => b.at - a.at);
  const acc = accuracy(st.right, st.wrong);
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
          <div className="pf-record">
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
              <b>{st.bestStreak}</b>
              <span>serie migliore</span>
            </div>
          </div>
        </div>
      </section>

      <section className="surface pf-sec">
        <h3>
          TROFEI <small>{profile.trophies.length} di {TROPHIES.length}</small>
        </h3>
        <div className="pf-trophies">
          {TROPHIES.map((t) => {
            const ok = profile.trophies.includes(t);
            const info = TROPHY_INFO[t];
            return (
              <div key={t} className={`pf-trophy ${ok ? "ok" : "locked"}`}>
                <Avatar avatar={trophyAvatar(info.slot, info.part)} size={48} side={ok ? "gold" : null} />
                <b>{info.name}</b>
                <span>{ok ? "SBLOCCATO" : info.how}</span>
              </div>
            );
          })}
        </div>
      </section>

      <section className="surface pf-sec">
        <h3>
          I TUOI GIOCHI <small>% risposte giuste</small>
        </h3>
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

      <section className="pf-defs note">
        Partite: quelle finite contro qualcuno (non l'allenamento né quelle interrotte). Risposte giuste: giuste ÷ (giuste + sbagliate) in ogni gioco
        {acc === null ? "" : `, in tutto il ${acc}% su ${st.right + st.wrong}`}. Serie: vittorie di fila. Allenamenti finiti: {st.training}. Aggiornato a fine di ogni partita (ultimo
        aggiornamento: {time(profile.updatedAt)}).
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

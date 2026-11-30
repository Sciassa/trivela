import { useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import type { PlayerIdx } from "@trivela/protocol";
import type { TeamMember } from "@trivela/engine";
import { audio } from "@trivela/audio";
import { Avatar } from "../components/Avatar";
import { decode, encode, fromName, type Avatar as AvatarData } from "../components/avatar";
import { mainSeat, saveAccountAvatar, signInSeat, signOutSeat, wantsFirebase, type MatchAccounts, type SeatAccount } from "../runtime/account";
import { guestAvatar, saveGuestAvatar } from "../runtime/settings";
import { useBackLayer } from "../runtime/nav";
import { AvatarEditor } from "./AvatarEditor";
import { Login } from "./Login";

/** A sub-screen over the current page (editor, login): full screen, its own scroll, closed by «back». */
export function OverlayPage({ children }: { children: ReactNode }) {
  return createPortal(<div className="overlay-page">{children}</div>, document.body);
}

/** One person at this screen (v21): a guest with a name, or an account. */
export interface Seat {
  name: string;
  /** Chosen avatar code; null: the one the name gives. */
  avatar: string | null;
  account: SeatAccount | null;
}

export const seatName = (s: Seat, fallback: string) => (s.account ? s.account.session.username.toUpperCase() : s.name.trim() || fallback);
export const seatAvatar = (s: Seat, fallback: string): AvatarData =>
  s.account ? decode(s.account.profile.avatar, fromName(s.account.session.username)) : decode(s.avatar ?? guestAvatar(seatName(s, fallback)), fromName(seatName(s, fallback)));

/** The seats as the engine wants them: a label per side and the people (with avatars) on each side. */
export function seatsConfig(sides: Seat[][], fallback: (side: number, k: number) => string): { players: [string, string]; teams: [TeamMember[], TeamMember[]]; accounts: MatchAccounts } {
  const teams = sides.map((seats, side) => seats.map((s, k) => ({ name: seatName(s, fallback(side, k)), avatar: encode(seatAvatar(s, fallback(side, k))) }))) as [TeamMember[], TeamMember[]];
  const label = (t: TeamMember[]) => (t.length === 1 ? t[0]!.name : t.map((m) => m.name).join(" + "));
  return {
    players: [label(teams[0]), label(teams[1] ?? [])] as [string, string],
    teams,
    accounts: sides.map((seats) => seats.map((s) => s.account).filter((a): a is SeatAccount => !!a)) as MatchAccounts,
  };
}

/** The first seat is the owner of the device when logged in. */
export function initialSeats(teams: boolean, solo: boolean): Seat[][] {
  const me = mainSeat();
  const first: Seat = me ? { name: "", avatar: null, account: me } : { name: "", avatar: null, account: null };
  if (solo) return [[first]];
  const guest = (): Seat => ({ name: "", avatar: null, account: null });
  return teams ? [[first, guest()], [guest(), guest()]] : [[first], [guest()]];
}

/**
 * The people of a match (SPEC §3.10, v21): one or two per side, each a guest (name and avatar) or an account
 * (ACCEDI: the friend logs in for this match only). Tap an avatar to change it. Sub-screens (editor, login) are back
 * layers: the system «back» closes them.
 */
export function SeatsField({ sides, setSides, solo = false, locked = false }: { sides: Seat[][]; setSides: (s: Seat[][]) => void; solo?: boolean; locked?: boolean }) {
  const [editing, setEditing] = useState<{ side: number; k: number } | null>(null);
  const [logging, setLogging] = useState<{ side: number; k: number } | null>(null);
  useBackLayer(editing !== null, () => setEditing(null));
  useBackLayer(logging !== null, () => setLogging(null));
  const fallback = (side: number, k: number) => (solo ? "GIOCATORE" : sides[side]!.length > 1 ? `G${side + 1}${String.fromCharCode(65 + k)}` : `GIOCATORE ${side + 1}`);
  const update = (side: number, k: number, s: Seat) => setSides(sides.map((row, i) => (i === side ? row.map((x, j) => (j === k ? s : x)) : row)));
  const taken = (uid: string) => sides.flat().some((s) => s.account?.session.uid === uid);

  if (editing) {
    const seat = sides[editing.side]![editing.k]!;
    const name = seatName(seat, fallback(editing.side, editing.k));
    return (
      <OverlayPage>
      <AvatarEditor
        title={`AVATAR DI ${name}`}
        initial={seatAvatar(seat, name)}
        unlocked={seat.account?.profile.trophies ?? []}
        side={editing.side as 0 | 1}
        onBack={() => history.back()}
        onSave={(a) => {
          const code = encode(a);
          if (seat.account) void saveAccountAvatar(seat.account, code);
          else saveGuestAvatar(name, code);
          update(editing.side, editing.k, { ...seat, avatar: code });
          history.back();
        }}
      />
      </OverlayPage>
    );
  }
  if (logging) {
    const { side, k } = logging;
    return (
      <OverlayPage>
      <Login
        title={`ACCEDI · ${side === 0 ? "CIANO" : "MAGENTA"}`}
        online={wantsFirebase()}
        onBack={() => history.back()}
        onSubmit={async (u, p, create) => {
          const acc = await signInSeat(u, p, create);
          if (taken(acc.session.uid)) {
            void signOutSeat(acc);
            throw new Error("Questo account sta già giocando questa partita.");
          }
          update(side, k, { name: "", avatar: null, account: acc });
          history.back();
        }}
      />
      </OverlayPage>
    );
  }

  return (
    <div className={`seats ${solo ? "solo" : ""}`}>
      {sides.map((row, side) => (
        <div key={side} className={`seat-side s${side}`}>
          {!solo && (
            <div className="seat-side-head">
              <span>{side === 0 ? "SQUADRA CIANO" : "SQUADRA MAGENTA"}</span>
              <span className="note">{row.length === 1 ? "da solo" : "in due"}</span>
            </div>
          )}
          {row.map((seat, k) => {
            const fb = fallback(side, k);
            const name = seatName(seat, fb);
            const isMain = !!seat.account && seat.account.session.slot === "main";
            return (
              <div key={k} className="seat">
                <button className="seat-ava" disabled={locked} onClick={() => setEditing({ side, k })} aria-label={`Cambia l'avatar di ${name}`}>
                  <Avatar avatar={seatAvatar(seat, fb)} size={64} side={side as PlayerIdx} />
                  <span className="seat-ava-edit" aria-hidden>
                    ✎
                  </span>
                </button>
                <div className="seat-body">
                  {seat.account ? (
                    <div className="seat-account">
                      <b>{name}</b>
                      <span className="note">{isMain ? "il tuo account" : "account · solo per questa partita"}</span>
                    </div>
                  ) : (
                    <input
                      className="input"
                      value={seat.name}
                      maxLength={14}
                      disabled={locked}
                      placeholder={solo ? "Nome (facoltativo)" : "Nome"}
                      aria-label={`Nome ${fb}`}
                      onChange={(e) => update(side, k, { ...seat, name: e.target.value })}
                      style={{ borderColor: side === 0 ? "var(--p1)" : "var(--p2)" }}
                    />
                  )}
                  {!locked && (
                    <div className="seat-actions">
                      {seat.account ? (
                        <button
                          className="btn ghost small"
                          onClick={() => {
                            if (!isMain) void signOutSeat(seat.account!);
                            update(side, k, { name: "", avatar: null, account: null });
                          }}
                        >
                          {isMain ? "GIOCA DA OSPITE" : "ESCI"}
                        </button>
                      ) : (
                        <button className="btn ghost small" onClick={() => (audio.play("select"), setLogging({ side, k }))}>
                          ACCEDI
                        </button>
                      )}
                      {row.length > 1 && (
                        <button className="btn ghost small" aria-label="Togli questo giocatore" onClick={() => setSides(sides.map((r, i) => (i === side ? r.filter((_, j) => j !== k) : r)))}>
                          ✕
                        </button>
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
          {!solo && !locked && row.length < 2 && (
            <button className="seat-add" onClick={() => setSides(sides.map((r, i) => (i === side ? [...r, { name: "", avatar: null, account: null }] : r)))}>
              + AGGIUNGI UN COMPAGNO
            </button>
          )}
        </div>
      ))}
      {!solo && (
        <span className="note seats-note">
          {sides[0]!.length === sides[1]!.length ? (sides[0]!.length === 2 ? "2 contro 2" : "1 contro 1") : "1 contro 2"} · nelle squadre risponde chiunque del lato; nei giochi a prenotazione risponde chi ha prenotato. Regole e tempi uguali per tutti.
        </span>
      )}
    </div>
  );
}

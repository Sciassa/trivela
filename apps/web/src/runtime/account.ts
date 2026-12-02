/**
 * Accounts (SPEC §16, v21): a username and a password, so that every player finds their avatar, statistics, trophies
 * and seen questions on any device. Online accounts live on the user's Firebase project (the one exception to «no
 * server of ours», recorded in the SPEC; rooms still have no server). Without a configuration, or with `?backend=local`
 * (tests, development), the same interface keeps local accounts on this device. Nobody has to log in: guests play as
 * they always did.
 */
import { useSyncExternalStore } from "react";
import type { MatchState } from "@trivela/engine";
import type { PlayerIdx } from "@trivela/protocol";
import { applyMatch, applyTournamentWin, emptyProfile, sanitizeProfile, TEAM_TROPHY_INFO, type Profile, type TeamTrophy } from "./stats";
import { toast } from "./toast";
import { TROPHY_INFO } from "../components/avatar";
import { FIREBASE_CONFIG } from "./firebase-config";
import type { Trophy } from "../components/avatar";

export type AccountErrorCode = "invalid-username" | "weak-password" | "taken" | "bad-credentials" | "network" | "not-configured" | "unknown";

export const ACCOUNT_ERRORS: Record<AccountErrorCode, string> = {
  "invalid-username": "Il nome va da 3 a 16 caratteri: lettere, numeri e trattino basso.",
  "weak-password": "La password deve avere almeno 6 caratteri.",
  taken: "Questo nome è già preso: scegline un altro.",
  "bad-credentials": "Nome o password sbagliati.",
  network: "Niente connessione: riprova tra poco.",
  "not-configured": "Gli account online non sono ancora attivi.",
  unknown: "Qualcosa è andato storto: riprova.",
};

export class AccountError extends Error {
  constructor(public code: AccountErrorCode) {
    super(ACCOUNT_ERRORS[code]);
  }
}

/** The username as stored (lower case), or null if it is not acceptable. */
export function normalizeUsername(u: string): string | null {
  const v = u.trim().toLowerCase();
  return /^[a-z0-9_]{3,16}$/.test(v) ? v : null;
}

export interface Session {
  uid: string;
  username: string;
  /** "main": the owner of the device (remembered); "seat-N": a friend logged in for one match only. */
  slot: string;
}

export interface AccountBackend {
  kind: "firebase" | "local";
  signUp(username: string, password: string, slot: string): Promise<Session>;
  signIn(username: string, password: string, slot: string): Promise<Session>;
  signOut(slot: string): Promise<void>;
  /** The remembered main session, if any. */
  restore(): Promise<Session | null>;
  load(s: Session): Promise<Profile>;
  save(s: Session, p: Profile): Promise<void>;
  changePassword(s: Session, oldPassword: string, newPassword: string): Promise<void>;
}

/* ------------------------------------------------------------ local backend */

const STORE = "trivela.accounts.v1";
const MAIN = "trivela.account.main";

interface LocalUser {
  uid: string;
  salt: string;
  hash: string;
  profile: Profile;
}

function readStore(): Record<string, LocalUser> {
  try {
    return (JSON.parse(localStorage.getItem(STORE) ?? "{}") as { users?: Record<string, LocalUser> }).users ?? {};
  } catch {
    return {};
  }
}
function writeStore(users: Record<string, LocalUser>): void {
  try {
    localStorage.setItem(STORE, JSON.stringify({ users }));
  } catch {
    /* storage full or blocked: the account works for this session */
  }
}

const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");

/** PBKDF2 where WebCrypto exists (https, localhost); a plain hash elsewhere (local accounts only, never sent anywhere). */
async function hashPassword(password: string, salt: string): Promise<string> {
  const subtle = globalThis.crypto?.subtle;
  if (subtle) {
    const key = await subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
    const bits = await subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: new TextEncoder().encode(salt), iterations: 120_000 }, key, 256);
    return hex(bits);
  }
  let h = 2166136261;
  for (const ch of salt + password) h = Math.imul(h ^ ch.charCodeAt(0), 16777619) >>> 0;
  return "f" + h.toString(16);
}

const randomId = () => {
  const a = new Uint8Array(12);
  globalThis.crypto?.getRandomValues?.(a);
  return hex(a.buffer) || Math.random().toString(36).slice(2);
};

export function localBackend(now: () => number = Date.now): AccountBackend {
  const slots = new Map<string, Session>();
  return {
    kind: "local",
    async signUp(username, password, slot) {
      const u = normalizeUsername(username);
      if (!u) throw new AccountError("invalid-username");
      if (password.length < 6) throw new AccountError("weak-password");
      const users = readStore();
      if (users[u]) throw new AccountError("taken");
      const salt = randomId();
      const uid = "local-" + randomId();
      users[u] = { uid, salt, hash: await hashPassword(password, salt), profile: emptyProfile(uid, u, now()) };
      writeStore(users);
      const s = { uid, username: u, slot };
      slots.set(slot, s);
      if (slot === "main") localStorage.setItem(MAIN, u);
      return s;
    },
    async signIn(username, password, slot) {
      const u = normalizeUsername(username);
      const rec = u ? readStore()[u] : undefined;
      if (!u || !rec || (await hashPassword(password, rec.salt)) !== rec.hash) throw new AccountError("bad-credentials");
      const s = { uid: rec.uid, username: u, slot };
      slots.set(slot, s);
      if (slot === "main") {
        try {
          localStorage.setItem(MAIN, u);
        } catch {
          /* not remembered */
        }
      }
      return s;
    },
    async signOut(slot) {
      slots.delete(slot);
      if (slot === "main") {
        try {
          localStorage.removeItem(MAIN);
        } catch {
          /* ignore */
        }
      }
    },
    async restore() {
      let u: string | null = null;
      try {
        u = localStorage.getItem(MAIN);
      } catch {
        return null;
      }
      const rec = u ? readStore()[u] : undefined;
      if (!u || !rec) return null;
      const s = { uid: rec.uid, username: u, slot: "main" };
      slots.set("main", s);
      return s;
    },
    async load(s) {
      const rec = readStore()[s.username];
      return sanitizeProfile(rec?.profile, s.uid, s.username);
    },
    async save(s, p) {
      const users = readStore();
      const rec = users[s.username];
      if (!rec) throw new AccountError("bad-credentials");
      rec.profile = p;
      writeStore(users);
    },
    async changePassword(s, oldPassword, newPassword) {
      if (newPassword.length < 6) throw new AccountError("weak-password");
      const users = readStore();
      const rec = users[s.username];
      if (!rec || (await hashPassword(oldPassword, rec.salt)) !== rec.hash) throw new AccountError("bad-credentials");
      rec.salt = randomId();
      rec.hash = await hashPassword(newPassword, rec.salt);
      writeStore(users);
    },
  };
}

/* ------------------------------------------------------------ choice of the backend */

let backendPromise: Promise<AccountBackend> | null = null;

/** Online accounts need the project configuration; `?backend=local` forces the local ones (tests, development). */
export function wantsFirebase(): boolean {
  const forced = typeof location !== "undefined" && new URLSearchParams(location.search).get("backend") === "local";
  return !forced && FIREBASE_CONFIG !== null;
}

export function getBackend(): Promise<AccountBackend> {
  if (!backendPromise) {
    backendPromise = wantsFirebase()
      ? import("./firebase").then((m) => m.firebaseBackend(FIREBASE_CONFIG!)).catch(() => localBackend())
      : Promise.resolve(localBackend());
  }
  return backendPromise;
}

/* ------------------------------------------------------------ the owner of the device */

export interface AccountState {
  status: "loading" | "guest" | "in";
  kind: "firebase" | "local" | null;
  session: Session | null;
  profile: Profile | null;
}

let state: AccountState = { status: "loading", kind: null, session: null, profile: null };
const listeners = new Set<() => void>();
const emit = (next: AccountState) => {
  state = next;
  listeners.forEach((l) => l());
};

let started = false;
/** Restore the remembered account once, at start-up. */
export function startAccounts(): void {
  if (started) return;
  started = true;
  void (async () => {
    try {
      const b = await getBackend();
      const s = await b.restore();
      if (!s) return emit({ status: "guest", kind: b.kind, session: null, profile: null });
      emit({ status: "in", kind: b.kind, session: s, profile: await b.load(s) });
    } catch {
      emit({ status: "guest", kind: null, session: null, profile: null });
    }
  })();
}

export function useAccount(): AccountState {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    () => state,
    () => state,
  );
}

export const currentAccount = (): AccountState => state;

export async function signIn(username: string, password: string, create: boolean): Promise<void> {
  const b = await getBackend();
  const s = create ? await b.signUp(username, password, "main") : await b.signIn(username, password, "main");
  emit({ status: "in", kind: b.kind, session: s, profile: await b.load(s) });
}

export async function signOut(): Promise<void> {
  const b = await getBackend();
  await b.signOut("main");
  emit({ status: "guest", kind: b.kind, session: null, profile: null });
}

/** Change the main profile (avatar, ...) and save it. */
export async function updateProfile(change: (p: Profile) => Profile): Promise<void> {
  if (!state.session || !state.profile) return;
  const b = await getBackend();
  const next = { ...change(state.profile), updatedAt: Date.now() };
  emit({ ...state, profile: next });
  await b.save(state.session, next);
}

export async function changePassword(oldPassword: string, newPassword: string): Promise<void> {
  if (!state.session) throw new AccountError("bad-credentials");
  await (await getBackend()).changePassword(state.session, oldPassword, newPassword);
}

/* ------------------------------------------------------------ friends at the same screen */

/** A player logged in on a seat for one match (not remembered by the device). */
export interface SeatAccount {
  session: Session;
  profile: Profile;
}

let seatSeq = 0;
export async function signInSeat(username: string, password: string, create = false): Promise<SeatAccount> {
  const b = await getBackend();
  const slot = `seat-${++seatSeq}`;
  const session = create ? await b.signUp(username, password, slot) : await b.signIn(username, password, slot);
  return { session, profile: await b.load(session) };
}

export async function signOutSeat(seat: SeatAccount): Promise<void> {
  await (await getBackend()).signOut(seat.session.slot);
}

/** The accounts playing a match on this screen, per side (the main account included where it plays). */
export type MatchAccounts = [SeatAccount[], SeatAccount[]];

/**
 * A match is over: every account in it gets its statistics, rivalries and seen questions; returns the trophies each
 * one has just earned (username → trophies) for the toast.
 */
export async function recordMatch(s: MatchState, accounts: MatchAccounts, seenIds: string[]): Promise<{ username: string; fresh: Trophy[]; freshTeam: { team: string; trophy: TeamTrophy }[] }[]> {
  const b = await getBackend();
  const out: { username: string; fresh: Trophy[]; freshTeam: { team: string; trophy: TeamTrophy }[] }[] = [];
  for (const side of [0, 1] as PlayerIdx[]) {
    for (const acc of accounts[side]) {
      const latest = state.session?.uid === acc.session.uid && state.profile ? state.profile : acc.profile;
      // personal or team statistics: applyMatch decides from the people on the side (v23)
      const { profile, fresh, freshTeam } = applyMatch(latest, s, side, seenIds, Date.now());
      acc.profile = profile;
      if (state.session?.uid === acc.session.uid) emit({ ...state, profile });
      try {
        await b.save(acc.session, profile);
      } catch {
        /* offline: Firestore retries by itself; the local backend cannot fail here */
      }
      out.push({ username: acc.session.username, fresh, freshTeam });
    }
  }
  return out;
}

/** The trophies a finished match unlocked, as toasts (v23: the team ones too, with the name of the team). */
export function announceTrophies(done: Awaited<ReturnType<typeof recordMatch>>, withName = true): void {
  for (const { username, fresh, freshTeam } of done) {
    fresh.forEach((t) => toast({ kind: "trophy", trophy: t, title: `TROFEO SBLOCCATO · ${TROPHY_INFO[t].name}`, text: `${withName ? `${username.toUpperCase()}: ` : ""}${TROPHY_INFO[t].how.toLowerCase()}` }));
    freshTeam.forEach(({ team, trophy }) => toast({ kind: "trophy", trophy, title: `TROFEO DI SQUADRA · ${TEAM_TROPHY_INFO[trophy].name}`, text: `${team}: ${TEAM_TROPHY_INFO[trophy].how.toLowerCase()}` }));
  }
}

/** A tournament won by an account. */
export async function recordTournamentWin(acc: SeatAccount): Promise<Trophy[]> {
  const b = await getBackend();
  const latest = state.session?.uid === acc.session.uid && state.profile ? state.profile : acc.profile;
  const { profile, fresh } = applyTournamentWin(latest, Date.now());
  acc.profile = profile;
  if (state.session?.uid === acc.session.uid) emit({ ...state, profile });
  await b.save(acc.session, profile).catch(() => undefined);
  return fresh;
}

/** The names on one side of a match: the team members if there are, else the side label. */
export function names(s: MatchState, side: PlayerIdx): string[] {
  const team = s.config.teams?.[side];
  return team && team.length ? team.map((m) => m.name) : [s.config.players[side]];
}

/** The main account as a seat account (it plays the match it set up). */
export function mainSeat(): SeatAccount | null {
  return state.session && state.profile ? { session: state.session, profile: state.profile } : null;
}

/** A new avatar for an account playing at this screen (the main one or a friend on a seat). */
export async function saveAccountAvatar(acc: SeatAccount, code: string): Promise<void> {
  if (state.session?.uid === acc.session.uid) {
    await updateProfile((p) => ({ ...p, avatar: code }));
    if (state.profile) acc.profile = state.profile;
    return;
  }
  acc.profile = { ...acc.profile, avatar: code, updatedAt: Date.now() };
  await (await getBackend()).save(acc.session, acc.profile).catch(() => undefined);
}

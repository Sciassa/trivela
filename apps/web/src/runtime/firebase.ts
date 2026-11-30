/**
 * Online accounts on Firebase (SPEC §16, v21): Authentication with email and password, where the email is made from
 * the username (no personal data reaches Firebase), and one Firestore document per player, `users/{uid}`, that only
 * its owner can read and write (firebase/firestore.rules). Loaded on demand: never in the first bundle nor in the
 * precache. The device owner's session is remembered; a friend logged in on a seat lives in memory for one match.
 */
import { deleteApp, initializeApp, type FirebaseApp, type FirebaseOptions } from "firebase/app";
import {
  browserLocalPersistence,
  createUserWithEmailAndPassword,
  EmailAuthProvider,
  inMemoryPersistence,
  initializeAuth,
  reauthenticateWithCredential,
  signInWithEmailAndPassword,
  signOut,
  updatePassword,
  type Auth,
} from "firebase/auth";
import { doc, getDoc, initializeFirestore, memoryLocalCache, persistentLocalCache, setDoc, type Firestore } from "firebase/firestore";
import { AccountError, normalizeUsername, type AccountBackend, type Session } from "./account";
import { emptyProfile, sanitizeProfile, type Profile } from "./stats";

/** A reserved domain (RFC 2606): nothing is ever sent to these addresses. */
const EMAIL_DOMAIN = "trivela.invalid";
const emailOf = (u: string) => `${u}@${EMAIL_DOMAIN}`;

interface Slot {
  app: FirebaseApp;
  auth: Auth;
  db: Firestore;
}

function failure(e: unknown): AccountError {
  const code = (e as { code?: string })?.code ?? "";
  if (code.includes("email-already-in-use")) return new AccountError("taken");
  if (code.includes("weak-password")) return new AccountError("weak-password");
  if (code.includes("invalid-credential") || code.includes("wrong-password") || code.includes("user-not-found") || code.includes("invalid-email")) return new AccountError("bad-credentials");
  if (code.includes("network") || code.includes("unavailable")) return new AccountError("network");
  return new AccountError("unknown");
}

export function firebaseBackend(config: FirebaseOptions): AccountBackend {
  const slots = new Map<string, Slot>();
  const slot = (name: string): Slot => {
    let s = slots.get(name);
    if (!s) {
      const app = initializeApp(config, name === "main" ? "[DEFAULT]" : name);
      const main = name === "main";
      const auth = initializeAuth(app, { persistence: main ? browserLocalPersistence : inMemoryPersistence });
      let db: Firestore;
      try {
        db = initializeFirestore(app, { localCache: main ? persistentLocalCache() : memoryLocalCache() });
      } catch {
        db = initializeFirestore(app, { localCache: memoryLocalCache() });
      }
      s = { app, auth, db };
      slots.set(name, s);
    }
    return s;
  };
  const session = (name: string, uid: string, username: string): Session => ({ uid, username, slot: name });
  const ref = (s: Session) => doc(slot(s.slot).db, "users", s.uid);

  return {
    kind: "firebase",
    async signUp(username, password, name) {
      const u = normalizeUsername(username);
      if (!u) throw new AccountError("invalid-username");
      if (password.length < 6) throw new AccountError("weak-password");
      try {
        // the email is the username: Firebase itself keeps usernames unique
        const cred = await createUserWithEmailAndPassword(slot(name).auth, emailOf(u), password);
        const s = session(name, cred.user.uid, u);
        await setDoc(ref(s), emptyProfile(s.uid, u, Date.now()));
        return s;
      } catch (e) {
        throw e instanceof AccountError ? e : failure(e);
      }
    },
    async signIn(username, password, name) {
      const u = normalizeUsername(username);
      if (!u) throw new AccountError("bad-credentials");
      try {
        const cred = await signInWithEmailAndPassword(slot(name).auth, emailOf(u), password);
        return session(name, cred.user.uid, u);
      } catch (e) {
        throw failure(e);
      }
    },
    async signOut(name) {
      const s = slots.get(name);
      if (!s) return;
      await signOut(s.auth).catch(() => undefined);
      if (name !== "main") {
        slots.delete(name);
        await deleteApp(s.app).catch(() => undefined);
      }
    },
    async restore() {
      const { auth } = slot("main");
      await auth.authStateReady();
      const user = auth.currentUser;
      const u = user?.email?.split("@")[0];
      return user && u ? session("main", user.uid, u) : null;
    },
    async load(s): Promise<Profile> {
      try {
        const snap = await getDoc(ref(s));
        if (!snap.exists()) {
          const p = emptyProfile(s.uid, s.username, Date.now());
          await setDoc(ref(s), p);
          return p;
        }
        return sanitizeProfile(snap.data(), s.uid, s.username);
      } catch (e) {
        throw failure(e);
      }
    },
    async save(s, p) {
      try {
        await setDoc(ref(s), { ...p, uid: s.uid, username: s.username });
      } catch (e) {
        throw failure(e);
      }
    },
    async changePassword(s, oldPassword, newPassword) {
      if (newPassword.length < 6) throw new AccountError("weak-password");
      const user = slot(s.slot).auth.currentUser;
      if (!user) throw new AccountError("bad-credentials");
      try {
        await reauthenticateWithCredential(user, EmailAuthProvider.credential(emailOf(s.username), oldPassword));
        await updatePassword(user, newPassword);
      } catch (e) {
        throw failure(e);
      }
    },
  };
}

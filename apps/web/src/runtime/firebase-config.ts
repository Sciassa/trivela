import type { FirebaseOptions } from "firebase/app";

/**
 * The public configuration of the Firebase project that holds the online accounts (SPEC §16). It is not a secret
 * (every web app that uses Firebase ships it), but the project belongs to the owner of TRIVELA: create it and paste
 * here the object from «Impostazioni progetto → Le tue app → Configurazione SDK» (see docs/firebase.md).
 * Null: online accounts are off and the app keeps local accounts on each device.
 */
export const FIREBASE_CONFIG: FirebaseOptions | null = null;

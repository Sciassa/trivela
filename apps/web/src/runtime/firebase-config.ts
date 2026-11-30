import type { FirebaseOptions } from "firebase/app";

/**
 * The public configuration of the Firebase project that holds the online accounts (SPEC §0.11). It is not a secret
 * (every web app that uses Firebase ships it): the protection is in the security rules (firebase/firestore.rules).
 * The project belongs to the owner of TRIVELA (docs/firebase.md). Null would turn online accounts off.
 */
export const FIREBASE_CONFIG: FirebaseOptions | null = {
  apiKey: "AIzaSyCRwpzDuGy-gJzBuRv3XQ5_ns3yosg39oI",
  authDomain: "trivela-6c07b.firebaseapp.com",
  projectId: "trivela-6c07b",
  storageBucket: "trivela-6c07b.firebasestorage.app",
  messagingSenderId: "788607074352",
  appId: "1:788607074352:web:16ab866a3de93661e9adf5",
};

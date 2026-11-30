/**
 * Updates of the installed app (SPEC §12.7, v21). The app shell is cached by the service worker, so a phone that
 * added TRIVELA to its home screen (iOS) or installed it (Chrome on Android) can keep running an old version for a
 * long time. Two signals say that a newer one is online:
 * - the service worker found new files (`waiting`, or a new worker took over while this page runs the old code);
 * - `version.json` (never cached) names a build different from the one this page was built with: asked at start-up,
 *   every 15 minutes and whenever the app comes back to the foreground (iOS checks the worker rarely by itself).
 * Then the «AGGIORNA» button appears (components/UpdateBanner.tsx); pressing it activates the new worker and
 * reloads. Nothing reloads by itself: a match in progress is never cut off.
 */
import { useSyncExternalStore } from "react";
import { Workbox } from "workbox-window";

let available = false;
const listeners = new Set<() => void>();
const set = (v: boolean) => {
  if (available === v) return;
  available = v;
  listeners.forEach((l) => l());
};

let reg: ServiceWorkerRegistration | undefined;
let started = false;

const CHECK_EVERY_MS = 15 * 60 * 1000;

/** Is a newer version online than the one running? */
export async function checkForUpdate(): Promise<boolean> {
  try {
    const r = await fetch(`./version.json?t=${Date.now()}`, { cache: "no-store" });
    if (!r.ok) return false;
    const { build } = (await r.json()) as { build?: unknown };
    if (typeof build === "string" && build !== __BUILD_ID__) {
      set(true);
      void reg?.update().catch(() => undefined); // let the worker fetch the new files meanwhile
      return true;
    }
  } catch {
    /* offline: try again later */
  }
  return false;
}

export function startUpdates(): void {
  if (started) return;
  started = true;
  if (import.meta.env.PROD && "serviceWorker" in navigator) {
    const wb = new Workbox("./sw.js", { scope: "./" });
    wb.addEventListener("waiting", () => set(true));
    // the new worker activates by itself (it also serves the old versions of the app): this page still runs the old
    // code until it is reloaded
    wb.addEventListener("activated", (e) => {
      if (e.isUpdate || e.isExternal) set(true);
    });
    void wb.register().then((r) => (reg = r));
    // the hand-written worker of the first versions kept its own cache
    void caches?.delete("trivela-v2").catch(() => undefined);
  }
  void checkForUpdate();
  window.setInterval(() => void checkForUpdate(), CHECK_EVERY_MS);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") void checkForUpdate();
  });
}

/** Take the new version: ask the worker for the new files, let it take over, reload the page. */
export async function applyUpdate(): Promise<void> {
  try {
    if (reg && navigator.serviceWorker) {
      await reg.update().catch(() => undefined);
      const worker = reg.waiting ?? reg.installing;
      if (worker) {
        await new Promise<void>((done) => {
          const t = window.setTimeout(done, 5000);
          navigator.serviceWorker.addEventListener("controllerchange", () => (window.clearTimeout(t), done()), { once: true });
          worker.postMessage({ type: "SKIP_WAITING" });
        });
      }
    }
  } finally {
    location.reload();
  }
}

export function useUpdateAvailable(): boolean {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    () => available,
    () => false,
  );
}

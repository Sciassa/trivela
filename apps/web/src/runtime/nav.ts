import { useEffect, useRef } from "react";
import { flushSync } from "react-dom";

/**
 * The system «back» of phones (SPEC §12.10): the Android back button and gesture, the iOS edge swipe in an installed
 * app, the browser's back button. The app keeps its screens in React state; every screen the player opens adds an
 * entry to the browser history, so «back» goes to the previous screen instead of leaving the app (a blank page).
 *
 * - the App's route stack is the base listener;
 * - a sub-screen or a sheet opened inside a screen is a layer (`useBackLayer`): it adds its own entry and closes on back;
 * - during a match a guard (`useBackGuard`) turns «back» into the exit confirmation, and the history entry comes back.
 */

type Listener = () => "stay" | void;

const layers: { id: number; fn: Listener }[] = [];
let base: Listener = () => undefined;
let skip = 0;
let seq = 0;
let started = false;

function onPop() {
  if (skip > 0) {
    skip -= 1;
    return;
  }
  const top = layers[layers.length - 1];
  const r = top ? top.fn() : base();
  if (r === "stay") history.pushState({ trivela: true }, "");
}

/** Installs the listener once; `fn` handles «back» when no layer or guard is open (the App's route stack). */
export function initNav(fn: Listener): void {
  base = fn;
  if (started) return;
  started = true;
  history.replaceState({ trivela: true }, "");
  window.addEventListener("popstate", onPop);
}

/** A new screen: one more entry in the history. */
export function pushEntry(): void {
  history.pushState({ trivela: true }, "");
}

/** Leave n screens at once (back to the menu) without the listener acting on it. */
export function popEntries(n: number): void {
  if (n <= 0) return;
  skip += 1;
  history.go(-n);
}

/** A screen change with a short native-like transition, where the browser has View Transitions (SPEC §12.10). */
export function transition(update: () => void, dir: "push" | "back" | "fade" = "fade"): void {
  // the direction of the move (v21): forward slides in from the right, back from the left (styles in v21.css)
  document.documentElement.dataset.nav = dir;
  const doc = document as Document & { startViewTransition?: (cb: () => void) => { ready?: Promise<void>; finished?: Promise<void>; updateCallbackDone?: Promise<void> } };
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!doc.startViewTransition || reduce) {
    update();
    return;
  }
  const vt = doc.startViewTransition(() => flushSync(update));
  // a transition that is skipped or times out (a busy phone, a hidden tab) must not surface as an error: the screen
  // has changed all the same
  for (const p of [vt?.ready, vt?.finished, vt?.updateCallbackDone]) p?.catch(() => undefined);
}

/**
 * A sub-screen or a sheet inside a screen: while `open`, «back» closes it (`onBack`). Opening adds a history entry;
 * closing it from the app (a button) removes that entry again.
 */
export function useBackLayer(open: boolean, onBack: () => void): void {
  const cb = useRef(onBack);
  cb.current = onBack;
  useEffect(() => {
    if (!open) return;
    const id = ++seq;
    let byBack = false;
    pushEntry();
    layers.push({
      id,
      fn: () => {
        byBack = true;
        cb.current();
      },
    });
    return () => {
      const i = layers.findIndex((l) => l.id === id);
      if (i >= 0) layers.splice(i, 1);
      if (!byBack) popEntries(1);
    };
  }, [open]);
}

/** During a match: «back» asks before leaving (`onBack` opens the confirmation) and the player stays where they are. */
export function useBackGuard(active: boolean, onBack: () => void): void {
  const cb = useRef(onBack);
  cb.current = onBack;
  useEffect(() => {
    if (!active) return;
    const id = ++seq;
    layers.push({
      id,
      fn: () => {
        cb.current();
        return "stay";
      },
    });
    return () => {
      const i = layers.findIndex((l) => l.id === id);
      if (i >= 0) layers.splice(i, 1);
    };
  }, [active]);
}

/**
 * The single screen in landscape (SPEC §12.4): where the browser allows it (Android, in full screen or installed) the
 * orientation is locked during the match; elsewhere the «rotate» notice stays.
 */
export function useLandscapeLock(active: boolean): void {
  useEffect(() => {
    if (!active) return;
    const o = screen.orientation as ScreenOrientation & { lock?: (o: string) => Promise<void>; unlock?: () => void };
    if (!matchMedia("(pointer: coarse)").matches || !o?.lock) return;
    void o.lock("landscape").catch(() => undefined);
    return () => {
      try {
        o.unlock?.();
      } catch {
        /* not locked */
      }
    };
  }, [active]);
}

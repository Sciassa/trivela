import { useSyncExternalStore } from "react";

/**
 * «Reduce motion» of the system (SPEC §14.1): read live, so that turning it on or off while the app is open takes
 * effect at once (it used to be read once at start-up).
 */
const QUERY = "(prefers-reduced-motion: reduce)";

const mql = (): MediaQueryList | null => (typeof matchMedia === "function" ? matchMedia(QUERY) : null);

export const reducedMotion = (): boolean => mql()?.matches ?? false;

function subscribe(cb: () => void): () => void {
  const m = mql();
  if (!m) return () => {};
  m.addEventListener("change", cb);
  return () => m.removeEventListener("change", cb);
}

export function useReducedMotion(): boolean {
  return useSyncExternalStore(subscribe, reducedMotion, () => false);
}

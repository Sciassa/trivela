import { useSyncExternalStore } from "react";

/** Short messages over every screen (a trophy unlocked, an account saved): a tiny store, shown by <Toasts/>. */
export interface Toast {
  id: number;
  title: string;
  text: string;
  kind: "trophy" | "info";
  /** For a trophy: which one (the avatar accessory drawn in the toast). */
  trophy?: string;
}

let toasts: Toast[] = [];
let seq = 0;
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());

export function toast(t: Omit<Toast, "id">, ms = 3600): void {
  const item = { ...t, id: ++seq };
  toasts = [...toasts, item].slice(-3);
  emit();
  window.setTimeout(() => {
    toasts = toasts.filter((x) => x.id !== item.id);
    emit();
  }, ms);
}

export function useToasts(): Toast[] {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    () => toasts,
    () => toasts,
  );
}

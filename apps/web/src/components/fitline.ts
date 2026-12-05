/** Pure layout helpers (v28), tested without a DOM. */

/**
 * How a line of text fits its box (v28): the scale of the full text, or of the short one when the full one would have
 * to shrink below `min`; `cut` when even that does not fit (the last resort: an ellipsis).
 */
export function fitPlan(full: number, short: number | null, avail: number, min = 0.6): { k: number; useShort: boolean; cut: boolean } {
  if (avail <= 0 || full <= 0) return { k: 1, useShort: false, cut: false };
  const kFull = Math.min(1, avail / full);
  if (kFull >= min || short === null || short <= 0) return { k: Math.max(kFull, min), useShort: false, cut: kFull < min };
  const kShort = Math.min(1, avail / short);
  return { k: Math.max(kShort, min), useShort: true, cut: kShort < min };
}

/** The label of a side in La Formazione: the team name, plus the formation in brackets only when the source gives one.
 *  The World Cups 1930–2002 (SPEC §0.16) have no formation: never empty brackets, a dash or a made-up one. */
export function teamLabel(name: string, formation?: string | null): string {
  const f = formation?.trim();
  return f ? `${name} (${f})` : name;
}

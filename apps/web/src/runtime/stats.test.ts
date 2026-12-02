import { describe, expect, it } from "vitest";
import type { MatchState } from "@trivela/engine";
import { applyMatch, emptyProfile, HISTORY_CAP, sanitizeProfile, STATS_VERSION, teamKey } from "./stats";

/** A finished match, just the fields the statistics read. */
function match(o: { teams: [string[], string[]]; accounts?: [(string | undefined)[], (string | undefined)[]]; scores: [number, number]; points?: [number, number][]; rounds?: number }): MatchState {
  const points = o.points ?? [[o.scores[0], o.scores[1]]];
  const teams = o.teams.map((side, k) => side.map((name, i) => ({ name, ...(o.accounts?.[k]?.[i] ? { account: o.accounts[k]![i] } : {}) })));
  return {
    config: { judging: "auto", players: o.teams.map((t) => t.join(" + ")) as [string, string], teams, yearFrom: null, seed: 1, colors: [["oro", "bianco"], ["verde", "bianco"]], ...(o.rounds ? { rounds: o.rounds } : {}) },
    scores: o.scores,
    order: points.map(() => "tiro_secco"),
    gameIdx: points.length - 1,
    gamePoints: points,
    tally: points.map(() => ({ right: [2, 1], wrong: [1, 2], tris: [0, 0] })),
  } as unknown as MatchState;
}

const pietro = () => emptyProfile("u1", "pietro", 0);

describe("statistics: personal and team (SPEC §16, v23)", () => {
  it("a match played alone counts in the personal statistics, rivalry with the other side as a whole", () => {
    const s = match({ teams: [["PIETRO"], ["MARIO", "JACOPO"]], accounts: [["pietro"], ["mario", "jacopo"]], scores: [8, 5] });
    const { profile } = applyMatch(pietro(), s, 0, ["q1"], 100);
    expect(profile.stats.matches).toBe(1);
    expect(profile.stats.wins).toBe(1);
    expect(profile.history).toHaveLength(1);
    expect(profile.history[0]).toMatchObject({ vs: "MARIO + JACOPO", us: 8, them: 5, r: "w" });
    expect(Object.values(profile.rivals).map((r) => r.name)).toEqual(["MARIO + JACOPO"]);
    expect(profile.teams).toEqual({});
    expect(profile.seen).toEqual(["q1"]);
  });
  it("a match in a pair of accounts counts only for that team, never in the personal statistics", () => {
    const s = match({ teams: [["PIETRO"], ["MARIO", "JACOPO"]], accounts: [["pietro"], ["mario", "jacopo"]], scores: [8, 5] });
    const mario = emptyProfile("u2", "mario", 0);
    const { profile, freshTeam } = applyMatch(mario, s, 1, ["q1"], 100);
    expect(profile.stats.matches).toBe(0);
    expect(profile.history).toHaveLength(0);
    expect(profile.rivals).toEqual({});
    const t = profile.teams[teamKey("mario", "jacopo")]!;
    expect(t.stats.matches).toBe(1);
    expect(t.stats.losses).toBe(1);
    expect(t.name).toBe("MARIO + JACOPO");
    expect(t.colors).toEqual(["verde", "bianco"]);
    expect(t.history[0]).toMatchObject({ vs: "PIETRO", r: "l" });
    expect(freshTeam).toEqual([]);
    expect(profile.seen).toEqual(["q1"]); // the questions are remembered all the same
  });
  it("in a pair with a guest the match does not count anywhere", () => {
    const s = match({ teams: [["PIETRO", "OSPITE"], ["MARIO"]], accounts: [["pietro", undefined], ["mario"]], scores: [8, 5] });
    const { profile } = applyMatch(pietro(), s, 0, [], 100);
    expect(profile.stats.matches).toBe(0);
    expect(profile.teams).toEqual({});
    expect(profile.history).toHaveLength(0);
  });
  it("team trophies: first win, sweep, comeback; the name is the last one used", () => {
    let p = pietro();
    const sweep = match({ teams: [["PIETRO", "MARIO"], ["ANNA"]], accounts: [["pietro", "mario"], ["anna"]], scores: [9, 3], points: [[3, 1], [4, 2], [2, 0]] });
    const a = applyMatch(p, sweep, 0, [], 1);
    expect(a.freshTeam.map((x) => x.trophy).sort()).toEqual(["cappotto", "prima_stella"]);
    p = a.profile;
    const back = match({ teams: [["I LUPI"], ["ANNA"]], scores: [7, 6], points: [[0, 4], [1, 2], [6, 0]] });
    back.config.teams = [[{ name: "PIETRO", account: "pietro" }, { name: "MARIO", account: "mario" }], [{ name: "ANNA", account: "anna" }]];
    const b = applyMatch(p, back, 0, [], 2);
    expect(b.freshTeam.map((x) => x.trophy)).toEqual(["rimonta"]);
    expect(b.profile.teams[teamKey("pietro", "mario")]!.name).toBe("I LUPI");
    expect(b.profile.trophies).toEqual([]); // no personal trophy from a team match
  });
  it("keeps the last ten matches, most recent first", () => {
    let p = pietro();
    for (let k = 0; k < HISTORY_CAP + 3; k++) p = applyMatch(p, match({ teams: [["PIETRO"], ["ANNA"]], scores: [k, 1] }), 0, [], k).profile;
    expect(p.history).toHaveLength(HISTORY_CAP);
    expect(p.history[0]!.us).toBe(HISTORY_CAP + 2);
  });
  it("a profile of an older version starts again from zero, keeping name, avatar and seen questions", () => {
    const old = { username: "pietro", avatar: "a0123456789abcdef", stats: { matches: 9, wins: 5 }, trophies: ["corona"], rivals: { anna: { name: "ANNA", w: 1 } }, seen: ["q1"], createdAt: 5 };
    const p = sanitizeProfile(old, "u1", "pietro");
    expect(p.stats.matches).toBe(0);
    expect(p.trophies).toEqual([]);
    expect(p.rivals).toEqual({});
    expect(p.avatar).toBe("a0123456789abcdef");
    expect(p.seen).toEqual(["q1"]);
    expect(p.v).toBe(STATS_VERSION);
    // a current one is kept as it is
    const again = sanitizeProfile({ ...p, stats: { ...p.stats, matches: 3 } }, "u1", "pietro");
    expect(again.stats.matches).toBe(3);
  });
});

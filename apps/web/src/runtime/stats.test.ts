import { describe, expect, it } from "vitest";
import type { MatchState } from "@trivela/engine";
import { applyMatch, earnedTrophies, emptyProfile, HISTORY_CAP, matchId, sanitizeProfile, STATS_VERSION, teamKey } from "./stats";

/** A finished match, just the fields the statistics read. */
let seeds = 1000;
/** Every match has its own seed, as in the app (`newSeed`); `seed` fixes it to build the same match twice. */
function match(o: { teams: [string[], string[]]; accounts?: [(string | undefined)[], (string | undefined)[]]; scores: [number, number]; points?: [number, number][]; rounds?: number; seed?: number }): MatchState {
  const points = o.points ?? [[o.scores[0], o.scores[1]]];
  const teams = o.teams.map((side, k) => side.map((name, i) => ({ name, ...(o.accounts?.[k]?.[i] ? { account: o.accounts[k]![i] } : {}) })));
  return {
    config: { judging: "auto", players: o.teams.map((t) => t.join(" + ")) as [string, string], teams, yearFrom: null, seed: o.seed ?? ++seeds, colors: [["oro", "bianco"], ["verde", "bianco"]], ...(o.rounds ? { rounds: o.rounds } : {}) },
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

describe("one match, one entry (v30: the history is idempotent on the identity of the match)", () => {
  const solo = (seed?: number) => match({ teams: [["PIETRO"], ["MARIO"]], accounts: [["pietro"], ["mario"]], scores: [8, 5], ...(seed ? { seed } : {}) });

  it("a finished match writes one entry, with its identity", () => {
    const s = solo(77);
    const { profile } = applyMatch(pietro(), s, 0, ["q1"], 100);
    expect(profile.history).toHaveLength(1);
    expect(profile.history[0]!.id).toBe(matchId(s));
  });

  it("the same match processed twice (reload, reconnection, a repeated callback) counts once", () => {
    const s = solo(77);
    const once = applyMatch(pietro(), s, 0, ["q1"], 100).profile;
    // the phone reloads: the profile comes back from the account, the room still shows the finished match
    const reloaded = sanitizeProfile(JSON.parse(JSON.stringify(once)), "u1", "pietro");
    const again = applyMatch(reloaded, s, 0, ["q1", "q2"], 5000);
    expect(again.profile.history).toHaveLength(1);
    expect(again.profile.stats).toEqual(once.stats);
    expect(again.profile.rivals).toEqual(once.rivals);
    expect(again.profile.trophies).toEqual(once.trophies);
    expect(again.fresh).toEqual([]);
    expect(again.freshTeam).toEqual([]);
    // the seen questions are still remembered
    expect(again.profile.seen).toEqual(["q1", "q2"]);
  });

  it("two different matches with the same people and the same score both stay", () => {
    let p = pietro();
    p = applyMatch(p, solo(), 0, [], 100).profile;
    p = applyMatch(p, solo(), 0, [], 100).profile;
    expect(p.history).toHaveLength(2);
    expect(p.stats.matches).toBe(2);
    expect(p.stats.wins).toBe(2);
    expect(Object.values(p.rivals)[0]).toMatchObject({ w: 2 });
  });

  it("a match in a room is written once for each account, each in its own profile", () => {
    const s = solo(91);
    const mario = emptyProfile("u2", "mario", 0);
    const a = applyMatch(applyMatch(pietro(), s, 0, [], 100).profile, s, 0, [], 200).profile;
    const b = applyMatch(applyMatch(mario, s, 1, [], 100).profile, s, 1, [], 200).profile;
    expect([a.history.length, b.history.length]).toEqual([1, 1]);
    expect([a.stats.wins, a.stats.losses, b.stats.wins, b.stats.losses]).toEqual([1, 0, 0, 1]);
  });

  it("a team match repeated does not count twice for the team, nor earn its trophies twice", () => {
    const s = match({ teams: [["PIETRO"], ["MARIO", "JACOPO"]], accounts: [["pietro"], ["mario", "jacopo"]], scores: [3, 8], seed: 55 });
    const mario = emptyProfile("u2", "mario", 0);
    const first = applyMatch(mario, s, 1, [], 100);
    const second = applyMatch(first.profile, s, 1, [], 200);
    const key = teamKey("mario", "jacopo");
    expect(first.freshTeam.map((t) => t.trophy)).toContain("prima_stella");
    expect(second.freshTeam).toEqual([]);
    expect(second.profile.teams[key]!.history).toHaveLength(1);
    expect(second.profile.teams[key]!.stats.matches).toBe(1);
  });

  it("the history saved before v30 is kept as it is: entries without identity are never merged nor dropped", () => {
    const old = pietro();
    const entry = { at: 50, vs: "MARIO", us: 8, them: 5, r: "w" as const, kind: "classic" as const, games: ["tiro_secco" as const] };
    old.history = [entry, { ...entry }];
    old.stats = { ...old.stats, matches: 2, wins: 2 };
    const loaded = sanitizeProfile(JSON.parse(JSON.stringify(old)), "u1", "pietro");
    expect(loaded.history).toHaveLength(2);
    expect(loaded.stats.matches).toBe(2);
    expect(loaded.v).toBe(STATS_VERSION);
    const after = applyMatch(loaded, solo(), 0, [], 100).profile;
    expect(after.history).toHaveLength(3);
    expect(after.stats.matches).toBe(3);
    expect(earnedTrophies(after)).toEqual(after.trophies);
  });

  it("the identity survives the trip to the account and back, and a malformed one is dropped, not trusted", () => {
    const p = applyMatch(pietro(), solo(77), 0, [], 100).profile;
    const raw = JSON.parse(JSON.stringify(p));
    expect(sanitizeProfile(raw, "u1", "pietro").history[0]!.id).toBe(p.history[0]!.id);
    raw.history[0].id = "<script>";
    expect(sanitizeProfile(raw, "u1", "pietro").history[0]!.id).toBeUndefined();
  });
});

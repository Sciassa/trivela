"""Whose total is certain, club by club and season by season (SPEC §0.17): what decides if a ranking may be asked.

For every scorer of a club in one season and competition there are two countings: the goals of the matches, and the goals
his row of the season's summary table declares. The table is never used as a number: it only confirms or denies.

- the two agree: confirmed, whatever single goals were in doubt;
- they differ: open, with both numbers kept. One exception: the table says fewer, two articles agree on every one of his
  goals, and the table fails its own balance (its goals do not add up to the goals of the matches): a table left behind,
  confirmed. A table that says more is never dismissed: that is how a missing goal shows;
- no row for him: open only if something about him is loose (a disputed goal, an incomplete match of the club that season,
  a bare name with his surname that no article ties to a person).

`make()` returns only what is open: {club: {season: {comp: [[person, goals of the matches, goals of the table or null,
goals more he may own]]}}}: his total lies between the lowest and the highest of these numbers (facts.Totals).
A person `*` means that the whole club-season is open (goals nobody is named for, and no table to compare with).
"""

from __future__ import annotations

from collections import Counter, defaultdict

from . import declared, facts, wiki
from .build import People, norm


def surname(name: str) -> str:
    return (norm(name).split(" ") or [""])[-1]


def table(ref: dict, club: str, season: str, people: People) -> dict[str, Counter]:
    """{competition: {person or article: goals}} of the season article of a club; empty if it has no table."""
    out: dict[str, Counter] = defaultdict(Counter)
    for who, row in declared.players(wiki.text(ref), season).items():
        p = people.pid({"who": who, "text": who}, f"{club}:{season}")
        for comp, (_, g) in row.items():
            out[comp][p] += g
    return out


def make(matches: list[dict], pages: dict, people: People, name_of) -> dict:
    sure: dict[tuple, Counter] = defaultdict(Counter)
    loose: dict[tuple, Counter] = defaultdict(Counter)
    single: dict[tuple, Counter] = defaultdict(Counter)     # goals only one article tells
    told: Counter = Counter()                               # goals of its players in the account kept
    lost: Counter = Counter()                               # goals of the score that no sure goal explains
    for m in matches:
        if m["gs"] == "a":
            continue
        gs = facts.goals(m)
        for i, club in enumerate((m["hk"], m["ak"])):
            k = (club, m["s"], m["c"])
            sure[k] += Counter()
            for g, ok, _ in gs:
                if g[0] == i and g[4] != "o":
                    (sure if ok else loose)[k][g[1]] += 1
                    single[k][g[1]] += m["gs"] != "2"
            told[k] += sum(1 for g in m["g"] if g[0] == i and g[4] != "o")
            if m["gs"] == "i":
                lost[k] += max(0, m["sc"][i] - sum(1 for g, ok, _ in gs if g[0] == i and ok))
    out: dict = {}
    for club in sorted(pages):
        for season in sorted(pages[club]):
            tab = table(pages[club][season], club, season, people)
            for k in sorted(k for k in sure if k[0] == club and k[1] == season):
                comp, got = k[2], sure[k]
                rows = dict(tab.get(comp, {}))
                # a row under a name that no scorer has: his, if one scorer without a row has that surname
                free = defaultdict(list)
                for p in set(got) | set(loose[k]):
                    if p not in rows:
                        free[surname(name_of(p))].append(p)
                for p in sorted(p for p, n in rows.items() if n and p not in got and p not in loose[k]):
                    fit = free.get(surname(name_of(p)), [])
                    if len(fit) == 1 and fit[0] not in rows:
                        rows[fit[0]] = rows.pop(p)
                bare = Counter()
                for p in set(got) | set(loose[k]):
                    if p.startswith("n:"):
                        bare[surname(name_of(p))] += got[p] + loose[k][p]
                # the goals the matches tell for its players, the doubtful ones of the first account included
                balance = sum(rows.values()) == told[k]
                bad = []
                for p in sorted(set(got) | set(loose[k]) | {p for p, n in rows.items() if n}):
                    if p in rows:
                        if rows[p] != got[p] and (balance or rows[p] > got[p] or loose[k][p] or single[k][p]):
                            bad.append([p, got[p], rows[p], loose[k][p]])
                    elif loose[k][p] or p.startswith("n:") or bare[surname(name_of(p))] or (lost[k] and any(rows.values())):
                        mine = 0 if p.startswith("n:") else bare[surname(name_of(p))]
                        bad.append([p, got[p], None, loose[k][p] + mine + (lost[k] if any(rows.values()) else 0)])
                if lost[k] and not any(rows.values()):
                    bad.append(["*", 0, None, lost[k]])
                if bad:
                    out.setdefault(club, {}).setdefault(season, {})[comp] = bad
    return out

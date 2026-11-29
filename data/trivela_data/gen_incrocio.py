"""L'Incrocio (SPEC §4.18, v19): the data the engine needs to draw a 3×3 grid at the start of every match.

Not a list of questions but a «universe»: every player of the five leagues with the criteria he satisfies (clubs,
nationality, coaches, a few achievements), and the list of criteria. The engine (packages/engine, `makeGrid`) draws
three criteria for the rows and three for the columns with the seeded RNG, keeps only grids where every cell has at
least three well-known answers, and the league filter of the match decides both the clubs that can be drawn and the
players that count (SPEC §3.4): with only Serie A, every valid answer is a player who passed through Serie A.

Facts, all from the Transfermarkt dataset (and the World Cup / Euro line-ups of intl.py), with their window declared in
the rules: «played for a club» = at least one game for it in the dataset (2012/13–2025/26) or a transfer to or from it
(the transfers table goes back to the 1990s); «passed through a league» = a game in that league, or a club of that
league in his transfers; «coached by» = at least one game under that manager in the dataset.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from . import intl
from .gen_bandiere import flag_of
from .tm_core import IN_COMP, L5, SRC_DATASET, TM, nat_it

LEAGUE_BIT = {lg: 1 << i for i, lg in enumerate(L5)}  # the order of protocol LEAGUES: IT1, GB1, ES1, L1, FR1
MIN_CLUB = 40     # well-known players a club needs to be a criterion
MIN_NAT = 30
MIN_COACH = 45
# the famous ones: a cell needs at least three of them (the engine checks), the others are accepted all the same
FAME_KNOWN = 60


def generate(t: TM) -> dict[str, list[dict]]:
    leagues = ",".join(f"'{c}'" for c in L5)
    # league of a club: the league of the dataset where it played most seasons
    seasons = Counter()
    for comp, club, n in t.q(f"select comp, home, count(distinct season) from gm where comp in ({leagues}) group by 1, 2"):
        seasons[(int(club), comp)] = int(n)
    club_league: dict[int, str] = {}
    for (club, comp), n in sorted(seasons.items(), key=lambda x: (-x[1], x[0])):
        club_league.setdefault(club, comp)
    clubs = defaultdict(set)     # pid -> clubs
    lmask = defaultdict(int)     # pid -> leagues bit mask
    for pid, club, comp in t.q("select p.pid, p.club, gm.comp from pres p join gm using(gid)"):
        clubs[int(pid)].add(int(club))
        if comp in LEAGUE_BIT:
            lmask[int(pid)] |= LEAGUE_BIT[comp]
    for pid, a, b in t.q("select player_id, from_club_id, to_club_id from transfers where transfer_date <= date '2026-07-06'"):
        for c in (a, b):
            if c is not None and int(c) in club_league:
                clubs[int(pid)].add(int(c))
                lmask[int(pid)] |= LEAGUE_BIT[club_league[int(c)]]
    coaches = defaultdict(set)
    for pid, man in t.q(f"""select p.pid, case when p.club = gm.home then gm.hman else gm.aman end from pres p join gm using(gid)
                            where gm.comp in ({leagues}, 'CL')"""):
        if man:
            coaches[int(pid)].add(man)
    # achievements (all with their window in the label)
    wc_goal = {int(p) for (p,) in t.q("select distinct pg.pid from pg join gm using(gid) where gm.comp = 'FIWC'")}
    euro_goal = {int(p) for (p,) in t.q("select distinct pg.pid from pg join gm using(gid) where gm.comp = 'EURO'")}
    cl_goal = {int(p) for (p,) in t.q("select distinct pg.pid from pg join gm using(gid) where gm.comp = 'CL'")}
    lu = intl.load()
    wc_play, euro_play = set(), set()
    for m in lu["matches"]:
        for side in m["lineups"].values():
            for p in side:
                if p["id"].startswith("tm:p:"):
                    (wc_play if m["comp"] == "FIWC" else euro_play).add(int(p["id"].split(":")[2]))
    for (p,) in t.q("select distinct p.pid from pres p join gm using(gid) where gm.comp = 'FIWC'"):
        wc_play.add(int(p))
    pool = [pid for pid in lmask if t.known(pid) and t.players[pid]["name"]]
    known = {pid for pid in pool if t.is_notable(pid) and t.fame(pid) >= FAME_KNOWN}

    crit: list[dict] = []
    members: list[set] = []

    def add(c: dict, who: set) -> None:
        if len(who & known) >= (MIN_CLUB if c["kind"] == "club" else MIN_NAT if c["kind"] == "nat" else MIN_COACH if c["kind"] == "coach" else 40):
            crit.append(c)
            members.append(who)

    by_club = defaultdict(set)
    for pid in pool:
        for c in clubs[pid]:
            by_club[c].add(pid)
    for c, who in sorted(by_club.items()):
        if c in club_league:
            add({"id": f"club:{c}", "kind": "club", "label": t.club(c), "league": club_league[c], "ent": t.cid(c)}, who)
    by_nat = defaultdict(set)
    for pid in pool:
        if t.players[pid]["nat"]:
            by_nat[t.players[pid]["nat"]].add(pid)
    for nat, who in sorted(by_nat.items()):
        if flag_of(nat):
            add({"id": f"nat:{nat}", "kind": "nat", "label": nat_it(nat), "flag": flag_of(nat)}, who)
    by_coach = defaultdict(set)
    for pid in pool:
        for man in coaches[pid]:
            by_coach[man].add(pid)
    for man, who in sorted(by_coach.items()):
        add({"id": f"coach:{man}", "kind": "coach", "label": f"Allenato da {man}"}, who)
    pool_set = set(pool)
    for key, label, who in (
        ("wc_goal", "In gol ai Mondiali (2006–2026)", wc_goal), ("euro_goal", "In gol agli Europei (2008–2024)", euro_goal),
        ("cl_goal", "In gol in Champions (dal 2012/13)", cl_goal), ("wc_play", "Ha giocato un Mondiale (2006–2026)", wc_play),
        ("euro_play", "Ha giocato un Europeo (2008–2024)", euro_play),
        ("mv50", "Valutato almeno 50 mln € in carriera", {p for p in pool if t.players[p]["mv"] >= 50_000_000}),
    ):
        add({"id": f"flag:{key}", "kind": "flag", "label": label}, who & pool_set)
    index = {pid: k for k, pid in enumerate(sorted(pool, key=lambda p: (-t.fame(p), p)))}
    of = defaultdict(list)
    for ci, who in enumerate(members):
        for pid in who:
            of[pid].append(ci)
    players = [[t.pid(pid), t.pname(pid), lmask[pid], 1 if pid in known else 0, sorted(of[pid])]
               for pid in sorted(index, key=index.get) if of[pid]]
    universe = {
        "id": "incrocio-universo", "generator": "incrocio", "yearMin": 2012, "yearMax": 2026, "difficulty": 2, "fame": 80, "entities": [],
        "sources": [SRC_DATASET, intl.SRC_WC, intl.SRC_EURO], "script": "",
        "leagues": list(L5), "leagueNames": {lg: IN_COMP[lg] for lg in L5}, "criteria": crit, "players": players,
    }
    return {"incrocio": [universe]}


def estimate_grids(u: dict, trials: int = 4000, seed: int = 7) -> int:
    """How many different grids the engine can draw with every league on (a sampling estimate, SPEC §4.18): random rows
    of three clubs and columns of three criteria, the share that passes the engine's rule (three known answers per
    cell), times the number of combinations. Deterministic (seeded)."""
    import math
    import random

    r = random.Random(seed)
    crit = u["criteria"]
    known = defaultdict(set)
    for k, p in enumerate(u["players"]):
        if p[3]:
            for c in p[4]:
                known[c].add(k)
    usable = [c for c in range(len(crit)) if len(known[c]) >= 9]
    clubs = [c for c in usable if crit[c]["kind"] == "club"]
    ok = 0
    for _ in range(trials):
        rows = r.sample(clubs, 3)
        cols = r.sample([c for c in usable if c not in rows], 3)
        if sum(1 for c in cols if crit[c]["kind"] == "nat") > 1:
            continue
        if all(len(known[a] & known[b]) >= 3 for a in rows for b in cols):
            ok += 1
    total = math.comb(len(clubs), 3) * math.comb(len(usable) - 3, 3)
    return int(total * ok / trials)


if __name__ == "__main__":
    import json

    u = generate(TM())["incrocio"][0]
    print(estimate_grids(u), "griglie;", len(u["players"]), "giocatori;", Counter(c["kind"] for c in u["criteria"]), len(json.dumps(u, ensure_ascii=False)) // 1024, "KB")

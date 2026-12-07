"""L'Incrocio (SPEC §4.18, v19): the data the engine needs to draw a 3×3 grid at the start of every match.

Not a list of questions but a «universe»: every player of the five leagues with the criteria he satisfies (clubs,
nationality, coaches, a few achievements), and the list of criteria. The engine (packages/engine, `makeGrid`) draws
three criteria for the rows and three for the columns with the seeded RNG, keeps only grids where every cell has at
least three well-known answers, and the league filter of the match decides both the clubs that can be drawn and the
players that count (SPEC §3.4): with only Serie A, every valid answer is a player who passed through Serie A.

Facts, all from the Transfermarkt dataset (and the World Cup / Euro line-ups of intl.py), with their window declared in
the rules: «played for a club» = at least one official game for it in the match reports of the dataset (every
competition, 2013/14–2025/26; v28: a transfer alone no longer counts) or, as a soft answer, at least one game for it in
his Wikidata career (careers.py, SPEC §0.13: Luca Toni at Juventus in 2011); «passed through a league» = a game for a
club of that league; «coached by» = the manager on the bench in an official game he took the field in.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from . import careers, citizenship, intl
from .gen_bandiere import flag_of
from .tm_core import GID_OF, IN_COMP, L5, SRC_DATASET, TM, nat_it, season_label, surname_of

LEAGUE_BIT = {lg: 1 << i for i, lg in enumerate(L5)}  # the order of protocol LEAGUES: IT1, GB1, ES1, L1, FR1
MIN_CLUB = 40     # well-known players a club needs to be a criterion
MIN_NAT = 30
MIN_COACH = 45
# the famous ones: a cell needs at least three of them (the engine checks), the others are accepted all the same
FAME_KNOWN = 60
# v28: the headers of the grid never wrap. Each criterion has a `short` name (one line) and a `cap`tion (one small line,
# with the window of the fact where there is one); the full `label` stays for the answer prompt and the reveal
CLUB_SHORT = {int(k): v for k, v in json.loads((Path(__file__).parent.parent / "static" / "club_short.json").read_text(encoding="utf-8")).items() if not k.startswith("_")}
LEAGUE_CAP = {"IT1": "SERIE A", "GB1": "PREMIER", "ES1": "LIGA", "L1": "BUNDESLIGA", "FR1": "LIGUE 1"}
FLAG_TEXT = {  # key -> (short, caption)
    "wc_goal": ("IN GOL", "MONDIALI 2006–26"),
    "euro_goal": ("IN GOL", "EUROPEI 2008–24"),
    "cl_goal": ("IN GOL", "CHAMP. 12/13–24/25"),
    "wc_play": ("IN CAMPO", "MONDIALI 2006–26"),
    "euro_play": ("IN CAMPO", "EUROPEI 2008–24"),
    "mv50": ("≥ 50 MLN €", "VALORE IN CARRIERA"),
}


def coach_shorts(names: list[str]) -> dict[str, str]:
    """The surname of each coach (from the particle on: «Di Francesco», «ten Hag»); «S. Inzaghi» when two share it."""
    sur = {n: surname_of(n) for n in names}
    seen = Counter(sur.values())
    return {n: (f"{n.split()[0][0]}. {s}" if seen[s] > 1 and len(n.split()) > 1 else s) for n, s in sur.items()}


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
    # v28 (SPEC §0.15): «played for» = at least one official game with the first team, from the match reports of every
    # competition of the dataset (leagues, domestic cups, European cups): starters and substitutes who came on, in games
    # whose line-ups are complete. A transfer alone is not a game (bought and loaned out at once): it no longer counts.
    for pid, club in t.q("""with st as (select game_id, club_id, count(*) n from game_lineups where type = 'starting_lineup' group by 1, 2),
                               ok as (select g.game_id from games g join st h on h.game_id = g.game_id and h.club_id = g.home_club_id
                                      join st a on a.game_id = g.game_id and a.club_id = g.away_club_id where h.n = 11 and a.n = 11)
                            select distinct l.player_id, l.club_id from game_lineups l join ok using(game_id) where l.type = 'starting_lineup'
                            union
                            select distinct e.player_in_id, e.club_id from game_events e join ok using(game_id)
                            where e.type = 'Substitutions' and e.player_in_id is not null"""):
        if pid is not None and club is not None:
            clubs[int(pid)].add(int(club))
            if int(club) in club_league:
                lmask[int(pid)] |= LEAGUE_BIT[club_league[int(club)]]
    # v26: the clubs Wikidata says he played at least one game for (careers.py, SPEC §0.13), before 2012 too. Only «soft»:
    # accepted as answers, but they never make a grid valid and are never shown as a solution (2–3% of the spells that
    # only Wikidata knows are a reserve side counted as the first team)
    soft_clubs = defaultdict(set)
    if t.careers.ok:
        for pid, spells in sorted(t.careers.by_player.items()):
            for team, *_ in spells:
                if team in club_league and team not in clubs[pid]:
                    soft_clubs[pid].add(team)
                    lmask[pid] |= LEAGUE_BIT[club_league[team]]
    # v28: games without complete line-ups (the whole of 2012/13) cannot prove who played, but they must not refuse him
    # either: a player with an event of the game that puts him on the pitch (a goal, coming on) for the club, or appearance rows in two games of
    # one season for it, is a soft answer. A lone appearance row is not enough: the rows put some players under the
    # opponent's club (Quintillà, 2018/19), and where the line-ups are complete they decide
    for pid, club in t.q("""with st as (select game_id, club_id, count(*) n from game_lineups where type = 'starting_lineup' group by 1, 2),
                               ok as (select g.game_id from games g join st h on h.game_id = g.game_id and h.club_id = g.home_club_id
                                      join st a on a.game_id = g.game_id and a.club_id = g.away_club_id where h.n = 11 and a.n = 11),
                               nok as (select game_id, season from games where game_id not in (select game_id from ok))
                            select distinct e.player_id, e.club_id from game_events e join nok using(game_id)
                            where e.type = 'Goals' and e.player_id is not null and e.description not ilike '%own-goal%'
                            union
                            select distinct e.player_in_id, e.club_id from game_events e join nok using(game_id)
                            where e.type = 'Substitutions' and e.player_in_id is not null
                            union
                            select a.player_id, a.player_club_id from appearances a join nok using(game_id)
                            group by a.player_id, a.player_club_id, nok.season having count(*) >= 2"""):
        if pid is not None and club is not None and int(club) in club_league and int(club) not in clubs[int(pid)]:
            soft_clubs[int(pid)].add(int(club))
            lmask[int(pid)] |= LEAGUE_BIT[club_league[int(club)]]
    coaches = defaultdict(set)
    # «coached by» = the manager on the bench in an official game the player took the field in: every competition of the
    # dataset (Ronaldo and Jorge Jesus at Al-Nassr, Suárez and Bielsa with Uruguay), complete line-ups only, plus the
    # knock-outs of the 2026 World Cup (openfootball, in the facts layer)
    for pid, man in t.q("""with st as (select game_id, club_id, count(*) n from game_lineups where type = 'starting_lineup' group by 1, 2),
                              ok as (select g.game_id, g.home_club_id home, g.away_club_id away, g.home_club_manager_name hman,
                                            g.away_club_manager_name aman from games g
                                     join st h on h.game_id = g.game_id and h.club_id = g.home_club_id
                                     join st a on a.game_id = g.game_id and a.club_id = g.away_club_id where h.n = 11 and a.n = 11),
                              onf as (select game_id, player_id pid, club_id club from game_lineups where type = 'starting_lineup'
                                      union select game_id, player_in_id, club_id from game_events
                                      where type = 'Substitutions' and player_in_id is not null)
                           select onf.pid, case when onf.club = ok.home then ok.hman when onf.club = ok.away then ok.aman end
                           from onf join ok using(game_id)"""):
        if man and pid is not None:
            coaches[int(pid)].add(man)
    for pid, man in t.q(f"""select p.pid, case when p.club = gm.home then gm.hman else gm.aman end from pres p join gm using(gid)
                            where gm.gid >= {GID_OF}"""):
        if man:
            coaches[int(pid)].add(man)
    # achievements (all with their window in the label)
    wc_goal = {int(p) for (p,) in t.q("select distinct pg.pid from pg join gm using(gid) where gm.comp = 'FIWC'")}
    euro_goal = {int(p) for (p,) in t.q("select distinct pg.pid from pg join gm using(gid) where gm.comp = 'EURO'")}
    # v28: the Champions League up to its last complete season (the 2025/26 final is missing from the dataset), no
    # qualifiers in the dataset; who scored in a game whose goals do not add up is accepted but not counted (soft)
    cl_seasons = sorted(s for (s,) in t.q("select distinct season from gm where comp = 'CL'"))
    cl_last = max(s for s in cl_seasons if all(t.season_full("CL", x) for x in cl_seasons if x <= s))
    cl_goal = {int(p) for (p,) in t.q(f"select distinct pg.pid from pg join gm using(gid) where gm.comp = 'CL' and gm.season <= {cl_last}")}
    flag_soft = {"cl_goal": {int(p) for (p,) in t.q(f"""select distinct e.pid from goal0 e join gm using(gid)
        where gm.comp = 'CL' and gm.season <= {cl_last} and not gm.ev_ok and not e.own and e.pid is not null""")} - cl_goal}
    lu = intl.load()
    wc_play, euro_play = set(), set()
    for m in lu["matches"]:
        for side in m["lineups"].values():
            for p in side:
                # v28: the Euro line-ups hold the whole bench: only who started or came on has played
                if p["id"].startswith("tm:p:") and (p["start"] or p.get("on")):
                    (wc_play if m["comp"] == "FIWC" else euro_play).add(int(p["id"].split(":")[2]))
        for ids in m.get("played", {}).values():  # sides without eleven starters in the source: they played all the same
            for i in ids:
                if i.startswith("tm:p:"):
                    (wc_play if m["comp"] == "FIWC" else euro_play).add(int(i.split(":")[2]))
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
            add({"id": f"club:{c}", "kind": "club", "label": t.club(c), "short": CLUB_SHORT.get(c, t.club(c)), "cap": LEAGUE_CAP[club_league[c]],
                 "league": club_league[c], "ent": t.cid(c)}, who)
    crit_of_club = {int(c["id"][5:]): k for k, c in enumerate(crit) if c["kind"] == "club"}
    by_nat = defaultdict(set)
    for pid in pool:
        for n in t.nats(pid):  # v28: his one sporting nationality (SPEC §0.14)
            by_nat[n].add(pid)
    for nat, who in sorted(by_nat.items()):
        if flag_of(nat):
            add({"id": f"nat:{nat}", "kind": "nat", "label": nat_it(nat), "short": nat_it(nat), "cap": "NAZIONALITÀ", "flag": flag_of(nat)}, who)
    by_coach = defaultdict(set)
    for pid in pool:
        for man in coaches[pid]:
            by_coach[man].add(pid)
    shorts = coach_shorts(sorted(by_coach))
    for man, who in sorted(by_coach.items()):
        add({"id": f"coach:{man}", "kind": "coach", "label": f"Allenato da {man}", "short": shorts[man], "cap": "ALLENATORE"}, who)
    pool_set = set(pool)
    for key, label, who in (
        ("wc_goal", "In gol ai Mondiali (2006–2026)", wc_goal), ("euro_goal", "In gol agli Europei (2008–2024)", euro_goal),
        ("cl_goal", f"In gol in Champions ({season_label(2012)}–{season_label(cl_last)}, qualificazioni escluse)", cl_goal), ("wc_play", "Ha giocato un Mondiale (2006–2026)", wc_play),
        ("euro_play", "Ha giocato un Europeo (2008–2024)", euro_play),
        ("mv50", "Valutato almeno 50 mln € in carriera", {p for p in pool if t.players[p]["mv"] >= 50_000_000}),
    ):
        cap_ = FLAG_TEXT[key][1] if key != "cl_goal" else f"CHAMP. 12/13–{season_label(cl_last)[2:]}"
        add({"id": f"flag:{key}", "kind": "flag", "label": label, "short": FLAG_TEXT[key][0], "cap": cap_}, who & pool_set)
    index = {pid: k for k, pid in enumerate(sorted(pool, key=lambda p: (-t.fame(p), p)))}
    of = defaultdict(list)
    for ci, who in enumerate(members):
        for pid in who:
            of[pid].append(ci)
    soft = {pid: sorted(crit_of_club[c] for c in cs if c in crit_of_club) for pid, cs in soft_clubs.items()}
    for key, who in flag_soft.items():
        ci = next((k for k, c in enumerate(crit) if c["id"] == f"flag:{key}"), None)
        for pid in who:
            if ci is not None and pid in index:
                soft[pid] = sorted(set(soft.get(pid, [])) | {ci})

    players = [[t.pid(pid), t.pname(pid), lmask[pid], 1 if pid in known else 0, sorted(of[pid]), *([soft[pid]] if soft.get(pid) else [])]
               for pid in sorted(index, key=index.get) if of[pid] or soft.get(pid)]
    universe = {
        "id": "incrocio-universo", "generator": "incrocio", "yearMin": 2012, "yearMax": 2026, "difficulty": 2, "fame": 80, "entities": [],
        "sources": [SRC_DATASET, intl.SRC_WC, intl.SRC_EURO, *([careers.SRC_WD] if t.careers.ok else []),
                    *([citizenship.SRC_WD] if t.cit.ok else [])], "script": "",
        "leagues": list(L5), "leagueNames": {lg: IN_COMP[lg] for lg in L5}, "criteria": crit, "players": players,
    }
    return {"incrocio": [universe]}


def estimate_grids(u: dict, trials: int = 50000, seed: int = 7) -> int:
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

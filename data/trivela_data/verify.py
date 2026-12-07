"""Independent verification of every question (SPEC §0.15, v28, decision of the user).

No question may ever have a «right» answer that is wrong, nor refuse a right one. The generators compute facts from
the events and line-ups of the Transfermarkt dataset (tm_core); this module recomputes them along another path, the
`appearances` table of the same dataset (one row per player per game, with his club, goals and cards), and compares.
A question passes only when both paths agree; otherwise it is reported with the players in disagreement.

    uv run python -m trivela_data.verify [--game asta,decina] [--show 5]    # writes data/review/verify.md

Definitions (SPEC §0.15): «played for» = at least one official appearance with the first team; goals never include
own goals nor shoot-out penalties; a player has one nationality, the sporting one (§0.14).
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict

import duckdb

from .paths import PACKS_OUT, ROOT
from .tm_core import TM_DB

OUT = ROOT / "review" / "verify.md"


def pid_of(x: str) -> int | str | None:
    """A player id (int), or the slug of a manager («tm:m:antonio-conte»)."""
    if x.startswith("tm:m:"):
        return x[5:]
    return int(x[5:]) if x.startswith("tm:p:") and x[5:].isdigit() else None


def slug(name: str) -> str:
    import unicodedata

    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


class Facts:
    """Facts recomputed from the match reports of the dataset (line-ups and events), with fresh SQL that shares no code
    with tm_core, and the `appearances` table as a second opinion.

    The `appearances` table cannot be the reference: it misses whole seasons of some players (Ilicic, Fiorentina
    2014/15: 25 games in the reports, no row) and puts some rows under the opponent's club (Quintillà, 2018/19: one game
    each «for» Real Madrid, Celta, Girona...). A game counts only when its report is complete: eleven starters on each
    side and goal events that add up to the score. A question that needs an incomplete game cannot be verified."""

    def __init__(self, nat_of=None):
        self.db = duckdb.connect(str(TM_DB), read_only=True)
        q = lambda s: self.db.execute(s).fetchall()  # noqa: E731
        self.games = {}
        for gid, comp, season, home, away, rnd, hman, aman, d, hg, ag in q(
            """select game_id, competition_id, cast(season as int), home_club_id, away_club_id, round, home_club_manager_name,
               away_club_manager_name, date, home_club_goals, away_club_goals from games where home_club_goals is not null"""):
            self.games[int(gid)] = (comp, season, home, away, rnd, hman, aman, d, hg, ag)
        self.by_scope = defaultdict(list)  # (comp, season) -> game ids
        for gid, g in self.games.items():
            self.by_scope[(g[0], g[1])].append(gid)
        # who took the field, from the reports: starters + substitutes who came on
        self.on = defaultdict(set)  # gid -> {(pid, club)}
        starters = Counter()
        for gid, pid, club in q("select game_id, player_id, club_id from game_lineups where type = 'starting_lineup'"):
            self.on[int(gid)].add((int(pid), int(club)))
            starters[(int(gid), int(club))] += 1
        for gid, pin, club in q("select game_id, player_in_id, club_id from game_events where type = 'Substitutions' and player_in_id is not null"):
            self.on[int(gid)].add((int(pin), int(club)))
        self.lu_ok = {gid for gid, g in self.games.items() if starters[(gid, g[2])] == 11 and starters[(gid, g[3])] == 11}
        # goals from the events, own goals apart; a game's goals count only when they add up to the score
        self.goals = defaultdict(Counter)  # gid -> Counter((pid, club))
        tally, nulls, shootout = Counter(), Counter(), set()
        for gid, club, pid, descr, typ in q("""select game_id, club_id, player_id, description, type from game_events
                                               where type in ('Goals', 'Shootout')"""):
            gid = int(gid)
            if typ == "Shootout":
                shootout.add(gid)
                continue
            tally[(gid, int(club))] += 1
            if pid is None:
                nulls[gid] += 1
            elif "own-goal" not in (descr or "").lower():
                self.goals[gid][(int(pid), int(club))] += 1
        # a shoot-out is added to the recorded score: then the goals of the game must be level
        self.goal_ok = {gid for gid, g in self.games.items() if not nulls[gid] and (
            (gid not in shootout and tally[(gid, g[2])] == g[8] and tally[(gid, g[3])] == g[9])
            or (gid in shootout and tally[(gid, g[2])] == tally[(gid, g[3])]))}
        self.reds = defaultdict(set)  # gid -> {(pid, club)}: straight red or second yellow
        for gid, pid, club, descr in q("""select game_id, player_id, club_id, description from game_events where type = 'Cards'
                                          and player_id is not null"""):
            d = (descr or "").lower()
            if d.startswith("red card") or d.startswith("second yellow"):
                self.reds[int(gid)].add((int(pid), int(club)))
        self.captains = defaultdict(set)  # gid -> {(pid, club)}: captain in the starting line-up
        for gid, pid, club in q("select game_id, player_id, club_id from game_lineups where type = 'starting_lineup' and team_captain = 1"):
            self.captains[int(gid)].add((int(pid), int(club)))
        # second opinion
        self.app = defaultdict(set)  # gid -> {(pid, club)}
        self.app_reds = defaultdict(set)
        for gid, pid, club, rc in q("select game_id, player_id, player_club_id, red_cards from appearances"):
            self.app[int(gid)].add((int(pid), int(club)))
            if rc:
                self.app_reds[int(gid)].add((int(pid), int(club)))
        self.names = {int(p): n for p, n in q("select player_id, name from players")}
        self.pos = {int(p): l for p, l in q("select player_id, position from players")}
        self.nat_of = nat_of or (lambda pid: None)

    def scope(self, comp: str, seasons, club: int | None = None) -> list[int]:
        out = []
        for s in seasons:
            for gid in self.by_scope.get((comp, s), ()):
                g = self.games[gid]
                if club is None or club in (g[2], g[3]):
                    out.append(gid)
        return out

def seasons_of(it: dict) -> range:
    return range(int(it["yearMin"]), int(it["yearMax"]) + 1)


def ents(it: dict, prefix: str) -> list[str]:
    return [e[len(prefix):] for e in it["entities"] if e.startswith(prefix)]


def num(title: str, pattern: str) -> int:
    m = re.search(pattern, title)
    if not m:
        raise ValueError(f"no threshold in «{title}»")
    return int(m.group(1))


# ---------------------------------------------------------------------------------------------- sets (Asta, Decina)
class Unverifiable(Exception):
    """The question needs a game whose report is incomplete."""


def expected_set(f: Facts, it: dict) -> set[int] | None:
    """The members the definition of the title asks for, recomputed from the match reports; None when not handled."""
    g = it["generator"].split("@")[0]
    t = it["title"]
    comps = ents(it, "comp:")
    clubs = [int(c) for c in ents(it, "tm:c:")]
    comp = comps[0] if comps else None
    ss = seasons_of(it)

    def games(club=None, need=("lu",), comp_=None, ss_=None):
        gids = f.scope(comp_ or comp, ss_ or ss, club)
        bad = [gid for gid in gids if ("lu" in need and gid not in f.lu_ok) or ("goal" in need and gid not in f.goal_ok)]
        if bad:
            raise Unverifiable(f"{len(bad)} partite con tabellino incompleto")
        return gids

    if g in ("set_season_scorers", "set_regulars", "set_100", "set_apps_n", "set_goals_n", "set_cl_squad", "set_gk", "set_nat_club"):
        club = clubs[0]
        need = ("goal",) if g in ("set_season_scorers", "set_goals_n") else ("lu",)
        apps_by, goals_by = Counter(), Counter()
        for gid in games(club, need):
            for pid, c in f.on[gid]:
                if c == club:
                    apps_by[pid] += 1
            for (pid, c), n in f.goals[gid].items():
                if c == club:
                    goals_by[pid] += n
        if g == "set_season_scorers":
            return {p for p, n in goals_by.items() if n > 0}
        if g in ("set_regulars", "set_100", "set_apps_n"):
            return {p for p, n in apps_by.items() if n >= num(t, r"almeno (\d+) presenze")}
        if g == "set_goals_n":
            return {p for p, n in goals_by.items() if n >= num(t, r"almeno (\d+) gol")}
        if g == "set_cl_squad":
            return set(apps_by)
        if g == "set_gk":
            return {p for p in apps_by if f.pos.get(p) == "Goalkeeper"}
        if g == "set_nat_club":
            nat = re.search(r"nazionalità (.+?) scesi in campo", t).group(1)
            return {p for p in apps_by if f.nat_of(p) == nat}
    if g == "set_season_against":
        club = clubs[0]
        return {pid for gid in games(club, ("goal",)) for (pid, c), n in f.goals[gid].items() if c != club and n > 0}
    if g == "set_season_scorers_all":
        return None
    if g == "set_season_nat_scorers":
        nat = re.search(r"nazionalità (.+?) nella", t).group(1)
        return {pid for gid in games(None, ("goal",)) for (pid, c), n in f.goals[gid].items() if n > 0 and f.nat_of(pid) == nat}
    if g == "set_doppi_ex":
        by = defaultdict(set)
        for club in clubs:
            for gid in games(club):
                for pid, c in f.on[gid]:
                    if c == club:
                        by[pid].add(c)
        return {p for p, cs in by.items() if len(cs) == 2}
    if g == "set_doppi_ex_europa":
        by = defaultdict(set)
        for club in clubs:
            league = next((g_[0] for g_ in f.games.values() if g_[2] == club and g_[0] in ("IT1", "GB1", "ES1", "L1", "FR1")), None)
            for gid in games(club, comp_=league):
                for pid, c in f.on[gid]:
                    if c == club:
                        by[pid].add(c)
        return {p for p, cs in by.items() if len(cs) == 2}
    if g == "set_fixture":
        out = set()
        for gid in games(clubs[0], ("goal",)):
            gg = f.games[gid]
            if {gg[2], gg[3]} == set(clubs):
                out |= {pid for (pid, c), n in f.goals[gid].items() if n > 0}
        return out
    if g == "set_red":
        club = clubs[0]
        gids = games(club, ("goal",))
        out = {pid for gid in gids for pid, c in f.reds[gid] if c == club}
        # second opinion: a red card in the appearances table that the events do not have
        doubt = {pid for gid in gids for pid, c in f.app_reds[gid] if c == club and (pid, c) not in f.reds[gid]}
        if doubt:
            raise Unverifiable("espulsioni nelle presenze ma non negli eventi: " + ", ".join(sorted(f.names.get(p, str(p)) for p in doubt)))
        return out
    if g == "set_caps":
        club = clubs[0]
        return {pid for gid in games(club) for pid, c in f.captains[gid] if c == club}
    if g == "set_managers":
        club = clubs[0]
        names = set()
        for gid in f.scope(comp, ss, club):
            gg = f.games[gid]
            man = gg[5] if gg[2] == club else gg[6]
            if not man:
                raise Unverifiable("partita senza allenatore nel tabellino")
            names.add(slug(man))
        return names
    if g == "set_shirts":
        by = defaultdict(set)
        for gid in games():
            for pid, c in f.on[gid]:
                by[pid].add(c)
        return {p for p, cs in by.items() if len(cs) >= num(t, r"almeno (\d+) maglie")}
    return None


def check_sets(f: Facts, items: list[dict]) -> dict:
    res = defaultdict(lambda: {"ok": 0, "bad": [], "skip": 0})
    for it in items:
        g = it["generator"]
        try:
            exp = expected_set(f, it)
        except Unverifiable as e:
            res[g]["bad"].append((it, set(), set(), f"non verificabile: {e}"))
            continue
        except Exception as e:  # noqa: BLE001 - a definition we cannot read is itself a finding
            res[g]["bad"].append((it, set(), set(), f"titolo non leggibile: {e}"))
            continue
        if exp is None:
            res[g]["skip"] += 1
            continue
        got = {pid_of(m["id"]) for m in it["members"]}
        if None in got:
            res[g]["skip"] += 1
            continue
        if got == exp:
            res[g]["ok"] += 1
        else:
            res[g]["bad"].append((it, exp - got, got - exp, ""))
    return res


def report(title: str, res: dict, f: Facts, show: int) -> list[str]:
    nm = lambda p: f.names.get(p, f"tm:p:{p}")  # noqa: E731
    lines = [f"## {title}", "", "| tipo | giuste | sbagliate | non verificate |", "|---|---|---|---|"]
    for g in sorted(res):
        r = res[g]
        lines.append(f"| {g} | {r['ok']} | {len(r['bad'])} | {r['skip']} |")
    lines.append("")
    for g in sorted(res):
        for it, missing, extra, why in res[g]["bad"][:show]:
            lines.append(f"- **{g}** `{it['id']}` {it.get('title', '')}")
            if why:
                lines.append(f"  - {why}")
            if missing:
                lines.append(f"  - mancano: {', '.join(sorted(nm(p) for p in missing))}")
            if extra:
                lines.append(f"  - di troppo: {', '.join(sorted(nm(p) for p in extra))}")
    return lines


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", default="asta,decina")
    ap.add_argument("--show", type=int, default=5)
    a = ap.parse_args()
    from .tm_core import TM, nat_it

    tm = TM()
    f = Facts(nat_of=lambda p: nat_it(tm.players[p]["nat"]) if p in tm.players and tm.players[p]["nat"] else None)
    out = ["# Verifica indipendente delle domande", ""]
    total_bad = 0
    for game in a.game.split(","):
        items = json.loads((PACKS_OUT / "games" / f"{game}.json").read_text(encoding="utf-8"))
        if game in ("asta", "decina"):
            res = check_sets(f, items)
            total_bad += sum(len(r["bad"]) for r in res.values())
            out += report(f"{game}: insiemi", res, f, a.show)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(OUT, "errori:", total_bad)


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------------------------------------- World Cups and Euros
class Tournaments:
    """Goals of the World Cups 2006–2022 (Fjelstul) and of the Euros 2008–2024 (UEFA files), read straight from the
    sources, tied to the ids of the line-ups file (intl.py) by name and date of birth (World Cups) or by name, team and
    year (Euros). The generators use Transfermarkt's events: two independent paths."""

    def __init__(self):
        import ast
        import csv

        from . import intl
        from .tm_core import norm

        lu = json.loads((ROOT / "static" / "intl_lineups.json").read_text(encoding="utf-8"))
        by_dob, by_team = {}, {}
        for tid, v in lu.get("tm_names", {}).items():  # scorers Transfermarkt has without a name (Vastic, 2008)
            if v.get("dob"):
                by_dob[(norm(v["name"]), v["dob"])] = f"tm:p:{tid}"
        for xid, person in lu["people"].items():  # people without a Transfermarkt id
            if person.get("dob"):
                by_dob[(norm(person["name"]), person["dob"])] = xid
        db = duckdb.connect(str(TM_DB), read_only=True)
        for pid, name, first, last, dob in db.execute("select player_id, name, first_name, last_name, date_of_birth from players").fetchall():
            if dob:
                for n in {name, f"{first or ''} {last or ''}".strip()}:
                    if n:
                        by_dob.setdefault((norm(n), str(dob)[:10]), f"tm:p:{pid}")
        for m in lu["matches"]:
            for side, lst in m["lineups"].items():
                for p in lst:
                    if p.get("dob"):
                        by_dob[(norm(p["name"]), p["dob"])] = p["id"]
                    by_team[(m["comp"], m["year"], m[side], norm(p["name"]))] = p["id"]
        self.goals = []  # (comp, year, team, id or None, name, knockout, penalty)
        self.unmatched = []
        wc_players = {r["player_id"]: r for r in csv.DictReader(open(intl.CACHE / "wc" / "players.csv", encoding="utf-8"))}
        for r in csv.DictReader(open(intl.CACHE / "wc" / "goals.csv", encoding="utf-8")):
            year = int(r["tournament_id"][3:])
            if year not in intl.WC_YEARS or r["own_goal"] == "1":
                continue
            p = wc_players[r["player_id"]]
            given = "" if p["given_name"] == "not applicable" else p["given_name"]
            name = f"{given} {p['family_name']}".strip()
            pid = by_dob.get((norm(name), p["birth_date"])) or by_team.get(("FIWC", year, r["team_name"], norm(name)))
            ko = r["stage_name"] not in ("group stage", "first group stage", "second group stage")
            self.goals.append(("FIWC", year, r["team_name"], pid, name, ko, r["penalty"] == "1"))
        euro_dob = {}
        for r in csv.DictReader(open(intl.CACHE / "euro" / "euro_lineups.csv", encoding="utf-8")):
            euro_dob[(r["year"], r["name"].strip(), r["country_code"])] = r["birth_date"]
        for y in intl.EURO_YEARS:
            dob = {(n, cc): d for (yy, n, cc), d in euro_dob.items() if yy == str(y)}
            for m in csv.DictReader(open(intl.CACHE / "euro" / f"{y}.csv", encoding="utf-8")):
                ko = not (m["round"] or "").upper().startswith("GROUP")
                for gl in ast.literal_eval(m["goals"]) if m["goals"] else []:
                    if gl.get("goal_type") in ("OWN", "OWN_GOAL") or "PENALTY_SHOOTOUT" in (gl.get("phase") or "").upper():
                        continue
                    team = m["home_team"] if gl["country_code"] == m["home_team_code"] else m["away_team"]
                    name = gl["international_name"].strip()
                    pid = by_team.get(("EURO", y, team, norm(name))) or by_dob.get((norm(name), dob.get((name, gl["country_code"]), "")))
                    self.goals.append(("EURO", y, team, pid, name, ko, gl.get("goal_type") == "PENALTY"))
        self.unmatched = [g for g in self.goals if g[3] is None]


def expected_naz(tz: Tournaments, it: dict, team_en) -> set[str] | None:
    """Tournament sets recomputed from the sources (World Cups up to 2022: 2026 is checked by WC2026.ok, §0.12)."""
    from .tm_core import NAT_ALIAS, TEAM_NAT

    g = it["generator"].split("@")[0]
    comps = set(ents(it, "comp:"))
    ys = set(range(int(it["yearMin"]), int(it["yearMax"]) + 1))
    if "EURO" in comps and 2021 in ys:
        ys.add(2020)  # Euro 2020 was played in 2021: the packs say 2021, the source 2020
    if "FIWC" in comps and max(ys) > 2022:
        raise Unverifiable("comprende il Mondiale 2026 (verificato con openfootball, §0.12)")
    canon = lambda n: NAT_ALIAS.get(TEAM_NAT.get(n, n), TEAM_NAT.get(n, n))  # noqa: E731
    goals = [x for x in tz.goals if x[0] in comps and x[1] in ys]
    if g == "set_naz_marcatori":
        team = canon(team_en(re.search(r"Marcatori (?:dell'|della|degli|dei|del) ?(.+?):", it["title"]).group(1)))
        goals = [x for x in goals if canon(x[2]) == team]
    if any(x[3] is None for x in goals):
        names = sorted({x[4] for x in goals if x[3] is None})
        raise Unverifiable("marcatori della fonte non abbinati: " + ", ".join(names[:5]))
    if g == "set_naz_marcatori":
        return {x[3] for x in goals}
    if g == "set_naz_doppietta":
        c = Counter(x[3] for x in goals)
        return {p for p, n in c.items() if n >= 2}
    if g == "set_naz_eliminazione":
        return {x[3] for x in goals if x[5]}
    if g == "set_naz_rigori":
        return {x[3] for x in goals if x[6]}
    return None

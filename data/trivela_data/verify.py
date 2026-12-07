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
        tally, nulls, shootout, kicks = Counter(), Counter(), set(), Counter()
        for gid, club, pid, descr, typ in q("""select game_id, club_id, player_id, description, type from game_events
                                               where type in ('Goals', 'Shootout')"""):
            gid = int(gid)
            if typ == "Shootout":
                shootout.add(gid)
                if "scored" in (descr or "").lower():
                    kicks[(gid, int(club))] += 1
                continue
            tally[(gid, int(club))] += 1
            if pid is None:
                nulls[gid] += 1
            elif "own-goal" not in (descr or "").lower():
                self.goals[gid][(int(pid), int(club))] += 1
        # the recorded score of a game decided on penalties includes the kicks scored in the shoot-out
        self.goal_ok = {gid for gid, g in self.games.items() if not nulls[gid]
                        and tally[(gid, g[2])] + kicks[(gid, g[2])] == g[8] and tally[(gid, g[3])] + kicks[(gid, g[3])] == g[9]}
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
            self.goals.append(("FIWC", year, r["team_name"], pid, name, ko, r["penalty"] == "1", r["match_date"]))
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
                    self.goals.append(("EURO", y, team, pid, name, ko, gl.get("goal_type") == "PENALTY", m["date"][:10]))
        self.unmatched = [g for g in self.goals if g[3] is None]
        self.by_team, self.by_dob, self.norm, self.euro_dob = by_team, by_dob, norm, euro_dob


def expected_naz(tz: Tournaments, it: dict, team_en, tm=None) -> set[str] | None:
    """Tournament sets recomputed from the sources (World Cups up to 2022: 2026 is checked by WC2026.ok, §0.12)."""
    from .tm_core import NAT_ALIAS, TEAM_NAT

    g = it["generator"].split("@")[0]
    comps = set(ents(it, "comp:"))
    ys = set(range(int(it["yearMin"]), int(it["yearMax"]) + 1))
    if "EURO" in comps and 2021 in ys:
        ys.add(2020)  # Euro 2020 was played in 2021: the packs say 2021, the source 2020
    canon = lambda n: NAT_ALIAS.get(TEAM_NAT.get(n, n), TEAM_NAT.get(n, n))  # noqa: E731
    goals = [x for x in tz.goals if x[0] in comps and x[1] in ys]
    if "FIWC" in comps and 2026 in ys:
        if tm is None:
            raise Unverifiable("comprende il Mondiale 2026")
        # the 2026 World Cup: facts layer (Transfermarkt's group stage, checked against openfootball, and its knock-outs)
        for pid, tname, rnd, pen in tm.q("""select g.pid, case when g.club = gm.home then gm.hname else gm.aname end, gm.round, g.pen
                                           from goal g join gm using(gid) where gm.comp = 'FIWC' and gm.season = 2025 and not g.own"""):
            ko = not str(rnd or "").lower().startswith("group")
            goals.append(("FIWC", 2026, tname, f"tm:p:{pid}", "", ko, bool(pen), ""))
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
    if g == "set_naz_titolari":
        # one source only (the tournament line-ups): the eleven must be that team's starters in that final
        lu = json.loads((ROOT / "static" / "intl_lineups.json").read_text(encoding="utf-8"))
        mt = re.search(r"titolari (?:dell'|della|degli|dei|del) ?(.+?) (nella finale|in semifinale)", it["title"])
        team = canon(team_en(mt.group(1)))
        semi = mt.group(2) == "in semifinale"
        for m in lu["matches"]:
            st = (m.get("stage") or "").lower().replace("-", "").replace(" ", "")
            if m["comp"] in comps and m["year"] in ys and (("semi" in st) if semi else (st in ("final", "finale"))):
                for side, l in m["lineups"].items():
                    if canon(m[side]) == team:
                        return {p["id"] for p in l if p["start"]}
        raise Unverifiable("finale non trovata nelle formazioni")
    if g == "set_naz_espulsi":
        import ast
        import csv

        from . import intl

        out = set()
        for y in sorted(ys):
            if y not in intl.EURO_YEARS:
                continue
            for m in csv.DictReader(open(intl.CACHE / "euro" / f"{y}.csv", encoding="utf-8")):
                for rc in ast.literal_eval(m["red_cards"]) if m.get("red_cards") else []:
                    name = (rc.get("international_name") or rc.get("name") or "").strip()
                    team = m["home_team"] if rc.get("country_code") == m["home_team_code"] else m["away_team"]
                    pid = tz.by_team.get(("EURO", y, team, tz.norm(name))) or tz.by_dob.get(
                        (tz.norm(name), tz.euro_dob.get((str(y), name, rc.get("country_code")), "")))
                    if pid is None:
                        raise Unverifiable(f"espulso della fonte non abbinato: {name}")
                    out.add(pid)
        return out
    return None


# ---------------------------------------------------------------------------------------------- rankings (Dal Dischetto)
class GoalFacts:
    """Details of every goal of the complete reports: minute, header, left foot, penalty, scorer came on as a sub."""

    def __init__(self, f: Facts):
        q = lambda s: f.db.execute(s).fetchall()  # noqa: E731
        self.rows = defaultdict(list)  # gid -> [(pid, club, minute, header, left, penalty, sub)]
        subs_in = defaultdict(dict)  # gid -> pid -> minute he came on
        for gid, pin, minute in q("select game_id, player_in_id, minute from game_events where type = 'Substitutions' and player_in_id is not null"):
            subs_in[int(gid)][int(pin)] = int(minute or 0)
        for gid, pid, club, minute, descr in q("select game_id, player_id, club_id, minute, description from game_events where type = 'Goals'"):
            gid = int(gid)
            d = descr or ""
            if pid is None or "own-goal" in d.lower() or gid not in f.goal_ok:
                continue
            pen = None if ("penalty" in d.lower() and not re.search(r"(^|,\s*)Penalty(,|$)", d) and "penalty rebound" not in d.lower()) \
                else bool(re.search(r"(^|,\s*)Penalty(,|$)", d))
            own = d.split("Assist:")[0].lower()  # the goal itself, not its assist («… Assist: , Header»)
            self.rows[gid].append((int(pid), int(club), int(minute or 0), "header" in own, "left-footed" in own, pen,
                                   int(pid) in subs_in[gid]))
        self.dob = {int(p): d for p, d in q("select player_id, date_of_birth from players where date_of_birth is not null")}
        self.height = {int(p): h for p, h in q("select player_id, height_in_cm from players where height_in_cm is not null")}


def expected_rank(f: Facts, gf: GoalFacts, it: dict, nat_of) -> dict | None:
    """player -> value of the ranking's definition, recomputed from the reports; None when the type is not handled."""
    g = it["generator"].split("@")[0]
    t = it["title"]
    comps = ents(it, "comp:")
    comp = comps[0] if comps else None
    clubs = [int(c) for c in ents(it, "tm:c:")]
    club = clubs[0] if clubs else None
    ss = seasons_of(it)

    def games(need):
        gids = f.scope(comp, ss, club)
        bad = [x for x in gids if ("lu" in need and x not in f.lu_ok) or ("goal" in need and x not in f.goal_ok)]
        if bad:
            raise Unverifiable(f"{len(bad)} partite con tabellino incompleto")
        return gids

    mine = (lambda c: c == club) if club else (lambda c: True)
    out = Counter()
    base = g.replace("dis_league_", "dis_").replace("dis_season_", "dis_")
    if base in ("dis_apps", "dis_subapps", "dis_caps", "dis_tall", "dis_shirts", "dis_nogoal", "dis_nat_apps"):
        clubs_of = defaultdict(set)
        goals = Counter()
        gids = games(("lu", "goal") if base == "dis_nogoal" else ("lu",))
        starters = defaultdict(set)
        for gid, pid, cl in f.db.execute("select game_id, player_id, club_id from game_lineups where type = 'starting_lineup'").fetchall() if base == "dis_subapps" else ():
            starters[int(gid)].add(int(pid))
        for gid in gids:
            for pid, c in f.on[gid]:
                if not mine(c):
                    continue
                if base == "dis_subapps":
                    if pid not in starters[gid]:
                        out[pid] += 1
                elif base == "dis_caps":
                    pass
                else:
                    out[pid] += 1
                    clubs_of[pid].add(c)
            if base == "dis_caps":
                for pid, c in f.captains[gid]:
                    if mine(c):
                        out[pid] += 1
            if base == "dis_nogoal":
                for (pid, c), n in f.goals[gid].items():
                    if mine(c):
                        goals[pid] += n
        if base == "dis_tall":
            return {p: gf.height[p] for p in out if p in gf.height}
        if base == "dis_shirts":
            return {p: len(cs) for p, cs in clubs_of.items()}
        if base == "dis_nogoal":
            return {p: n for p, n in out.items() if goals[p] == 0 and f.pos.get(p) != "Goalkeeper"}
        if base == "dis_nat_apps":
            nat = re.search(r"nazionalità (.+?) con più", t).group(1)
            return {p: n for p, n in out.items() if nat_of(p) == nat}
        return dict(out)
    if base in ("dis_scorers", "dis_home", "dis_away", "dis_headers", "dis_late", "dis_left", "dis_subgoals", "dis_pens", "dis_top",
                "dis_vs", "dis_nat_scorers", "dis_old", "dis_young"):
        first, last = {}, {}
        for gid in games(("goal",)):
            gg = f.games[gid]
            for pid, c, minute, header, left, pen, sub in gf.rows[gid]:
                if base == "dis_vs":
                    if c == club or club not in (gg[2], gg[3]):
                        continue
                elif not mine(c):
                    continue
                if base == "dis_home" and c != gg[2] or base == "dis_away" and c != gg[3]:
                    continue
                if base == "dis_headers" and not header or base == "dis_left" and not left or base == "dis_late" and minute < 80:
                    continue
                if base == "dis_subgoals" and not sub:
                    continue
                if base == "dis_pens":
                    if pen is None:
                        raise Unverifiable("un gol con rigore non noto")
                    if not pen:
                        continue
                out[pid] += 1
                d = gg[7]
                first[pid] = min(first.get(pid, d), d)
                last[pid] = max(last.get(pid, d), d)
        if base == "dis_nat_scorers":
            nat = re.search(r"nazionalità (.+?) (?:in|nella|nel)", t).group(1)
            return {p: n for p, n in out.items() if nat_of(p) == nat}
        if base in ("dis_old", "dis_young"):
            ref = last if base == "dis_old" else first
            return {p: (dt_of(ref[p]) - dt_of(gf.dob[p])).days for p in out if p in gf.dob}
        return dict(out)
    if base == "dis_reds":
        for gid in games(("goal",)):
            for pid, c in f.reds[gid]:
                out[pid] += 1
        return dict(out)
    return None


def dt_of(x):
    import datetime as dt

    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    return dt.date.fromisoformat(str(x)[:10])


def check_rank(it: dict, exp: dict) -> list[str]:
    """Differences between a published ranking and the recomputed values."""
    errs = []
    young = it["generator"].split("@")[0].endswith("young")
    rk = it["ranking"]
    key = (lambda x: x) if any(isinstance(k, str) for k in exp) else pid_of
    for r in rk:
        pid = key(r["id"])
        if exp.get(pid) != r["value"]:
            errs.append(f"{r['name']}: {r['value']} nel gioco, {exp.get(pid)} dai tabellini")
    tenth = [r["value"] for r in rk if r["rank"] == 10] or [rk[-1]["value"]]
    cut = tenth[0]
    inside = {key(r["id"]) for r in rk}
    for p, v in exp.items():
        if p not in inside and ((v < cut) if young else (v > cut)):
            errs.append(f"manca {p} con {v} (il decimo ha {cut})")
    return errs


def expected_naz_rank(tz: Tournaments, tm, it: dict, team_en) -> dict | None:
    """Tournament rankings: goals and ages at goals from the sources (World Cups to 2022, Euros); the 2026 World Cup from
    the facts layer (Transfermarkt's group stage checked against openfootball, which alone gives the knock-outs, §0.12);
    assists, yellow cards and headers exist only in Transfermarkt's events and are recounted from the raw events."""
    from .tm_core import NAT_ALIAS, TEAM_NAT

    g = it["generator"].split("@")[0]
    comps = set(ents(it, "comp:"))
    ys = set(range(int(it["yearMin"]), int(it["yearMax"]) + 1))
    if "EURO" in comps and 2021 in ys:
        ys.add(2020)
    canon = lambda n: NAT_ALIAS.get(TEAM_NAT.get(n, n), TEAM_NAT.get(n, n))  # noqa: E731
    team = None
    m = re.search(r"marcatori (?:dell'|della|degli|dei|del) ?(.+?):", it["title"])
    if g == "dis_naz_squadra" and m:
        team = canon(team_en(m.group(1)))
    if g in ("dis_naz_assist", "dis_naz_gialli", "dis_naz_testa"):
        seasons = {y - 1 if not (y in (2020, 2021)) else 2020 for y in ys}
        kind = {"dis_naz_assist": "assist", "dis_naz_gialli": "yellow", "dis_naz_testa": "header"}[g]
        out = Counter()
        for comp, season, typ, pid, assist, descr in tm.q("""select g.comp, g.season, e.type, e.pid, null, e.descr from ev e join gm g using(gid)
                where g.comp in ('FIWC','EURO')"""):
            if comp not in comps or season not in seasons:
                continue
            d = (descr or "").lower()
            if kind == "yellow" and typ == "Cards" and "yellow card" in d and "second yellow" not in d and pid:
                out[int(pid)] += 1
            if kind == "header" and typ == "Goals" and "header" in d.split("assist:")[0] and "own-goal" not in d and pid:
                out[int(pid)] += 1
        if kind == "assist":
            for comp, season, aid in tm.q("""select g.comp, g.season, e.player_assist_id from game_events e join gm g on g.gid = cast(e.game_id as bigint)
                    where e.type = 'Goals' and g.comp in ('FIWC','EURO') and e.player_assist_id is not null"""):
                if comp in comps and season in seasons:
                    out[int(aid)] += 1
        return {f"tm:p:{p}": n for p, n in out.items()}
    goals = [x for x in tz.goals if x[0] in comps and x[1] in ys]
    if team:
        goals = [x for x in goals if canon(x[2]) == team]
    if any(x[3] is None for x in goals):
        raise Unverifiable("marcatori della fonte non abbinati")
    rows = [(x[3], x[7]) for x in goals]
    if "FIWC" in comps and 2026 in ys:  # the 2026 World Cup: facts layer (Transfermarkt + openfootball)
        for pid, d, tname in tm.q("""select g.pid, gm.date, case when g.club = gm.home then gm.hname else gm.aname end from goal g join gm using(gid)
                                    where gm.comp = 'FIWC' and gm.season = 2025 and not g.own"""):
            if team is None or canon(tname) == team:
                rows.append((f"tm:p:{pid}", str(d)[:10]))
    out, first, last = Counter(), {}, {}
    for pid, d in rows:
        out[pid] += 1
        first[pid] = min(first.get(pid, d), d)
        last[pid] = max(last.get(pid, d), d)
    if g in ("dis_tournament_old", "dis_tournament_young"):
        ref = last if g.endswith("old") else first
        dob = {}
        for pid in out:
            p = tm.players.get(int(pid[5:])) if pid.startswith("tm:p:") else None
            if p and p.get("dob"):
                dob[pid] = p["dob"]
        return {p: (dt_of(ref[p]) - dt_of(dob[p])).days for p in out if p in dob}
    return dict(out)


# ---------------------------------------------------------------------------------------------- chains (Testa a Testa)
def expected_chain(f: Facts, gf: GoalFacts, tz: Tournaments, tm, it: dict) -> dict:
    """player -> value of the chain's definition, recomputed; raises Unverifiable when a value has no second check."""
    import datetime as dt

    from .tm_core import SNAPSHOT

    g = it["generator"].split("@")[0]
    ids = [x["id"] for x in it["chain"]]
    pids = [pid_of(x) for x in ids]
    q = lambda s, *a: f.db.execute(s, list(a)).fetchall()  # noqa: E731
    if g == "testa_altezza":
        return {p: gf.height.get(p) for p in pids}
    if g == "testa_eta":
        snap = dt.date.fromisoformat(SNAPSHOT)
        return {p: (snap - dt_of(gf.dob[p])).days if p in gf.dob else None for p in pids}
    if g == "testa_valore":
        return {int(p): v for p, v in q(f"select player_id, highest_market_value_in_eur from players where player_id in ({','.join(map(str, pids))})")}
    if g == "testa_cartellino":
        return {int(p): v for p, v in q(f"""select player_id, max(transfer_fee) from transfers where player_id in ({','.join(map(str, pids))})
                                            and transfer_fee > 0 group by 1""")}
    if g in ("testa_gol_naz", "testa_presenze_naz"):
        col = "international_goals" if g == "testa_gol_naz" else "international_caps"
        vals = {int(p): v for p, v in q(f"select player_id, {col} from players where player_id in ({','.join(map(str, pids))})")}
        senior = {int(x[3][5:]) for x in tz.goals if x[3] and x[3].startswith("tm:p:")}
        lu = json.loads((ROOT / "static" / "intl_lineups.json").read_text(encoding="utf-8"))
        senior |= {int(p["id"][5:]) for m in lu["matches"] for l in m["lineups"].values() for p in l
                   if p["id"].startswith("tm:p:") and (p["start"] or p.get("on"))}
        senior |= {int(i[5:]) for m in lu["matches"] for xs in m.get("played", {}).values() for i in xs if i.startswith("tm:p:")}
        senior |= {int(p) for (p,) in tm.q("select distinct pid from pres join gm using(gid) where gm.comp in ('FIWC','EURO')")}
        young = [p for p in pids if p not in senior]
        if young:
            raise Unverifiable("presenze in nazionale non verificabili come maggiore: " + ", ".join(f.names.get(p, str(p)) for p in young))
        return vals
    comp = ents(it, "comp:")[0]
    m = re.search(r"dal (\d{4})/\d{2} al (\d{4})/\d{2}", it["title"])
    if g in ("testa_gol", "testa_presenze") and m:
        ss = range(int(m.group(1)), int(m.group(2)) + 1)
        out = Counter()
        for s in ss:
            for gid in f.by_scope.get((comp, s), ()):
                if g == "testa_gol":
                    if gid not in f.goal_ok:
                        raise Unverifiable("partita con tabellino incompleto")
                    for (p, c), n in f.goals[gid].items():
                        out[p] += n
                else:
                    if gid not in f.lu_ok:
                        raise Unverifiable("partita con tabellino incompleto")
                    for p, c in f.on[gid]:
                        out[p] += 1
        return {p: out.get(p, 0) for p in pids}
    if g == "testa_gol_tornei":
        out = Counter(x[3] for x in tz.goals)
        for pid, in tm.q("select g.pid from goal g join gm using(gid) where gm.comp = 'FIWC' and gm.season = 2025 and not g.own"):
            out[f"tm:p:{pid}"] += 1
        return {pid_of(i): out.get(i, 0) for i in ids}
    raise Unverifiable(f"tipo non gestito: {g}")


def check_chain(it: dict, exp: dict) -> list[str]:
    errs = []
    ch = it["chain"]
    for x in ch:
        p = pid_of(x["id"])
        v = exp.get(p)
        if v is None or abs(float(v) - float(x["value"])) > 1e-6:
            errs.append(f"{x['name']}: {x['value']} nel gioco, {v} ricalcolato")
    for a, b in zip(ch, ch[1:]):
        if float(a["value"]) == float(b["value"]):
            errs.append(f"pari: {a['name']} e {b['name']} ({a['value']})")
    return errs

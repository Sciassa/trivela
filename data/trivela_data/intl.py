"""Line-ups of the World Cups and the Euros (SPEC §0.10, v19): the starting elevens that the Transfermarkt dataset
does not have before 2026.

Sources (decisions of the user, recorded in the SPEC):
- World Cups 2006–2022: the Fjelstul World Cup Database, `jfjelstul/worldcup` (CC BY-SA 4.0, © 2023 Joshua C.
  Fjelstul, Ph.D.), pinned commit WC_COMMIT;
- Euros 2008–2024: `bokamosho98/EURO-1960-2024` (no licence declared, data from UEFA): used by decision of the user,
  under their responsibility, like the logos of football-logos (SPEC §0.8). Pinned commit EURO_COMMIT.

Every player is imported with the name the source gives, whether Transfermarkt knows him or not (decision of the
user: no half measures). A player is tied to his Transfermarkt id only when name and date of birth agree (or the
date of birth, the national team and the surname agree, and only one Transfermarkt player fits); otherwise he gets an
id of his own, `x:p:<hash>`, the same in both sources for the same name and date of birth. A match is tied to the
Transfermarkt game of the same day between the same two teams.

    uv run python -m trivela_data.intl            # downloads (cache) and writes data/static/intl_lineups.json
"""

from __future__ import annotations

import ast
import csv
import datetime as dt
import hashlib
import io
import json
import re
import urllib.request
from collections import defaultdict

from .paths import ROOT
from .tm_core import NAT_ALIAS, TEAM_NAT, TM, USER_AGENT, norm

WC_COMMIT = "35a8667f518b07469182ae16d35574dd0e7a00fb"
EURO_COMMIT = "558e532a3da756e717eb35c2d53509863241b3b6"
WC_URL = f"https://raw.githubusercontent.com/jfjelstul/worldcup/{WC_COMMIT}/data-csv/"
EURO_URL = f"https://raw.githubusercontent.com/bokamosho98/EURO-1960-2024/{EURO_COMMIT}/"
WC_YEARS = (2006, 2010, 2014, 2018, 2022)
EURO_YEARS = (2008, 2012, 2016, 2020, 2024)
CACHE = ROOT / "cache" / "intl"
STATIC = ROOT / "static" / "intl_lineups.json"

SRC_WC = {"family": "fjelstul", "label": "Fjelstul World Cup Database (CC BY-SA 4.0)", "url": "https://github.com/jfjelstul/worldcup"}
SRC_EURO = {"family": "bokamosho98", "label": "bokamosho98/EURO-1960-2024 (dati UEFA, decisione dell'utente)", "url": "https://github.com/bokamosho98/EURO-1960-2024"}

# source team names -> Transfermarkt national team names (only the ones that differ)
TEAM_ALIASES = {
    "korea republic": "korea south", "south korea": "korea south", "ir iran": "iran", "usa": "united states", "united states": "united states",
    "cote d ivoire": "ivory coast", "czechia": "czech republic", "turkiye": "turkey", "china pr": "china", "republic of ireland": "ireland",
    "north macedonia": "north macedonia", "bosnia and herzegovina": "bosnia herzegovina", "serbia and montenegro": "serbia and montenegro",
    "dr congo": "democratic republic of the congo", "cabo verde": "cape verde",
}

POS = {"GK": "Goalkeeper", "DF": "Defender", "MF": "Midfield", "FW": "Attack",
       # the detailed positions of the World Cup database, on the pitch as Transfermarkt's
       "CB": "Centre-Back", "RB": "Right-Back", "LB": "Left-Back", "RWB": "Right-Back", "LWB": "Left-Back", "SW": "Sweeper",
       "DM": "Defensive Midfield", "CM": "Central Midfield", "AM": "Attacking Midfield", "RM": "Right Midfield", "LM": "Left Midfield",
       "RW": "Right Winger", "LW": "Left Winger", "CF": "Centre-Forward", "SS": "Second Striker", "LF": "Left Winger", "RF": "Right Winger",
       "GOALKEEPER": "Goalkeeper", "DEFENDER": "Defender", "MIDFIELDER": "Midfield", "FORWARD": "Attack"}


def fetch(url: str, path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as r:
            path.write_bytes(r.read())
    return path.read_text(encoding="utf-8")


def rows(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def team_key(name: str) -> str:
    k = norm(name).replace("&", "and")
    return TEAM_ALIASES.get(k, k)


def person_id(name: str, dob: str) -> str:
    return "x:p:" + hashlib.sha1(f"{norm(name)}|{dob}".encode()).hexdigest()[:10]


def parse_events(text: str) -> list[dict]:
    """The `events` column of the Euro matches: a Python literal (with `nan`), read without evaluating code."""
    if not text.strip():
        return []
    try:
        return ast.literal_eval(re.sub(r"\bnan\b", "None", text))
    except (ValueError, SyntaxError):
        return []


def load_sources() -> list[dict]:
    """Matches with the two starting elevens (and the bench where the source has it), both sources, as plain dicts."""
    out = []
    wc_players = {r["player_id"]: r for r in rows(fetch(WC_URL + "players.csv", CACHE / "wc" / "players.csv"))}
    wc_matches = {r["match_id"]: r for r in rows(fetch(WC_URL + "matches.csv", CACHE / "wc" / "matches.csv"))}
    apps = defaultdict(list)
    for r in rows(fetch(WC_URL + "player_appearances.csv", CACHE / "wc" / "player_appearances.csv")):
        if r["tournament_id"] in {f"WC-{y}" for y in WC_YEARS}:
            apps[r["match_id"]].append(r)
    for mid, lst in sorted(apps.items()):
        m = wc_matches[mid]
        side = {m["home_team_id"]: "home", m["away_team_id"]: "away"}
        lu = {"home": [], "away": []}
        for r in lst:
            p = wc_players[r["player_id"]]
            given = "" if p["given_name"] == "not applicable" else p["given_name"]
            lu[side[r["team_id"]]].append({"name": f"{given} {p['family_name']}".strip(), "dob": p["birth_date"], "num": int(r["shirt_number"] or 0) or None,
                                           "pos": POS.get(r["position_code"], ""), "start": r["starter"] == "1",
                                           # v28: the source lists only who took the field, so a non-starter came on
                                           "on": r["starter"] != "1"})
        out.append({"src": "wc", "comp": "FIWC", "year": int(m["tournament_id"][3:]), "date": m["match_date"], "stage": m["stage_name"],
                    "home": m["home_team_name"], "away": m["away_team_name"], "lineups": lu})
    lineups = defaultdict(list)
    for r in rows(fetch(EURO_URL + "ORIGINNAL%20CSV%20FILES/euro_lineups.csv", CACHE / "euro" / "euro_lineups.csv")):
        if r["year"] and int(r["year"]) in EURO_YEARS:
            lineups[r["id_match"]].append(r)
    for y in EURO_YEARS:
        for m in rows(fetch(EURO_URL + f"matches/matches/euro/{y}.csv", CACHE / "euro" / f"{y}.csv")):
            lst = lineups.get(m["id_match"], [])
            # v28: the Euro line-ups hold the whole bench; who came on is the player entering in a substitution event
            came_on = {e.get("secondaty_id_person") for e in parse_events(m.get("events") or "") if e.get("type") == "SUBSTITUTION"}
            lu = {"home": [], "away": []}
            for r in lst:
                s = "home" if r["country_code"] == m["home_team_code"] else "away" if r["country_code"] == m["away_team_code"] else None
                if not s:
                    continue
                num = re.sub(r"\.0$", "", r["jersey_namber"] or "")
                lu[s].append({"name": r["name"].strip(), "dob": r["birth_date"], "num": int(num) if num.isdigit() else None,
                              "pos": POS.get(r["position_field"] or r["position_national"], ""), "start": r["start"] == "field",
                              "on": r["start"] != "field" and r["id_player"] in came_on})
            out.append({"src": "euro", "comp": "EURO", "year": y, "date": m["date"], "stage": (m["round"] or "").lower(),
                        "home": m["home_team"], "away": m["away_team"], "lineups": lu})
    return out


def build(t: TM) -> dict:
    """Tie matches and players to Transfermarkt; keep only the team line-ups with exactly eleven starters."""
    games = defaultdict(list)
    for g in t.games("comp in ('FIWC','EURO')"):
        games[str(g["date"])].append(g)
    by_full = defaultdict(set)  # (norm name, dob) -> pids
    by_dob = defaultdict(set)   # dob -> pids
    for pid, p in t.players.items():
        if p["dob"]:
            by_full[(norm(p["name"]), str(p["dob"]))].add(pid)
            by_dob[str(p["dob"])].add(pid)
    people: dict[str, dict] = {}

    def tie(name: str, dob: str, team: str) -> str:
        cands = by_full.get((norm(name), dob), set())
        if len(cands) != 1:
            toks = set(norm(name).split())
            cands = {pid for pid in by_dob.get(dob, ()) if toks & set(norm(t.players[pid]["name"]).split())
                     and team_key(t.players[pid]["nat"] or "") == team_key(team)}
        if len(cands) == 1:
            pid = next(iter(cands))
            return t.pid(pid)
        iid = person_id(name, dob)
        people.setdefault(iid, {"name": name, "dob": dob})
        return iid

    matches = []
    for m in load_sources():
        # the same day, or the day after (kick-off times in different time zones)
        d0 = dt.date.fromisoformat(m["date"])
        day = [g for k in (d0, d0 + dt.timedelta(days=1), d0 - dt.timedelta(days=1)) for g in games.get(str(k), [])]
        g = next((g for g in day if {team_key(t.club(g["home"], g["hname"])), team_key(g["hname"]), team_key(g["aname"]),
                                                          team_key(t.club(g["away"], g["aname"]))} >= {team_key(m["home"]), team_key(m["away"])}), None)
        if g is None:
            g = next((g for g in day if {team_key(g["hname"]), team_key(g["aname"])} == {team_key(m["home"]), team_key(m["away"])}), None)
        rec = {"src": m["src"], "comp": m["comp"], "year": m["year"], "date": m["date"], "stage": m["stage"], "gid": g["gid"] if g else None,
               "home": m["home"], "away": m["away"], "lineups": {}}
        if g:
            # the Transfermarkt home side first, as in the game
            flip = team_key(g["hname"]) == team_key(m["away"]) or team_key(t.club(g["home"], g["hname"])) == team_key(m["away"])
            rec["tm_home"], rec["tm_away"] = (g["away"], g["home"]) if flip else (g["home"], g["away"])
        for side in ("home", "away"):
            team = m[side]
            players = [dict(p, id=tie(p["name"], p["dob"], team)) for p in m["lineups"][side]]
            if sum(1 for p in players if p["start"]) == 11:
                rec["lineups"][side] = players
            else:
                # v28: a line-up without eleven starters is not shown, but who took the field still played the tournament
                rec.setdefault("played", {})[side] = sorted({p["id"] for p in players if p["start"] or p.get("on")})
        matches.append(rec)
    retie(t, matches, people)
    tm_names = name_scorers(t, matches)
    # a person of the line-ups who is a named scorer above is that Transfermarkt id, not a new one
    by_key = {person_id(v["name"], v["dob"]): f"tm:p:{pid}" for pid, v in tm_names.items()}
    for m in matches:
        for lu in m["lineups"].values():
            for pl in lu:
                if pl["id"] in by_key:
                    pl["id"] = by_key[pl["id"]]
        for side, ids in m.get("played", {}).items():
            m["played"][side] = sorted({by_key.get(i, i) for i in ids})
    people = {k: v for k, v in people.items() if k not in by_key}
    return {"tm_names": tm_names, "about": {"wc": {**SRC_WC, "commit": WC_COMMIT, "licence": "CC BY-SA 4.0", "author": "© 2023 Joshua C. Fjelstul, Ph.D."},
                      "euro": {**SRC_EURO, "commit": EURO_COMMIT, "licence": "non dichiarata: usata per decisione dell'utente (SPEC §0.10)"}},
            "matches": matches, "people": dict(sorted(people.items()))}


def retie(t: TM, matches: list[dict], people: dict) -> None:
    """v28 (SPEC §0.15): a person the sources name differently from Transfermarkt is the same player when he was born on
    the same day, Transfermarkt gives him that national team, no other person of the line-ups already has that id, and
    either the names are close (a transliteration: «Georgi Schennikov» = «Georgiy Shchennikov», the right twin among the
    Berezutskis) or Transfermarkt has him in a game of that tournament (a nickname: «Javier Hernández» = «Chicharito»,
    «Mathias Jørgensen» = «Zanka»). Two different players born on the same day (Okazaki and Jogo) stay apart. The same
    name and national team with the same day and month of birth is the same player too (a wrong year in one source), and
    so is the only player of that name and national team when Transfermarkt has no birth date for him (Okazaki)."""
    from difflib import SequenceMatcher

    canon = lambda n: NAT_ALIAS.get(TEAM_NAT.get(n, n), TEAM_NAT.get(n, n))  # noqa: E731
    used = {p["id"] for m in matches for lu in m["lineups"].values() for p in lu if p["id"].startswith("tm:p:")}
    editions = defaultdict(set)
    for m in matches:
        season = 2020 if (m["comp"] == "EURO" and m["year"] == 2020) else m["year"] - 1
        for side, lu in m["lineups"].items():
            for p in lu:
                if p["id"].startswith("x:p:"):
                    editions[p["id"]].add((m["comp"], season, canon(m[side])))
    played = defaultdict(set)
    for a, b, comp, season in t.q("""select e.player_id, e.player_in_id, g.competition_id, cast(g.season as int) from game_events e
                                     join games g using(game_id) where g.competition_id in ('FIWC','EURO')"""):
        for x in (a, b):
            if x is not None:
                played[int(x)].add((comp, season))
    for pid, comp, season in t.q("""select a.player_id, a.competition_id, cast(g.season as int) from appearances a join games g using(game_id)
                                    where a.competition_id in ('FIWC','EURO')"""):
        played[int(pid)].add((comp, season))
    by_dob = defaultdict(list)
    for pid, p in t.players.items():
        if p.get("dob"):
            by_dob[str(p["dob"])].append(pid)
    new_id = {}
    for xid, person in sorted(people.items()):
        eds = editions.get(xid, set())
        teams = {e[2] for e in eds}
        scored = []
        for pid in by_dob.get(person["dob"] or "", []):
            if t.players[pid]["nat"] not in teams or t.pid(pid) in used:
                continue
            sim = SequenceMatcher(None, norm(person["name"]), norm(t.players[pid]["name"])).ratio()
            if sim >= 0.75 or any((c, s_) in played[pid] for c, s_, _ in eds):
                scored.append((sim, pid))
        # the same name and national team, born on the same day and month: one of the sources has the year wrong
        # (Samir Nasri: 26 June 1986 for the Euro files, 1987 for Transfermarkt)
        if not scored and person.get("dob"):
            for pid, p in t.players.items():
                if (p.get("dob") and str(p["dob"])[5:10] == person["dob"][5:10] and p["nat"] in teams and t.pid(pid) not in used
                        and norm(p["name"]) == norm(person["name"])):
                    scored.append((1.0, pid))
        # Transfermarkt without a birth date (Shinji Okazaki): the same name and national team, the only such player
        if not scored:
            same = [pid for pid, p in t.players.items() if not p.get("dob") and p["nat"] in teams and t.pid(pid) not in used
                    and norm(p["name"]) == norm(person["name"])]
            if len(same) == 1:
                scored.append((1.0, same[0]))
        scored.sort(reverse=True)
        if len(scored) == 1 or (len(scored) > 1 and scored[0][0] - scored[1][0] >= 0.1):
            new_id[xid] = t.pid(scored[0][1])
            used.add(new_id[xid])
    for m in matches:
        for lu in m["lineups"].values():
            for p in lu:
                p["id"] = new_id.get(p["id"], p["id"])
        for side, ids in m.get("played", {}).items():
            m["played"][side] = sorted({new_id.get(i, i) for i in ids})
    for xid in new_id:
        people.pop(xid, None)


def source_goals() -> dict[tuple, list[tuple[int, str, str, str]]]:
    """(competition, date, home, away) -> [(minute, scoring team, name, date of birth)], own goals left out."""
    import ast

    out: dict[tuple, list] = defaultdict(list)
    wc_players = {r["player_id"]: r for r in rows(fetch(WC_URL + "players.csv", CACHE / "wc" / "players.csv"))}
    wc_matches = {r["match_id"]: r for r in rows(fetch(WC_URL + "matches.csv", CACHE / "wc" / "matches.csv"))}
    for r in rows(fetch(WC_URL + "goals.csv", CACHE / "wc" / "goals.csv")):
        if r["tournament_id"] not in {f"WC-{y}" for y in WC_YEARS} or r["own_goal"] == "1":
            continue
        m = wc_matches[r["match_id"]]
        p = wc_players[r["player_id"]]
        given = "" if p["given_name"] == "not applicable" else p["given_name"]
        out[("FIWC", m["match_date"], m["home_team_name"], m["away_team_name"])].append(
            (int(r["minute_regulation"]) + int(r["minute_stoppage"] or 0), r["team_name"], f"{given} {p['family_name']}".strip(), p["birth_date"]))
    for y in EURO_YEARS:
        dob = {(r["name"].strip(), r["country_code"]): r["birth_date"] for r in rows(fetch(EURO_URL + "ORIGINNAL%20CSV%20FILES/euro_lineups.csv",
                                                                                       CACHE / "euro" / "euro_lineups.csv")) if r["year"] == str(y)}
        for m in rows(fetch(EURO_URL + f"matches/matches/euro/{y}.csv", CACHE / "euro" / f"{y}.csv")):
            for gl in ast.literal_eval(m["goals"]) if m["goals"] else []:
                if gl.get("goal_type") in ("OWN", "OWN_GOAL"):  # v28: the UEFA files say «OWN»
                    continue
                team = m["home_team"] if gl["country_code"] == m["home_team_code"] else m["away_team"]
                name = gl["international_name"].strip()
                out[("EURO", m["date"], m["home_team"], m["away_team"])].append((int(gl["time"]["minute"]), team, name, dob.get((name, gl["country_code"]), "")))
    return out


def name_scorers(t: TM, matches: list[dict]) -> dict[str, dict]:
    """Transfermarkt scorers of the World Cups and the Euros that the players' table does not know (players who
    stopped before 2012): the source tells who scored at that minute for that team in that match. Only one-to-one
    matches: a Transfermarkt id gets a name when every one of its goals points to the same source player."""
    goals = source_goals()
    votes: dict[int, set] = defaultdict(set)
    for m in matches:
        if not m["gid"]:
            continue
        src = goals.get((m["comp"], m["date"], m["home"], m["away"]), [])
        tm_side = {m.get("tm_home"): m["home"], m.get("tm_away"): m["away"]}
        for minute, club, pid in t.q("select minute, club, pid from goal where gid = ? and not own", m["gid"]):
            if t.known(pid) and int(pid) not in t.intl_named:
                continue  # the dataset knows him (the ones named here last time are named again, the same way)
            team = tm_side.get(int(club))
            cands = {(n, d) for mm, tm, n, d in src if tm == team and abs(mm - int(minute)) <= 2}
            votes[int(pid)].add(next(iter(cands)) if len(cands) == 1 else None)
    out = {}
    for pid, v in votes.items():
        if len(v) == 1 and None not in v:
            name, dob = next(iter(v))
            out[str(pid)] = {"name": name, "dob": dob}
    return dict(sorted(out.items()))


def load() -> dict:
    return json.loads(STATIC.read_text(encoding="utf-8")) if STATIC.exists() else {"matches": [], "people": {}}


if __name__ == "__main__":
    data = build(TM())
    STATIC.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    ms = data["matches"]
    print(len(ms), "partite;", sum(1 for m in ms if m["gid"]), "abbinate a Transfermarkt;",
          sum(1 for m in ms if len(m["lineups"]) == 2), "con le due formazioni;", len(data["people"]), "persone senza Transfermarkt")
    ids = [p["id"] for m in ms for lu in m["lineups"].values() for p in lu]
    print(sum(1 for i in ids if i.startswith("tm:")), "presenze abbinate a Transfermarkt su", len(ids))

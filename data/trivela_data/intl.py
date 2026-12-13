"""Line-ups of the World Cups and the Euros (SPEC §0.10, v19): the starting elevens that the Transfermarkt dataset
does not have before 2026.

Sources (decisions of the user, recorded in the SPEC), both CC BY-SA 4.0:
- World Cups 2006–2022: the Fjelstul World Cup Database, `jfjelstul/worldcup` (© 2023 Joshua C. Fjelstul, Ph.D.),
  pinned commit WC_COMMIT;
- Euros 2008–2024: the English Wikipedia (articles of the groups, knockout stage, final and squads), pinned revisions
  about.euro.pages (PR 38: it replaced bokamosho98/EURO-1960-2024, which declares no licence and copies UEFA's data).

Every player is imported with the name the source gives, whether Transfermarkt knows him or not (decision of the
user: no half measures). A player is tied to his Transfermarkt id only when name and date of birth agree (or the
date of birth, the national team and the surname agree, and only one Transfermarkt player fits); otherwise he gets an
id of his own, `x:p:<hash>`, the same in both sources for the same name and date of birth. A match is tied to the
Transfermarkt game of the same day between the same two teams.

Everything is public: data/static/intl_lineups.json (intl_store.py), with the licence and the exact version of every
input in `about`. It is rebuilt from a Transfermarkt layer that sees only its World Cup part (deterministic).

    uv run python -m trivela_data.intl            # downloads (cache) and rewrites data/static/intl_lineups.json
"""

from __future__ import annotations

import csv
import datetime as dt
import difflib
import hashlib
import io
import json
import urllib.request
from collections import defaultdict

from . import intl_store, wp_euro
from .paths import ROOT
from .tm_core import TM, USER_AGENT, norm

WC_COMMIT = "35a8667f518b07469182ae16d35574dd0e7a00fb"
WC_URL = f"https://raw.githubusercontent.com/jfjelstul/worldcup/{WC_COMMIT}/data-csv/"
WC_YEARS = (2006, 2010, 2014, 2018, 2022)
EURO_YEARS = wp_euro.YEARS
CACHE = ROOT / "cache" / "intl"
STATIC = intl_store.PUBLIC
# the files read from the World Cup repository, checked by sha256 against the public file
WC_FILES = {n: n for n in ("players.csv", "matches.csv", "player_appearances.csv", "goals.csv")}
PUBLIC_LICENCE = ("CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Mondiali 2006-2022: dati del Fjelstul World Cup Database (© 2023 Joshua C. Fjelstul, "
                  "Ph.D., https://github.com/jfjelstul/worldcup, CC BY-SA 4.0). Europei 2008-2024: dati tratti dalle voci "
                  "della Wikipedia in inglese (contributori di en.wikipedia.org, CC BY-SA 4.0), revisioni in about.euro.pages. "
                  "Adattati da Trivela: abbinamento agli ID Transfermarkt e nomi dei ruoli.")

SRC_WC = {"family": "fjelstul", "label": "Fjelstul World Cup Database (CC BY-SA 4.0)", "url": "https://github.com/jfjelstul/worldcup"}
SRC_EURO = {"family": "wikipedia", "label": "Wikipedia, voci degli Europei 2008-2024 (CC BY-SA 4.0)",
            "url": "https://en.wikipedia.org/wiki/UEFA_European_Championship"}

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


def _wc(name: str) -> str:
    return fetch(WC_URL + WC_FILES[name], CACHE / "wc" / WC_COMMIT[:12] / name)


# the Wikipedia revisions read for the Euros: those recorded in the file (a rebuild reads the same pages), or the
# current ones when the file is refreshed (static_refresh sets EURO_PAGES from wp_euro.pin())
EURO_PAGES: dict[str, dict] | None = None
_EURO_CACHE: dict[str, tuple] = {}


def euro_pages() -> dict[str, dict]:
    if EURO_PAGES is not None:
        return EURO_PAGES
    about = json.loads(STATIC.read_text(encoding="utf-8")).get("about", {}).get("euro", {})
    if not about.get("pages"):
        raise RuntimeError("data/static/intl_lineups.json records no Wikipedia revision for the Euros (about.euro.pages)")
    return about["pages"]


def _euro() -> tuple[list[dict], dict]:
    pages = euro_pages()
    key = json.dumps(pages, sort_keys=True)
    if key not in _EURO_CACHE:
        _EURO_CACHE[key] = wp_euro.all_tournaments(pages)
    return _EURO_CACHE[key]


def file_hashes() -> dict[str, str]:
    """sha256 of every World Cup file read at the pinned commit (downloaded once into the cache)."""
    return {n: hashlib.sha256(_wc(n).encode("utf-8")).hexdigest() for n in sorted(WC_FILES)}


def rows(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def team_key(name: str) -> str:
    k = norm(name).replace("&", "and")
    return TEAM_ALIASES.get(k, k)


def person_id(name: str, dob: str) -> str:
    return "x:p:" + hashlib.sha1(f"{norm(name)}|{dob}".encode()).hexdigest()[:10]


def load_sources() -> list[dict]:
    """Matches with the two starting elevens and the substitutes who came on, both sources, as plain dicts."""
    out = []
    wc_players = {r["player_id"]: r for r in rows(_wc("players.csv"))}
    wc_matches = {r["match_id"]: r for r in rows(_wc("matches.csv"))}
    apps = defaultdict(list)
    for r in rows(_wc("player_appearances.csv")):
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
                                           "pos": POS.get(r["position_code"], ""), "start": r["starter"] == "1"})
        out.append({"src": "wc", "comp": "FIWC", "year": int(m["tournament_id"][3:]), "date": m["match_date"], "stage": m["stage_name"],
                    "home": m["home_team_name"], "away": m["away_team_name"], "lineups": lu})
    out += _euro()[0]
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
        if not cands and dob:
            # the two sources disagree on the day of birth (Yann Sommer 7 or 17 December 1988): the only player of
            # that country with the same surname born within a month of it
            last = norm(name).split()[-1:]
            d = dt.date.fromisoformat(dob)
            cands = {pid for k in range(-31, 32) for pid in by_dob.get(str(d + dt.timedelta(days=k)), ())
                     if set(last) <= set(norm(t.players[pid]["name"]).split()) and team_key(t.players[pid]["nat"] or "") == team_key(team)}
        if not cands and dob:
            # the same day of birth and country, the surname spelt another way (Husiev / Gusev, Semyonov / Semenov)
            last = (norm(name).split() or [""])[-1]
            cands = {pid for pid in by_dob.get(dob, ()) if team_key(t.players[pid]["nat"] or "") == team_key(team)
                     and max(difflib.SequenceMatcher(None, last, (norm(t.players[pid]["name"]).split() or [""])[-1]).ratio(),
                             difflib.SequenceMatcher(None, norm(name), norm(t.players[pid]["name"])).ratio()) >= 0.75}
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
        matches.append(rec)
    tm_names = name_scorers(t, matches)
    # a person of the line-ups who is a named scorer above is that Transfermarkt id, not a new one
    by_key = {person_id(v["name"], v["dob"]): f"tm:p:{pid}" for pid, v in tm_names.items()}
    for m in matches:
        for lu in m["lineups"].values():
            for pl in lu:
                if pl["id"] in by_key:
                    pl["id"] = by_key[pl["id"]]
    people = {k: v for k, v in people.items() if k not in by_key}
    return {"licence": PUBLIC_LICENCE, "tm_names": tm_names,
            "about": {"wc": {**SRC_WC, "commit": WC_COMMIT, "licence": "CC BY-SA 4.0", "author": "© 2023 Joshua C. Fjelstul, Ph.D.",
                             "files": file_hashes()},
                      "euro": {**SRC_EURO, "licence": wp_euro.LICENCE, "author": wp_euro.ATTRIBUTION,
                               "pages": {t: dict(v) for t, v in sorted(euro_pages().items())}}},
            "matches": matches, "people": dict(sorted(people.items()))}


def source_goals() -> dict[tuple, list[tuple[int, str, str, str]]]:
    """(competition, date, home, away) -> [(minute, scoring team, name, date of birth)], own goals left out."""

    out: dict[tuple, list] = defaultdict(list)
    wc_players = {r["player_id"]: r for r in rows(_wc("players.csv"))}
    wc_matches = {r["match_id"]: r for r in rows(_wc("matches.csv"))}
    for r in rows(_wc("goals.csv")):
        if r["tournament_id"] not in {f"WC-{y}" for y in WC_YEARS} or r["own_goal"] == "1":
            continue
        m = wc_matches[r["match_id"]]
        p = wc_players[r["player_id"]]
        given = "" if p["given_name"] == "not applicable" else p["given_name"]
        out[("FIWC", m["match_date"], m["home_team_name"], m["away_team_name"])].append(
            (int(r["minute_regulation"]) + int(r["minute_stoppage"] or 0), r["team_name"], f"{given} {p['family_name']}".strip(), p["birth_date"]))
    for k, lst in _euro()[1].items():
        out[k].extend(lst)
    return out


def name_scorers(t: TM, matches: list[dict]) -> dict[str, dict]:
    """Transfermarkt scorers of the World Cups and the Euros that the players' table does not know (players who
    stopped before 2012): the source tells who scored at that minute for that team in that match. Only one-to-one
    matches: a Transfermarkt id gets a name when every one of its goals points to the same source player."""
    goals = source_goals()
    votes: dict[int, set] = defaultdict(set)
    src_of: dict[int, str] = {}
    for m in matches:
        if not m["gid"]:
            continue
        src = goals.get((m["comp"], m["date"], m["home"], m["away"]), [])
        tm_side = {m.get("tm_home"): m["home"], m.get("tm_away"): m["away"]}
        for minute, club, pid in t.q("select minute, club, pid from goal where gid = ? and not own", m["gid"]):
            if t.known(pid) and int(pid) not in t.intl_named:
                continue  # the dataset knows him (the ones named here last time are named again, the same way)
            team = tm_side.get(int(club))
            # the same minute (give or take two); failing that, a stoppage-time goal that Transfermarkt files at 45/90/105/120
            cands = {(n, d) for mm, tm, n, d in src if tm == team and abs(mm - int(minute)) <= 2}
            if not cands and int(minute) in (45, 90, 105, 120):
                cands = {(n, d) for mm, tm, n, d in src if tm == team and 0 < mm - int(minute) <= 15}
            votes[int(pid)].add(next(iter(cands)) if len(cands) == 1 else None)
            src_of.setdefault(int(pid), m["src"])
    out = {}
    for pid, v in votes.items():
        if len(v) == 1 and None not in v:
            name, dob = next(iter(v))
            out[str(pid)] = {"name": name, "dob": dob, "src": src_of[pid]}
    return dict(sorted(out.items()))


def _dump(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"))


def write(full: dict) -> None:
    STATIC.write_text(_dump(full), encoding="utf-8")


def build_cold() -> dict:
    """The whole file from its pinned inputs, with a Transfermarkt layer that sees only the World Cup part of the
    current file (intl_store.SCOPE_ENV): the same inputs give the same file on every runner."""
    import os
    old = os.environ.get(intl_store.SCOPE_ENV)
    os.environ[intl_store.SCOPE_ENV] = "wc"
    try:
        return build(TM())
    finally:
        if old is None:
            os.environ.pop(intl_store.SCOPE_ENV, None)
        else:
            os.environ[intl_store.SCOPE_ENV] = old


def load() -> dict:
    """The line-ups of the World Cups and the Euros (data/static/intl_lineups.json)."""
    return intl_store.load()


if __name__ == "__main__":
    data = build_cold()
    write(data)
    ms = data["matches"]
    print(len(ms), "partite;", sum(1 for m in ms if m["gid"]), "abbinate a Transfermarkt;",
          sum(1 for m in ms if len(m["lineups"]) == 2), "con le due formazioni;", len(data["people"]), "persone senza Transfermarkt")
    ids = [p["id"] for m in ms for lu in m["lineups"].values() for p in lu]
    print(sum(1 for i in ids if i.startswith("tm:")), "presenze abbinate a Transfermarkt su", len(ids))

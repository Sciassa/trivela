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

Licences (PR 38): the two sources are stored apart (intl_store.py). The World Cups (Fjelstul, CC BY-SA 4.0) are the
public, versioned data/static/intl_lineups.json; the Euros (bokamosho98, no licence declared) are never versioned or
published: `ensure_private` rebuilds them into data/cache/intl/euro_lineups.json from the pinned commit (files checked
by sha256) whenever they are missing or were built from other inputs.

    uv run python -m trivela_data.intl            # downloads (cache), writes the public file and the private Euros
    uv run python -m trivela_data.intl --private  # only (re)builds the private Euros for the current public file
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import re
import urllib.request
from collections import defaultdict

from . import intl_store
from .paths import ROOT
from .tm_core import TM, USER_AGENT, norm

WC_COMMIT = "35a8667f518b07469182ae16d35574dd0e7a00fb"
EURO_COMMIT = "558e532a3da756e717eb35c2d53509863241b3b6"
WC_URL = f"https://raw.githubusercontent.com/jfjelstul/worldcup/{WC_COMMIT}/data-csv/"
EURO_URL = f"https://raw.githubusercontent.com/bokamosho98/EURO-1960-2024/{EURO_COMMIT}/"
WC_YEARS = (2006, 2010, 2014, 2018, 2022)
EURO_YEARS = (2008, 2012, 2016, 2020, 2024)
CACHE = ROOT / "cache" / "intl"
STATIC = intl_store.PUBLIC
# the files read from each repository (path in the repository), checked by sha256 against the public file
WC_FILES = {n: n for n in ("players.csv", "matches.csv", "player_appearances.csv", "goals.csv")}
EURO_FILES = {"euro_lineups.csv": "ORIGINNAL%20CSV%20FILES/euro_lineups.csv",
              **{f"{y}.csv": f"matches/matches/euro/{y}.csv" for y in EURO_YEARS}}
PUBLIC_LICENCE = ("CC BY-SA 4.0. Contiene dati del Fjelstul World Cup Database (© 2023 Joshua C. Fjelstul, Ph.D., "
                  "https://github.com/jfjelstul/worldcup, CC BY-SA 4.0), adattati da Trivela: abbinamento agli ID "
                  "Transfermarkt e nomi dei ruoli. Gli Europei (bokamosho98, licenza non dichiarata) non sono in "
                  "questo file: si ricostruiscono dal commit indicato in about.euro e non si ridistribuiscono.")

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


def _wc(name: str) -> str:
    return fetch(WC_URL + WC_FILES[name], CACHE / "wc" / WC_COMMIT[:12] / name)


def _euro(name: str) -> str:
    return fetch(EURO_URL + EURO_FILES[name], CACHE / "euro" / EURO_COMMIT[:12] / name)


def file_hashes() -> dict[str, dict[str, str]]:
    """sha256 of every source file read at the pinned commits (downloaded once into the cache)."""
    return {"wc": {n: hashlib.sha256(_wc(n).encode("utf-8")).hexdigest() for n in sorted(WC_FILES)},
            "euro": {n: hashlib.sha256(_euro(n).encode("utf-8")).hexdigest() for n in sorted(EURO_FILES)}}


def rows(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def team_key(name: str) -> str:
    k = norm(name).replace("&", "and")
    return TEAM_ALIASES.get(k, k)


def person_id(name: str, dob: str) -> str:
    return "x:p:" + hashlib.sha1(f"{norm(name)}|{dob}".encode()).hexdigest()[:10]


def load_sources() -> list[dict]:
    """Matches with the two starting elevens (and the bench where the source has it), both sources, as plain dicts."""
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
    lineups = defaultdict(list)
    for r in rows(_euro("euro_lineups.csv")):
        if r["year"] and int(r["year"]) in EURO_YEARS:
            lineups[r["id_match"]].append(r)
    for y in EURO_YEARS:
        for m in rows(_euro(f"{y}.csv")):
            lst = lineups.get(m["id_match"], [])
            lu = {"home": [], "away": []}
            for r in lst:
                s = "home" if r["country_code"] == m["home_team_code"] else "away" if r["country_code"] == m["away_team_code"] else None
                if not s:
                    continue
                num = re.sub(r"\.0$", "", r["jersey_namber"] or "")
                lu[s].append({"name": r["name"].strip(), "dob": r["birth_date"], "num": int(num) if num.isdigit() else None,
                              "pos": POS.get(r["position_field"] or r["position_national"], ""), "start": r["start"] == "field"})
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
    return {"tm_names": tm_names, "about": {"wc": {**SRC_WC, "commit": WC_COMMIT, "licence": "CC BY-SA 4.0", "author": "© 2023 Joshua C. Fjelstul, Ph.D."},
                      "euro": {**SRC_EURO, "commit": EURO_COMMIT, "licence": "non dichiarata: usata per decisione dell'utente (SPEC §0.10)"}},
            "matches": matches, "people": dict(sorted(people.items()))}


def source_goals() -> dict[tuple, list[tuple[int, str, str, str]]]:
    """(competition, date, home, away) -> [(minute, scoring team, name, date of birth)], own goals left out."""
    import ast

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
    for y in EURO_YEARS:
        dob = {(r["name"].strip(), r["country_code"]): r["birth_date"] for r in rows(_euro("euro_lineups.csv")) if r["year"] == str(y)}
        for m in rows(_euro(f"{y}.csv")):
            for gl in ast.literal_eval(m["goals"]) if m["goals"] else []:
                if gl.get("goal_type") == "OWN_GOAL":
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


def split(full: dict) -> tuple[dict, dict]:
    """(public, private) by provenance: public = every record whose content comes from Fjelstul (World Cup matches,
    the people who appear in them, the names Fjelstul's goals give to Transfermarkt scorers); private = the Euros."""
    wc_scorers = {(n, d) for k, lst in source_goals().items() if k[0] == "FIWC" for _, _, n, d in lst}
    wc_ids = {p["id"] for m in full["matches"] if m["src"] == "wc" for lu in m["lineups"].values() for p in lu}
    public = {"licence": PUBLIC_LICENCE,
              "tm_names": {k: v for k, v in full["tm_names"].items() if (v["name"], v["dob"]) in wc_scorers},
              "about": full["about"],
              "matches": [m for m in full["matches"] if m["src"] == "wc"],
              "people": {k: v for k, v in full["people"].items() if k in wc_ids}}
    private = {"tm_names": {k: v for k, v in full["tm_names"].items() if k not in public["tm_names"]},
               "matches": [m for m in full["matches"] if m["src"] != "wc"],
               "people": {k: v for k, v in full["people"].items() if k not in public["people"]}}
    return public, private


def _dump(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"))


def write(full: dict, *, tm_db_sha256: str | None, public: bool = True) -> None:
    """Write the public file (when `public`) and the private Euros, the latter keyed to the exact inputs."""
    pub, priv = split(full)
    if public:
        hashes = file_hashes()
        pub["about"] = {k: dict(v) for k, v in pub["about"].items()}
        pub["about"]["wc"]["files"] = hashes["wc"]
        pub["about"]["euro"]["files"] = hashes["euro"]
        STATIC.write_text(_dump(pub), encoding="utf-8")
    priv = {"built_from": intl_store.private_key(STATIC.read_bytes(), tm_db_sha256), **priv}
    intl_store.PRIVATE.parent.mkdir(parents=True, exist_ok=True)
    intl_store.PRIVATE.write_text(_dump(priv), encoding="utf-8")


def tm_db_sha256() -> str:
    from .tm_core import TM_DB
    h = hashlib.sha256()
    with open(TM_DB, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def ensure_private(digest: str | None = None) -> None:
    """Rebuild the private Euros if missing or built from other inputs: from the commits and the files' sha256 that
    the public file records, with a Transfermarkt layer that sees the public line-ups only (deterministic)."""
    import os
    global EURO_COMMIT, EURO_URL, WC_COMMIT, WC_URL
    digest = digest or tm_db_sha256()
    try:
        intl_store.load(digest)
        return
    except intl_store.PrivateMissing:
        pass
    about = json.loads(STATIC.read_text(encoding="utf-8"))["about"]
    WC_COMMIT, EURO_COMMIT = about["wc"]["commit"], about["euro"]["commit"]
    WC_URL = f"https://raw.githubusercontent.com/jfjelstul/worldcup/{WC_COMMIT}/data-csv/"
    EURO_URL = f"https://raw.githubusercontent.com/bokamosho98/EURO-1960-2024/{EURO_COMMIT}/"
    got = file_hashes()
    for fam in ("wc", "euro"):
        want = about[fam].get("files")
        if not want or want != got[fam]:
            bad = sorted(n for n in (want or got[fam]) if not want or want.get(n) != got[fam].get(n))
            raise RuntimeError(f"{fam} source files at {about[fam]['commit']} are not the recorded ones: {bad}")
    old = os.environ.get(intl_store.PUBLIC_ONLY_ENV)
    os.environ[intl_store.PUBLIC_ONLY_ENV] = "1"
    try:
        full = build(TM())
    finally:
        if old is None:
            os.environ.pop(intl_store.PUBLIC_ONLY_ENV, None)
        else:
            os.environ[intl_store.PUBLIC_ONLY_ENV] = old
    write(full, tm_db_sha256=digest, public=False)
    intl_store.load(digest)                       # the result must now be valid


def load() -> dict:
    """The full line-ups (public World Cups + private Euros), building the private part when needed."""
    if intl_store.public_only():
        return intl_store.load(require_private=False)
    digest = tm_db_sha256()
    ensure_private(digest)
    return intl_store.load(digest)


if __name__ == "__main__":
    import os
    import sys
    if "--private" in sys.argv:
        ensure_private()
        print(intl_store.PRIVATE)
        raise SystemExit(0)
    os.environ[intl_store.PUBLIC_ONLY_ENV] = "1"        # a full refresh is always built cold (deterministic)
    data = build(TM())
    write(data, tm_db_sha256=tm_db_sha256())
    ms = data["matches"]
    print(len(ms), "partite;", sum(1 for m in ms if m["gid"]), "abbinate a Transfermarkt;",
          sum(1 for m in ms if len(m["lineups"]) == 2), "con le due formazioni;", len(data["people"]), "persone senza Transfermarkt")
    ids = [p["id"] for m in ms for lu in m["lineups"].values() for p in lu]
    print(sum(1 for i in ids if i.startswith("tm:")), "presenze abbinate a Transfermarkt su", len(ids))

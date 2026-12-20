"""The men's World Cups 1930–2002 (SPEC §0.16, M02): matches, goals, shoot-outs, squads, appearances, managers and
awards of the Fjelstul World Cup Database, the source already used for the line-ups from 2006 (intl.py), at the same
pinned commit. One public file, `data/static/wc_history.json`, CC BY-SA 4.0 with the attribution in `about`.

Perimeter (men's football only): an explicit list of tournament ids (`TOURNAMENTS`), never a filter by year: the
source also holds the women's World Cups (WC-1991, WC-1995, …) under the same id scheme. Every row of another
tournament is dropped while the source is read, before anything is written; the build also refuses a listed tournament
that the source does not call «Men's», and a player the source marks as female.

What the source gives, and nothing more is derived:
- squads for every edition (shirt numbers from 1954; before, the source has none: `null`, never 0);
- who played, who started and who came on: from 1970 only (`appearances`); before 1970 a squad is not a line-up;
- goals with own goals and penalties marked; the kicks of a shoot-out are a separate list and are never goals.

Identity: a player is the source's own `player_id`. His public id is the Transfermarkt one only when name and date of
birth agree with exactly one Transfermarkt player, or when intl_lineups.json already ties the same name and date of
birth (the same person at the World Cups from 2006); otherwise `x:p:<hash of name and date of birth>`, the id scheme
of intl.py. Two people of the file with the same name, or a person without a date of birth, are marked (`amb`) and are
never the answer of a question (gen_mondiali.py).

    uv run python -m trivela_data.wc_history     # downloads the pinned files (cache) and rewrites the static file
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict

from . import intl, intl_store
from .paths import ROOT
from .tm_core import norm

COMMIT = intl.WC_COMMIT
URL = f"https://raw.githubusercontent.com/jfjelstul/worldcup/{COMMIT}/data-csv/"
PUBLIC = ROOT / "static" / "wc_history.json"
# the men's World Cups before 2006, by the id of the source (an allowlist: the women's cups share the id scheme)
TOURNAMENTS = ("WC-1930", "WC-1934", "WC-1938", "WC-1950", "WC-1954", "WC-1958", "WC-1962", "WC-1966", "WC-1970",
               "WC-1974", "WC-1978", "WC-1982", "WC-1986", "WC-1990", "WC-1994", "WC-1998", "WC-2002")
FILES = ("tournaments.csv", "matches.csv", "goals.csv", "penalty_kicks.csv", "squads.csv", "player_appearances.csv",
         "players.csv", "manager_appointments.csv", "award_winners.csv", "tournament_standings.csv")
LICENCE = ("CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Mondiali maschili 1930-2002: dati del Fjelstul "
           "World Cup Database (© 2023 Joshua C. Fjelstul, Ph.D., https://github.com/jfjelstul/worldcup), selezionati e "
           "adattati: solo i tornei maschili elencati in `about.tournaments`, identificativi dei giocatori riconciliati.")
MISSING = {"", "not available", "not applicable", "NA"}


class OutOfPerimeter(ValueError):
    """The source disagrees with the allowlist (a listed tournament is not a men's one, a female player in it)."""


def _read(name: str) -> str:
    return intl.fetch(URL + name, intl.CACHE / "wc" / COMMIT[:12] / name)


def _rows(name: str, texts: dict[str, str] | None = None) -> list[dict]:
    """The rows of one file that belong to the listed tournaments (players.csv has no tournament: all its rows)."""
    rows = intl.rows(texts[name] if texts is not None else _read(name))
    if rows and "tournament_id" in rows[0]:
        rows = [r for r in rows if r["tournament_id"] in TOURNAMENTS]
    return rows


def _int(v: str) -> int | None:
    return int(v) if v not in MISSING and v.lstrip("-").isdigit() else None


def _shirt(v: str) -> int | None:
    """A documented shirt number, or nothing: the source writes 0 where it has none (every squad before 1954)."""
    n = _int(v)
    return n if n and n > 0 else None


def _name(r: dict) -> str:
    given = "" if r["given_name"] in MISSING else r["given_name"]
    return f"{given} {r['family_name']}".strip()


def _known_ids() -> dict[tuple[str, str], str]:
    """(name, date of birth) -> public id already used by intl_lineups.json for the same person (World Cups 2006–22)."""
    out = {}
    for m in intl_store.load().get("matches", []):
        if m.get("src") != "wc":
            continue
        for lu in m["lineups"].values():
            for p in lu:
                out[(norm(p["name"]), p.get("dob") or "")] = p["id"]
    return out


def build(tm_players: dict | None = None, texts: dict[str, str] | None = None, known: dict | None = None) -> dict:
    """The file. `tm_players`: pid -> {name, dob} of Transfermarkt (None: nobody is tied). `texts`: the source files
    as text (tests); `known`: the ids of intl_lineups.json (tests)."""
    tours = _rows("tournaments.csv", texts)
    if {t["tournament_id"] for t in tours} != set(TOURNAMENTS):
        raise OutOfPerimeter("the source does not hold every listed tournament")
    bad = [t["tournament_id"] for t in tours if "Men's" not in t["tournament_name"] or "Women" in t["tournament_name"]]
    if bad:
        raise OutOfPerimeter(f"not a men's tournament: {bad}")
    squads = _rows("squads.csv", texts)
    apps = _rows("player_appearances.csv", texts)
    goals = _rows("goals.csv", texts)
    kicks = _rows("penalty_kicks.csv", texts)
    wanted = {r["player_id"] for r in squads} | {r["player_id"] for r in apps} | {r["player_id"] for r in goals}
    src_people = {r["player_id"]: r for r in _rows("players.csv", texts) if r["player_id"] in wanted}
    women = [k for k, r in src_people.items() if r["female"] not in ("0", "")]
    if women:
        raise OutOfPerimeter(f"female players in the listed tournaments: {women[:5]}")

    # ---- identities ---------------------------------------------------------------------------------------------
    known = _known_ids() if known is None else known
    by_full = defaultdict(set)
    for pid, p in (tm_players or {}).items():
        if p.get("dob"):
            by_full[(norm(p["name"]), str(p["dob"])[:10])].add(pid)
    names = Counter(norm(_name(r)) for r in src_people.values())
    people, pub = {}, {}
    for fid in sorted(src_people):
        r = src_people[fid]
        name, dob = _name(r), ("" if r["birth_date"] in MISSING else r["birth_date"])
        amb = [k for k, on in (("homonym", names[norm(name)] > 1), ("no_dob", not dob)) if on]
        cands = by_full.get((norm(name), dob), set()) if dob else set()
        if dob and (norm(name), dob) in known:
            pid = known[(norm(name), dob)]
        elif len(cands) == 1:
            pid = f"tm:p:{next(iter(cands))}"
        else:
            # without a date of birth the hash of the name alone would merge two people: the source's id goes in it
            pid = intl.person_id(name, dob or f"fjelstul:{fid}")
        pub[fid] = pid
        rec = {"name": name, "dob": dob or None, "fid": fid}
        if amb:
            rec["amb"] = amb
        if pid in people and people[pid]["fid"] != fid:
            # two source players on one public id (the same name and date of birth twice): neither can be an answer
            people[pid].setdefault("amb", []).append("same_id")
            continue
        people[pid] = rec

    # ---- tournaments, matches -----------------------------------------------------------------------------------
    standings = defaultdict(list)
    for r in sorted(_rows("tournament_standings.csv", texts), key=lambda r: (r["tournament_id"], int(r["position"]))):
        standings[r["tournament_id"]].append(r["team_name"])
    managers = defaultdict(lambda: defaultdict(list))
    for r in _rows("manager_appointments.csv", texts):
        managers[r["tournament_id"]][r["team_name"]].append(_name(r))
    awards = defaultdict(list)
    for r in _rows("award_winners.csv", texts):
        if r["player_id"] in pub:
            awards[r["tournament_id"]].append({"award": r["award_name"], "player": pub[r["player_id"]], "team": r["team_name"],
                                               "shared": r["shared"] == "1"})
    tournaments = [{"id": t["tournament_id"], "year": int(t["year"]), "name": t["tournament_name"], "host": t["host_country"],
                    "winner": t["winner"], "teams": int(t["count_teams"]), "standings": standings[t["tournament_id"]],
                    "managers": {k: v for k, v in sorted(managers[t["tournament_id"]].items())},
                    "awards": awards[t["tournament_id"]]}
                   for t in sorted(tours, key=lambda t: t["tournament_id"])]
    matches = []
    for m in sorted(_rows("matches.csv", texts), key=lambda m: (m["match_date"], m["match_id"])):
        shoot = m["penalty_shootout"] == "1"
        matches.append({"id": m["match_id"], "t": m["tournament_id"], "date": m["match_date"], "stage": m["stage_name"],
                        "group": None if m["group_name"] in MISSING else m["group_name"], "home": m["home_team_name"],
                        "away": m["away_team_name"], "hs": int(m["home_team_score"]), "as": int(m["away_team_score"]),
                        "et": m["extra_time"] == "1", "replay": m["replay"] == "1",
                        "pens": [int(m["home_team_score_penalties"]), int(m["away_team_score_penalties"])] if shoot else None,
                        "result": m["result"]})
    ids = {m["id"] for m in matches}

    # ---- goals (never the kicks of a shoot-out), kicks, squads, appearances --------------------------------------
    gl = [{"m": g["match_id"], "team": g["team_name"], "p": pub[g["player_id"]], "pteam": g["player_team_name"],
           "min": _int(g["minute_regulation"]), "plus": _int(g["minute_stoppage"]) or 0, "own": g["own_goal"] == "1",
           "pen": g["penalty"] == "1"} for g in goals]
    ks = [{"m": k["match_id"], "team": k["team_name"], "p": pub[k["player_id"]], "ok": k["converted"] == "1"}
          for k in kicks if k["player_id"] in pub]
    sq = defaultdict(lambda: defaultdict(list))
    for r in squads:
        sq[r["tournament_id"]][r["team_name"]].append({"p": pub[r["player_id"]], "num": _shirt(r["shirt_number"]),
                                                       "pos": intl.POS.get(r["position_code"], "")})
    ap = defaultdict(lambda: defaultdict(list))
    for r in apps:
        ap[r["match_id"]][r["team_name"]].append({"p": pub[r["player_id"]], "num": _shirt(r["shirt_number"]),
                                                  "pos": intl.POS.get(r["position_code"], ""), "start": r["starter"] == "1"})
    if not {g["m"] for g in gl} | set(ap) <= ids:
        raise ValueError("a goal or an appearance of a match that is not in the file")
    return {"licence": LICENCE,
            "about": {"source": "Fjelstul World Cup Database", "url": "https://github.com/jfjelstul/worldcup", "commit": COMMIT,
                      "licence": "CC BY-SA 4.0", "author": "© 2023 Joshua C. Fjelstul, Ph.D.", "tournaments": list(TOURNAMENTS),
                      "files": {n: hashlib.sha256((texts[n] if texts is not None else _read(n)).encode("utf-8")).hexdigest()
                                for n in FILES},
                      "notes": "Presenze e titolari dal 1970; numeri di maglia dal 1954; i rigori della serie finale non sono gol."},
            "tournaments": tournaments, "matches": matches, "goals": gl, "shootout": ks,
            "squads": {t: {k: v for k, v in sorted(d.items())} for t, d in sorted(sq.items())},
            "appearances": {m: {k: v for k, v in sorted(d.items())} for m, d in sorted(ap.items())},
            "people": dict(sorted(people.items()))}


def load() -> dict:
    return json.loads(PUBLIC.read_text(encoding="utf-8"))


def counts(d: dict) -> dict[str, int]:
    """The figures of the file, as the source audit counts them (docs/data-pipeline/reports/m02-mondiali-storici.md)."""
    apps = [p for m in d["appearances"].values() for lu in m.values() for p in lu]
    return {"tournaments": len(d["tournaments"]), "matches": len(d["matches"]), "goals": len(d["goals"]),
            "own_goals": sum(g["own"] for g in d["goals"]), "penalty_goals": sum(g["pen"] for g in d["goals"]),
            "shootout_kicks": len(d["shootout"]), "squad_entries": sum(len(v) for t in d["squads"].values() for v in t.values()),
            "appearances": len(apps), "starters": sum(p["start"] for p in apps),
            "elevens": sum(1 for m in d["appearances"].values() for lu in m.values() if sum(p["start"] for p in lu) == 11),
            "people": len(d["people"]), "people_tm": sum(k.startswith("tm:p:") for k in d["people"]),
            "people_ambiguous": sum(1 for p in d["people"].values() if p.get("amb"))}


if __name__ == "__main__":
    from .tm_core import TM
    t = TM()
    data = build({pid: {"name": p["name"], "dob": p["dob"]} for pid, p in t.players.items()})
    PUBLIC.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(counts(data), PUBLIC.stat().st_size, "bytes")

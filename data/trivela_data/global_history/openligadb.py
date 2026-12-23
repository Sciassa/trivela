"""OpenLigaDB: Bundesliga and DFB-Pokal of the current season, in an archive of its own (data/warehouse/openligadb.duckdb).

The licence is the ODbL 1.0: a database derived from it must stay ODbL and name the source, while the warehouse takes facts from
Wikipedia (CC BY-SA 4.0). So nothing goes from here into history.duckdb (`build.catalogue` refuses an ODbL source) and nothing of the
warehouse comes in here: only identities, from Wikidata and Transfermarkt (CC0). The two are compared, never merged.

The service is live and has no versions: data/history/openligadb.json records the day and the checksum of the reading, not the data.
Only the two men's competitions listed in LEAGUES are ever asked for."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import duckdb

from . import clubs, comps, coverage, net, people, reconcile
from .store import CACHE, DB, HERE, OUT, PLATFORM, ROOT, WAREHOUSE, Batch, Register, bulk, create

SOURCE = "openligadb"
ARCHIVE = WAREHOUSE / "openligadb.duckdb"
FILES = CACHE / SOURCE
SQUADS = FILES / "squads.json"
READING = OUT / "openligadb.json"
REPORT = ROOT.parent / "docs" / "history" / "HISTORICAL_OPENLIGADB.md"
PLAYERS = WAREHOUSE / "gold" / "transfermarkt_compat.duckdb"
LEAGUES = {"bl1": ("GER.BL", "1. Fußball-Bundesliga"), "dfb": ("GER.CUP", "DFB Pokal")}      # shortcut: (competition, how its name must start)
NOTICE = "Contains information from OpenLigaDB (https://www.openligadb.de), made available here under the Open Database License (ODbL) 1.0"


def catalogue() -> list[dict]:
    with (HERE / "sources_odbl.csv").open(encoding="utf-8") as f:
        return [{k: v or None for k, v in r.items()} for r in csv.DictReader(f)]


def finished(m: dict) -> bool:
    return bool(m["matchIsFinished"] and "After90Minutes" in results(m))


def results(m: dict) -> dict[str, tuple[int, int]]:
    return {r["resultTypeKind"]: (r["pointsTeam1"], r["pointsTeam2"]) for r in m["matchResults"]}


def fetch(y: int = comps.CURRENT, log=print) -> dict:
    """One request for each competition, then the squads of its clubs (Wikidata). A new reading takes the place of the old one."""
    out = {"source": "https://api.openligadb.de", "licence": "ODbL 1.0", "read": date.today().isoformat(), "files": {}}
    met: set[str] = set()
    for league in LEAGUES:
        name = f"{league}-{y}.json"
        fresh = FILES / f"{name}.new"
        fresh.unlink(missing_ok=True)
        sha = net.fetch(f"https://api.openligadb.de/getmatchdata/{league}/{y}", fresh)
        ms = check(json.loads(fresh.read_text(encoding="utf-8")), league, y)
        fresh.replace(FILES / name)
        done = [m for m in ms if finished(m)]
        out["files"][name] = {"sha256": sha, "matches": len(ms), "finished": len(done), "last": max((m["matchDateTime"][:10] for m in done), default=None)}
        met |= {q for m in done for t in ("team1", "team2") if (q := club(m[t], y))}
        log(f"{name}: {out['files'][name]}")
    people.fetch(sorted(met), log=log, file=SQUADS)
    READING.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def check(ms: list[dict], league: str, y: int) -> list[dict]:
    """The answer is the competition that was asked for: a women's or youth league under another shortcut can never slip in."""
    for m in ms:
        if m["leagueShortcut"] != league or m["leagueSeason"] != y or not m["leagueName"].startswith(LEAGUES[league][1]) or re.search(r"frauen|junior|\bU\d\d", m["leagueName"], re.IGNORECASE):
            raise ValueError(f"not {league} {y}: {m['leagueShortcut']} {m['leagueSeason']} {m['leagueName']}")
    return ms


def club(t: dict, y: int) -> str | None:
    """The item of a club: the one OpenLigaDB gives and the one of our table must agree; when only one is known, that one."""
    ours = clubs.resolve(t["teamName"], "Germany", y, SOURCE)[0]
    theirs = t.get("wikidataId") or None
    if ours and theirs and clubs.same().get(ours, (ours,))[0] != clubs.same().get(theirs, (theirs,))[0]:
        raise ValueError(f"{t['teamName']}: {theirs} there, {ours} here")
    return ours or theirs


def when(minute: int | None, total: int, ht: int | None, ft: int) -> tuple[int | None, int | None]:
    """(minute, added). The service writes 45+2 as 47 and 90+13 as 103; the half a goal belongs to is told by the score at half time and
    at the 90th. A minute that does not fit its half is unknown."""
    if minute is None or ht is None:
        return None, None
    lo, hi = (1, 45) if total <= ht else (46, 90) if total <= ft else (91, 120)
    if minute < lo or minute > hi + 20:
        return None, None
    return (minute, None) if minute <= hi else (hi, minute - hi)


def read(m: dict) -> dict:
    """Score, shoot-out and goals of a finished match. Shoot-out kicks are listed among the goals, not all of them: they are left out.
    The points «after penalties» include the goals of the match (checked on two matches of 2026/27): the kicks are the difference."""
    r = results(m)
    ft, ht = r["After90Minutes"], r.get("HalfTime")
    end = r.get("AfterExtraTime", ft)
    pens = r.get("AfterPenalties")
    if pens:
        pens = (pens[0] - end[0], pens[1] - end[1])
        if min(pens) < 0 or pens[0] == pens[1] or end[0] != end[1]:
            raise ValueError(f"match {m['matchID']}: shoot-out {r}")
    goals, at = [], (0, 0)
    whole = True
    listed = sorted((g for g in m["goals"] if g["scoreTeam1"] + g["scoreTeam2"] <= sum(end)), key=lambda g: (g["scoreTeam1"] + g["scoreTeam2"], g["goalID"]))
    for g in listed:
        now = (g["scoreTeam1"], g["scoreTeam2"])
        side = {m["team1"]["teamId"]: 0, m["team2"]["teamId"]: 1}.get(g["scoringTeamId"])
        whole &= side is not None and now == (at[0] + (side == 0), at[1] + (side == 1)) and bool((g["goalGetterName"] or "").strip())
        at = now
        if side is not None and (g["goalGetterName"] or "").strip():
            minute, added = when(g["matchMinute"], sum(now), sum(ht) if ht else None, sum(ft))
            goals.append({"side": side, "id": g["goalGetterID"], "name": full(g["goalGetterName"]), "minute": minute, "added": added,
                          "kind": "o" if g["isOwnGoal"] else "p" if g["isPenalty"] else ""})
    whole &= at == end
    return {"hs": end[0], "as": end[1], "ht": ht or (None, None), "ft": ft, "aet": "AfterExtraTime" in r, "pens": pens or (None, None), "goals": goals,
            "told": "complete" if whole else "incomplete" if goals else "none"}


def full(name: str) -> str:
    """« Poulsen, Yussuf» is «Yussuf Poulsen»."""
    last, _, first = name.strip().partition(",")
    return f"{first.strip()} {last.strip()}".strip()


def fits(shown: str, name: str) -> bool:
    """Whether a shown name is that full name: the same words, or «J. Vagnoman» for «Josha Vagnoman». Both already normalised but the initial."""
    k = re.match(r"^([^\W\d_])\.\s*(.+)$", shown)
    if not k:
        return clubs.norm(shown) == name
    return name.startswith(clubs.norm(k[1])) and name.endswith(" " + clubs.norm(k[2]))


class Men:
    """Who played for a club in the season: Wikidata's spells and Transfermarkt's current club. A scorer is linked when exactly one man of his
    club fits the name; two men, or two sources that point to different men, link nobody."""

    def __init__(self, reg: Register, y: int):
        if not SQUADS.exists():
            raise FileNotFoundError(f"{SQUADS}: run fetch-openligadb first")
        self.reg, self.y = reg, y
        self.squads = people.Squads(SQUADS).of
        self.tm: dict[str, list[tuple[str, str]]] = defaultdict(list)
        with duckdb.connect(str(PLAYERS), read_only=True) as con:
            for c, p, n in con.execute("select current_club_id, player_id, name from players where try_cast(last_season as integer) >= ? order by all", [y - 1]).fetchall():
                self.tm[str(c)].append((str(p), clubs.norm(n)))

    def find(self, qid: str | None, tm: str | None, shown: str) -> tuple[dict, str]:
        q = {p for n, xs in self.squads.get(qid or "", {}).items() if fits(shown, n) for p, a, b in xs if (a or b) and (a is None or a <= self.y + 1) and (b is None or b >= self.y)} - self.reg.not_men
        t = {p for p, n in self.tm.get(str(tm), []) if fits(shown, n)}
        if len(q) > 1 or len(t) > 1:
            return {}, "ambiguous"
        one, two = next(iter(q), None), next(iter(t), None)
        if one and two and self.reg.q2tm.get(one, two) != two:
            return {}, "ambiguous"
        return ({"qid": one, "tm": two}, "two squads" if one and two else "wikidata squad" if one else "transfermarkt squad") if one or two else ({}, "unknown")


def load(con, reg: Register, y: int = comps.CURRENT) -> dict:
    b, seen = Batch(SOURCE), Counter()
    reading = json.loads(READING.read_text(encoding="utf-8"))
    men = Men(reg, y)
    said: dict[int, list[tuple[dict, str]]] = defaultdict(list)
    rows: list[tuple[dict, int]] = []
    for league, (comp, _) in LEAGUES.items():
        name = f"{league}-{y}.json"
        raw = (FILES / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != reading["files"][name]["sha256"]:
            raise ValueError(f"{name} is not the recorded reading: run fetch-openligadb again")
        b.doc(name, name, reading["read"], reading["files"][name]["sha256"])
        for m in check(json.loads(raw), league, y):
            if not finished(m):
                seen["not played yet"] += 1
                continue
            r, key, ids, tms = read(m), str(m["matchID"]), [], []
            for t in ("team1", "team2"):
                q = club(m[t], y)
                tid = reg.team(name=m[t]["teamName"], qid=q, tm=clubs.load().get(q or "", {}).get("tm"), key=f"{SOURCE}:{m[t]['teamId']}", country="Germany")
                ids.append(tid), tms.append((q, reg.teams[tid]["tm"]))
            b.add("match", key=key, doc=name, comp=comp, season=comps.label(comp, y), round=m["group"]["groupName"], date=m["matchDateTime"][:10], kickoff=datetime.fromisoformat(m["matchDateTime"]).strftime("%H:%M"),
                  home_id=ids[0], away_id=ids[1], home_name=m["team1"]["teamName"], away_name=m["team2"]["teamName"], hs=r["hs"], a_s=r["as"], ht_h=r["ht"][0], ht_a=r["ht"][1],
                  ft_h=r["ft"][0], ft_a=r["ft"][1], aet=r["aet"], pen_h=r["pens"][0], pen_a=r["pens"][1], status="played", goals_told="complete" if r["hs"] + r["as"] == 0 else r["told"], lineup_told="none")
            for i, g in enumerate(r["goals"]):
                own = g["side"] if g["kind"] != "o" else 1 - g["side"]
                said[g["id"]].append(men.find(*tms[own], g["name"]))
                row = {"key": key, "n": i, "side": g["side"], "name": g["name"], "minute": g["minute"], "added": g["added"], "kind": g["kind"]}
                rows.append((row, g["id"]))
                seen["minute not told"] += g["minute"] is None
    who: dict[int, str] = {}
    shown = {i: r["name"] for r, i in rows}
    for i, xs in sorted(said.items()):                       # one man for each number of the service: his goals must all point to the same one
        found = {(x.get("qid"), x.get("tm")): why for x, why in xs if x}
        qs, ts = {q for q, _ in found if q}, {t for _, t in found if t}
        ok = found and len(qs) < 2 and len(ts) < 2 and not any(why == "ambiguous" for _, why in xs)
        why = min(found.values()) if ok else "ambiguous" if found or any(w == "ambiguous" for _, w in xs) else "unknown"
        who[i] = reg.person(name=shown[i], qid=next(iter(qs), None) if ok else None, tm=next(iter(ts), None) if ok else None, key=(SOURCE, str(i)), evidence=f"name + club + season: {why}" if ok else why)
        seen[f"goals, {why}"] += len(xs)
    for row, i in rows:
        b.add("goal", person_id=who[i], **row)
    return {**b.write(con), **seen}


def build(path: Path | None = None, log=print):
    con = create(path or ARCHIVE)
    bulk(con, "source", catalogue())
    reg = Register(con, PLATFORM)
    log(f"{SOURCE}: {load(con, reg)}")
    reg.write()
    log(f"reconciled: {reconcile.run(con)}")
    coverage.run(con)
    con.execute("checkpoint")
    return con


def compare(archive: Path | None = None, main: Path | None = None) -> dict:
    """The matches both have, looked at side by side; neither is changed."""
    out = {}
    with duckdb.connect() as con:
        con.execute(f"attach '{archive or ARCHIVE}' as o (read_only)")
        con.execute(f"attach '{main or DB}' as h (read_only)")
        for comp in sorted(c for c, _ in LEAGUES.values()):
            season = comps.label(comp, comps.CURRENT)
            n = con.execute("select count(*), max(date), count(*) filter (where goal_state = 'complete' or hs + a_s = 0), sum(hs + a_s) from o.main.match where comp = ? and season = ?", [comp, season]).fetchone()
            h = con.execute("select count(*), max(date), count(*) filter (where goal_state = 'complete' or hs + a_s = 0) from h.main.match where comp = ? and season = ?", [comp, season]).fetchone()
            # a club plays once a day: one of the two is enough where an amateur side is known under another id
            both = con.execute("""select count(*), count(*) filter (where (a.hs, a.a_s, a.pen_h, a.pen_a) is not distinct from (b.hs, b.a_s, b.pen_h, b.pen_a)), count(*) filter (where a.home_id = b.home_id and a.away_id = b.away_id)
                from o.main.match a join h.main.match b using (comp, season, date) where comp = ? and season = ? and (a.home_id = b.home_id or a.away_id = b.away_id)""", [comp, season]).fetchone()
            out[comp] = {"archive": n, "warehouse": h, "both": both}
    return out


def report(archive: Path | None = None, main: Path | None = None) -> None:
    path = archive or ARCHIVE
    rows = compare(path, main)
    reading = json.loads(READING.read_text(encoding="utf-8"))
    with duckdb.connect(str(path), read_only=True) as con:
        goals, known, minutes, people_n, known_n = con.execute("""select count(*), count(*) filter (where anchor <> ?), count(minute), count(distinct person_id), count(distinct person_id) filter (where anchor <> ?)
            from claim.goal join person using (person_id)""", [SOURCE, SOURCE]).fetchone()
        names = dict(con.execute("select comp, name from competition").fetchall())
    day = lambda d: f"{d:%d/%m/%Y}" if d else "–"
    text = ["# Archivio separato: OpenLigaDB", "",
            "Generato da `python -m trivela_data.global_history openligadb`. Qui stanno solo i conteggi: i dati restano nell'archivio locale, non versionato.", "",
            f"> {NOTICE}.", "",
            f"Lettura del {date.fromisoformat(reading['read']):%d/%m/%Y}. L'archivio (`data/warehouse/openligadb.duckdb`) è una banca dati a sé, con licenza ODbL 1.0: non entra nel magazzino storico e non alimenta i giochi.", "",
            "| Competizione 2026/27 | Partite | Fino al | Con tutti i marcatori | Gol | Nel magazzino | Fino al | Stesso giorno e stessa squadra | Stesso risultato | Stesse due identità |", "|---|---|---|---|---|---|---|---|---|---|"]
    for comp, r in rows.items():
        (n, last, ok, g), (hn, hlast, _), (both, same, ids) = r["archive"], r["warehouse"], r["both"]
        text.append(f"| {names[comp]} | {n} | {day(last)} | {ok} | {g} | {hn} | {day(hlast)} | {both} | {same} | {ids} |")
    text += ["", f"Marcatori: {goals} gol letti, {minutes} con il minuto, {known} ({known / goals:.0%}) di un giocatore riconosciuto ({known_n} su {people_n}). Gli altri restano un nome di questa fonte.", ""]
    REPORT.write_text("\n".join(text), encoding="utf-8")

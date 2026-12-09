"""Club careers from Wikidata (CC0, SPEC §0.13, v26): the clubs a player really played for, before 2012 too.

The transfers table of the Transfermarkt dataset has gaps (Luca Toni at Juventus in 2011, Gerrard at LA Galaxy,
Gilardino at Spezia). Wikidata's «member of sports team» (P54) fills some of them, but it also records reserve sides
under the first team (Arnáiz «at Barcelona») and a few plain mistakes (Becão «at Milan»). So a spell is kept only when:

- the player is matched by his Transfermarkt ID (P2446), the team by its Transfermarkt club ID (P7223), never by name;
- Wikidata records at least one game for him there (qualifier P1350 ≥ 1) and a start year (P580);
- the team is a club Transfermarkt knows (clubs table or transfers), not a national team;
- it started before the dataset snapshot (2025 at the latest: Wikidata already has moves of the 2026/27 season);
- the player is well known (`TM.notable`): for the others Wikidata is less looked after (77% agreement, against 93%).

An unconfirmed spell (no game and no transfer of Transfermarkt with that club) is also dropped when Transfermarkt
proves it wrong: R1, the dataset has every league game of that club in those seasons and none of his (Tapia «at
Barcelona» 2022–2025, Vargas «at Everton»); R2, Transfermarkt moves him in those years to a club of the dataset that
Wikidata does not list (Vidal «at Universidad de Chile» 2007–2011 in place of Leverkusen, Reguilón «at Boca»). These two
rules can only drop spells, never add one.

Before use, the spells since 2013 at the clubs of the dataset are checked against Transfermarkt (games or transfers):
`Careers.ok` needs at least `MIN_AGREE` of them confirmed, the rest being moves the transfers table misses (checked by
hand on a sample, v26). The result is versioned in data/static/wd_careers.json so generation is offline and reproducible.
Refresh with:  uv run python -m trivela_data.careers
"""

from __future__ import annotations

import datetime as dt
import json
import time
from collections import defaultdict

import duckdb

from .managers import sparql
from .paths import CACHE, ROOT
from .tm_core import SNAPSHOT

STATIC = ROOT / "static" / "wd_careers.json"
RAW = CACHE / "wd_careers_raw.json"
SRC_WD = {"family": "wikidata", "label": "Wikidata: carriere dei giocatori (CC0)", "url": "https://www.wikidata.org"}
MIN_AGREE = 0.88
LAST_START = int(SNAPSHOT[:4]) - 1   # spells started before the year of the data snapshot


def _int(x) -> int | None:
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def refresh(tm_db: str) -> dict:
    db = duckdb.connect(tm_db, read_only=True)
    ids = [str(r[0]) for r in db.execute("select player_id from players order by player_id").fetchall()]
    # every batch is kept in the cache as soon as it arrives: an interrupted download resumes where it stopped
    done: dict[str, list[dict]] = json.loads(RAW.read_text(encoding="utf-8")) if RAW.exists() else {}
    for i in range(0, len(ids), 400):
        key = f"{ids[i]}-{len(ids[i:i + 400])}"
        if key in done:
            continue
        vals = " ".join(f'"{p}"' for p in ids[i:i + 400])
        done[key] = sparql(f"""SELECT ?tm ?teamtm ?start ?end ?apps WHERE {{ VALUES ?tm {{ {vals} }}
            ?p wdt:P2446 ?tm ; p:P54 ?st . ?st ps:P54 ?team ; pq:P1350 ?apps ; pq:P580 ?start . ?team wdt:P7223 ?teamtm .
            OPTIONAL {{ ?st pq:P582 ?end }} }}""")
        RAW.write_text(json.dumps(done), encoding="utf-8")
        time.sleep(1.0)
    rows = [r for batch in done.values() for r in batch]
    best: dict[tuple, int] = {}
    for r in rows:
        pid, team, apps = _int(r["tm"]), _int(r["teamtm"]), _int(r.get("apps"))
        start, end = _int(r["start"][:4]), _int((r.get("end") or "")[:4])
        if pid is None or team is None or start is None or apps is None:
            continue
        k = (pid, team, start, end)
        best[k] = max(best.get(k, 0), apps)
    spells = sorted(([*k, n] for k, n in best.items()), key=lambda s: (s[0], s[2], s[1], s[3] if s[3] is not None else 9999))
    return {"source": "Wikidata P54 (pq:P1350, pq:P580), P2446, P7223", "fetched": dt.date.today().isoformat(), "spells": spells}


def load() -> dict:
    return json.loads(STATIC.read_text(encoding="utf-8")) if STATIC.exists() else {}


class Careers:
    """The spells kept by the rules of the module docstring, and the check against Transfermarkt."""

    def __init__(self, db, raw: dict | None = None, players: set[int] | None = None):
        raw = raw if raw is not None else load()
        self.report: dict = {}
        self.by_player: dict[int, list[tuple[int, int, int | None, int]]] = defaultdict(list)
        self.ok = False
        if not raw:
            return
        q = lambda s: db.execute(s).fetchall()  # noqa: E731
        national = {_int(r[0]) for r in q("select national_team_id from national_teams")}
        dataset_clubs = {_int(r[0]) for r in q("select club_id from clubs")}
        tm_known = defaultdict(set)
        moves = defaultdict(list)  # pid -> (year, club) of every transfer to a club of the dataset
        for pid, a, b, d in q("select player_id, from_club_id, to_club_id, transfer_date from transfers where transfer_date is not null"):
            tm_known[_int(pid)].update(x for x in (_int(a), _int(b)) if x is not None)
            if _int(b) in dataset_clubs:
                moves[_int(pid)].append((d.year, _int(b)))
        tm_clubs = dataset_clubs | {c for s in tm_known.values() for c in s}
        for pid, club in q("select distinct player_id, player_club_id from appearances"):
            tm_known[_int(pid)].add(_int(club))
        league = {(_int(c), _int(y)) for c, y in q("""select home_club_id, season from games where competition_type = 'domestic_league'
                                                     union select away_club_id, season from games where competition_type = 'domestic_league'""")}
        listed = defaultdict(set)  # every club Wikidata lists for a player, games or not
        for pid, team, *_ in raw["spells"]:
            listed[pid].add(team)
        checked = agreed = 0
        dropped = {"covered": 0, "replaced": 0}
        for pid, team, start, end, apps in raw["spells"]:
            if players is not None and pid not in players:
                continue
            if apps < 1 or team in national or team not in tm_clubs or start > LAST_START or (end is not None and end < start):
                continue
            if 2013 <= start and team in dataset_clubs:
                checked += 1
                agreed += team in tm_known[pid]
            if team not in tm_known[pid]:
                last = end if end is not None else LAST_START + 1
                # R1: the dataset has every league game of that club in those seasons, and none of his
                if any((team, y) in league for y in range(start, max(start, last - 1) + 1)):
                    dropped["covered"] += 1
                    continue
                # R2: Transfermarkt moves him to a club of the dataset in those years that Wikidata does not list: the
                # spell took the place of the real club (Vidal: «Universidad de Chile» 2007–2011 instead of Leverkusen)
                if any(start <= y <= last and c not in listed[pid] for y, c in moves[pid]):
                    dropped["replaced"] += 1
                    continue
            self.by_player[pid].append((team, start, end, apps))
        self.report = {"fetched": raw.get("fetched"), "players": len(self.by_player),
                       "spells": sum(len(v) for v in self.by_player.values()), "checked": checked, "agreed": agreed, "dropped": dropped,
                       "added": sum(team not in tm_known[pid] for pid, v in self.by_player.items() for team, *_ in v)}
        self.ok = checked > 1000 and agreed >= MIN_AGREE * checked

    def clubs(self, pid: int) -> set[int]:
        return {s[0] for s in self.by_player.get(pid, ())} if self.ok else set()


if __name__ == "__main__":
    from .tm_core import TM_DB

    data = refresh(str(TM_DB))
    STATIC.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(STATIC, len(data["spells"]), "spells (the check runs in TM, on the well-known players)")

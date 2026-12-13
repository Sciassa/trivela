"""openfootball adapters (CC0): `world` (fixtures and results of leagues outside the big European ones) and
`leagues` (league codes, names and aliases).

Discovery is `git ls-remote` (the commit of the default branch); fetch is a shallow clone into staging, of which only
the text files and the licence are kept in bronze (a directory per commit, checksums per file).

Silver: competitions (with aliases), seasons, teams and matches with full-time score, half-time score when the line
states it unambiguously, and the result notes (`aet`, `pen`, `awarded`, `cancelled`, `postponed`, `abandoned`).
The parser never guesses: a line it does not recognise is counted (`unparsed`) and skipped, never approximated.

Identity: openfootball has no ids. Teams are `name|country code` within openfootball (anchor); seasons and the few
competitions that Transfermarkt also covers are linked to the Transfermarkt canonical ids through an explicit,
reviewed table (`COMPETITION_MAP`, label rule for seasons) with status `bridged`; nothing is linked by fuzzy names.
These rows feed silver and the coverage matrix only: gold (and so every question) stays on Transfermarkt.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import shutil
import subprocess
from pathlib import Path

from .. import ids, perimeter
from ..paths import STAGING
from ..util import sha256_file, temp_table
from .base import Adapter, Discovery, EmptySource, FetchResult, PinUnavailable

REPOS = {"openfootball_world": "https://github.com/openfootball/world",
         "openfootball_leagues": "https://github.com/openfootball/leagues"}
P = "openfootball"
# openfootball league code -> Transfermarkt competition id (reviewed by hand; only competitions TM covers)
COMPETITION_MAP = {"it.1": "IT1", "eng.1": "GB1", "es.1": "ES1", "de.1": "L1", "fr.1": "FR1", "uefa.cl": "CL",
                   "uefa.el": "EL", "uefa.conf": "UCOL", "world": "FIWC", "euro": "EURO", "it.cup": "CIT"}

MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}
WORLD_FILE = re.compile(r"(\d{4}(?:-\d{2})?)_([a-z0-9.]+)")      # <season>_<competition code>.txt
RE_HEADER = re.compile(r"^=\s*(.+?)\s+(\d{4})(?:/(\d{2}|\d{4}))?\s*$")
RE_DATE = re.compile(r"^\s*(?:[A-Z][a-z]{2}\s+)?([A-Z][a-z]{2})\s+(\d{1,2})(?:\s+(\d{4}))?\s*$")
RE_ROUND = re.compile(r"^\s*[▪»]+\s*(.+?)\s*$")
RE_DATE_NUM = re.compile(r"^\s*(\d{1,2})\.(\d{1,2})\.(\d{4})?\s*$")
RE_DATEISH = re.compile(r"^\s*(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b.*|[\d./\s-]+)$")
RE_SCORE = re.compile(r"^(\d+)-(\d+)(?:\s+(pen\.|a\.e\.t\.))?(?:\s+(\d+)-(\d+)\s+a\.e\.t\.)?"
                      r"(?:\s+\(([^)]*)\))?\s*(\[[^\]]*\])?\s*$")
NOTES = ("awarded", "cancelled", "postponed", "abandoned", "annulled", "replay")
RE_TEAM = re.compile(r"^(.*?)(?:\s+\(([A-Z]{2,4})\))?$")


def _team(tok: str) -> tuple[str, str | None]:
    m = RE_TEAM.match(tok.strip())
    return m.group(1).strip(), m.group(2)


def _match_line(body: str) -> dict | None:
    """One match line without its kick-off time; None if it is not a match line this parser understands."""
    hs = as_ = None
    ht, note = None, None
    if " abd. " in f" {body} ":
        home, rest = body.split(" abd. ", 1)
        away = re.sub(r"\s*\[.*$", "", rest)
        note = "abandoned"
    elif " v " in body:
        home, rest = body.split(" v ", 1)
        m = re.search(r"\s+(?=(\d+-\d+|\[))", rest)
        if not m:
            if not re.fullmatch(r"[^\d\[\]]+", rest.strip()):
                return None
            away = rest.strip()                       # fixture without a result yet
        else:
            away, score = rest[: m.start()].strip(), rest[m.end():].strip()
            if score.startswith("["):
                note = score.strip("[]").split()[0].lower()
            else:
                sm = RE_SCORE.match(score)
                if not sm:
                    return None
                a, b, extra, c, d, paren, tag = sm.groups()
                hs, as_ = int(a), int(b)
                if extra == "pen.":
                    note = "pen"
                    if c is not None:                 # "4-5 pen. 2-2 a.e.t. (…)": the match ended 2-2
                        hs, as_ = int(c), int(d)
                    else:                             # "3-2 pen. (1-1, 0-0)": the match score is the first pair
                        pm = re.fullmatch(r"(\d+)-(\d+)", (paren or "").split(",")[0].strip())
                        hs, as_ = (int(pm.group(1)), int(pm.group(2))) if pm else (None, None)
                elif extra == "a.e.t.":
                    note = "aet"
                elif paren and re.fullmatch(r"\d+-\d+", paren.strip()):
                    ht = tuple(int(x) for x in paren.strip().split("-"))
                if tag:
                    word = re.sub(r"[^a-z]", "", tag.strip("[]").split()[0].lower())
                    note = word if word in NOTES else note
                    if word in ("cancelled", "postponed"):
                        hs = as_ = ht = None
    else:
        return None
    (hn, hc), (an, ac) = _team(home), _team(away)
    if not hn or not an:
        return None
    return {"home": hn, "home_cc": hc, "away": an, "away_cc": ac, "hs": hs, "as": as_, "ht": ht, "note": note}


def parse_matches(text: str) -> tuple[dict, list[dict], int]:
    """(header, matches, unparsed lines) of one openfootball match file."""
    header = {"name": None, "season": None}
    out, unparsed = [], 0
    rnd, cur = None, None
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("="):
            m = RE_HEADER.match(line)
            if m:
                y2 = m.group(3)
                season = m.group(2) + (f"/{y2[-2:]}" if y2 else "")
                header = {"name": m.group(1).replace(" | ", " "), "season": season}
            continue
        if m := RE_ROUND.match(line):
            rnd = m.group(1)
            continue
        m = RE_DATE.match(line)
        mn = None if m else RE_DATE_NUM.match(line)
        if mn:
            m = mn
        if m:
            if mn:
                mon, day, year = int(mn.group(2)), int(mn.group(1)), mn.group(3)
            else:
                mon, day, year = MONTHS.get(m.group(1)), int(m.group(2)), m.group(3)
            if mon is None or not 1 <= mon <= 12:
                unparsed += 1
                cur = None                      # never attach the next matches to the previous day
                continue
            if year:
                y = int(year)
            elif header["season"]:
                # openfootball omits the year after the first date: a split season "YYYY/YY" runs from July to June,
                # a calendar season "YYYY" is that year (the same convention as openfootball's own tools)
                base = int(header["season"][:4])
                y = base + (1 if "/" in header["season"] and mon < 7 else 0)
            else:
                unparsed += 1
                cur = None
                continue
            try:
                cur = dt.date(y, mon, day)
            except ValueError:
                unparsed += 1
                cur = None
            continue
        if RE_DATEISH.match(line):
            unparsed += 1
            cur = None
            continue
        body = re.sub(r"^\s*\d{1,2}[:.]\d{2}\s+", "", line).strip()
        rec = _match_line(body)
        if rec is None or cur is None:
            unparsed += 1
            continue
        rec.update(date=cur, round=rnd)
        out.append(rec)
    return header, out, unparsed


def parse_leagues(text: str, region: str) -> list[dict]:
    """League definitions of one leagues.txt. A code is unique only inside its `= Country =` section ("1" is the top
    division of every country), so `key` qualifies it: the bare code in the International section, else
    region/section/code. `key` is what the perimeter list (perimeter.py) reviews."""
    out, cur, section = [], None, None
    for raw in text.splitlines():
        line = re.sub(r"\s##.*$", "", raw).rstrip()
        sec = re.match(r"^=\s*(.+?)\s*=\s*$", line)
        if sec:
            section, cur = sec.group(1), None
            continue
        if not line.strip() or line.lstrip().startswith("#") or line.startswith("="):
            continue
        if line.lstrip().startswith("|"):
            if cur:
                cur["aliases"] += [a.strip() for a in line.strip()[1:].split("|") if a.strip()]
            continue
        if line[0].isspace():
            continue
        m = re.match(r"^(\S+)\s+(?:(\d{4}(?:/\d{2})?-(?:\d{4}(?:/\d{2})?)?|-\d{4}(?:/\d{2})?)\s+)?(.+?)\s*$", line)
        if not m:
            continue
        code = m.group(1)
        key = code if section in (None, "International") else f"{region}/{section}/{code}"
        if any(r["key"] == key for r in out):          # the same code reused for another period (Mexico "2")
            key = f"{key}@{m.group(2) or m.group(3)}"
        cur = {"code": code, "years": m.group(2), "name": m.group(3), "aliases": [], "region": region,
               "section": section, "key": key}
        out.append(cur)
    return out


class OpenFootball(Adapter):
    def __init__(self, source_id: str, local_dir: Path | None = None):
        self.fetch_excluded: int | None = None     # files left out at fetch (men-only perimeter); None: bronze reused
        self.source_id = source_id
        self.dataset_id = source_id.split("_", 1)[1]
        self.repo = REPOS[source_id]
        self.local_dir = local_dir

    def _git(self, *args, cwd: Path | None = None) -> str:
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True, cwd=cwd, timeout=600).stdout

    def discover(self, pin: dict | None = None) -> Discovery:
        self.check_allowed()
        if pin and pin.get("commit"):
            commit = pin["commit"]
        elif self.local_dir:
            commit = self._git("rev-parse", "HEAD", cwd=self.local_dir).strip()
        else:
            commit = self._git("ls-remote", self.repo, "HEAD").split()[0]
        return Discovery(version=commit[:12], upstream_ref=f"commit:{commit}", extra={"commit": commit})

    def pin(self, discovery: Discovery, fetched: FetchResult) -> dict:
        return {"commit": discovery.extra["commit"]}

    def fetch(self, discovery: Discovery, dest: Path, staging: Path) -> FetchResult:
        self.check_allowed()
        final = dest / discovery.version
        clone = staging / f"{self.source_id}.clone"
        commit = discovery.extra["commit"]
        if not final.exists():
            shutil.rmtree(clone, ignore_errors=True)
            if self.local_dir:
                if self._git("rev-parse", "HEAD", cwd=self.local_dir).strip() != commit:
                    raise PinUnavailable(f"{self.source_id}: local clone is not at {commit}")
                shutil.copytree(self.local_dir, clone, ignore=shutil.ignore_patterns(".git"))
            else:
                # exactly the commit that was discovered (or approved), never "whatever HEAD is now"
                clone.mkdir(parents=True)
                self._git("init", "-q", cwd=clone)
                self._git("fetch", "-q", "--depth", "1", self.repo, commit, cwd=clone)
                self._git("checkout", "-q", "FETCH_HEAD", cwd=clone)
            tmp = staging / f"{self.source_id}.fetch"
            shutil.rmtree(tmp, ignore_errors=True)
            self.fetch_excluded = 0
            for f in sorted(clone.rglob("*")):
                if f.is_file() and f.suffix == ".txt" and ".git" not in f.parts and not self._in_perimeter(f):
                    self.fetch_excluded += 1         # a file of a competition outside the reviewed men's list
                if f.is_file() and self._in_perimeter(f) and ".git" not in f.parts:
                    target = tmp / f.relative_to(clone)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(f, target)
            if not tmp.exists():
                raise EmptySource(f"{self.source_id}: no text file at {commit}")
            final.parent.mkdir(parents=True, exist_ok=True)
            tmp.replace(final)
            shutil.rmtree(clone, ignore_errors=True)
        files = {str(f.relative_to(final)): sha256_file(f) for f in sorted(final.rglob("*")) if f.is_file()}
        return FetchResult(version=discovery.version, files=files, bytes=sum((final / k).stat().st_size for k in files),
                           upstream_ref=discovery.upstream_ref, upstream_commit=commit)

    def _in_perimeter(self, f: Path) -> bool:
        """Files copied to bronze (PR 38, B1): the licence, every leagues.txt (its definitions are filtered one by one
        when loaded, and the bronze is mirrored only if all of them are men's), and only the match files of the
        reviewed men's competitions: a competition that is not in the list never enters, a new one neither."""
        if f.name.startswith("LICENSE"):
            return True
        if f.suffix != ".txt":
            return False
        if self.source_id == "openfootball_leagues":
            return f.name == "leagues.txt"
        m = WORLD_FILE.fullmatch(f.stem)
        return bool(m) and perimeter.openfootball_world_ok(m.group(2), None)

    def loaded_as_of(self, con) -> str | None:
        row = con.execute("select max(date) from silver.matches where _source = ? and record_status = 'complete'",
                          [self.source_id]).fetchone()
        return str(row[0]) if row and row[0] else None

    # ---- silver ---------------------------------------------------------------------------------------------------
    def load_silver(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        self.delete_source_rows(con, self.source_id)
        if self.source_id == "openfootball_leagues":
            return self._load_leagues(con, bronze, version, ts)
        return self._load_world(con, bronze, version, ts)

    def _link_competitions(self, con, ts: str) -> None:
        for code, tm in sorted(COMPETITION_MAP.items()):
            con.execute(f"""insert into meta.entity_external_ids select x.canonical_entity_id, 'competition', '{P}', ?,
                null, null, 0.95, 'bridged', 'controlled_map', '{ts}', '{ts}' from meta.entity_external_ids x
                where x.entity_type = 'competition' and x.provider_id = 'transfermarkt' and x.mapping_status = 'anchor'
                and x.external_id = ? and not exists (select 1 from meta.entity_external_ids y
                where y.entity_type = 'competition' and y.provider_id = '{P}' and y.external_id = ?)""", [code, tm, code])

    def _load_leagues(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        rows = []
        for f in sorted(bronze.rglob("leagues.txt")):
            region = "/".join(f.relative_to(bronze).parts[:-1]) or "international"
            rows += parse_leagues(f.read_text(encoding="utf-8"), region)
        every = len(rows)
        rows = [r for r in rows if perimeter.openfootball_league_ok(r["key"], r["name"], r["aliases"])]
        if not rows:
            raise EmptySource(f"{self.source_id}: no league definition parsed")
        temp_table(con, "_lg", "code varchar, name varchar, aliases varchar, region varchar, n bigint",
                   [(r["key"], r["name"], " | ".join(r["aliases"]), r["region"], i) for i, r in enumerate(rows)], STAGING)
        self._link_competitions(con, ts)
        ids.register(con, "competition", P, "select code ext from _lg", evidence=self.source_id, ts=ts)
        con.execute(f"""insert into silver.competitions select c.cid, l.code, l.name, null, null, null, null, null, null,
            null, null, l.region, l.aliases, '{self.source_id}', '{version}', l.n
            from _lg l join idm_{P}_competition c on c.ext = l.code order by l.n""")
        con.execute("drop table _lg")
        return {"competitions": len(rows), "_excluded_not_men": every - len(rows)}

    def _load_world(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        matches, unparsed, comps, excluded = [], 0, {}, 0
        for f in sorted(bronze.rglob("*.txt")):
            m = WORLD_FILE.fullmatch(f.stem)
            if not m:
                continue
            header, rows, bad = parse_matches(f.read_text(encoding="utf-8"))
            if not perimeter.openfootball_world_ok(m.group(2), header["name"]):
                excluded += 1                    # not a reviewed men's competition (or a women's name): left out
                continue
            unparsed += bad
            code = m.group(2)
            season = header["season"] or m.group(1).replace("-", "/")
            comps.setdefault(code, header["name"] or code)
            rel = str(f.relative_to(bronze))
            for i, r in enumerate(rows):
                key = f"{code}|{season}|{r['date']}|{r['home']}|{r['away']}"
                matches.append((hashlib.sha256(key.encode()).hexdigest()[:20], code, season, r["round"], r["date"],
                                r["home"], r["home_cc"], r["away"], r["away_cc"], r["hs"], r["as"],
                                r["ht"][0] if r["ht"] else None, r["ht"][1] if r["ht"] else None, r["note"],
                                f"{rel}#{i}", len(matches)))
        temp_table(con, "_of", """k varchar, code varchar, season varchar, round varchar, date date, home varchar,
            home_cc varchar, away varchar, away_cc varchar, hs integer, as_ integer, hth integer, hta integer, note varchar,
            ref varchar, n bigint""", matches, STAGING)
        # a match listed twice (same competition, season, date and teams) is one match: the first occurrence wins
        con.execute("create or replace temp table _of1 as select * from _of qualify row_number() over (partition by k order by n) = 1")
        self._link_competitions(con, ts)
        temp_table(con, "_cm", "code varchar, name varchar", sorted(comps.items()), STAGING)
        ids.register(con, "competition", P, "select code ext from _cm", evidence=self.source_id, ts=ts)
        # seasons: 'YYYY/YY' is the Transfermarkt season 'YYYY' (same label rule as the TM adapter)
        con.execute(f"""insert into meta.entity_external_ids select distinct x.canonical_entity_id, 'season', '{P}', o.season,
            null, null, 1.0, 'bridged', 'label_rule', '{ts}', '{ts}' from _of1 o join meta.entity_external_ids x
            on x.entity_type = 'season' and x.provider_id = 'transfermarkt' and x.mapping_status = 'anchor'
            and o.season = x.external_id || '/' || lpad(cast((try_cast(x.external_id as int) + 1) % 100 as varchar), 2, '0')
            where not exists (select 1 from meta.entity_external_ids y where y.entity_type = 'season'
            and y.provider_id = '{P}' and y.external_id = o.season)""")
        ids.register(con, "season", P, "select season ext from _of1", evidence=self.source_id, ts=ts)
        ids.register(con, "team", P, """select home || '|' || coalesce(home_cc, code) ext from _of1
            union select away || '|' || coalesce(away_cc, code) from _of1""", evidence=self.source_id, ts=ts)
        ids.register(con, "match", P, "select k ext from _of1", evidence=self.source_id, ts=ts)
        sid = self.source_id
        con.execute(f"""insert into silver.competitions select c.cid, m.code, m.name, null, null, null, null, null, null,
            null, null, null, null, '{sid}', '{version}', null from _cm m join idm_{P}_competition c on c.ext = m.code
            where not exists (select 1 from silver.competitions s where s.competition_id = c.cid and s._source = '{sid}')
            order by m.code""")
        con.execute(f"""insert into silver.seasons select distinct s.cid, o.season, cast(substr(o.season, 1, 4) as int),
            cast(substr(o.season, 1, 4) as int) + case when length(o.season) > 4 then 1 else 0 end, '{sid}', '{version}', null
            from _of1 o join idm_{P}_season s on s.ext = o.season order by o.season""")
        con.execute(f"""insert into silver.teams select t.cid, 'club', split_part(t.ext, '|', 1), split_part(t.ext, '|', 2),
            '{sid}', '{version}', null from idm_{P}_team t
            where t.ext in (select home || '|' || coalesce(home_cc, code) from _of1 union select away || '|' || coalesce(away_cc, code) from _of1)
            order by t.ext""")
        con.execute(f"""insert into silver.matches select m.cid, c.cid, s.cid, o.round, o.date, h.cid, a.cid, o.hs, o.as_,
            null, null, null, null, null, null, null, null, null, null, o.home, o.away, null, null, o.hth, o.hta, o.note,
            case when o.note in ('cancelled', 'postponed', 'abandoned', 'annulled') then 'not_played'
                 when o.note = 'pen' and o.hs is null then 'incomplete_score'
                 when o.hs is null or o.as_ is null then 'no_result'
                 when year(o.date) < cast(substr(o.season, 1, 4) as int) - 1
                   or year(o.date) > cast(substr(o.season, 1, 4) as int) + 2 then 'date_inconsistent'
                 else 'complete' end,
            '{sid}', '{version}', o.n
            from _of1 o join idm_{P}_match m on m.ext = o.k join idm_{P}_competition c on c.ext = o.code
            join idm_{P}_season s on s.ext = o.season
            join idm_{P}_team h on h.ext = o.home || '|' || coalesce(o.home_cc, o.code)
            join idm_{P}_team a on a.ext = o.away || '|' || coalesce(o.away_cc, o.code) order by o.n""")
        con.execute(f"""insert into silver.competition_seasons select competition_id, season_id, count(*), min(date), max(date),
            '{sid}', '{version}' from silver.matches where _source = '{sid}' group by all order by all""")
        n = con.execute(f"select count(*) from silver.matches where _source = '{sid}'").fetchone()[0]
        if n == 0:
            raise EmptySource(f"{sid}: no match parsed")
        if unparsed > 0.02 * max(len(matches), 1):
            raise EmptySource(f"{sid}: {unparsed} lines not understood for {len(matches)} matches (format changed?)")
        dup = con.execute("select count(*) from _of").fetchone()[0] - con.execute("select count(*) from _of1").fetchone()[0]
        for t in ("_of", "_of1", "_cm"):
            con.execute(f"drop table {t}")
        return {"matches": n, "_duplicates_dropped": dup, "_unparsed_lines": unparsed,   # "_": not records
                "_excluded_not_men": excluded}

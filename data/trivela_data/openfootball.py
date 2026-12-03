"""openfootball (CC0 / public domain) as a second source, v26 decision of the user (SPEC §0.12).

Two uses, both checked against Transfermarkt before anything enters the packs:

1. **Cross-check of results** (`crosscheck`): every league game of football.json that is also in the Transfermarkt
   dataset is compared score by score. It is a report (and a test), not a source of new facts.
2. **The knockout stage of the 2026 World Cup** (`knockouts`): the Transfermarkt snapshot (6 July 2026) stops at the
   group stage. openfootball/worldcup `more/2026_full.txt` has every game with line-ups, substitutions, cards,
   scorers and penalty shoot-outs, and `more/2026_squads.txt` the 26 players of every squad with date of birth.
   - National teams are matched to Transfermarkt by the 72 group games (same day, same score), never by name;
   - players by squad (the players Transfermarkt lists for that national team in the group stage) and date of birth,
     with the name only to tell apart two players born the same day;
   - the 72 group games must agree with Transfermarkt (score, scorers, sendings-off, starters), otherwise nothing
     is added; the 32 knockout games must agree with the other openfootball file (`cup_finals.txt`: scores and
     scorers) and the final with Wikidata (winner), and every player named in them must be matched, otherwise
     nothing is added.
   The 32 games are then added to the facts layer (`inject`) as if they were in the dataset, with what openfootball
   does not have left empty (assists, kind of goal, positions): the generators that need those leave 2026 out
   (`TM.of_games`).

The parsed files are versioned in data/static/openfootball_wc2026.json so that generation is offline and
reproducible. Refresh with:  uv run python -m trivela_data.openfootball   (clones or updates openfootball/worldcup)
"""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher

from .paths import OF_DIR, ROOT

STATIC = ROOT / "static" / "openfootball_wc2026.json"
REPO = "https://github.com/openfootball/worldcup.git"
SRC_OF = {"family": "openfootball", "label": "openfootball/worldcup (pubblico dominio, CC0)", "url": "https://github.com/openfootball/worldcup"}
GID_BASE = 2_000_000_000  # synthetic game ids: GID_BASE + match number (Transfermarkt ids are below 10 million)
ROUNDS = {"Round of 32": "Round of 32", "Round of 16": "Round of 16", "Quarter-final": "Quarter-Finals",
          "Semi-final": "Semi-Finals", "Bronze final": "Third Place Play-Off", "Final": "Final"}
MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}
MIN_RE = re.compile(r"(\d+)(?:\+(\d+))?'\s*(?:\((p|og)\))?")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s.replace("ø", "o").replace("ß", "ss")).split())


def minute(base: str, extra: str | None) -> tuple[int, int]:
    """(minute as Transfermarkt stores it, extra time): «90+4'» is 90 in the dataset."""
    return int(base), int(extra or 0)


# ---------------------------------------------------------------------------------------------------- parsing
def _split_top(s: str, sep: str) -> list[str]:
    """Split on `sep` outside brackets and parentheses."""
    out, depth, cur, i = [], 0, [], 0
    while i < len(s):
        ch = s[i]
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if depth == 0 and s.startswith(sep, i):
            out.append("".join(cur))
            cur, i = [], i + len(sep)
            continue
        cur.append(ch)
        i += 1
    out.append("".join(cur))
    return [x.strip() for x in out if x.strip()]


def _player(tok: str, on: tuple[int, int] | None = None, for_: str | None = None) -> list[dict]:
    """«Name [c] [Y 23'] (66' Sub [R 84'] (80' Sub2))» -> the player and, recursively, who replaced him."""
    m = re.match(r"([^\[(]+)", tok)
    name = m.group(1).strip()
    rest = tok[m.end():]
    me = {"name": name, "cap": False, "cards": [], "on": on, "off": None, "for": for_}
    out = [me]
    i = 0
    while i < len(rest):
        ch = rest[i]
        if ch == "[":
            j = rest.index("]", i)
            body = rest[i + 1:j].strip()
            if body == "c":
                me["cap"] = True
            else:
                kind, mm = body.split(None, 1)
                b, e, _ = MIN_RE.match(mm).groups()
                me["cards"].append({"kind": {"Y": "Y", "R": "R", "Y/R": "YR"}[kind], "min": minute(b, e)})
            i = j + 1
        elif ch == "(":
            depth, j = 0, i
            while True:
                depth += {"(": 1, ")": -1}.get(rest[j], 0)
                if depth == 0:
                    break
                j += 1
            body = rest[i + 1:j].strip()
            mm = MIN_RE.match(body)
            b, e, _ = mm.groups()
            me["off"] = minute(b, e)
            out += _player(body[mm.end():].strip(), minute(b, e), name)
            i = j + 1
        else:
            i += 1
    return out


def _goals(side: str) -> list[dict]:
    """«Kylian MBAPPE 48', 66', Bradley BARCOLA 54'» -> one entry per goal."""
    out, last, pos = [], None, 0
    for m in MIN_RE.finditer(side):
        name = side[pos:m.start()].strip(" ,")
        if name:
            last = name
        b, e, kind = m.groups()
        out.append({"name": last, "min": minute(b, e), "pen": kind == "p", "og": kind == "og"})
        pos = m.end()
    return out


def parse_full(text: str, year: int) -> list[dict]:
    lines = text.splitlines()
    games, rnd, i, n = [], None, 0, 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("▪"):
            rnd = ln[1:].strip()
            i += 1
            continue
        hm = re.match(r"(\w{3}) (\w{3}) (\d+)(?: \d\d:\d\d)?.*?@ ([^,]+), ([^,]+)(?:, [^,]+)?, Att: (\d+)", ln)
        if not hm or i + 1 >= len(lines):
            i += 1
            continue
        sm = re.match(r"\s+(.+?) v (.+?)\s+(\d+)-(\d+)(?: a\.e\.t\.)?(?: \(([^)]*)\))?(?:, (\d+)-(\d+) pen\.)?\s*$", lines[i + 1])
        assert sm, lines[i + 1]
        n += 1
        g = {"n": n, "round": rnd, "date": dt.date(year, MONTHS[hm.group(2)], int(hm.group(3))).isoformat(),
             "venue": hm.group(4).strip(), "att": int(hm.group(6)), "home": sm.group(1).strip(), "away": sm.group(2).strip(),
             "hg": int(sm.group(3)), "ag": int(sm.group(4)), "aet": "a.e.t." in lines[i + 1],
             "pens": [int(sm.group(6)), int(sm.group(7))] if sm.group(6) else None,
             "goals": [[], []], "shootout": [], "lineups": {}, "ref": None}
        i += 2
        # scorers: a parenthesised block over one or more lines, home ; away
        if i < len(lines) and lines[i].strip().startswith("("):
            buf = lines[i].strip()
            while buf.count("(") > buf.count(")") or not buf.endswith(")"):
                i += 1
                buf += " " + lines[i].strip()
            body = buf[1:-1]
            sides = body.split(";")
            g["goals"] = [_goals(sides[0]), _goals(sides[1]) if len(sides) > 1 else []]
            i += 1
        while i < len(lines) and not lines[i].startswith("Refs:"):
            ln = lines[i]
            if ln.startswith("Penalties:"):
                buf = ln[len("Penalties:"):]
                while i + 1 < len(lines) and lines[i + 1].strip() and not re.match(r"\S[^:]*: ", lines[i + 1]):
                    i += 1
                    buf += "," + lines[i]
                for tok in _split_top(buf, ","):
                    km = re.match(r"(?:(\d+)-(\d+)\s+)?(.+?)(\s*\(missed\))?$", tok.strip())
                    g["shootout"].append({"name": km.group(3).strip(), "scored": not km.group(4),
                                          "score": [int(km.group(1)), int(km.group(2))] if km.group(1) else None})
            else:
                tm = re.match(r"(\S[^:]*): (.*)$", ln)
                if tm and tm.group(1) in (g["home"], g["away"]):
                    buf = tm.group(2)
                    while i + 1 < len(lines) and lines[i + 1].startswith(" ") and lines[i + 1].strip():
                        i += 1
                        buf += " " + lines[i].strip()
                    players, lines_ = [], _split_top(buf, " - ")
                    for k, grp in enumerate(lines_):
                        for tok in _split_top(grp, ","):
                            ps = _player(tok)
                            ps[0]["line"] = k
                            players += ps
                    g["lineups"][tm.group(1)] = players
            i += 1
        if i < len(lines):
            g["ref"] = lines[i][len("Refs:"):].strip()
        games.append(g)
        i += 1
    return games


def parse_squads(text: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    team = None
    for ln in text.splitlines():
        m = re.match(r"== (.+?)\s+#", ln)
        if m:
            team = m.group(1).strip()
            out[team] = []
            continue
        m = re.match(r"\s+(\d+|-),\s*(.+?),\s+(GK|DF|MF|FW|MG),\s+b\. (\d{4})/(\d\d)/(\d\d)", ln)
        if m and team:
            name = m.group(2).strip()
            out[team].append({"num": None if m.group(1) == "-" else int(m.group(1)), "name": re.sub(r"\s*\([A-Z]{3}\)$", "", name),
                              "pos": m.group(3), "dob": f"{m.group(4)}-{m.group(5)}-{m.group(6)}"})
    return out


def parse_finals(text: str) -> list[dict]:
    """The other openfootball file (cup_finals.txt): match number, teams, scores and scorers only."""
    out, lines, i, day = [], text.splitlines(), 0, None
    while i < len(lines):
        dm = re.match(r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun) (\w{3}) (\d+)\s*$", lines[i])
        if dm:
            day = dt.date(2026, MONTHS[dm.group(2)], int(dm.group(3))).isoformat()
        m = re.match(r"\s*\((\d+)\)\s+\d\d:\d\d \S+\s+(.+?)\s+(\d+)-(\d+)(?: a\.e\.t\.)?(?: \([^)]*\))?(?:, (\d+)-(\d+) pen\.)?\s+(.+?)\s+@", lines[i])
        if m:
            g = {"n": int(m.group(1)), "date": day, "home": m.group(2).strip(), "away": m.group(7).strip(), "hg": int(m.group(3)), "ag": int(m.group(4)),
                 "pens": [int(m.group(5)), int(m.group(6))] if m.group(5) else None, "goals": [[], []]}
            if i + 1 < len(lines) and lines[i + 1].strip().startswith("("):
                i += 1
                buf = lines[i].strip()
                while buf.count("(") > buf.count(")") or not buf.rstrip().endswith(")"):
                    i += 1
                    buf += " " + lines[i].strip()
                sides = buf.strip()[1:-1].split(";")
                g["goals"] = [_goals(sides[0]), _goals(sides[1]) if len(sides) > 1 else []]
            out.append(g)
        i += 1
    return out


def refresh() -> dict:
    d = OF_DIR / "worldcup"
    if (d / ".git").exists():
        subprocess.run(["git", "-C", str(d), "pull", "-q", "--ff-only"], check=True)
    else:
        d.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--depth", "1", REPO, str(d)], check=True)
    commit = subprocess.run(["git", "-C", str(d), "log", "-1", "--format=%H %cs"], capture_output=True, text=True, check=True).stdout.split()
    return {"source": REPO, "commit": commit[0], "commit_date": commit[1],
            "games": parse_full((d / "more" / "2026_full.txt").read_text(encoding="utf-8"), 2026),
            "squads": parse_squads((d / "more" / "2026_squads.txt").read_text(encoding="utf-8")),
            "finals": parse_finals((d / "2026--canada-usa-mexico" / "cup_finals.txt").read_text(encoding="utf-8"))}


def load() -> dict:
    return json.loads(STATIC.read_text(encoding="utf-8")) if STATIC.exists() else {}


# ---------------------------------------------------------------------------------------------------- matching
class WC2026:
    """openfootball's 2026 World Cup matched to Transfermarkt ids, with the checks of the module docstring."""

    def __init__(self, db, raw: dict | None = None):
        self.db = db
        self.raw = raw if raw is not None else load()
        self.problems: list[str] = []
        self.report: dict = {}
        self.ok = False
        if not self.raw:
            self.problems.append("no openfootball data")
            return
        self.games = self.raw["games"]
        self.group = [g for g in self.games if g["round"].startswith("First Stage")]
        self.ko = [g for g in self.games if not g["round"].startswith("First Stage")]
        for g in self.games:
            self._side_goals(g)
        self._teams()
        self._players()
        self._check_groups()
        self._check_knockouts()
        self.ok = not self.problems

    def _side_goals(self, g: dict) -> None:
        """The scorers' block does not always say which side a goal is for («France 0-2 Spain: (Oyarzabal 22', Porro 58')»):
        the line-ups decide. g["sg"] = [(team the goal counts for, team of the scorer, goal)]."""
        names = {t: {norm(p["name"]) for p in ps} for t, ps in g["lineups"].items()}
        out = []
        for x in g["goals"][0] + g["goals"][1]:
            mine = [t for t in (g["home"], g["away"]) if norm(x["name"]) in names.get(t, ())]
            if len(mine) != 1:
                self.problems.append(f"game {g['home']}-{g['away']}: scorer {x['name']} not in one line-up")
                continue
            other = g["away"] if mine[0] == g["home"] else g["home"]
            out.append((other if x["og"] else mine[0], mine[0], x))
        g["sg"] = out
        if [sum(1 for c, _, _ in out if c == t) for t in (g["home"], g["away"])] != [g["hg"], g["ag"]]:
            self.problems.append(f"game {g['home']}-{g['away']}: goals do not add up with {g['hg']}-{g['ag']}")

    def q(self, sql: str):
        return self.db.execute(sql).fetchall()

    def _teams(self) -> None:
        tm = self.q("""select cast(game_id as bigint), date, home_club_id, away_club_id, home_club_goals, away_club_goals, home_club_name,
                       away_club_name, stadium, referee, home_club_manager_name, away_club_manager_name
                       from games where competition_id = 'FIWC' and season = '2025'""")
        self.tm_group = {r[0]: r for r in tm}
        co: dict[str, Counter] = defaultdict(Counter)
        for g in self.group:
            d = dt.date.fromisoformat(g["date"])
            for r in tm:
                if abs((r[1] - d).days) <= 1 and (r[4], r[5]) == (g["hg"], g["ag"]):
                    co[g["home"]][r[2]] += 1
                    co[g["away"]][r[3]] += 1
        self.team = {}
        for name, c in co.items():
            (best, n), *rest = c.most_common(2) + [(None, 0)]
            if n >= 2 and n > rest[0][1]:
                self.team[name] = best
        if len(self.team) != 48 or len(set(self.team.values())) != 48:
            self.problems.append(f"national teams matched: {len(self.team)}/48")
        self.tname = {r[2]: r[6] for r in tm} | {r[3]: r[7] for r in tm}
        # the coach: the one of the group stage, if openfootball's squad names the same person (same surname)
        self._mgr = {r[2]: r[10] for r in tm} | {r[3]: r[11] for r in tm}
        self.manager: dict[int, str] = {}
        # the Transfermarkt group game of every openfootball group game
        self.pair = {}
        for g in self.group:
            h, a = self.team.get(g["home"]), self.team.get(g["away"])
            m = [r for r in tm if r[2] == h and r[3] == a]
            if len(m) == 1:
                self.pair[g["n"]] = m[0][0]
            else:
                self.problems.append(f"group game {g['home']}-{g['away']} not in Transfermarkt")
        # venues and referees by the group games (the names differ between the two sources)
        vc: dict[str, Counter] = defaultdict(Counter)
        for g in self.group:
            if g["n"] in self.pair:
                vc[g["venue"]][self.tm_group[self.pair[g["n"]]][8]] += 1
        self.venue = {v: c.most_common(1)[0][0] for v, c in vc.items()}
        self.referees = {norm(r[9]): r[9] for r in tm if r[9]}

    def _players(self) -> None:
        """Squad player -> Transfermarkt id, among the players Transfermarkt lists for that national team in the group
        stage: same date of birth (and the same name when two were born that day); then, for the few dates that differ
        by a day or are missing in one source, the same name written the same way (letters only)."""
        rows = self.q("""select distinct l.club_id, l.player_id, coalesce(p.name, l.player_name), cast(p.date_of_birth as date)
                         from game_lineups l join games g on cast(g.game_id as bigint) = l.game_id
                         left join players p on p.player_id = l.player_id
                         where g.competition_id = 'FIWC' and g.season = '2025'""")
        tm_squad = defaultdict(dict)
        for club, pid, name, dob in rows:
            tm_squad[club][pid] = (name or "", dob)
        self.pid: dict[tuple[int, str], int] = {}  # (Transfermarkt national team, normalized name) -> Transfermarkt id
        # the squads file names some teams differently from the games file («Czechia» / «Czech Republic»): its teams are
        # matched to the games file by the players they have in common
        lineup_names = defaultdict(set)
        for g in self.games:
            for t, ps in g["lineups"].items():
                lineup_names[t] |= {norm(p["name"]) for p in ps}
        self.squad_club = {}
        for team, squad in self.raw["squads"].items():
            names = {norm(p["name"]) for p in squad}
            best = max(lineup_names, key=lambda t: (len(names & lineup_names[t]), t))
            if len(names & lineup_names[best]) >= 11 and best in self.team:
                self.squad_club[team] = self.team[best]
        compact = lambda s: norm(s).replace(" ", "")  # noqa: E731  «ALHARBI» = «Al-Harbi»
        unmatched: list[str] = []
        self.by_name: list[str] = []
        for team, squad in sorted(self.raw["squads"].items()):
            club = self.squad_club.get(team)
            if club is None:
                unmatched.append(f"{team}: squad not matched")
                continue
            free = dict(tm_squad[club])
            players = [p for p in squad if p["pos"] != "MG"]
            todo = []
            for p in players:  # pass 1: date of birth
                dob = dt.date.fromisoformat(p["dob"])
                cands = [k for k, (n, d) in free.items() if d == dob]
                if len(cands) > 1:
                    cands = [k for k in cands if compact(free[k][0]) == compact(p["name"])]
                if len(cands) == 1:
                    self.pid[(club, norm(p["name"]))] = cands[0]
                    del free[cands[0]]
                else:
                    todo.append(p)
            left = []
            for p in todo:  # pass 2: the same name, the date at most a day apart (or unknown, or a placeholder 1 January)
                dob = dt.date.fromisoformat(p["dob"])
                cands = [k for k, (n, d) in free.items() if compact(n) == compact(p["name"]) and
                         (d is None or abs((d - dob).days) <= 1 or p["dob"].endswith("-01-01"))]
                if len(cands) == 1:
                    self.pid[(club, norm(p["name"]))] = cands[0]
                    del free[cands[0]]
                else:
                    left.append(p)
            for p in left:  # pass 3: the last of the squad, by name only (spelled differently, or a different date of birth)
                last = norm(p["name"]).split()[-1]
                cands = [k for k, (n, d) in free.items() if norm(n).split() and (norm(n).split()[-1] == last or
                         SequenceMatcher(None, compact(n), compact(p["name"])).ratio() >= 0.8)]
                if len(cands) == 1:
                    self.pid[(club, norm(p["name"]))] = cands[0]
                    self.by_name.append(f"{team}: {p['name']} ({p['dob']}) = {free[cands[0]][0]} ({free[cands[0]][1]})")
                    del free[cands[0]]
                else:
                    unmatched.append(f"{team}: {p['name']} ({p['dob']})")
        self.unmatched_squad = unmatched
        for team, squad in self.raw["squads"].items():
            club = self.squad_club.get(team)
            of_mg = [norm(p["name"]).split() for p in squad if p["pos"] == "MG"]
            tm_mg = norm(self._mgr.get(club) or "").split()
            if club and len(of_mg) == 1 and tm_mg and (set(of_mg[0]) & set(tm_mg)):
                self.manager[club] = self._mgr[club]

    def who(self, team: str, name: str) -> int | None:
        """`team` as the games file names it."""
        return self.pid.get((self.team.get(team), norm(name)))

    def _check_groups(self) -> None:
        """Every group game against Transfermarkt: score, scorers, sendings-off, starters."""
        tm_goal, tm_min = defaultdict(Counter), defaultdict(Counter)
        for gid, club, pid, m in self.q("""select cast(game_id as bigint), club_id, player_id, minute from game_events
                                           where type = 'Goals' and game_id in (select game_id from games where competition_id = 'FIWC' and season = '2025')"""):
            tm_goal[gid][(club, pid)] += 1
            tm_min[gid][(club, pid, m)] += 1
        tm_red = defaultdict(set)
        for gid, pid in self.q("""select cast(game_id as bigint), player_id from game_events where type = 'Cards'
                                  and (description ilike 'Red card%' or description ilike 'Second yellow%')
                                  and game_id in (select game_id from games where competition_id = 'FIWC' and season = '2025')"""):
            tm_red[gid].add(pid)
        tm_start = defaultdict(set)
        for gid, pid in self.q("""select game_id, player_id from game_lineups where type = 'starting_lineup'
                                  and game_id in (select cast(game_id as int) from games where competition_id = 'FIWC' and season = '2025')"""):
            tm_start[int(gid)].add(pid)
        tm_yel = defaultdict(Counter)
        tm_sub = defaultdict(set)
        for gid, typ, pid, pin, descr in self.q("""select cast(game_id as bigint), type, player_id, player_in_id, description from game_events
                                       where type in ('Cards', 'Substitutions')
                                       and game_id in (select game_id from games where competition_id = 'FIWC' and season = '2025')"""):
            if typ == "Cards" and "yellow" in descr.lower() and not descr.lower().startswith("second"):
                tm_yel[gid][pid] += 1
            elif typ == "Substitutions":
                tm_sub[gid].add((pid, pin))
        c = Counter()
        for g in self.group:
            gid = self.pair.get(g["n"])
            if gid is None:
                continue
            r = self.tm_group[gid]
            c["games"] += 1
            c["score"] += (r[4], r[5]) == (g["hg"], g["ag"])
            of_goal, of_min = Counter(), Counter()
            for credit, scorer_team, x in g["sg"]:
                club, pid = self.team[credit], self.who(scorer_team, x["name"])
                of_goal[(club, pid)] += 1
                of_min[(club, pid, x["min"][0])] += 1
            c["goals"] += sum(of_goal.values())
            c["goals_ok"] += sum((of_goal & tm_goal[gid]).values())
            c["minutes_ok"] += sum((of_min & tm_min[gid]).values())
            reds = {self.who(t, p["name"]) for t, ps in g["lineups"].items() for p in ps for k in p["cards"] if k["kind"] in ("R", "YR")}
            c["reds"] += len(reds)
            c["reds_ok"] += len(reds & tm_red[gid]) if reds == tm_red[gid] else 0
            c["red_games_bad"] += reds != tm_red[gid]
            yel = Counter(self.who(t, p["name"]) for t, ps in g["lineups"].items() for p in ps for k in p["cards"] if k["kind"] in ("Y", "YR"))
            c["yellows"] += sum(yel.values())
            c["yellows_ok"] += sum((yel & tm_yel[gid]).values())
            c["yellows_tm"] += sum(tm_yel[gid].values())
            subs = {(self.who(t, p["for"]), self.who(t, p["name"])) for t, ps in g["lineups"].items() for p in ps if p["on"] is not None}
            c["subs"] += len(subs)
            c["subs_ok"] += len(subs & tm_sub[gid])
            c["subs_tm"] += len(tm_sub[gid])
            starters = {self.who(t, p["name"]) for t, ps in g["lineups"].items() for p in ps if p["on"] is None}
            c["starters"] += len(starters)
            c["starters_ok"] += len(starters & tm_start[gid])
        self.report["group"] = dict(c)
        if c["games"] != 72 or c["score"] != 72 or c["goals_ok"] != c["goals"] or c["red_games_bad"] or c["starters_ok"] != c["starters"]:
            self.problems.append(f"group stage disagrees with Transfermarkt: {dict(c)}")

    def _check_knockouts(self) -> None:
        """The other openfootball file (cup_finals.txt), game by game (same day, same score): same scorers.
        It also gives the official match number (73-104)."""
        c = Counter()
        self.disputed: set[int] = set()
        finals = self.raw.get("finals", [])
        for g in self.ko:
            c["games"] += 1
            f = [x for x in finals if x["date"] == g["date"] and (x["hg"], x["ag"], x["pens"]) == (g["hg"], g["ag"], g["pens"])]
            if len(f) > 1:
                f = [x for x in f if _same_scorers(x["goals"][0] + x["goals"][1], [y[2] for y in g["sg"]], 999)[0]]
            if len(f) != 1:
                self.problems.append(f"knockout {g['date']} {g['home']}-{g['away']} {g['hg']}-{g['ag']}: not in cup_finals.txt")
                continue
            f = f[0]
            g["no"] = f["n"]
            same, mdiff = _same_scorers(f["goals"][0] + f["goals"][1], [y[2] for y in g["sg"]], 2)
            if not same:
                if _same_scorers(f["goals"][0] + f["goals"][1], [y[2] for y in g["sg"]], 999)[0]:
                    self.disputed.add(GID_BASE + f["n"])  # same scorers in the same order, the minutes differ: they are not shown
                else:
                    self.problems.append(f"knockout {g['home']}-{g['away']}: scorers differ between the two openfootball files")
            c["minute_diff"] += mdiff
            c["goals"] += len(g["sg"])
            for team in (g["home"], g["away"]):
                if team not in self.team:
                    self.problems.append(f"knockout {g['home']}-{g['away']}: {team} not matched")
                    continue
                for p in g["lineups"].get(team, []):
                    if self.who(team, p["name"]) is None:
                        self.problems.append(f"knockout {g['home']}-{g['away']}: {team} {p['name']} not matched")
            n_start = [sum(1 for p in g["lineups"].get(t, []) if p["on"] is None) for t in (g["home"], g["away"])]
            if n_start != [11, 11]:
                self.problems.append(f"knockout {g['home']}-{g['away']}: starters {n_start}")
            for k in g["shootout"]:
                if [self.who(t, k["name"]) is not None and norm(k["name"]) in {norm(p["name"]) for p in g["lineups"][t]}
                        for t in (g["home"], g["away"])].count(True) != 1:
                    self.problems.append(f"knockout {g['home']}-{g['away']}: kicker {k['name']} not matched")
            if g["pens"]:
                made = [sum(1 for k in g["shootout"] if k["scored"] and norm(k["name"]) in {norm(p["name"]) for p in g["lineups"][t]})
                        for t in (g["home"], g["away"])]
                if made != g["pens"]:
                    self.problems.append(f"knockout {g['home']}-{g['away']}: shoot-out {made} != {g['pens']}")
        if sorted(g.get("no", 0) for g in self.ko) != list(range(73, 105)):
            self.problems.append("knockout games are not 73-104")
        self.report["knockout"] = dict(c)
        self.final = next((g for g in self.ko if g["round"] == "Final"), None)

    # ------------------------------------------------------------------------------------------------ rows
    def rows(self) -> dict[str, list[tuple]]:
        """Rows in the shape of the dataset tables, for the 32 knockout games."""
        out = {"games": [], "game_events": [], "game_lineups": [], "appearances": []}
        for g in self.ko:
            gid = GID_BASE + g["no"]
            h, a = self.team[g["home"]], self.team[g["away"]]
            d = dt.date.fromisoformat(g["date"])
            ph, pa = g["pens"] or (0, 0)
            ref = self.referees.get(norm(re.sub(r"\s*\([A-Z]{3}\)$", "", g["ref"] or "")))
            out["games"].append((str(gid), "FIWC", "2025", ROUNDS[g["round"]], d, h, a, g["hg"] + ph, g["ag"] + pa, None, None,
                                 self.manager.get(h), self.manager.get(a), self.venue.get(g["venue"]), g["att"], ref, None, None, None,
                                 self.tname[h], self.tname[a], f"{g['hg'] + ph}:{g['ag'] + pa}", "national_team_competition"))
            ev = []
            stats = defaultdict(lambda: [0, 0, 0, 0])  # pid -> goals, yellow, red, minutes
            # in the order they were scored: «90+10'» after «90'», both 90 for Transfermarkt (the line-ups list home goals first)
            for credit, scorer_team, x in sorted(g["sg"], key=lambda s: tuple(s[2]["min"])):
                club = self.team[credit]
                pid = self.who(scorer_team, x["name"])
                descr = ", Own-goal, openfootball" if x["og"] else ", Penalty, openfootball" if x["pen"] else ", openfootball"
                ev.append((x["min"][0], "Goals", club, pid, descr, None))
                if not x["og"]:
                    stats[pid][0] += 1
            for team, club in ((g["home"], h), (g["away"], a)):
                end = 120 if g["aet"] else 90
                for p in g["lineups"][team]:
                    pid = self.who(team, p["name"])
                    if p["on"] is not None:
                        out_pid = self.who(team, p["for"])
                        ev.append((p["on"][0], "Substitutions", club, out_pid, ", openfootball", pid))
                    for k in p["cards"]:
                        descr = {"Y": "1. Yellow card", "R": "Red card", "YR": "Second yellow"}[k["kind"]]
                        ev.append((k["min"][0], "Cards", club, pid, descr + ", openfootball", None))
                        stats[pid][1 if k["kind"] == "Y" else 2] += 1
                    start = 0 if p["on"] is None else p["on"][0]
                    stop = p["off"][0] if p["off"] else next((k["min"][0] for k in p["cards"] if k["kind"] in ("R", "YR")), end)
                    stats[pid][3] = max(0, min(stop, end) - start) or 1
                    if p["on"] is None:
                        out["game_lineups"].append((f"of-{gid}-{pid}", d, gid, pid, club, p["name"], "starting_lineup", None,
                                                    None, int(p["cap"])))
                    out["appearances"].append((f"{gid}_{pid}", gid, pid, club, None, d, p["name"], "FIWC", stats[pid][1],
                                               stats[pid][2], stats[pid][0], 0, stats[pid][3]))
            for k in g["shootout"]:
                for team, club in ((g["home"], h), (g["away"], a)):
                    pid = self.who(team, k["name"])
                    if pid:
                        ev.append((-1, "Shootout", club, pid, ", Scored" if k["scored"] else ", Missed", None))
            for j, (m, typ, club, pid, descr, pin) in enumerate(ev):
                out["game_events"].append((f"of-{gid}-{j}", d, str(gid), m, typ, club, self.tname[club], pid, descr, pin, None))
            # appearances were written before all the goals and cards of the game were counted: write the totals
            out["appearances"] = [r if r[1] != gid else r[:8] + (stats[r[2]][1], stats[r[2]][2], stats[r[2]][0], 0, stats[r[2]][3])
                                  for r in out["appearances"]]
        return out


def _same_scorers(a: list[dict], b: list[dict], tol: int) -> tuple[bool, int]:
    """Same goals in two lists written differently («Neymar» / «NEYMAR Jr», «Enzo Fernández 86'» / «Enzo FERNANDEZ 85'»):
    every goal of one has a goal of the other with a name in common and a minute at most 2 apart. Returns (same, minutes that differ)."""
    if len(a) != len(b):
        return False, 0
    left = list(b)
    diff = 0
    for x in a:
        tx = {w for w in norm(x["name"]).split() if len(w) > 2}
        hit = next((y for y in left if tx & {w for w in norm(y["name"]).split() if len(w) > 2}
                    and abs(sum(x["min"]) - sum(y["min"])) <= tol), None)
        if hit is None:
            return False, diff
        diff += sum(x["min"]) != sum(hit["min"])
        left.remove(hit)
    return True, diff


def inject(db, wc: WC2026) -> None:
    """Shadow the four dataset tables with temporary copies that also hold the 32 knockout games."""
    cat = db.execute("select current_database()").fetchone()[0]
    rows = wc.rows()
    for table, data in rows.items():
        # same rows in the same order (rowid): the generators that read rows in table order give the same results
        db.execute(f'create temp table {table} as select * from "{cat}".main.{table} order by rowid')
        cols = len(db.execute(f"select * from {table} limit 0").description)
        db.executemany(f"insert into {table} values ({','.join('?' * cols)})", data)


# ---------------------------------------------------------------------------------------------------- cross-check
LEAGUES = {"it.1": "IT1", "en.1": "GB1", "es.1": "ES1", "de.1": "L1", "fr.1": "FR1"}


def crosscheck(db) -> dict:
    """Every league game of football.json (five leagues) against Transfermarkt: same day (±3), same teams, same score."""
    base = OF_DIR / "football.json"
    out = Counter()
    diffs = []
    if not base.exists():
        return {"games": 0}
    for sd in sorted(p for p in base.iterdir() if p.is_dir() and re.match(r"\d{4}-\d\d$", p.name)):
        season = sd.name[:4]
        for key, comp in LEAGUES.items():
            f = sd / f"{key}.json"
            if not f.exists():
                continue
            tm = db.execute(f"""select date, home_club_id, away_club_id, home_club_goals, away_club_goals from games
                                where competition_id = '{comp}' and season = '{season}' and home_club_goals is not null""").fetchall()
            if not tm:
                continue
            ms = []
            for m in json.loads(f.read_text(encoding="utf-8"))["matches"]:
                sc = m.get("score")
                ft = sc.get("ft") if isinstance(sc, dict) else sc
                if ft:
                    ms.append((dt.date.fromisoformat(m["date"]), m["team1"], m["team2"], list(ft)))
            byd = defaultdict(list)
            for r in tm:
                byd[r[0]].append(r)
            co: dict[str, Counter] = defaultdict(Counter)
            for d, t1, t2, _ in ms:
                for dd in (d - dt.timedelta(1), d, d + dt.timedelta(1)):
                    for r in byd.get(dd, []):
                        co[t1][r[1]] += 1
                        co[t2][r[2]] += 1
            team = {k: c.most_common(1)[0][0] for k, c in co.items()}
            idx = defaultdict(list)
            for r in tm:
                idx[(r[1], r[2])].append(r)
            for d, t1, t2, ft in ms:
                cand = [r for r in idx[(team.get(t1), team.get(t2))] if abs((r[0] - d).days) <= 3]
                if not cand:
                    out["not_found"] += 1
                    continue
                out["games"] += 1
                if [cand[0][3], cand[0][4]] == ft:
                    out["same"] += 1
                else:
                    diffs.append(f"{comp} {season} {d} {t1}-{t2} {ft} / TM {cand[0][3]}-{cand[0][4]}")
    return dict(out) | {"diffs": diffs}


if __name__ == "__main__":
    data = refresh()
    STATIC.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(STATIC, len(data["games"]), "games")

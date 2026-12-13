"""Line-ups and scorers of the Euros 2008–2024 from the English Wikipedia (SPEC §0.10, PR 38).

The articles of every group, of the knockout stage, of the final and of the squads, at pinned revisions. Wikipedia's
text is CC BY-SA 4.0 (the same licence as the Fjelstul World Cup Database, which is itself built from Wikipedia), so
the data derived from it is public: it lives in data/static/intl_lineups.json with the revision of every page read.

What is read, and nothing else:
- the match box (`{{#invoke:Football box}}`): date, the two teams (FIFA codes), the goals of each side (own goals are
  left out, as in the World Cup source);
- the line-up table after it: the starting eleven of each side and the substitutes who came on (`{{subon}}`), with
  their shirt numbers and their position in that match (CB, RWB, DM, LW…; the role used by La Formazione and La Maglia,
  per match as in the World Cup source). Unused substitutes are not players of the match (the same as the World Cup source);
- the squads article: number, position (GK/DF/MF/FW) and date of birth of every player of the tournament.

A player of a match is the squad player linked to the same article (or, when the line-up does not link him, the one
with the same shirt number in that team). Nothing is matched on a name.

Pages are read with `index.php?action=raw` at a revision (`oldid`), one request at a time with our User-Agent
(assets.polite_get); `action=info` tells the current revision of a page when the file is refreshed.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import defaultdict

from .paths import ROOT

WIKI = "https://en.wikipedia.org/w/index.php"
YEARS = (2008, 2012, 2016, 2020, 2024)
GROUPS = {2008: "ABCD", 2012: "ABCD", 2016: "ABCDEF", 2020: "ABCDEF", 2024: "ABCDEF"}
CACHE = ROOT / "cache" / "intl" / "wikipedia"
LICENCE = "CC BY-SA 4.0"
ATTRIBUTION = "Wikipedia, l'enciclopedia libera (contributori di en.wikipedia.org), CC BY-SA 4.0"

# FIFA code of the match boxes -> team name (the names the line-up data has always used; TEAM_ALIASES ties them to
# Transfermarkt). Squad sections are named by Wikipedia: SECTION maps the ones that differ.
TEAM = {
    "ALB": "Albania", "AUT": "Austria", "BEL": "Belgium", "CRO": "Croatia", "CZE": "Czechia", "DEN": "Denmark",
    "ENG": "England", "FIN": "Finland", "FRA": "France", "GEO": "Georgia", "GER": "Germany", "GRE": "Greece",
    "HUN": "Hungary", "ISL": "Iceland", "ITA": "Italy", "NED": "Netherlands", "MKD": "North Macedonia",
    "NIR": "Northern Ireland", "POL": "Poland", "POR": "Portugal", "IRL": "Republic of Ireland", "ROU": "Romania",
    "RUS": "Russia", "SCO": "Scotland", "SRB": "Serbia", "SVK": "Slovakia", "SVN": "Slovenia", "ESP": "Spain",
    "SWE": "Sweden", "SUI": "Switzerland", "TUR": "Türkiye", "UKR": "Ukraine", "WAL": "Wales",
}
SECTION = {"Czech Republic": "Czechia", "Turkey": "Türkiye", "Ireland": "Republic of Ireland"}
SQUAD_POS = {"GK": "GK", "DF": "DF", "MF": "MF", "FW": "FW"}


def titles(year: int) -> list[str]:
    return ([f"UEFA Euro {year} Group {g}" for g in GROUPS[year]]
            + [f"UEFA Euro {year} knockout stage", f"UEFA Euro {year} final", f"UEFA Euro {year} squads"])


def current_revision(title: str) -> int:
    """The current revision of a page (action=info), following a redirect if the title is one."""
    from .assets import polite_get

    html = polite_get(f"{WIKI}?title={title.replace(' ', '_')}&action=info", binary=True).decode("utf-8")
    m = re.search(r'"wgCurRevisionId":(\d+)', html)
    if not m:
        raise RuntimeError(f"Wikipedia: no revision for {title!r}")
    return int(m.group(1))


def page(revid: int, sha256: str | None = None) -> str:
    """The wikitext of a revision (cached; checked against the recorded sha256 when given)."""
    path = CACHE / f"{revid}.txt"
    if not path.exists():
        from .assets import polite_get

        body = polite_get(f"{WIKI}?oldid={revid}&action=raw", binary=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    text = path.read_text(encoding="utf-8")
    if sha256 and digest(text) != sha256:
        raise RuntimeError(f"Wikipedia revision {revid} is not the recorded one (sha256)")
    return text


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def pin(year_titles: dict[int, list[str]] | None = None) -> dict[str, dict]:
    """{title: {"revid", "sha256"}} of the current revisions of every page read."""
    out = {}
    for y in YEARS:
        for t in (year_titles or {}).get(y, titles(y)):
            rev = current_revision(t)
            text = page(rev)
            if text.lstrip().upper().startswith("#REDIRECT"):
                raise RuntimeError(f"Wikipedia: {t!r} is a redirect, name the target page in wp_euro.titles")
            out[t] = {"revid": rev, "sha256": digest(text)}
    return out


# ------------------------------------------------------------------ parsing
def _templates(text: str, start: str) -> list[tuple[int, int]]:
    """(begin, end) of every `{{start...}}` with nested braces (the name in any case, spaces after the braces)."""
    out, i = [], 0
    pat = re.compile(r"\{\{\s*" + re.escape(start[2:]).replace("\\ ", r"\s*"), re.IGNORECASE)
    while (m := pat.search(text, i)) is not None:
        i = m.start()
        depth, j = 0, i
        while j < len(text):
            if text.startswith("{{", j):
                depth += 1
                j += 2
            elif text.startswith("}}", j):
                depth -= 1
                j += 2
                if depth == 0:
                    break
            else:
                j += 1
        out.append((i, j))
        i = j
    return out


def _params(body: str) -> dict[str, str]:
    """Top-level `|name=value` parameters of a template body."""
    out, depth, cur, k = {}, 0, [], 0
    parts = []
    while k < len(body):
        two = body[k:k + 2]
        if two in ("{{", "[["):
            depth += 1
            cur.append(two)
            k += 2
            continue
        if two in ("}}", "]]"):
            depth -= 1
            cur.append(two)
            k += 2
            continue
        if body[k] == "|" and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(body[k])
        k += 1
    parts.append("".join(cur))
    for p in parts[1:]:
        if "=" in p:
            name, _, value = p.partition("=")
            out[name.strip()] = value.strip()
    return out


LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]")


def link_target(s: str) -> str | None:
    m = LINK.search(s)
    return m.group(1).strip().replace("_", " ") if m else None


def person_name(title: str) -> str:
    """The article title without its disambiguation: «Xavi (footballer, born 1980)» -> «Xavi»."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", title).strip()


def _minutes(goal_args: list[str]) -> list[tuple[int, bool]]:
    """(minute, own goal) of every goal of a `{{goal|...}}` template; stoppage time added (45+1 -> 46)."""
    out = []
    for a in goal_args:
        a = a.strip()
        m = re.fullmatch(r"(\d+)(?:\+(\d+))?", a)
        if m:
            out.append([int(m.group(1)) + int(m.group(2) or 0), False])
        elif out and re.fullmatch(r"o\.?\s*g\.?", a.lower()):
            out[-1][1] = True
    return [(a, b) for a, b in out]


def parse_goals(value: str) -> list[tuple[str | None, int, bool]]:
    """(linked article, minute, own goal) of every goal listed in a `goals1`/`goals2` parameter."""
    out = []
    for line in value.splitlines():
        line = line.strip().lstrip("*").strip()
        if not line:
            continue
        who = link_target(line)
        for b, e in _templates(line, "{{goal"):
            args = line[b + 2:e - 2].split("|")[1:]
            for minute, og in _minutes(args):
                out.append((who, minute, og))
    return out


ROW = re.compile(r"^\|\s*([A-Z]{1,3})\s*\|\|\s*(?:'''\s*(\d+)\s*'''|(\d+))?\s*\|\|\s*(.+)$")


def parse_lineups(block: str) -> list[dict]:
    """The two sides of a line-up table: [{"starters": [...], "subs": [...]}, ...]; every player
    {"pos", "num", "link", "text", "on"} (on: came on as a substitute)."""
    sides, cur, part = [], None, "start"
    for raw in block.splitlines():
        line = raw.strip()
        if "Substitutions:" in line:
            part = "subs"
            continue
        if re.search(r"(Managers?|Head coach(es)?)\s*:", line):     # «Managers:» when two share the bench
            if cur is not None:
                sides.append(cur)
            cur, part = None, "start"
            continue
        m = ROW.match(line)
        if not m:
            continue
        if cur is None:
            cur = {"starters": [], "subs": []}
        rest = m.group(4)
        cell = rest.split("||")[0]
        p = {"pos": m.group(1), "num": int(m.group(2) or m.group(3)) if (m.group(2) or m.group(3)) else None,
             "link": link_target(cell), "text": re.sub(r"\(.*?\)|\[\[|\]\]|'''", "", cell.split("|")[-1] if "[[" not in cell else
                                                         (LINK.search(cell).group(2) or LINK.search(cell).group(1))).strip(),
             "on": "{{subon" in rest}
        cur["starters" if part == "start" else "subs"].append(p)
    return sides


def parse_matches(text: str) -> list[dict]:
    """Every match box of a page with its line-up table: date, team codes, goals, the two sides."""
    boxes = sorted(_templates(text, "{{#invoke:Football box") + _templates(text, "{{Football box"))
    boxes = [b for k, b in enumerate(boxes) if not k or b[0] >= boxes[k - 1][1]]     # never one box inside another
    out = []
    for k, (b, e) in enumerate(boxes):
        prm = _params(text[b + 2:e - 2])
        d = re.search(r"\{\{\s*[Ss]tart date\s*\|\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})", prm.get("date", ""))
        codes = [re.search(r"\{\{\s*(?:#invoke:\s*flag\s*\|\s*)?fb(?:-rt)?\s*\|\s*([A-Z]{3})", prm.get(f"team{i}", ""), re.IGNORECASE)
                 for i in (1, 2)]
        if not d or not all(codes):
            continue
        nxt = boxes[k + 1][0] if k + 1 < len(boxes) else len(text)
        sides = parse_lineups(text[e:nxt])
        head = [h for pos, h in HEADINGS(text) if pos < b]
        out.append({"heading": head[-1] if head else "", "date": f"{int(d.group(1)):04d}-{int(d.group(2)):02d}-{int(d.group(3)):02d}",
                    "codes": (codes[0].group(1), codes[1].group(1)),
                    "goals": (parse_goals(prm.get("goals1", "")), parse_goals(prm.get("goals2", ""))),
                    "sides": sides[:2]})
    return out


def HEADINGS(text: str) -> list[tuple[int, str]]:
    return [(m.start(), m.group(1).strip()) for m in re.finditer(r"^==\s*([^=].*?)\s*==\s*$", text, re.MULTILINE)]


SQUAD = re.compile(r"\{\{\s*nat fs (?:g )?player\s*\|")


def parse_squads(text: str) -> dict[str, list[dict]]:
    """{team name: [{"num", "pos", "link", "name", "dob"}]} from a squads article."""
    out: dict[str, list[dict]] = defaultdict(list)
    team = None
    heads = [(m.start(), m.group(1).strip()) for m in re.finditer(r"^===\s*([^=]+?)\s*===\s*$", text, re.MULTILINE)]
    for b, e in _templates(text, "{{nat fs"):
        body = text[b + 2:e - 2]
        if not SQUAD.match(text[b:e]):
            continue
        team = next((h for pos, h in reversed(heads) if pos < b), None)
        prm = _params(body)
        nums = re.findall(r"\|\s*(\d+)\s*(?=[|}])", prm.get("age", ""))
        age = nums[-3:] if len(nums) >= 6 else None          # {{birth date and age2|Y|M|D|Y|M|D(|df=y)}}
        raw = prm.get("name", "")
        sort = re.match(r"\{\{\s*sortname\s*\|([^|}]*)\|([^|}]*)(?:\|([^|}]*))?", raw, re.IGNORECASE)
        if sort:            # {{sortname|First|Last|link|dab=…}}: the link, or "First Last (dab)", or "First Last"
            full = f"{sort.group(1).strip()} {sort.group(2).strip()}".strip()
            third = (sort.group(3) or "").strip()
            dab = re.search(r"\|\s*dab\s*=\s*([^|}]*)", raw)
            if "=" in third:
                third = ""
            link = third or (f"{full} ({dab.group(1).strip()})" if dab and dab.group(1).strip() else full)
        else:
            link = link_target(raw)
        if team is None or not prm.get("no", "").strip().isdigit():
            continue
        out[SECTION.get(team, team)].append({
            "num": int(prm["no"]), "pos": SQUAD_POS.get(prm.get("pos", "").strip(), ""), "link": link,
            "name": person_name(link) if link else re.sub(r"[\[\]']", "", prm.get("name", "")).strip(),
            "dob": f"{int(age[0]):04d}-{int(age[1]):02d}-{int(age[2]):02d}" if age else ""})
    return dict(out)


# ------------------------------------------------------------------ the tournaments
STAGE = {"round of 16": "round_of_16", "quarter-finals": "quarter_finals", "semi-finals": "semifinal"}
POS = {"GK": "Goalkeeper", "DF": "Defender", "MF": "Midfield", "FW": "Attack"}
# the position of the line-up row, i.e. of that match (the World Cup source and the old Euro source are per match too):
# the same Transfermarkt names as intl.POS. The squad's GK/DF/MF/FW only when a row has no position.
ROW_POS = {"GK": "Goalkeeper", "CB": "Centre-Back", "RB": "Right-Back", "LB": "Left-Back", "RWB": "Right-Back",
           "LWB": "Left-Back", "SW": "Sweeper", "DM": "Defensive Midfield", "CM": "Central Midfield",
           "AM": "Attacking Midfield", "RM": "Right Midfield", "LM": "Left Midfield", "RW": "Right Winger",
           "LW": "Left Winger", "RF": "Right Winger", "LF": "Left Winger", "CF": "Centre-Forward", "SS": "Second Striker",
           "DF": "Defender", "MF": "Midfield", "FW": "Attack"}


class SourceError(RuntimeError):
    """A page does not say what the line-up data needs (a player missing from the squad, a side without eleven)."""


def _tokens(s: str) -> set[str]:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return set(re.findall(r"[a-z]+", s))


def _entry(squad: list[dict], link: str | None, num: int | None, text: str = "") -> dict | None:
    """The squad player of a line-up row: the one linked to the same article; else (a row linked through a redirect,
    or not linked) the one with the same number, only if the row's text shares a word with his name."""
    e = next((e for e in squad if link and e["link"] == link), None)
    if e is None and num is not None:
        e = next((e for e in squad if e["num"] == num), None)
        if e is not None and not (_tokens(text) | _tokens(link or "")) & _tokens(e["name"]):
            return None
    if e is None and num is None and link:
        # a scorer linked through a redirect («Dani Güiza» -> «Daniel Güiza»): the only squad player with his surname
        last = re.findall(r"[a-z]+", " ".join(sorted(_tokens(person_name(link).split()[-1]))))
        cands = [x for x in squad if last and set(last) <= _tokens(x["name"])]
        e = cands[0] if len(cands) == 1 else None
    return e


def _texts(year: int, pages: dict[str, dict]) -> dict[str, str]:
    return {t: page(pages[t]["revid"], pages[t]["sha256"]) for t in titles(year)}


def tournament(year: int, pages: dict[str, dict]) -> tuple[list[dict], dict[tuple, list]]:
    """(matches, goals) of one Euro, in the layout intl.py reads: every match with its two line-ups (starters and the
    substitutes who came on: name, date of birth, number, squad position), every goal (own goals left out)."""
    texts = _texts(year, pages)
    squads = parse_squads(texts[f"UEFA Euro {year} squads"])
    for code in {c for t in texts for m in parse_matches(texts[t]) for c in m["codes"]}:
        if TEAM.get(code) not in squads:
            raise SourceError(f"Euro {year}: no squad for {code}")
    errors, matches, goals = [], [], defaultdict(list)
    seen = set()
    for t, text in texts.items():
        if t.endswith("squads"):
            continue
        for m in parse_matches(text):
            names = (TEAM[m["codes"][0]], TEAM[m["codes"][1]])
            key = (m["date"], names)
            if key in seen:                 # the final is also summarised in the knockout article
                continue
            seen.add(key)
            stage = ("group_standings" if " Group " in t else "final" if t.endswith(" final")
                     else STAGE.get(m["heading"].lower(), m["heading"].lower()))
            entry = lambda team, link, num, text="": _entry(squads[team], link, num, text)
            lineups = {}
            for side, team, lu in zip(("home", "away"), names, m["sides"]):
                players = []
                for start, rows in ((True, lu["starters"]), (False, [p for p in lu["subs"] if p["on"]])):
                    for p in rows:
                        e = entry(team, p["link"], p["num"], p["text"])
                        if e is None:
                            errors.append(f"{year} {m['date']} {team}: {p['text'] or p['link']} non è nella rosa")
                            continue
                        if p["num"] is not None and p["num"] != e["num"]:
                            errors.append(f"{year} {m['date']} {team}: {e['name']} numero {p['num']} ≠ rosa {e['num']}")
                        players.append({"name": e["name"], "dob": e["dob"], "num": e["num"],
                                        "pos": ROW_POS.get(p["pos"]) or POS.get(e["pos"], ""),
                                        "start": start})
                if sum(1 for p in players if p["start"]) != 11:
                    errors.append(f"{year} {m['date']} {team}: {sum(1 for p in players if p['start'])} titolari")
                lineups[side] = players
            for team, other, lst in ((names[0], names[1], m["goals"][0]), (names[1], names[0], m["goals"][1])):
                for link, minute, og in lst:
                    if og:
                        continue
                    e = entry(team, link, None)
                    if e is None:
                        errors.append(f"{year} {m['date']} {team}: marcatore {link} non è nella rosa")
                        continue
                    goals[("EURO", m["date"], names[0], names[1])].append((minute, team, e["name"], e["dob"]))
            matches.append({"src": "euro", "comp": "EURO", "year": year, "date": m["date"], "stage": stage,
                            "home": names[0], "away": names[1], "lineups": lineups})
    if errors:
        raise SourceError(f"Euro {year}: " + "; ".join(errors[:20]) + (f" (+{len(errors) - 20})" if len(errors) > 20 else ""))
    return sorted(matches, key=lambda m: (m["date"], m["home"])), dict(goals)


def all_tournaments(pages: dict[str, dict]) -> tuple[list[dict], dict[tuple, list]]:
    matches, goals = [], {}
    for y in YEARS:
        ms, gs = tournament(y, pages)
        matches += ms
        goals.update(gs)
    return matches, goals

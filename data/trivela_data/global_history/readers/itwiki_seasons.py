"""What the season articles of the Italian clubs say besides the scorers: the season table of the players, crowds, coaches.

The articles are those of SPEC §0.17 (data/static/club_history.json: revision and sha256), so nothing new is downloaded.
`Statistiche dei giocatori` gives, for each player and competition, appearances, goals and cards of the season. They are aggregates of the
source (`claim.season_player`): a control for the goals counted match by match and the only trace of the appearances before the
line-ups; they are never spread over matches. A dash is «none» (0), «?» or an empty cell is unknown (NULL), «5+» is unknown too:
a lower bound is not a number.
"""

from __future__ import annotations

import re
from functools import partial

from ...history import comps as itcomps
from ...history import facts, parse
from ...history import wiki as itwiki
from ...history.clubs import BY_KEY
from ...wp_euro import _templates
from .. import clubs, comps
from ..store import Batch, Register
from ..wiki import Items, Pages
from . import club_articles
from .existing import IT

SOURCE = "wikipedia_it_seasons"
ABROAD_SOURCE = "wikipedia_it_seasons_abroad"
LINK = re.compile(r"\[\[([^\[\]|]+)(?:\|([^\[\]]*))?\]\]")


def split(body: str) -> list[str]:
    """The parts of a template body between the `|` outside links and templates."""
    out, depth, buf, i = [], 0, "", 0
    while i < len(body):
        two = body[i:i + 2]
        if two in ("{{", "[[", "}}", "]]"):
            depth += 1 if two in ("{{", "[[") else -1
            buf += two
            i += 2
        elif body[i] == "|" and depth == 0:
            out.append(buf)
            buf, i = "", i + 1
        else:
            buf += body[i]
            i += 1
    return [*out, buf]


def clean(t: str) -> str:
    return re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", re.sub(r"<!--.*?-->", "", t, flags=re.DOTALL), flags=re.DOTALL | re.IGNORECASE)


def number(s: str) -> int | None:
    """A cell of the table as a number; None when the source does not say one («?», empty, «5+»)."""
    s = re.sub(r"[−–—¬]", "-", parse.plain(s)).strip(" '*").replace(" ", "").rstrip("*")
    if s == "-":
        return 0
    s = re.sub(r"\([^)]*\)$", "", s)
    if re.fullmatch(r"(\d+|-)(\+(\d+|-))*", s):                                # «27+1»: league and play-off
        return sum(0 if x == "-" else int(x) for x in s.split("+"))
    return None


def scored(s: str) -> int | None:
    """Goals scored: a goalkeeper has the goals conceded with a minus, and «-26 (1)» also scored one."""
    t = re.sub(r"[−–—¬]", "-", parse.plain(s)).replace(" ", "")
    if re.match(r"'*-[\d?]", t):
        m = re.search(r"\((\d+)\)$", t)
        return int(m.group(1)) if m else 0
    return number(s)


def cap(t: str | None) -> str | None:
    t = " ".join((t or "").split("#")[0].replace("_", " ").split())
    return t[:1].upper() + t[1:] if t else None


def templates(t: str, name: str):
    done = set()
    for v in sorted({name, name[0].lower() + name[1:], name.replace(" ", "_")}):
        for sp in ("{{", "{{ "):
            if sp + v not in t:
                continue
            for a, b in _templates(t, sp + v):
                body = t[a + 2:b - 2]
                if a not in done and re.match(r"\s*" + re.escape(v) + r"\s*(\||$|\n)", body):
                    done.add(a)
                    yield body


def table(t: str, season: str, classify=lambda lab, target, season: itcomps.classify([lab], target, season)):
    """Rows of `Statistiche dei giocatori`: {player, text, comp, apps, goals, yellow, red}; `comp` is what `classify` makes of the label
    (by default the codes of history/comps.py)."""
    for body in templates(t, "Statistiche dei giocatori"):
        parts, names, opts = split(body), {}, {}
        for p in parts[1:]:
            k, eq, v = p.partition("=")
            if eq and "{{" not in k and "[[" not in k:
                m = re.fullmatch(r"\s*Competizione\s*(\d+)\s*", k, re.IGNORECASE)
                if m and parse.plain(v):
                    names[int(m.group(1))] = v.strip()
                elif not m:
                    opts[" ".join(k.split()).lower()] = parse.plain(v)
        for p in parts[1:]:
            stat = next(iter(templates(p, "Sommastat")), None)
            if stat is None:
                continue
            sn = next(iter(templates(p, "Sortname")), None)
            head = p[: p.find("{{Sommastat")] if "{{Sommastat" in p else p
            if sn:
                a = [x.strip() for x in split(sn)[1:]]
                pos = [*(x for x in a if "=" not in x), "", "", ""]
                text = " ".join(x for x in (parse.plain(pos[0]), parse.plain(pos[1])) if x)
                link = None if any(re.match(r"\s*nolink\s*=", x) for x in a) else cap(parse.plain(pos[2]) or text)
            else:
                m = LINK.search(head)
                text, link = parse.plain(head).strip(" -"), cap(m.group(1)) if m else None
            sv = split(stat)[1:]
            o = {x.partition("=")[0].strip().lower(): x.partition("=")[2].strip().lower() for x in sv if re.match(r"\s*[A-Za-zà]+\s*=", x)}
            vals = [x for x in sv if not re.match(r"\s*[A-Za-zà]+\s*=", x)]
            cards = not (o.get("c") == "no" or opts.get("cartellini", "").lower() == "no")
            step = 2 if len(vals) <= 2 else 4                                 # four positions even when the cards are hidden
            while len(vals) > step * max(len(names), 1) and not parse.plain(vals[-1]):
                vals.pop()
            for i in range(0, len(vals), step):
                g = [*vals[i:i + step], "", "", "", ""]
                lab = names.get(i // step + 1)
                if lab and "+" not in parse.plain(lab):                        # «Serie A + spareggi» in one column is no single competition
                    yield {"player": link, "text": text, "comp": classify(parse.plain(lab), parse.target(lab), season), "apps": number(g[0]), "goals": scored(g[1]),
                           "yellow": number(g[2]) if step == 4 and cards else None, "red": number(g[3]) if step == 4 and cards else None}


def crowds(t: str):
    """((date, home, away), attendance) of the match templates that give it."""
    for body in templates(clean(t), "Incontro di club"):
        f = parse.fields(body)
        n = re.sub(r"\D", "", parse.plain(f.get("spettatori", "")).split("(")[0])
        if n and f.get("sport", "calcio").lower() == "calcio" and 0 < int(n) < 200_000:
            yield (parse.iso_date(f.get("giornomese", ""), f.get("anno", "")), parse.plain(f.get("squadra 1", "")), parse.plain(f.get("squadra 2", ""))), int(n)


ABROAD = {("Germany", "bundesliga"): ("GER.BL",), ("Spain", "liga"): ("ESP.L",), ("Spain", "la liga"): ("ESP.L",), ("Spain", "primera división"): ("ESP.L",), ("Spain", "primera division"): ("ESP.L",),
          ("France", "ligue 1"): ("FRA.D1", "FRA.L1"), ("France", "division 1"): ("FRA.D1", "FRA.L1"), ("United Kingdom", "premier league"): ("ENG.PL",), ("United Kingdom", "first division"): ("ENG.D1",)}


def abroad(label: str, country: str | None, y: int, leagues: set[str]) -> str | None:
    """The competition of a column in the article of a foreign club: a league by its exact name, and only where the club played it
    (`leagues`: the top divisions whose grid has the club that season); a cup by its name; None for anything else."""
    if re.search(r"<br|/|qual|spareg|play|releg", label, re.IGNORECASE):
        return None
    codes = ABROAD.get((country or "", label.lower().strip(" .")))
    if codes:
        return next((c for c in codes if c in leagues), None)
    code = club_articles.classify([label], None)
    return club_articles.dated(code, y) if code and code not in ("league", "?") else None


def _column(country, y, leagues, label, _target, _season):
    return abroad(label, country, y, leagues)


def load_abroad(con, reg: Register) -> dict:
    """The same table in the articles of the foreign clubs (data/history/wiki_club_seasons_it.json)."""
    items, pages, b, src = Items("it"), Pages("club_seasons_it", "it"), Batch(ABROAD_SOURCE), "wikipedia_it_clubs_abroad"
    played: dict[tuple[str, str], set[str]] = {}
    for team, season, comp in con.execute("""select distinct id, season, comp from (select home_id id, season, comp from claim.match where source_id = 'wikipedia_en_grids'
            union all select away_id, season, comp from claim.match where source_id = 'wikipedia_en_grids')""").fetchall():
        played.setdefault((team, season), set()).add(comp)
    seen: dict[tuple, dict] = {}
    skipped = 0
    for asked, final, club, y in club_articles.articles("it"):
        text = pages.text(asked)
        if "tatistiche dei giocatori" not in text:
            continue
        q = clubs.linked(club_articles.owner("it", club, items, asked, final), club, None, None, src)
        x = clubs.known(q)
        tid, season = reg.team(name=club, qid=q, tm=x.get("tm"), key=f"it:{club}", country=x.get("country")), f"{y}/{(y + 1) % 100:02d}"
        doc = b.doc(f"it:{asked}", final, *pages.refs[asked][1:])
        name = partial(_column, club_articles.LEAGUE_OF.get(x.get("country"), x.get("country")), y, played.get((tid, season), set()))
        for r in table(clean(text), f"{y}-{y + 1}", name):
            if not r["comp"] or r["comp"] in comps.YEARLY:
                skipped += 1
                continue
            qid = items.get(r["player"]) if r["player"] else None
            who = reg.person(name=re.sub(r"\s*\([^)]*\)$", "", r["player"]) if r["player"] else r["text"], qid=qid, key=("itwiki", r["player"] or f"{tid}|{season}|{r['text']}"), evidence="it.wikipedia link")
            if (o := seen.get((doc, r["comp"], who))) is not None:
                for f in ("apps", "goals", "yellow", "red"):
                    o[f] = o[f] + r[f] if o[f] is not None and r[f] is not None else None
                continue
            seen[doc, r["comp"], who] = {"source_id": ABROAD_SOURCE, "doc": doc, "team_id": tid, "season": season, "comp": r["comp"], "person_id": who, "name": r["text"],
                                         **{f: r[f] for f in ("apps", "goals", "yellow", "red")}}
    b.rows["season_player"] = list(seen.values())
    return {**b.write(con), "columns of other competitions": skipped}


def load(con, reg: Register) -> dict:
    return {"italian": load_italian(con, reg), "abroad": load_abroad(con, reg)}


def load_italian(con, reg: Register) -> dict:
    d, items = facts.load(), Items("it")
    b = Batch(SOURCE)
    att: dict[tuple, set[int]] = {}
    seen: dict[tuple, dict] = {}
    for club, seasons in sorted(d["pages"].items()):
        c = BY_KEY[club]
        tid = reg.team(name=c.name, tm=c.tm, qid=c.qid, country="Italy")
        for s, p in sorted(seasons.items()):
            t = clean(itwiki.text(p))
            y = int(s[:4])
            doc = b.doc(f"{club}:{s}", p["title"], p["revid"], p["sha256"])
            for k, n in crowds(t):
                att.setdefault(k, set()).add(n)
            for r in table(t, s):
                comp = IT.get(r["comp"]) or {"CL": "EUR.EC" if y < 1992 else "EUR.UCL", "EL": "EUR.UC" if y < 2009 else "EUR.UEL"}.get(r["comp"], f"ITX.{r['comp']}")
                qid = items.get(r["player"]) if r["player"] else None
                who = reg.person(name=re.sub(r"\s*\([^)]*\)$", "", r["player"]) if r["player"] else r["text"], qid=qid, key=("itwiki_name", f"n:{r['player'] or f'{club}|{r['text']}'}"),
                                 evidence="it.wikipedia link")
                k = (doc, comp, who)
                if k in seen:                          # a player listed twice (left and came back): the two lines are added
                    o = seen[k]
                    for f in ("apps", "goals", "yellow", "red"):
                        o[f] = o[f] + r[f] if o[f] is not None and r[f] is not None else None
                    continue
                seen[k] = {"source_id": SOURCE, "doc": doc, "team_id": tid, "season": f"{y}/{(y + 1) % 100:02d}", "comp": comp, "person_id": who, "name": r["text"],
                           **{f: r[f] for f in ("apps", "goals", "yellow", "red")}}
    b.rows["season_player"] = list(seen.values())
    out = b.write(con)
    # crowds go to the match claims of the same articles; two articles that differ say nothing
    con.execute("create temp table _att(date date, home varchar, away varchar, n integer)")
    con.executemany("insert into _att values (?, ?, ?, ?)", [(*k, min(v)) for k, v in sorted(att.items(), key=str) if k[0] and len(v) == 1])
    con.execute("""update claim.match m set attendance = a.n from _att a where m.source_id = 'wikipedia_it_clubs' and m.date = a.date and m.home_name = a.home and m.away_name = a.away""")
    out["crowds"] = con.execute("select count(attendance) from claim.match where source_id = 'wikipedia_it_clubs'").fetchall()[0][0]
    out["crowds told differently"] = sum(len(v) > 1 for v in att.values())
    return out

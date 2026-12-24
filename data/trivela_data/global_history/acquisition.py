"""What to read next, decided by the matrix and never by the fame of a club.

`registry` lists, club by club, what is known to exist and what has been read; `queue` turns every unread page into the matches it could complete,
counting the opponents too, and orders the work by facts gained per page. A page is a promise, not a fact: the state says how far we went.
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from functools import lru_cache

from . import census, clubs, comps
from .report import AUTO, DOCS, _csv
from .store import OUT
from .wiki import Items

STATES = {"NOT_AUDITED": "non ancora cercata", "SOURCES_IDENTIFIED": "la pagina esiste, non è stata letta", "SAMPLE_VERIFIED": "letto un campione", "PARTIALLY_INGESTED": "letta in parte", "INGESTED": "letta tutta",
          "RECONCILIATION_REQUIRED": "letta, identità da sistemare", "BLOCKED_BY_ACCESS": "non raggiungibile da qui", "BLOCKED_BY_LICENCE": "le condizioni non lo permettono", "NO_SOURCE_FOUND_YET": "cercata, non trovata",
          "VERIFIED_FOR_SCOPE": "completa e controllata"}
WIKIS = {"it": "italiana", "en": "inglese", "de": "tedesca", "es": "spagnola", "fr": "francese", "ca": "catalana"}
# archives of a single club that have been examined: club item -> (name, url, verdict, licence, source in the warehouse, note)
OWN = OUT / "club_archives.csv"
COMP_CLASS = {"ITA.A": 0, "ITA.CH": 0, "ENG.D1": 0, "ENG.PL": 0, "ESP.L": 0, "GER.CH": 0, "GER.BL": 0, "FRA.D1": 0, "FRA.L1": 0}      # P0: the top divisions


def read_pages() -> dict[tuple[str, str], set[int]]:
    """(wiki, club item) -> first years of the season articles already in the pins, those of the Italian archive included."""
    from .readers import club_articles

    out: dict[tuple[str, str], set[int]] = defaultdict(set)
    for lang in ("en", "it", "fr", "es", "ca"):
        items = Items(lang)
        for asked, final, club, y in club_articles.articles(lang):
            if q := club_articles.owner(lang, club, items, asked, final):
                out[lang, q].add(y)
    return out


GONE = OUT / "season_pages_gone.json"                                 # wiki -> title -> where it leads, for the titles Wikidata lists that are no season article
EXAMINED = {("ca", "Temporada 1962–63 del Leicester City"): "opened: totals of the players, no match"}
WOMEN = re.compile(r"f[ée]min|women|femen|frauen|ladies", re.IGNORECASE)


@lru_cache(maxsize=1)
def gone() -> dict[str, dict[str, str]]:
    return json.loads(GONE.read_text(encoding="utf-8")) if GONE.exists() else {}


def nothing_there(wiki: str, title: str) -> bool:
    """A title that will never give a match: checked and found to lead to the page of the club or nowhere, opened and without a match, or the season of a women's team."""
    return (wiki, title) in EXAMINED or title in gone().get(wiki, {}) or bool(WOMEN.search(title))


def check(log=print) -> dict[str, int]:
    """Ask the wikis where the unread titles lead (network). A redirect to the page of the club is no season article, however many matches the club lacks."""
    from .wiki import BATCH, api

    read, todo = read_pages(), defaultdict(set)
    italian = {p["club"] for p in census.participations() if p["comp"].startswith("ITA")}
    for q, ws in census.season_pages().items():
        for w, ys in ws.items():
            if w == "it" and q in italian:
                continue                                             # read by trivela_data.history, as in `queue`
            todo[w] |= {t for y, t in ys.items() if y not in read.get((w, q), ()) and not WOMEN.search(t)}
    out = {}
    for w, titles in sorted(todo.items()):
        found, ts = {}, sorted(titles)
        for i in range(0, len(ts), BATCH):
            r = api(w, action="query", prop="info", redirects=1, titles="|".join(ts[i:i + BATCH]))["query"]
            led = {x["from"]: x["to"] for k in ("normalized", "redirects") for x in r.get(k, [])}
            there = {p["title"] for p in r.get("pages", []) if not p.get("missing")}
            for t in ts[i:i + BATCH]:
                x = t
                for _ in range(4):
                    x = led.get(x, x)
                if x not in there:
                    found[t] = ""
                elif x != t and not re.search(r"\d{4}", x):
                    found[t] = x
        out[w] = found
        log(f"{w}: {len(ts)} unread, {len(found)} lead to no season article")
    GONE.write_text(json.dumps(out, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    gone.cache_clear()
    return {w: len(x) for w, x in out.items()}


def _seen(con) -> dict[str, dict[str, dict]]:
    """team -> source -> what the claims of that source say of the matches of the club."""
    out: dict[str, dict[str, dict]] = defaultdict(dict)
    for t, s, *v in con.execute("""with g as (select source_id, key, count(*) n from claim.goal group by all), l as (select source_id, key, count(distinct side) n, bool_or(on_min is not null) subs from claim.lineup group by all),
            c as (select source_id, key, unnest([home_id, away_id]) t, comp, cast(season[1:4] as integer) y, hs, a_s from claim.match)
        select c.t, c.source_id, min(y), max(y), count(*), count(*) filter (where hs is not null), count(*) filter (where g.n >= hs + a_s), count(*) filter (where l.n = 2), count(*) filter (where l.subs)
        from c left join g using (source_id, key) left join l using (source_id, key) where t in (select team_id from participation where level = 'top') group by 1, 2""").fetchall():
        out[t][s] = dict(zip(("y0", "y1", "matches", "results", "scorers", "lineups", "subs"), v, strict=True))
    return out


def registry(con, rs: list[dict]) -> list[dict]:
    pages, read = census.season_pages(), read_pages()
    seen, sources = _seen(con), {s: (o, v, u, lic) for s, o, v, u, lic in con.execute("select source_id, origin, verdict, url, licence from source").fetchall()}
    archives: dict[str, list[dict]] = defaultdict(list)
    if OWN.exists():
        with OWN.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                archives[r["item"]].append(r)
    out = []
    for r in rs:
        if not r["top"]:
            continue
        base = {"country": r["country"], "club": r["team_name"], "team_id": r["team_id"], "item": r["item"]}
        mine = seen.get(r["team_id"], {})
        for w, wiki in WIKIS.items():
            ys = {y for y, t in pages.get(r["item"] or "", {}).get(w, {}).items() if y <= comps.LAST and not nothing_there(w, t)}
            done = read.get((w, r["item"]), set())
            if w == "it" and "wikipedia_it_clubs" in mine and r["country"] == "ITA":
                done = done | {y for y in ys if y <= comps.LAST}               # the archive of the Italian clubs reads them all (trivela_data.history)
            if ys or done:
                state = "SOURCES_IDENTIFIED" if not done else "INGESTED" if ys <= done else "PARTIALLY_INGESTED"
                al = sorted(ys | done)
                out.append({**base, "source": f"voci di stagione, Wikipedia {wiki}", "url": f"https://{w}.wikipedia.org", "type": "voci di stagione del club", "from": al[0], "to": al[-1], "pages": len(al), "read": len(ys & done) or len(done), "state": state,
                            "licence": "CC BY-SA 4.0", "publishable": "sì", "access": "API pubblica", "last_check": "2026-12"})
        for s, x in sorted(mine.items()):
            o, v, u, lic = sources.get(s, ("", "", "", ""))
            out.append({**base, "source": s, "url": u, "type": "letta nel magazzino", "from": x["y0"], "to": x["y1"], "pages": None, "read": x["matches"], "results": x["results"], "scorers": x["scorers"], "lineups": x["lineups"], "substitutions": x["subs"],
                        "state": "INGESTED", "licence": lic, "publishable": "sì" if v == "publishable" else "no, solo verifica", "origin": o, "access": "versione fissata", "last_check": "2026-12"})
        for a in archives.get(r["item"] or "", ()):
            out.append({**base, **{k: a.get(k) for k in ("source", "url", "type", "from", "to", "pages", "licence", "publishable", "state", "why", "last_check", "access", "origin")}})
        if not any(x["type"] == "voci di stagione del club" for x in out[-(len(mine) + 8):] if x["team_id"] == r["team_id"]) and not archives.get(r["item"] or ""):
            out.append({**base, "source": "archivio o voci di stagione del club", "type": "da cercare", "state": "NOT_AUDITED", "why": "nessuna voce di stagione su Wikidata; archivi del club non ancora cercati", "last_check": "2026-12"})
    return out


def yields(con) -> dict[tuple[str, str], dict[str, int]]:
    """(wiki, country of the club) -> {read, useful: with at least one match}: many articles of old seasons are a squad list and nothing else, so
    what the pages already read gave says what the next ones are worth."""
    useful = {d for (d,) in con.execute("select distinct doc from claim.match where source_id like 'wikipedia_%_clubs%'").fetchall()}
    land = dict(con.execute("select item, any_value(comp[1:3]) from participation where level = 'top' and item is not null group by 1").fetchall())
    out: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: {"read": 0, "useful": 0})
    from .readers import club_articles

    for w in ("en", "it", "fr", "es", "ca"):
        items = Items(w)
        for asked, final, club, _y in club_articles.articles(w):
            q = club_articles.owner(w, club, items, asked, final)
            if c := land.get(clubs.same().get(q, (q,))[0]):
                out[w, c]["read"] += 1
                out[w, c]["useful"] += bool({f"{w}:{asked}", f"{w}:{final}"} & useful)
    return out


def queue(con) -> list[dict]:
    """Unread season articles grouped by (wiki, country of the club): for each page the matches of that club and season that lack scorers, elevens or
    substitutions. `gain` counts the opponents: one match completed serves two clubs."""
    pages, read = census.season_pages(), read_pages()
    team = dict(con.execute("select qid, team_id from team where qid is not null and kind = 'club'").fetchall())
    lack: dict[tuple[str, int], list] = {(t, y): v for t, y, *v in con.execute("""select team_id, y, count(*), count(*) filter (where not scorers_both), count(*) filter (where not xi_both), list(distinct opp_id) from club_match
        where comp not like 'ENX%' and comp not like 'ITX%' group by 1, 2""").fetchall()}
    out: dict[tuple[str, str], dict] = {}
    for q, ws in pages.items():
        t = team.get(clubs.same().get(q, (q,))[0])
        country = con.execute("select any_value(comp[1:3]) from participation where team_id = ? and level = 'top'", [t]).fetchone()[0] if t else None
        if not country:
            continue
        for w, ys in ws.items():
            if w == "it" and country == "ITA":
                continue                                             # read by trivela_data.history
            for y, title in ys.items():
                if y > comps.LAST or y in read.get((w, q), ()) or nothing_there(w, title):
                    continue
                m, g, x, opp = lack.get((t, y), (0, 0, 0, []))
                k = "senza marcatori" if g else "senza formazioni"
                e = out.setdefault((w, country), {"task": f"Voci di stagione della Wikipedia {WIKIS[w]} sui club: {country}", "wiki": w, "country": country, "pages": 0, "clubs": set(), "opponents": set(), "matches": 0, "no_scorers": 0, "no_lineups": 0, "useful_pages": 0})
                e["pages"] += 1
                e["clubs"].add(t)
                e["opponents"] |= set(opp)
                e["matches"] += m
                e["no_scorers"] += g
                e["no_lineups"] += x
                e["useful_pages"] += k == "senza marcatori"
    rows, gave = [], yields(con)
    for e in out.values():
        r = gave.get((e["wiki"], e["country"]), {"read": 0, "useful": 0})
        share = r["useful"] / r["read"] if r["read"] >= 10 else 1.0
        rows.append({**e, "clubs": len(e["clubs"]), "opponents": len(e["opponents"] - e["clubs"]), "share": round(share, 2), "gain_per_page": round(2 * e["no_scorers"] * share / e["pages"], 2), "state": "SOURCES_IDENTIFIED"})
    return sorted(rows, key=lambda r: (-r["gain_per_page"], r["wiki"], r["country"]))


def unread(least: float = 4.0) -> dict[str, list[str]]:
    """wiki -> titles of the unread season articles of the tasks of the committed queue that gain at least so much per page."""
    with (DOCS / "HISTORICAL_ACQUISITION_QUEUE.csv").open(encoding="utf-8") as f:
        tasks = {(r["wiki"], r["country"]) for r in csv.DictReader(f) if float(r["gain_per_page"]) >= least}
    pages, read, land = census.season_pages(), read_pages(), {p["club"]: p["comp"][:3] for p in census.participations() if p["level"] == "top"}
    out: dict[str, set[str]] = defaultdict(set)
    for q, ws in pages.items():
        for w, ys in ws.items():
            if (w, land.get(q)) in tasks:
                out[w] |= {t for y, t in ys.items() if y not in read.get((w, q), ()) and not nothing_there(w, t)}
    return {w: sorted(ts) for w, ts in sorted(out.items())}


def pin(least: float = 4.0, log=print) -> dict[str, int]:
    """Read what the queue puts first: record the revisions of those articles and the items of the clubs and men they link to (network)."""
    from .readers import club_articles
    from .wiki import Pages

    n = {}
    for w, titles in unread(least).items():
        titles = [t for t in titles if w in club_articles.TITLE and club_articles.subject(w, t)]
        missing = Pages(f"club_seasons_{w}", w).pin(titles, log)
        n[w] = len(titles) - len(missing)
        Items(w).add(club_articles.wanted(w), log)
    return n


def holes(con) -> list[dict]:
    """Competition and decade by the facts still missing, seen from the clubs: where a source for many clubs is worth most."""
    q = con.execute(f"""select comp, y // 10 * 10 d, count(distinct team_id), sum(coalesce(expected, acquired)), sum(coalesce(missing, 0)), sum(greatest(coalesce(expected, acquired) - scorers_both, 0)), sum(greatest(coalesce(expected, acquired) - xi_both, 0)),
            sum(greatest(coalesce(expected, acquired) - referee, 0)) from club_season where level = 'top' and y <= {comps.LAST} group by 1, 2""").fetchall()
    return sorted(({"comp": c, "decade": d, "clubs": n, "expected": int(e or 0), "missing": int(m or 0), "no_scorers": int(g or 0), "no_lineups": int(x or 0), "no_referee": int(r or 0)} for c, d, n, e, m, g, x, r in q),
                  key=lambda r: (COMP_CLASS.get(r["comp"], 1), -(r["missing"] * 4 + r["no_scorers"] * 2 + r["no_lineups"]), r["comp"], r["decade"]))


def write(con, rs: list[dict]) -> dict[str, int]:
    reg = registry(con, rs)
    head = ["country", "club", "team_id", "item", "source", "url", "access", "type", "from", "to", "pages", "read", "results", "scorers", "lineups", "substitutions", "licence", "origin", "publishable", "state", "why", "last_check"]
    _csv("HISTORICAL_CLUB_SOURCE_REGISTRY.csv", head, ([r.get(h) for h in head] for r in reg))
    qs, hs = queue(con), holes(con)
    head = ["rank", "task", "wiki", "country", "state", "pages", "useful_pages", "clubs", "opponents", "matches", "no_scorers", "no_lineups", "share", "gain_per_page"]
    _csv("HISTORICAL_ACQUISITION_QUEUE.csv", head, ([i, *(r[h] for h in head[1:])] for i, r in enumerate(qs, 1)))
    out = [AUTO, "# Piano delle acquisizioni\n\n", ("L'ordine lo dà la matrice: quante partite senza marcatori può completare una pagina non ancora letta, contate per le due squadre. La notorietà del club non entra mai nel calcolo.\n\n"
           "## Pagine già individuate e non lette\n\n| # | Che cosa | Pagine | di cui su stagioni con marcatori mancanti | Club | Avversari toccati | Partite senza marcatori | senza i due undici | Guadagno per pagina |\n|---|---|---|---|---|---|---|---|---|\n")]
    out += [f"| {i} | {r['task']} | {r['pages']} | {r['useful_pages']} | {r['clubs']} | {r['opponents']} | {r['no_scorers']} | {r['no_lineups']} | {str(r['gain_per_page']).replace('.', ',')} |\n" for i, r in enumerate(qs, 1)]
    out.append("\n## Quanto rendono le voci già lette\n\nMolte voci delle stagioni più vecchie sono solo una rosa, senza partite: la resa misurata corregge il guadagno atteso delle prossime.\n\n"
               "| Wikipedia | Paese del club | Voci lette | con almeno una partita | Resa |\n|---|---|---|---|---|\n")
    out += [f"| {WIKIS[w]} | {c} | {r['read']} | {r['useful']} | {100 * r['useful'] // r['read']}% |\n" for (w, c), r in sorted(yields(con).items(), key=lambda x: -x[1]["read"]) if r["read"]]
    out.append("\n## Dove manca di più\n\nPosizioni club-partita (ogni partita conta due volte, una per squadra), massime divisioni. Qui serve una fonte che copra molti club insieme.\n\n"
               "| Competizione | Decennio | Club | Attese | Partite mancanti | Senza marcatori | Senza i due undici | Senza arbitro |\n|---|---|---|---|---|---|---|---|\n")
    out += [f"| `{r['comp']}` | {r['decade']} | {r['clubs']} | {r['expected']} | {r['missing']} | {r['no_scorers']} | {r['no_lineups']} | {r['no_referee']} |\n" for r in hs if r["no_scorers"] or r["no_lineups"]]
    out.append("\n## Fonti per molti club non raggiungibili o non ancora lette\n\nDal catalogo delle fonti. «Non raggiungibile» vale per questa sessione: non vuol dire che la fonte non esista.\n\n| Area | Fonte | Accesso | Verdetto | Competizioni | Nota |\n|---|---|---|---|---|---|\n")
    with (OUT / "source_catalog.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["area"] != "datasets" and (r["accessible"] != "yes" or r["verdict"].startswith("unverified")):
                cell = lambda x: x.replace("|", "/").strip()
                out.append(f"| {cell(r['area'])} | [{cell(r['name'])}]({r['url']}) | {cell(r['accessible'])} | {cell(r['verdict'])} | {cell(r['competitions'])} | {cell(r['notes'])[:160]} |\n")
    out.append("\n## Stati usati nel registro\n\n" + "".join(f"- `{k}`: {v}\n" for k, v in STATES.items()))
    (DOCS / "HISTORICAL_ACQUISITION_PLAN.md").write_text("".join(out), encoding="utf-8")
    return {"sources by club": len(reg), "tasks": len(qs)}

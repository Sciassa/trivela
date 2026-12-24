"""The committed reports that start from the clubs (directive of the owner: every club of the five countries, whatever its fame).

docs/history/HISTORICAL_CLUB_CENSUS.md/.csv              who has played: every club of the top divisions, its names, years, relations
docs/history/HISTORICAL_CLUB_PARTICIPATIONS.csv          club by season; the German regional level is in the .gz beside it
docs/history/HISTORICAL_CLUB_IDENTITY_AUDIT.md, HISTORICAL_CLUB_IDENTITY_CONFLICTS.csv   what is decided and what is open about who is who
docs/history/HISTORICAL_CLUB_COVERAGE.md/.csv, HISTORICAL_CLUB_SEASON_COVERAGE.csv.gz, HISTORICAL_CLUB_GAPS.csv, HISTORICAL_CLUB_EQUITY.csv
docs/history/HISTORICAL_CLUB_BENCHMARKS.md/.csv          every club against an all-time table computed by others
docs/history/HISTORICAL_CLUB_SOURCE_REGISTRY.csv, HISTORICAL_ACQUISITION_QUEUE.csv, HISTORICAL_ACQUISITION_PLAN.md

Everything is computed from the warehouse; the decisions made by hand are in data/history/club_spells.csv.
"""

from __future__ import annotations

import csv
import gzip
import io
from collections import Counter, defaultdict

from . import census, club_coverage, clubs, comps
from .readers import german_leagues
from .report import AUTO, DOCS, _csv

COUNTRIES = {"ITA": "Italia", "ENG": "Inghilterra", "ESP": "Spagna", "GER": "Germania", "FRA": "Francia"}
LABEL = {"result": "risultato", "date": "data", "half_time": "primo tempo", "scorers_both": "marcatori delle due squadre", "scorers_own": "marcatori del club", "scorers_opp": "marcatori avversari",
         "scorer_identity": "identità dei marcatori", "goal_minutes": "minuti dei gol", "assists": "assist (tutti)", "xi_both": "due undici", "xi_own": "undici del club", "xi_opp": "undici avversario",
         "lineup_identity": "identità degli schierati", "bench": "panchine", "substitutions": "sostituzioni", "numbers": "numeri", "positions": "ruoli", "captains": "capitani", "formation": "moduli",
         "coaches": "allenatori", "cards": "cartellini", "referee": "arbitro", "venue": "stadio", "attendance": "spettatori", "advanced": "statistiche avanzate"}
STATUS_IT = {"confirmed": "confermata da due letture", "single": "una sola lettura", "listed_only": "solo in elenco", "matches_only": "solo dalle partite"}
OTHER_DAY = "tabella aggiornata a un'altra data"
it = lambda n: f"{n:,}".replace(",", ".")


def _gz(name: str, head: list[str], rows) -> int:
    """A csv too long to be read by eye, compressed; without a time inside, so two runs give the same bytes."""
    buf, n = io.StringIO(), 0
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(head)
    for r in rows:
        w.writerow(["" if x is None else x for x in r])
        n += 1
    with (DOCS / name).open("wb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as z:
        z.write(buf.getvalue().encode())
    return n


def _years(ys: list[int]) -> str:
    """1929–1935, 1947: consecutive first years joined (the war years are holes, as they were)."""
    out, ys = [], sorted(set(ys))
    for y in ys:
        if out and y == out[-1][1] + 1:
            out[-1][1] = y
        else:
            out.append([y, y])
    return "; ".join(str(a) if a == b else f"{a}–{b}" for a, b in out)


def rows(con) -> list[dict]:
    """One row per club and country, top division; the German regional level is only counted."""
    facts, spells = census.facts(), clubs.spells()
    heirs: dict[str, list[tuple]] = defaultdict(list)
    for item, rs in spells.items():
        for r in rs:
            heirs[item].append((r["relation"], r["club"], r["y0"], r["y1"]))
            heirs[r["club"]].append(("heir" if r["relation"] == "successor" else r["relation"], item, r["y0"], r["y1"]))
    names = {q: n for q, n in con.execute("select qid, min(name) from team where qid is not null group by 1").fetchall()}
    out: dict[tuple[str, str], dict] = {}
    for t, item, comp, y, level, name, city, status, joined, tm, tname in con.execute("""select p.team_id, coalesce(p.item, t.qid), comp, y, level, p.name, p.city, p.status, p.joined, t.tm, t.name from participation p join team t using (team_id)
            order by p.team_id, y, comp""").fetchall():
        r = out.setdefault((comp[:3], t), {"country": comp[:3], "team_id": t, "item": item, "tm": tm, "team_name": tname, "names": {}, "city": None, "top": [], "low": [], "comps": Counter(), "status": Counter(), "joined": Counter()})
        r["city"] = city or r["city"]
        if level == "top":
            r["top"].append(y)
            r["comps"][comp] += 1
            r["status"][status] += 1
            r["joined"][joined] += 1
            if name:
                r["names"].setdefault(name, y)
        else:
            r["low"].append(y)
    for r in out.values():
        f = facts.get(r["item"] or "", {})
        rel = f.get("rel", {})
        r.update(founded=f.get("from"), ended=f.get("to"), city=r["city"] or (f.get("city") or None), rel=rel, site=f.get("site"), wikis=f.get("links"), aliases=f.get("names") or [], spells=heirs.get(r["item"] or "", []))
        r["relatives"] = {k: [names.get(q) or (facts.get(q, {}).get("names") or [q])[0] + f" ({q})" for q in (v if isinstance(v, list) else [v])] for k, v in rel.items()}
        r["decided"] = [f"{k}: {names.get(q) or q} ({a}–{b})" for k, q, a, b in r["spells"]]
    return sorted(out.values(), key=lambda r: (r["country"], min(r["top"] or r["low"]), r["team_name"] or ""))


def write_census(con, rs: list[dict]) -> None:
    top = [r for r in rs if r["top"]]
    text = lambda x: "; ".join(map(str, x)) if isinstance(x, (list, tuple, set)) else x
    _csv("HISTORICAL_CLUB_CENSUS.csv", ["country", "team_id", "wikidata", "transfermarkt", "name", "names_in_the_lists", "other_names", "city", "founded", "ended", "active_in_the_top_division", "first", "last", "seasons", "years",
                                        "competitions", "status", "joined_to_the_warehouse", "relations", "decided", "site"],
         ([r["country"], r["team_id"], r["item"], r["tm"], r["team_name"], text(sorted(r["names"], key=r["names"].get)), text(r["aliases"][:8]), text(r["city"]), text(r["founded"]), text(r["ended"]), max(r["top"]) >= comps.LAST, min(r["top"]), max(r["top"]),
           len(set(r["top"])), _years(r["top"]), "; ".join(f"{c} {n}" for c, n in sorted(r["comps"].items())), "; ".join(f"{k} {n}" for k, n in sorted(r["status"].items())),
           "; ".join(f"{k} {n}" for k, n in sorted(r["joined"].items())), "; ".join(f"{k}: {', '.join(v)}" for k, v in sorted(r["relatives"].items())), "; ".join(r["decided"]), text(r["site"])] for r in top))
    cols = "comp, season, y, stage, level, grp, name, city, team_id, item, status, witness, joined, doc"
    _csv("HISTORICAL_CLUB_PARTICIPATIONS.csv", cols.split(", "), con.execute(f"select {cols} from participation where level = 'top' order by comp, y, stage, grp, name, team_id").fetchall())
    _gz("HISTORICAL_CLUB_PARTICIPATIONS_GERMANY_REGIONAL.csv.gz", cols.split(", "), con.execute(f"select {cols} from participation where level <> 'top' order by comp, y, stage, grp, name, team_id").fetchall())
    out = [AUTO, "# Censimento dei club\n\n", ("Il censimento non parte dalle partite che abbiamo: parte dagli elenchi delle partecipanti e dalle classifiche perpetue pubblicate dalle Wikipedia (revisioni fissate in `data/history/wiki_census_*.json`). "
           "Un club di cui non abbiamo nessuna partita compare lo stesso. L'anno è quello di inizio della stagione.\n\n## Quanti sono\n\n"
           "| Paese | Club negli elenchi della massima divisione | Partecipazioni | confermate da due letture | una sola lettura | elenco senza conferma | solo dalle partite | Altri nomi trovati solo nelle partite, da riconciliare |\n|---|---|---|---|---|---|---|---|\n")]
    for c, n in COUNTRIES.items():
        mine = [r for r in top if r["country"] == c]
        s = sum((r["status"] for r in mine), Counter())
        only = sum(set(r["status"]) == {"matches_only"} for r in mine)
        out.append(f"| {n} | **{len(mine) - only}** | {it(sum(s.values()))} | {it(s['confirmed'])} | {it(s['single'])} | {it(s['listed_only'])} | {it(s['matches_only'])} | {only} |\n")
    out.append(f"| **Totale** | **{sum(set(r['status']) != {'matches_only'} for r in top)}** | {it(sum(sum(r['status'].values()) for r in top))} | | | | | {sum(set(r['status']) == {'matches_only'} for r in top)} |\n\n")
    low = [r for r in rs if r["low"]]
    out.append(f"In Germania prima della Bundesliga (1963) il titolo si assegnava in una fase nazionale fra le vincitrici dei campionati regionali. Nella tabella c'è la fase nazionale; con i campionati regionali di vertice (1897–1963) i club tedeschi sono **{it(len({r['team_id'] for r in rs if r['country'] == 'GER'}))}**, "
               f"di cui {it(sum(not r['item'] for r in low))} conosciuti solo per nome: è un limite superiore, perché lo stesso club può comparire sotto due nomi.\n\n")
    out.append("## Per competizione\n\n| Competizione | Stagioni | Club | Partecipazioni |\n|---|---|---|---|\n")
    out += [f"| {comps.BY_CODE[c].name if c in comps.BY_CODE else c} (`{c}`) | {s} | {k} | {it(n)} |\n" for c, s, k, n in con.execute("select comp, count(distinct y), count(distinct team_id), count(distinct (y, team_id)) from participation where level = 'top' group by 1 order by 1").fetchall()]
    out.append("\n## Come si legge la conferma\n\nPer i sette campionati a girone unico ogni partecipazione è stata letta due volte, da voci diverse: la voce della stagione e la classifica perpetua di un'altra edizione di Wikipedia; dove possibile tornano anche i totali (campionati disputati, partite giocate). "
               "Per il campionato italiano a gironi (1898–1929 e 1945/46) e per le fasi nazionali tedesche la lettura è una, con i totali come controprova quando ci sono.\n\n"
               "Fuori dal censimento, in attesa di una decisione: la DDR-Oberliga (1949–1991) e il campionato italiano di guerra 1943/44.\n\n## I club\n\n")
    for c, n in COUNTRIES.items():
        mine = sorted((r for r in top if r["country"] == c), key=lambda r: (-len(set(r["top"])), r["team_name"] or ""))
        out.append(f"### {n}\n\n" + " · ".join(f"{r['team_name']} ({len(set(r['top']))})" for r in mine) + "\n\n")
    (DOCS / "HISTORICAL_CLUB_CENSUS.md").write_text("".join(out), encoding="utf-8")


def identities(con, rs: list[dict]) -> list[dict]:
    """Every doubt about who a club is, with its state: DECIDED (a rule or a line of club_spells.csv), OPEN (nobody has looked at it yet)."""
    out, spells = [], clubs.spells()
    heirs = {r["club"] for v in spells.values() for r in v}
    for item, v in sorted(spells.items()):
        out += [{"kind": r["relation"], "state": "DECIDED", "item": item, "other": r["club"], "from": r["y0"], "to": r["y1"], "matches": None, "what": r.get("why") or r.get("reason") or ""} for r in v]
    first = con.execute("""select t.team_id, t.qid, t.name, m.comp[1:3], min(m.y), max(m.y), count(*), list(m.y) from team t join (select home_id t, comp, y from match union all select away_id, comp, y from match) m on m.t = t.team_id
        where t.kind = 'club' and t.qid is not null group by all""").fetchall()
    facts, best = census.facts(), {}
    for t, q, name, _c, a, b, n, ys in first:
        x = best.setdefault(t, [q, name, a, b, 0, []])
        x[2], x[3], x[4] = min(x[2], a), max(x[3], b), x[4] + n
        x[5] += ys
    year = lambda v: next((int(str(x)[:4]) for x in (v if isinstance(v, list) else [v]) if x and str(x)[:4].isdigit()), None)
    for q, name, a, b, _n, ys in best.values():
        f = facts.get(q)
        if not f:
            continue
        born, dead = year(f.get("from")), year(f.get("to"))
        early, late = [y for y in ys if born and y < born - 1], [y for y in ys if dead and y > dead]
        state = "DECIDED" if q in spells or q in heirs else "OPEN"
        if early:
            out.append({"kind": "before_foundation", "state": state, "item": q, "other": "", "from": a, "to": born, "matches": len(early), "what": f"{name}: partite dal {a}, fondazione dichiarata {born}"})
        if late:
            out.append({"kind": "after_the_end", "state": state, "item": q, "other": "", "from": dead, "to": b, "matches": len(late), "what": f"{name}: partite fino al {b}, cessazione dichiarata {dead}"})
    for r in rs:
        if r["top"] and not r["item"]:
            out.append({"kind": "no_item", "state": "OPEN", "item": "", "other": "", "from": min(r["top"]), "to": max(r["top"]), "matches": None, "what": f"{r['team_name']} ({r['country']}): nessun elemento Wikidata trovato"})
        if r["joined"]["name"]:
            out.append({"kind": "joined_by_name", "state": "OPEN", "item": r["item"], "other": "", "from": min(r["top"] or r["low"]), "to": max(r["top"] or r["low"]), "matches": None, "what": f"{r['team_name']}: nelle partite di {r['joined']['name']} stagioni il club ha un'altra identità, abbinata per nome"})
    return sorted(out, key=lambda x: (x["state"] != "OPEN", x["kind"], -(x["matches"] or 0), x["what"]))


KINDS = {"successor": "società distinta, con un'erede", "same": "stessa società, due elementi", "error": "errore di una fonte", "before_foundation": "partite prima della fondazione dichiarata", "after_the_end": "partite dopo la cessazione dichiarata",
         "no_item": "senza elemento Wikidata", "joined_by_name": "abbinato per nome nella stagione"}


def write_identities(con, rs: list[dict]) -> None:
    xs = identities(con, rs)
    _csv("HISTORICAL_CLUB_IDENTITY_CONFLICTS.csv", ["kind", "state", "item", "other", "from", "to", "matches", "what"], ([x[k] for k in ("kind", "state", "item", "other", "from", "to", "matches", "what")] for x in xs))
    n = Counter((x["kind"], x["state"]) for x in xs)
    out = [AUTO, "# Identità dei club\n\n", ("Due società non si sommano mai da sole. Si distinguono quattro cose: la **società** (chi era iscritto quell'anno), la **continuità sportiva** documentata, la **tradizione** condivisa (tifosi, colori, città) e il **criterio della competizione** "
           "(a chi la lega attribuisce i titoli). Il magazzino registra la prima; le altre sono relazioni fra società (`rel` in `census_clubs.json`, colonna `relations` del censimento) e si usano solo in viste che lo dichiarano. "
           "Ogni attribuzione è reversibile: basta cambiare una riga di `data/history/club_spells.csv` e ricostruire.\n\n## Stato\n\n| Caso | Decisi | Aperti |\n|---|---|---|\n")]
    out += [f"| {t} | {n[k, 'DECIDED']} | {n[k, 'OPEN']} |\n" for k, t in KINDS.items()]
    out.append("\n## Decisioni prese a mano\n\n| Elemento delle fonti | Club di quelle stagioni | Dal | Al | Relazione | Motivo |\n|---|---|---|---|---|---|\n")
    names = dict(con.execute("select qid, min(name) from team where qid is not null group by 1").fetchall())
    out += [f"| {names.get(x['item'], x['item'])} | {names.get(x['other'], x['other'])} | {x['from']} | {x['to']} | {KINDS[x['kind']]} | {x['what'].replace('|', '/')} |\n" for x in xs if x["kind"] in ("successor", "same", "error")]
    out.append("\n## I casi aperti con più partite\n\nUna data di fondazione diversa dalla prima partita non prova un errore: spesso Wikidata porta l'anno della fusione o della rifondazione. Sono casi da guardare uno per uno.\n\n| Caso | Partite | Che cosa non torna |\n|---|---|---|\n")
    out += [f"| {KINDS[x['kind']]} | {x['matches'] or ''} | {x['what'].replace('|', '/')} |\n" for x in sorted((x for x in xs if x["state"] == "OPEN"), key=lambda x: -(x["matches"] or 0))[:40]]
    (DOCS / "HISTORICAL_CLUB_IDENTITY_AUDIT.md").write_text("".join(out), encoding="utf-8")


def write_coverage(con) -> list[dict]:
    ns = club_coverage.NAMES
    cols = [x for n in ns for x in (n, "p_" + n)]
    _csv("HISTORICAL_CLUB_COVERAGE.csv", ["country", "team_id", "name", "seasons", "first", "last", "expected", "acquired", "acquired_of_expected", "seasons_without_matches", "missing", *(c.replace("p_", "publishable_", 1) if c[:2] == "p_" and c[2:] in ns else c for c in cols)],
         con.execute(f"select country, team_id, name, seasons, y0, y1, expected, acquired, acquired_of_expected, empty_seasons, missing, {', '.join(cols)} from club_total order by country, name, team_id").fetchall())
    _gz("HISTORICAL_CLUB_SEASON_COVERAGE.csv.gz", ["team_id", "comp", "season", "name", "level", "status", "expected", "acquired", "missing", "excess", "conflicting", *cols],
        con.execute(f"select team_id, comp, season, name, level, status, expected, acquired, missing, excess, conflicting, {', '.join(cols)} from club_season order by comp, y, team_id, name").fetchall())
    _csv("HISTORICAL_CLUB_GAPS.csv", ["comp", "season", "name", "team_id", "expected", "acquired", "missing", "without_result", "without_scorers", "without_lineups", "reason"], con.execute("""select comp, season, name, team_id, expected, acquired, missing,
        acquired - result, acquired - scorers_both, acquired - xi_both, case when acquired = 0 then 'nessuna partita' when missing > 0 then 'mancano partite' when expected is null then 'numero atteso non noto' when result < acquired then 'risultato da chiarire' when scorers_both < acquired then 'mancano marcatori' else 'mancano formazioni' end
        from club_season where level = 'top' and y <= ? and (acquired = 0 or coalesce(missing, 0) > 0 or result < acquired or scorers_both < acquired) order by comp, y, name, team_id""", [comps.LAST]).fetchall())
    eq = [dict(e, by=by) for by in ("comp", "country", "decade") for e in club_coverage.equity(con, by)]
    heads = ["by", "group", "field", "measure", "clubs", "complete", "expected", "weighted", "mean", "median", "p10", "lowest", *(b for b, _ in club_coverage.BANDS), "worst"]
    _csv("HISTORICAL_CLUB_EQUITY.csv", heads, ([e[h] for h in heads] for e in eq))
    out = [AUTO, "# Copertura vista dai club\n\n", ("Le righe vengono dal censimento, non dalle partite: un club senza dati resta visibile con zero. Le percentuali sono calcolate sulle partite attese dal formato, quindi solo nei campionati a girone unico; "
           "dove il formato non dice quante partite toccavano a un club (gironi, fasi nazionali, coppe) il numero atteso è **ignoto**, non zero. `HISTORICAL_CLUB_EQUITY.csv` ha tutte le misure per competizione, Paese e decennio, sull'acquisito e sul pubblicabile.\n\n"
           "## Quanto è uniforme\n\n| Paese | Dato | Club | Media ponderata | Media fra i club | Mediana | 10° percentile | Minimo | A zero | Sotto il 50% | Completi |\n|---|---|---|---|---|---|---|---|---|---|---|\n")]
    pc = lambda x: f"{x:.1f}%".replace(".", ",")
    show = ("result", "scorers_both", "goal_minutes", "xi_both", "substitutions", "referee", "attendance")
    out += [f"| {COUNTRIES[e['group']]} | {LABEL[e['field']]} | {e['clubs']} | {pc(e['weighted'])} | {pc(e['mean'])} | {pc(e['median'])} | {pc(e['p10'])} | {pc(e['lowest'])} | {e['zero']} | {e['lt50']} | {e['whole']} |\n"
            for e in eq if e["by"] == "country" and e["measure"] == "acquired" and e["field"] in show]
    out.append("\n## Germania prima della Bundesliga: i campionati regionali\n\nLe percentuali della Germania qui sopra riguardano la Bundesliga e non dicono nulla di questo livello, il più alto che un club tedesco giocava ogni settimana fino al 1963. "
               "Le partite disputate sono la somma delle classifiche finali delle voci; quelle acquisite sono solo i risultati dei tabelloni che quelle classifiche confermano.\n\n"
               "| Periodo | Partite disputate secondo le classifiche | Acquisite | Quota |\n|---|---|---|---|\n")
    there, got = german_leagues.played(), dict(con.execute("select y, count(*) from match where comp = ? group by 1", [german_leagues.COMP]).fetchall())
    for name, a, b in (("Campionati delle federazioni, 1897–1933", 0, 1932), ("Gauligen, 1933–1945", 1933, 1944), ("Oberligen, 1945–1963", 1945, 1962)):
        n, k = (sum(v for y, v in x.items() if a <= y <= b) for x in (there, got))
        out.append(f"| {name} | {it(n)} | {it(k)} | {pc(100 * k / n if n else 0)} |\n")
    out.append("\n## I venti club meno coperti di ogni Paese\n\nOrdinati per media delle quote di risultati, marcatori e formazioni sulle partite attese (o acquisite, dove le attese non sono note).\n")
    for c, n in COUNTRIES.items():
        out.append(f"\n### {n}\n\n| Club | Stagioni | Partite attese | Acquisite | Con risultato | Con marcatori | Con i due undici | Perché |\n|---|---|---|---|---|---|---|---|\n")
        for name, s, y0, y1, e, acq, r, g, x, empty in con.execute("""select name, seasons, y0, y1, expected, acquired, result, scorers_both, xi_both, empty_seasons from club_total where country = ? and y0 <= ?
                order by (result + scorers_both + xi_both) / greatest(coalesce(expected, 0), acquired, 1), seasons desc, name limit 20""", [c, comps.LAST]).fetchall():
            why = "nessuna partita: la stagione non ha ancora una fonte letta" if not acq else ("stagioni prima delle fonti con i tabellini" if y1 < 2012 and not x else "tabellini solo per una parte delle stagioni") + (f"; {empty} stagioni vuote" if empty else "")
            out.append(f"| {name} | {s} ({y0}–{y1}) | {e if e is not None else 'ignote'} | {acq} | {r} | {g} | {x} | {why} |\n")
    out.append("\n## Le coppe nazionali\n\nQui il regolamento non dice quante partite tocca giocare a un club, ma dice come finisce la sua corsa: con una sfida persa o con la coppa vinta. Ogni stagione di massima divisione è controllata così. "
               "**Chiuso**: si vede come il club è uscito. **Aperto**: ha vinto tutte le sfide che abbiamo e non la coppa, quindi manca almeno una partita. **Senza vincitore**: manca una ripetizione o decise una monetina. **Gironi**: il percorso non prova nulla. "
               "**Assente**: nessuna partita; può non essersi iscritto (Coppa di Lega inglese degli anni Sessanta) o può mancare a noi. L'elenco è in `HISTORICAL_CLUB_CUP_GAPS.csv`.\n\n"
               "| Coppa | Stagioni dei club | Chiuso | Aperto | Senza vincitore | Gironi | Assente |\n|---|---|---|---|---|---|---|\n")
    out += [f"| {comps.BY_CODE[c].name} | {it(n)} | {it(a)} | {b} | {d} | {e} | {f} |\n" for c, n, a, b, d, e, f in con.execute("""select comp, count(*), count(*) filter (where state = 'closed'), count(*) filter (where state = 'open'),
        count(*) filter (where state = 'level'), count(*) filter (where state = 'groups'), count(*) filter (where state = 'absent') from cup_run group by 1 order by 1""").fetchall()]
    _csv("HISTORICAL_CLUB_CUP_GAPS.csv", ["comp", "year", "club", "team_id", "state"], con.execute("select comp, y, name, team_id, state from cup_run where state <> 'closed' order by comp, y, name, team_id").fetchall())
    (DOCS / "HISTORICAL_CLUB_COVERAGE.md").write_text("".join(out), encoding="utf-8")
    return eq


def benchmark(con) -> list[dict]:
    """Every club of the single-table championships against an all-time table that somebody else computed: matches, wins, draws, losses, goals.
    A reference is never used as data. Strata: decade of the first season, how many seasons, still there or not, with an heir or not."""
    census.participations()                                          # it fills the last season each table knows
    heirs = {i for i, rs in clubs.spells().items()} | {r["club"] for rs in clubs.spells().values() for r in rs}
    team = dict(con.execute("select item, any_value(team_id) from participation where item is not null group by 1").fetchall())
    out = []
    for _lang, _title, cs in census.COUNTS:
        if cs[0] not in census.GRIDS:
            continue
        untils = Counter(x["until"] for x in census.references()[cs[0]].values() if "until" in x)
        last = untils.most_common(1)[0][0]
        ours = {t: r for t, *r in con.execute("""select t, count(*), count(*) filter (where f > a), count(*) filter (where f = a), count(*) filter (where f < a), sum(f), sum(a), min(y), max(y), count(distinct y) from (
            select home_id t, hs f, a_s a, y from match where comp in (select unnest(?)) and y <= ? and status is distinct from 'void' and hs is not null union all
            select away_id, a_s, hs, y from match where comp in (select unnest(?)) and y <= ? and status is distinct from 'void' and hs is not null) group by 1""", [list(cs), last, list(cs), last]).fetchall()}
        for q, x in sorted(census.references()[cs[0]].items()):
            t = team.get(q)
            if t not in ours or not x.get("expected"):
                continue
            n, w, d, lost, f, a, y0, y1, s = ours[t]
            rec = [*x["record"], None, None, None, None, None][:5]
            out.append({"country": cs[0][:3], "club": x["name"], "team_id": t, "first": y0, "last": y1, "seasons": s, "until": last, "stratum_decade": y0 // 10 * 10, "stratum_seasons": "1" if s == 1 else "2-5" if s < 6 else "6-20" if s < 21 else "21+",
                        "stratum_state": "nella massima divisione" if y1 >= last else "uscito", "stratum_identity": "con predecessori o eredi" if q in heirs else "semplice", "matches": n, "matches_told": x["matches"], "won": w, "won_told": rec[0], "drawn": d,
                        "drawn_told": rec[1], "lost": lost, "lost_told": rec[2], "scored": int(f), "scored_told": rec[3], "conceded": int(a), "conceded_told": rec[4]})
    for r in out:
        now = r["last"] >= r["until"] or r["matches"] < r["matches_told"] <= r["matches"] + 38
        r["verdict"] = "uguale" if r["matches"] == r["matches_told"] and [r["won"], r["drawn"], r["lost"]] == [r["won_told"], r["drawn_told"], r["lost_told"]] else \
            "stesse partite, esiti diversi" if r["matches"] == r["matches_told"] else OTHER_DAY if now and 0 < abs(r["matches_told"] - r["matches"]) <= 38 else "partite diverse"
        r["goals"] = "uguali" if (r["scored"], r["conceded"]) == (r["scored_told"], r["conceded_told"]) else "diversi"
    return out


def write_benchmarks(con) -> list[dict]:
    rs = benchmark(con)
    if rs:
        _csv("HISTORICAL_CLUB_BENCHMARKS.csv", list(rs[0]), (r.values() for r in rs))
    out = [AUTO, "# Ogni club contro una classifica perpetua\n\n", ("Non un campione di squadre famose: tutti i club dei campionati a girone unico, confrontati con una classifica perpetua calcolata da altri (Wikipedia, revisioni fissate). Il riferimento non entra mai nei dati. "
           "Partite, vittorie, pareggi e sconfitte sono contate qui una per una. Le differenze sono spesso della tabella (gare annullate, a tavolino, stagione in corso): l'elenco è in `HISTORICAL_CLUB_BENCHMARKS.csv`.\n")]
    for key, title in (("country", "Paese"), ("stratum_decade", "Decennio della prima stagione"), ("stratum_seasons", "Stagioni in massima divisione"), ("stratum_state", "Oggi"), ("stratum_identity", "Identità")):
        out.append(f"\n## {title}\n\n| {title} | Club | Partite, V, N, P uguali | Stesse partite, esiti diversi | Tabella di un'altra data | Partite diverse | Gol uguali |\n|---|---|---|---|---|---|---|\n")
        for v in sorted({r[key] for r in rs}, key=str):
            mine = [r for r in rs if r[key] == v]
            n = Counter(r["verdict"] for r in mine)
            out.append(f"| {COUNTRIES.get(v, v)} | {len(mine)} | {n['uguale']} | {n['stesse partite, esiti diversi']} | {n[OTHER_DAY]} | {n['partite diverse']} | {sum(r['goals'] == 'uguali' for r in mine)} |\n")
    (DOCS / "HISTORICAL_CLUB_BENCHMARKS.md").write_text("".join(out), encoding="utf-8")
    return rs


def write(con) -> dict[str, int]:
    rs = rows(con)
    write_census(con, rs)
    write_identities(con, rs)
    write_coverage(con)
    write_benchmarks(con)
    from . import acquisition

    return {"clubs": sum(bool(r["top"]) for r in rs), **acquisition.write(con, rs)}

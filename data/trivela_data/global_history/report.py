"""The committed reports of the warehouse, all computed: `python -m trivela_data.global_history report`.

docs/history/HISTORICAL_COVERAGE_MATRIX.csv   one line per competition and edition; for each domain `STATE:matches that have it`
docs/history/HISTORICAL_COVERAGE.md           the same by competition, for people
docs/history/HISTORICAL_CONFLICTS.csv         every disagreement between sources, with the decision
docs/history/HISTORICAL_BENCHMARKS.md         known totals against the goals counted: a reference is never used as data
docs/history/HISTORICAL_SOURCE_CATALOG.md      every source examined, from data/history/source_catalog.csv
"""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

import duckdb

from . import comps, stats
from .coverage import DOMAINS
from .store import DB, OUT

DOCS = Path(__file__).resolve().parents[3] / "docs" / "history"
IT = {"result": "risultati", "date": "date", "scorers": "marcatori", "goal_minutes": "minuti dei gol", "assists": "assist", "lineups": "formazioni", "lineup_one_side": "almeno una formazione", "substitutions": "cambi", "cards": "cartellini",
      "referee": "arbitro", "venue": "stadio", "attendance": "spettatori", "coaches": "allenatori", "advanced": "statistiche avanzate"}
AUTO = "<!-- generato da `python -m trivela_data.global_history report`: non modificare a mano -->\n\n"


def _csv(name: str, head: list[str], rows) -> int:
    n = 0
    with (DOCS / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        for r in rows:
            w.writerow(["" if x is None else x for x in r])
            n += 1
    return n


def matrix(con) -> int:
    got: dict[tuple, dict] = defaultdict(dict)
    for c, s, d, exp, basis, acq, ok, state, srcs, unid in con.execute("select comp, season, domain, expected, basis, acquired, complete, state, sources, unidentified from coverage order by comp, season").fetchall():
        e = got[c, s]
        e.update(expected=exp, basis=basis, acquired=acq, sources=srcs)
        e[d] = f"{state}:{ok}"
        if d == "scorers":
            e["unidentified"] = unid
    ds = list(DOMAINS)
    return _csv("HISTORICAL_COVERAGE_MATRIX.csv", ["comp", "name", "season", "expected", "basis", "acquired", *ds, "scorers_without_identity", "sources"],
                ([c, comps.BY_CODE[c].name, s, e["expected"], e["basis"], e["acquired"], *(e[d] for d in ds), e.get("unidentified"), e["sources"]] for (c, s), e in sorted(got.items())))


def by_competition(con) -> None:
    out = [AUTO, "# Copertura per competizione\n\n",
           ("Partite che hanno il dato, sul totale atteso quando il formato lo fa conoscere (`/ n`), altrimenti sulle partite acquisite (`di n`). Nessuna percentuale complessiva: "
           "una competizione con tutti i risultati può non avere nessuna formazione. Il dettaglio per edizione è in `HISTORICAL_COVERAGE_MATRIX.csv`.\n\n")]
    names = list(IT)
    out.append("| Competizione | Edizioni con dati / previste | " + " | ".join(IT[d] for d in names) + " |\n|" + "---|" * (len(names) + 2) + "\n")
    q = con.execute("""select comp, domain, count(*) filter (where acquired > 0), count(*), sum(acquired), sum(complete), sum(expected), count(expected), count(*) filter (where state = 'COMPLETE')
        from coverage where note is distinct from 'current' group by 1, 2""").fetchall()
    got = {(r[0], r[1]): r[2:] for r in q}
    for c in comps.COMPS:
        if (c.code, "result") not in got:
            continue
        held, eds = got[c.code, "result"][:2]
        cells = []
        for d in names:
            _h, n, acq, ok, exp, nexp, full = got[c.code, d]
            cells.append("–" if not ok else f"{ok:,} / {exp:,}".replace(",", ".") + (f" · {full} ed. complete" if d in ("result", "scorers") else "") if nexp == n else f"{ok:,} di {acq:,}".replace(",", "."))
        out.append(f"| {c.name} (`{c.code}`) | {held} / {eds} | " + " | ".join(cells) + " |\n")
    (DOCS / "HISTORICAL_COVERAGE.md").write_text("".join(out), encoding="utf-8")


def conflicts(con) -> int:
    return _csv("HISTORICAL_CONFLICTS.csv", ["comp", "season", "date", "home", "away", "field", "source_a", "value_a", "source_b", "value_b", "decision", "reason"], con.execute("""
        select m.comp, m.season, m.date, h.name, a.name, c.field, c.source_a, c.value_a, c.source_b, c.value_b, c.decision, c.reason from conflict c join match m using (match_id)
        join team h on h.team_id = m.home_id join team a on a.team_id = m.away_id order by all""").fetchall())


def benchmarks(con) -> list[dict]:
    stats.install(con)
    people: dict[str, set[str]] = defaultdict(set)
    for q, p in con.execute("select external_id, person_id from person_link where provider = 'wikidata' union select qid, person_id from person where qid is not null").fetchall():
        people[q].add(p)
    teams = dict(con.execute("select tm, team_id from team where tm is not null and kind = 'club'").fetchall())
    out = []
    with (OUT / "benchmarks.csv").open(encoding="utf-8") as f:
        for b in csv.DictReader(f):
            cs, team = [x for x in b["comps"].split("|") if x] or None, teams.get(b["team_tm"]) if b["team_tm"] else None
            ids = people.get(b["qid"], set())
            r = {**b, "ids": len(ids), "counted": None, "open": None, "nameless": None, "tables": None, "window": ""}
            if len(ids) == 1:
                p = next(iter(ids))
                if b["measure"] == "goals":
                    t = stats.total(con, p, cs, team)
                    r.update(counted=t["goals"], sure=t["sure"], elsewhere=t["elsewhere"], open=t["open_matches"], nameless=t["nameless"], window=f"{t['from'] or '–'}…{t['to'] or '–'}")
                else:
                    a = stats.appearances(con, p, cs, team)
                    r.update(counted=a["lineups"], tables=a["tables"], window=f"{a['seasons']} stagioni nelle tabelle")
            out.append(r)
    return out


def write_benchmarks(con) -> None:
    rows = benchmarks(con)
    out = [AUTO, "# Totali noti e totali contati\n\n",
           ("Il riferimento è un numero pubblicato altrove, scritto in `data/history/benchmarks.csv` solo per il confronto: non entra mai nei dati e nessun gol viene aggiunto per raggiungerlo. "
           "«Partite aperte» conta le partite di quelle squadre e stagioni in cui almeno un gol non ha un marcatore certo; «gol senza nome» quanti sono.\n\n## Gol\n\n"),
           "| Giocatore | Perimetro | Riferimento | Contati | di cui senza disaccordi | Altre versioni gliene danno | Differenza | Partite aperte | Gol senza nome | Finestra |\n|---|---|---|---|---|---|---|---|---|---|\n"]
    for r in rows:
        if r["measure"] == "goals":
            n = r["counted"]
            out.append(f"| {r['player']} | {r['note']} | {r['reference']} | {'–' if n is None else n} | {'' if n is None else r['sure']} | {'' if n is None else r['elsewhere']} | {'identità non unica' if n is None else n - int(r['reference'])} | {r['open'] if n is not None else ''} | {r['nameless'] if n is not None else ''} | {r['window']} |\n")
    out.append("\n## Presenze\n\nDue misure diverse, mai sommate: le formazioni partita per partita e le tabelle stagionali delle voci dei club.\n\n"
               "| Giocatore | Perimetro | Riferimento | Dalle formazioni | Dalle tabelle | Nota |\n|---|---|---|---|---|---|\n")
    out += [f"| {r['player']} | {r['note']} | {r['reference']} | {r['counted']} | {r['tables']} | {r['window']} |\n" for r in rows if r["measure"] == "apps"]
    c = con.execute("""select comp, count(*), count(*) filter (where told = counted), count(*) filter (where told <> counted and open_matches > 0), count(*) filter (where told <> counted and open_matches = 0)
        from v_control where told > 0 and comp in (select comp from competition) group by 1 order by 1""").fetchall()
    out.append("\n## Controllo sulle tabelle stagionali\n\nGiocatore × stagione × squadra con almeno un gol nella tabella della voce del club, confrontati con i gol contati partita per partita.\n\n"
               "| Competizione | Righe | Uguali | Diverse con partite aperte | Diverse senza partite aperte (da studiare) |\n|---|---|---|---|---|\n")
    out += [f"| {comps.BY_CODE[x[0]].name if x[0] in comps.BY_CODE else x[0]} | {x[1]} | {x[2]} ({100 * x[2] / x[1]:.1f}%) | {x[3]} | {x[4]} |\n" for x in c]
    (DOCS / "HISTORICAL_BENCHMARKS.md").write_text("".join(out), encoding="utf-8")


AREAS = {"world": "Mondo e più Paesi", "italy": "Italia", "england": "Inghilterra", "spain-france": "Spagna e Francia", "germany-europe": "Germania e coppe europee", "datasets": "Archivi, hub di dati e ricerca accademica"}
VERDICTS = {"publishable": "pubblicabile", "verify_only": "solo verifica", "not_usable": "non utilizzabile", "unverified": "non verificata"}


def catalogue() -> int:
    """HISTORICAL_SOURCE_CATALOG.md from data/history/source_catalog.csv, the list of the sources examined (used or not)."""
    with (OUT / "source_catalog.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cell = lambda x: x.replace("|", "/").strip()
    pct = lambda x: x + "%" if x.replace(".", "").isdigit() else x
    out = [AUTO, ("# Catalogo delle fonti\n\nOgni riga è una fonte esaminata, anche se scartata. «Non verificata» vuol dire che non è stata letta (rete, tempo), non che non esista. "
           "Tutte le colonne (versione, origine, controlli incrociati, percentuali) sono in `data/history/source_catalog.csv`; le licenze sono discusse in `HISTORICAL_LICENSING.md`.\n")]
    for a, title in AREAS.items():
        mine = [r for r in rows if r["area"] == a]
        if not mine:
            continue
        out.append(f"\n## {title}\n\n| Fonte | Licenza | Verdetto | Competizioni | Stagioni | Partite | Marcatori | Formazioni | Note |\n|---|---|---|---|---|---|---|---|---|\n")
        for r in sorted(mine, key=lambda r: (list(VERDICTS).index(r["verdict"].split(" ")[0]) if r["verdict"].split(" ")[0] in VERDICTS else 9, r["source_id"])):
            v = r["verdict"].replace(r["verdict"].split(" ")[0], VERDICTS.get(r["verdict"].split(" ")[0], r["verdict"]), 1)
            out.append(f"| [{cell(r['name'])}]({r['url']}) | {cell(r['licence']) or 'non letta'} | {v} | {cell(r['competitions'])} | {'–'.join(x for x in (r['first_season'], r['last_season']) if x)} | {cell(r['matches'])} | {cell(pct(r['scorers_pct']))} | {cell(pct(r['lineups_pct']))} | {cell(r['notes'])[:260]} |\n")
    (DOCS / "HISTORICAL_SOURCE_CATALOG.md").write_text("".join(out), encoding="utf-8")
    return len(rows)


def summary(con) -> dict[str, dict]:
    return {k: dict(Counter(dict(con.execute(q).fetchall()))) for k, q in {
        "claims by source": "select source_id, count(*) from claim.match group by 1", "goals by source": "select source_id, count(*) from claim.goal group by 1",
        "states": "select state, count(*) from coverage group by 1", "score": "select score_state, count(*) from match group by 1"}.items()}


def write(path=None) -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path or DB))
    print("matrix:", matrix(con), "editions · conflicts:", conflicts(con))
    by_competition(con)
    write_benchmarks(con)
    print("sources examined:", catalogue())
    from . import club_report

    print("from the clubs:", club_report.write(con))
    print(summary(con))
    con.close()

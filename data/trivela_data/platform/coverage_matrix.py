"""Coverage matrix of the warehouse (M02): source × competition × season × information domain.

One row per (source, competition, season) of silver.matches, one column per domain, each with a count and a state:

- `disponibile`: the datum is there for every match of the season (or, for events that may not happen, it is recorded);
- `parziale`: there for some matches only;
- `assente`: the source has none for that season;
- `non_applicabile`: the domain does not exist for that source in the canonical model;
- `non_verificabile`: nothing recorded where «none happened» and «not recorded» cannot be told apart.

A missing datum is never a zero: the count is empty (`null`) when the state is not `disponibile` or `parziale`.

    uv run python -m trivela_data.platform.coverage_matrix --csv ../docs/…/copertura.csv --md ../docs/…/copertura.md
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from .paths import DB

PER_MATCH = ("lineups", "starters", "appearances", "minutes", "coaches", "shirt_numbers")     # expected on every match
EVENTS = ("goals", "assists", "shootout", "cards", "substitutions")                           # may honestly be zero
DOMAINS = ("matches", "results", "teams", "squads", "players", *PER_MATCH, *EVENTS, "trophies")
# what a source can hold at all in the canonical model (anything else is `non_applicabile` for it)
CAN = {
    "transfermarkt": set(DOMAINS) - {"squads", "trophies"},
    "openfootball_world": {"matches", "results", "teams"},
    "fjelstul_worldcup": {"matches", "results", "teams", "squads", "players", "lineups", "starters", "shirt_numbers", "goals",
                          "shootout", "trophies"},
    # results and scorers only: no line-ups, squads or players beyond the scorers; of a shoot-out only the final count
    "international_results": {"matches", "results", "teams", "goals", "trophies"},
    "wikipedia_it_clubs": {"matches", "results", "teams", "goals"},
}
SQL = """
with m as (select _source src, competition_id, season_id, match_id, date, home_score, away_score, home_team_id, away_team_id,
                  home_coach_id, away_coach_id, record_status, _version from silver.matches),
lu as (select match_id, count(*) n, sum(case when type = 'starting_lineup' then 1 else 0 end) st,
              sum(case when number is not null and number <> '' then 1 else 0 end) num, count(distinct player_id) pl
       from silver.lineups group by 1),
ap as (select match_id, count(*) n, sum(case when minutes_played is not null then 1 else 0 end) mins from silver.appearances group by 1),
ev as (select match_id, sum(case when type = 'Goals' then 1 else 0 end) goals,
              sum(case when type = 'Goals' and player_assist_id is not null then 1 else 0 end) assists,
              sum(case when type = 'Shootout' then 1 else 0 end) shootout, sum(case when type = 'Cards' then 1 else 0 end) cards,
              sum(case when type = 'Substitutions' then 1 else 0 end) subs from silver.match_events group by 1),
tr as (select competition_id, season_id, _source src, count(*) n from silver.trophies group by 1, 2, 3),
pl as (select x.competition_id, x.season_id, x._source src, count(distinct l.player_id) n
       from silver.lineups l join silver.matches x using (match_id) group by 1, 2, 3)
select m.src, any_value(c.name) competition, any_value(c.code) code, any_value(s.label) season, any_value(m._version) version,
       count(*) matches, sum(case when m.home_score is not null and m.away_score is not null then 1 else 0 end) results,
       sum(case when m.record_status = 'complete' then 1 else 0 end) complete,
       count(distinct m.home_team_id) teams, cast(max(m.date) as varchar) last_date,
       sum(case when lu.n > 0 then 1 else 0 end) lineups, sum(case when lu.st >= 22 then 1 else 0 end) starters,
       sum(case when lu.num > 0 then 1 else 0 end) shirt_numbers,
       sum(case when ap.n > 0 then 1 else 0 end) appearances, sum(case when ap.mins > 0 then 1 else 0 end) "minutes",
       sum(case when m.home_coach_id is not null and m.away_coach_id is not null then 1 else 0 end) coaches,
       coalesce(sum(ev.goals), 0) goals, coalesce(sum(ev.assists), 0) assists, coalesce(sum(ev.shootout), 0) shootout,
       coalesce(sum(ev.cards), 0) cards, coalesce(sum(ev.subs), 0) substitutions, coalesce(max(tr.n), 0) trophies,
       coalesce(max(pl.n), 0) lineup_players
from m left join (select competition_id, any_value(name) name, any_value(code) code from silver.competitions group by 1) c using (competition_id)
       left join (select season_id, any_value(label) label from silver.seasons group by 1) s using (season_id)
       left join lu using (match_id) left join ap using (match_id) left join ev using (match_id)
       left join tr on tr.competition_id = m.competition_id and tr.season_id = m.season_id and tr.src = m.src
       left join pl on pl.competition_id = m.competition_id and pl.season_id = m.season_id and pl.src = m.src
group by m.src, m.competition_id, m.season_id order by 1, 2, 4
"""


def state(source: str, domain: str, value: int, row: dict) -> str:
    if domain not in CAN.get(source, set()):
        return "non_applicabile"
    n = row["matches"]
    if domain in ("matches", "teams"):
        return "disponibile"
    if domain == "results":
        return "disponibile" if value == n else ("parziale" if value else "assente")
    if domain in PER_MATCH:
        return "disponibile" if value == n else ("parziale" if value else "assente")
    if domain in ("squads", "players", "trophies"):
        return "disponibile" if value else "assente"
    if value:
        return "disponibile"
    # an event that may not happen: with goals recorded but no assist in a whole season, assists are not recorded;
    # a short tournament with no card or shoot-out on record cannot be told from one where none was given
    if domain == "assists":
        return "assente" if row["goals"] >= 50 else "non_verificabile"
    if domain == "goals":
        return "assente"
    return "assente" if n >= 100 else "non_verificabile"


def build(con, squads: dict[str, tuple[int, int]] | None = None) -> list[dict]:
    """`squads`: season label -> (squad entries, players) for the sources whose squads live in a static file."""
    cols = [d[0] for d in con.execute(SQL).description]
    out = []
    for r in con.execute(SQL).fetchall():
        row = dict(zip(cols, r))
        sq = (squads or {}).get(row["season"]) if row["src"] == "fjelstul_worldcup" else None
        # players: the people of the squads where the source has squads, else the people of its line-ups
        row["squads"], row["players"] = sq or (0, row["lineup_players"])
        rec = {"fonte": row["src"], "competizione": row["competition"] or row["code"], "stagione": row["season"],
               "versione": row["version"], "ultima_data": row["last_date"],
               "completezza": "completa" if row["complete"] == row["matches"] else f"{row['complete']}/{row['matches']} complete"}
        for d in DOMAINS:
            st = state(row["src"], d, row[d] or 0, row)
            rec[d] = row[d] if st in ("disponibile", "parziale") else None
            rec[f"{d}_stato"] = st
        out.append(rec)
    return out


def to_markdown(rows: list[dict]) -> str:
    """The readable summary: one line per source and competition, seasons folded, the state of every domain."""
    legend = ("Dettaglio per stagione nel file CSV accanto. Stati: `D` disponibile, `P` parziale, `A` assente, `–` non applicabile, "
              "`?` non verificabile. Con più stagioni nella riga: stato migliore/stato peggiore.")
    lines = ["# Matrice di copertura: fonte × competizione × stagione × dominio", "", legend, "",
             "| fonte | competizione | stagioni | partite | " + " | ".join(DOMAINS[1:]) + " |", "|---|---|---|---|" + "---|" * (len(DOMAINS) - 1)]
    sym = {"disponibile": "D", "parziale": "P", "assente": "A", "non_applicabile": "–", "non_verificabile": "?"}
    order = ["disponibile", "parziale", "non_verificabile", "assente", "non_applicabile"]
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        groups.setdefault((r["fonte"], r["competizione"]), []).append(r)
    for (src, comp), rs in sorted(groups.items(), key=lambda kv: (kv[0][0], -sum(r["matches"] or 0 for r in kv[1]))):
        seasons = sorted(r["stagione"] or "" for r in rs)
        cells = []
        for d in DOMAINS[1:]:
            states = sorted({r[f"{d}_stato"] for r in rs}, key=order.index)
            cells.append(sym[states[0]] if len(states) == 1 else f"{sym[states[0]]}/{sym[states[-1]]}")
        lines.append(f"| {src} | {comp} | {len(rs)} ({seasons[0]} … {seasons[-1]}) | {sum(r['matches'] or 0 for r in rs)} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main() -> None:
    import duckdb
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--md", required=True)
    a = ap.parse_args()
    from .. import wc_history
    d = wc_history.load()
    squads = {f"World Cup {t['year']}": (sum(len(v) for v in d["squads"][t["id"]].values()),
                                         len({e["p"] for v in d["squads"][t["id"]].values() for e in v})) for t in d["tournaments"]}
    con = duckdb.connect(str(DB), read_only=True)
    rows = build(con, squads)
    con.close()
    with open(a.csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    Path(a.md).write_text(to_markdown(rows), encoding="utf-8")
    print(json.dumps({"rows": len(rows), "sources": sorted({r["fonte"] for r in rows})}))


if __name__ == "__main__":
    main()

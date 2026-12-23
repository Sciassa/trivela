"""What MANITA already holds, read once more as claims: nothing of it is lost, nothing of it is changed.

- `transfermarkt`: the silver of the platform (2012/13–2025/26 and the final tournaments since 2006), men only;
- `wikipedia_it_clubs`: data/static/club_history.json (SPEC §0.17), with both readings of a disputed match;
- `fjelstul_worldcup`: data/static/wc_history.json (SPEC §0.16);
- `international_results`: data/static/euro_history.json (SPEC §0.18).
"""

from __future__ import annotations

import json
from datetime import date

from ...paths import ROOT
from .. import comps
from ..store import Batch, Register

STATIC = ROOT / "static"
# Transfermarkt competition -> ours
TM = {"IT1": "ITA.A", "CIT": "ITA.CUP", "SCI": "ITA.SC", "GB1": "ENG.PL", "FAC": "ENG.FAC", "CGB": "ENG.LC", "GBCS": "ENG.CS", "ES1": "ESP.L", "CDR": "ESP.CUP",
      "SUC": "ESP.SC", "L1": "GER.BL", "DFB": "GER.CUP", "DFL": "GER.SC", "FR1": "FRA.L1", "FRCH": "FRA.SC", "CL": "EUR.UCL", "CLQ": "EUR.UCL", "EL": "EUR.UEL",
      "ELQ": "EUR.UEL", "UCOL": "EUR.UECL", "ECLQ": "EUR.UECL", "USC": "EUR.SC", "KLUB": "WOR.CWC", "FIWC": "NAT.WC", "EURO": "NAT.EC"}
# a competition of club_history.json -> ours; the others keep their code behind `ITX.` and count for no edition of the programme
IT = {"DN": "ITA.CH", "DN46": "ITA.CH", "IT1": "ITA.A", "CIT": "ITA.CUP", "SCI": "ITA.SC", "ECL": "EUR.UECL", "CDC": "EUR.CWC", "FIE": "EUR.FC", "USC": "EUR.SC",
      "INT": "EUR.IT", "ICC": "WOR.IC", "CWC": "WOR.CWC"}
NATION = {"IR Iran": "Iran", "Czechia": "Czech Republic", "Türkiye": "Turkey"}


def transfermarkt(con, reg: Register) -> dict:
    """SQL from the platform's silver: 1.9 million line-up rows do not go through Python."""
    con.execute("create temp table tm_comp(code varchar, comp varchar)")
    con.executemany("insert into tm_comp values (?, ?)", sorted(TM.items()))
    con.execute("""create temp table tmm as
        select m.*, tc.comp, tc.code as tmcode, s.start_year y, x.external_id as gid,
               case when tc.comp = 'NAT.EC' and year(m.date) = 2021 then '2020'      -- played a year late, still Euro 2020
                    when tc.comp in ('NAT.WC', 'NAT.EC') then cast(year(m.date) as varchar)
                    when tc.comp in ('WOR.CWC', 'EUR.SC') then cast(year(m.date) as varchar)
                    else s.start_year || '/' || lpad(cast((s.start_year + 1) % 100 as varchar), 2, '0') end season
        from pf.silver.matches m
        join (select distinct canonical_entity_id cid, external_id code from pf.meta.entity_external_ids
              where provider_id = 'transfermarkt' and entity_type = 'competition') c on c.cid = m.competition_id
        join tm_comp tc on tc.code = c.code
        join (select distinct season_id, start_year from pf.silver.seasons where _source = 'transfermarkt') s on s.season_id = m.season_id
        join (select canonical_entity_id cid, min(external_id) external_id from pf.meta.entity_external_ids
              where provider_id = 'transfermarkt' and entity_type = 'match' group by 1) x on x.cid = m.match_id
        where m._source = 'transfermarkt'""")
    # Transfermarkt adds the penalties of a shoot-out to the score: the score on the pitch is recounted from the goals
    con.execute("""create temp table tme as select e.*, m.home_team_id = e.team_id as is_home from pf.silver.match_events e
        join tmm m using (match_id) where e._source = 'transfermarkt'""")
    con.execute("""create temp table tms as select match_id, count(*) filter (where type = 'Goals' and is_home) gh, count(*) filter (where type = 'Goals' and not is_home) ga,
        count(*) filter (where type = 'Shootout' and is_home and description ilike '%scored%') ph,
        count(*) filter (where type = 'Shootout' and not is_home and description ilike '%scored%') pa,
        count(*) filter (where type = 'Shootout') kicks, max(minute) filter (where type = 'Goals') lastg from tme group by 1""")
    con.execute("""create temp table tml as select match_id, count(*) filter (where type = 'starting_lineup' and h) sh,
        count(*) filter (where type = 'starting_lineup' and not h) sa from (select l.match_id, l.type, l.team_id = m.home_team_id h
        from pf.silver.lineups l join tmm m using (match_id) where l._source = 'transfermarkt') group by 1""")
    # the ids of the platform are already the canonical ones; national teams are named, so that every source meets them
    con.execute("create temp table tm_team(old varchar, new varchar)")
    nat = con.execute("""select distinct id, name from (select home_team_id id, home_team_name name from tmm where comp in ('NAT.WC', 'NAT.EC')
        union all select away_team_id, away_team_name from tmm where comp in ('NAT.WC', 'NAT.EC')) where name is not null order by 1, 2""").fetchall()
    done: dict[str, str] = {}
    for old, name in nat:
        done.setdefault(old, reg.team(name=TM_NATION.get(name, name), kind="national"))
    con.executemany("insert into tm_team values (?, ?)", sorted(done.items()))
    clubs = con.execute("""select x.canonical_entity_id, x.external_id, min(w.external_id), coalesce(any_value(t.name), any_value(n.name)), any_value(t.country)
        from (select distinct home_team_id id from tmm union select distinct away_team_id from tmm) u
        join pf.meta.entity_external_ids x on x.canonical_entity_id = u.id and x.provider_id = 'transfermarkt' and x.entity_type = 'team'
        left join pf.meta.entity_external_ids w on w.canonical_entity_id = u.id and w.provider_id = 'wikidata' and w.entity_type = 'team'
        left join (select team_id, any_value(name) name, any_value(country) country from pf.silver.teams where _source = 'transfermarkt' group by 1) t on t.team_id = u.id
        left join (select home_team_id id, any_value(home_team_name) name from tmm group by 1) n on n.id = u.id
        group by 1, 2 order by 1""").fetchall()
    for old, tm, qid, name, country in clubs:
        if old not in done:
            assert reg.team(name=name or f"tm:{tm}", tm=tm, qid=qid, country=country) == old
    con.execute("""insert into claim.match by name
        select 'transfermarkt' source_id, gid as key, null as doc, comp, season, case when tmcode in ('CLQ', 'ELQ', 'ECLQ') then 'qualifying' end stage, round,
               case when round ilike '%2nd leg%' then 2 when round ilike '%1st leg%' then 1 end leg, date,
               coalesce(h.new, home_team_id) home_id, coalesce(a.new, away_team_id) away_id, home_team_name home_name, away_team_name away_name,
               case when coalesce(s.kicks, 0) > 0 then s.gh else home_score end hs, case when coalesce(s.kicks, 0) > 0 then s.ga else away_score end a_s,
               case when s.kicks > 0 then true when s.lastg > 90 and comp not in ('ITA.A', 'ENG.PL', 'ESP.L', 'GER.BL', 'FRA.L1') then true end aet,
               case when s.kicks > 0 then s.ph end pen_h, case when s.kicks > 0 then s.pa end pen_a,
               'played' status, v.name venue, r.name referee, attendance, ch.name coach_h, ca.name coach_a, home_formation form_h, away_formation form_a,
               case when s.kicks > 0 then 'complete' when home_score + away_score = 0 then 'complete'
                    when coalesce(s.gh, 0) = home_score and coalesce(s.ga, 0) = away_score then 'complete'
                    when coalesce(s.gh, 0) + coalesce(s.ga, 0) = 0 then 'none' else 'incomplete' end goals_told,
               case when l.sh = 11 and l.sa = 11 then 'complete' when l.sh + l.sa > 0 then 'partial' else 'none' end lineup_told
        from tmm m left join tms s using (match_id) left join tml l using (match_id)
        left join tm_team h on h.old = home_team_id left join tm_team a on a.old = away_team_id
        left join (select venue_id, any_value(name) name from pf.silver.venues group by 1) v using (venue_id)
        left join (select referee_id, any_value(name) name from pf.silver.referees group by 1) r using (referee_id)
        left join (select coach_id, any_value(name) name from pf.silver.coaches group by 1) ch on ch.coach_id = m.home_coach_id
        left join (select coach_id, any_value(name) name from pf.silver.coaches group by 1) ca on ca.coach_id = m.away_coach_id""")
    con.execute("""insert into claim.goal by name select 'transfermarkt' source_id, m.gid as key, row_number() over (partition by match_id order by minute, e._src_row) n,
        case when e.is_home then 0 else 1 end side, e.player_id person_id, least(minute, 120) as minute,
        case when description ilike '%own-goal%' then 'o' when description ilike '%penalty%' and description not ilike '%assist: , penalty%'
             or description ilike ', penalty%' then 'p' else '' end kind, player_assist_id assist_id
        from tme e join tmm m using (match_id) where type = 'Goals'""")
    con.execute("""insert into claim.kick by name select 'transfermarkt' source_id, m.gid as key, row_number() over (partition by match_id order by e._src_row) n,
        case when e.is_home then 0 else 1 end side, e.player_id person_id, description ilike '%scored%' scored
        from tme e join tmm m using (match_id) where type = 'Shootout'""")
    con.execute("""insert into claim.card by name select 'transfermarkt' source_id, m.gid as key, case when e.is_home then 0 else 1 end side, e.player_id person_id,
        case when description ilike '%second yellow%' then 'Y2' when description ilike '%red card%' then 'R' else 'Y' end kind, minute
        from tme e join tmm m using (match_id) where type = 'Cards'""")
    con.execute("""insert into claim.lineup by name
        with sub_in as (select match_id, player_in_id pid, min(minute) as minute from tme where type = 'Substitutions' and player_in_id is not null group by all),
             sub_out as (select match_id, player_id pid, min(minute) as minute from tme where type = 'Substitutions' and player_id is not null group by all)
        select 'transfermarkt' source_id, m.gid as key, case when l.team_id = m.home_team_id then 0 else 1 end side, l.player_id person_id, l.player_name as name,
               case when l.type = 'starting_lineup' then 'start' else 'bench' end as role, try_cast(l.number as integer) number, l.position, l.team_captain = 1 captain,
               case when l.type = 'starting_lineup' then 0 else i.minute end on_min, o.minute off_min, l.type = 'starting_lineup' or i.minute is not null used
        from pf.silver.lineups l join tmm m using (match_id) left join sub_in i on i.match_id = l.match_id and i.pid = l.player_id
        left join sub_out o on o.match_id = l.match_id and o.pid = l.player_id where l._source = 'transfermarkt'""")
    # the people of those rows, with the items the crosswalk gives them
    for tm, qid, nq, name, dob in con.execute("""select x.external_id, min(w.external_id), count(distinct w.external_id), any_value(p.name), any_value(cast(p.date_of_birth as date))
            from (select person_id from claim.lineup union select person_id from claim.goal union select assist_id from claim.goal
                  union select person_id from claim.card union select person_id from claim.kick) u
            join pf.meta.entity_external_ids x on x.canonical_entity_id = u.person_id and x.provider_id = 'transfermarkt' and x.entity_type = 'player' and x.mapping_status = 'anchor'
            left join pf.meta.entity_external_ids w on w.canonical_entity_id = u.person_id and w.provider_id = 'wikidata' and w.entity_type = 'player'
            left join (select player_id, any_value(name) name, any_value(date_of_birth) date_of_birth from pf.silver.players where _source = 'transfermarkt' group by 1) p
                 on p.player_id = u.person_id group by 1 order by 1""").fetchall():
        reg.person(tm=tm, qid=qid if nq == 1 else None, name=name, dob=str(dob) if dob else None, evidence="platform crosswalk")
    return dict(con.execute("select 'match', count(*) from claim.match where source_id = 'transfermarkt'").fetchall())


# Transfermarkt's names of national teams that other sources write differently
TM_NATION = {"Türkiye": "Turkey", "Turkiye": "Turkey", "Democratic Republic of the Congo": "DR Congo", "Korea, South": "South Korea", "Korea, North": "North Korea", "Cote d'Ivoire": "Ivory Coast", "Bosnia-Herzegovina": "Bosnia and Herzegovina",
             "Czechia": "Czech Republic", "Curacao": "Curaçao", "Cabo Verde": "Cape Verde", "Ireland": "Republic of Ireland",
             "China": "China PR"}


def _goals_told(goals: list, score) -> str:
    if score is None or score[0] is None:
        return "none"
    n = [sum(1 for g in goals if g == s) for s in (0, 1)]
    return "complete" if n == list(score) else "none" if not goals else "incomplete"


def italian_clubs(con, reg: Register) -> dict:
    from ...history import facts
    from ...history.clubs import BY_KEY

    d = facts.load()
    # where the articles of the two clubs differ, the second account is a source of its own with the same origin: never a second witness
    b, second = Batch("wikipedia_it_clubs"), Batch("wikipedia_it_clubs_2")
    for club, seasons in d["pages"].items():
        for s, p in seasons.items():
            b.doc(f"{club}:{s}", p["title"], p["revid"], p["sha256"])
    people: dict[str, str] = {}

    def person(p: str) -> str:
        if p not in people:
            v = d["people"].get(p, {})
            people[p] = reg.person(name=v.get("n") or p.partition(":")[2], tm=v.get("tm"), qid=p if p.startswith("Q") else None,
                                   key=None if p.startswith("Q") else ("itwiki_name", p), dob=v.get("dob"), evidence="it.wikipedia link")
        return people[p]

    def team(key: str, name: str) -> str:
        c = BY_KEY.get(key)
        return reg.team(name=c.name, tm=c.tm, qid=c.qid, country="Italy") if c else reg.team(name=name, key=f"itwiki:{key}")

    for m in d["matches"]:
        y = int(m["s"][:4])
        comp = IT.get(m["c"]) or (("EUR.EC" if y < 1992 else "EUR.UCL") if m["c"] == "CL" else ("EUR.UC" if y < 2009 else "EUR.UEL") if m["c"] == "EL" else f"ITX.{m['c']}")
        season = f"{y}/{(y + 1) % 100:02d}"
        if comp in comps.YEARLY:
            season = (m["d"] or f"{y}")[:4]
        day = m["d"] if comps.in_season(date.fromisoformat(m["d"]) if m["d"] else None, y) else None      # «1942» in an article of 1945/46
        accounts = [("", m["sc"], m["g"])]
        if m.get("sc2") or m.get("g2") is not None:
            accounts.append(("#2", m.get("sc2") or m["sc"], m["g2"] if m.get("g2") is not None else m["g"]))
        for tag, sc, gs in accounts:
            key, out = m["id"], second if tag else b
            pens = m.get("pens") or [None, None]
            out.add("match", key=key, doc=m["src"][-1 if tag else 0][0], comp=comp, season=season, round=m["r"], date=day, home_id=team(m["hk"], m["h"]),
                  away_id=team(m["ak"], m["a"]), home_name=m["h"], away_name=m["a"], hs=sc[0], a_s=sc[1], aet=True if m.get("aet") else None, pen_h=pens[0], pen_a=pens[1],
                  status="awarded" if m["gs"] == "a" else "void" if m["c"] == "VOID" else "played", venue=m.get("ground"), referee=m.get("referee"),
                  attendance=m.get("att"), goals_told=_goals_told([g[0] for g in gs], sc), lineup_told="none")
            for n, g in enumerate(gs, 1):
                out.add("goal", key=key, n=n, side=g[0], person_id=person(g[1]), name=d["people"].get(g[1], {}).get("n") or g[1].partition(":")[2] or None,
                      minute=g[2], added=g[3] or None, kind=g[4])
    return {**b.write(con), "second accounts": second.write(con)["match"]}


def world_cups(con, reg: Register) -> dict:
    d = json.loads((STATIC / "wc_history.json").read_text(encoding="utf-8"))
    b = Batch("fjelstul_worldcup")
    nation = lambda n: reg.team(name=NATION.get(n, n), kind="national")

    def person(p: str) -> str:
        v = d["people"][p]
        return reg.person(name=v["name"], dob=v.get("dob"), tm=p[5:] if p.startswith("tm:p:") else None, key=("manita", p), evidence="SPEC §0.16")

    goals: dict[str, list] = {}
    for g in d["goals"]:
        goals.setdefault(g["m"], []).append(g)
    for m in d["matches"]:
        gs, ap = goals.get(m["id"], []), d["appearances"].get(m["id"], {})
        side = {m["home"]: 0, m["away"]: 1}
        starts = [sum(1 for x in ap.get(t, []) if x["start"]) for t in (m["home"], m["away"])]
        pens = m["pens"] or [None, None]
        b.add("match", key=m["id"], doc=None, comp="NAT.WC", season=m["t"][3:], stage=m["stage"], grp=m["group"], date=m["date"], home_id=nation(m["home"]),
              away_id=nation(m["away"]), home_name=m["home"], away_name=m["away"], neutral=None, hs=m["hs"], a_s=m["as"], aet=m["et"], pen_h=pens[0], pen_a=pens[1],
              status="played", goals_told=_goals_told([side[g["team"]] for g in gs], (m["hs"], m["as"])),
              lineup_told="complete" if starts == [11, 11] else "partial" if any(starts) else "none")
        for n, g in enumerate(gs, 1):
            b.add("goal", key=m["id"], n=n, side=side[g["team"]], person_id=person(g["p"]), name=d["people"][g["p"]]["name"], minute=g["min"], added=g["plus"] or None,
                  kind="o" if g["own"] else "p" if g["pen"] else "")
        for t, xs in ap.items():
            for x in xs:
                b.add("lineup", key=m["id"], side=side[t], person_id=person(x["p"]), name=d["people"][x["p"]]["name"], role="start" if x["start"] else "bench",
                      number=x["num"] or None, position=x["pos"], used=True)     # the file has only who played
    for n, k in enumerate(d["shootout"], 1):
        m = next(x for x in d["matches"] if x["id"] == k["m"])
        b.add("kick", key=k["m"], n=n, side=0 if k["team"] == m["home"] else 1, person_id=person(k["p"]), name=d["people"][k["p"]]["name"], scored=k["ok"])
    return b.write(con)


def euros(con, reg: Register) -> dict:
    d = json.loads((STATIC / "euro_history.json").read_text(encoding="utf-8"))
    b = Batch("international_results")
    nation = lambda n: reg.team(name=n, kind="national")
    by = {m["id"]: m for m in d["matches"]}
    goals: dict[str, list] = {}
    for g in d["goals"]:
        goals.setdefault(g["m"], []).append(g)
        assert g["m"] in by
    for m in d["matches"]:
        gs = goals.get(m["id"], [])
        side = {m["home"]: 0, m["away"]: 1}
        pens = m["pens"] or [None, None]
        b.add("match", key=m["id"], comp="NAT.EC", season=str(m["year"]), stage=m["stage"], grp=m["group"], date=m["date"], home_id=nation(m["home"]), away_id=nation(m["away"]),
              home_name=m["home"], away_name=m["away"], hs=m["hs"], a_s=m["as"], aet=m["et"], pen_h=pens[0], pen_a=pens[1], status="played", city=m["city"],
              goals_told=_goals_told([side[g["team"]] for g in gs], (m["hs"], m["as"])), lineup_told="none")
        for n, g in enumerate(gs, 1):
            p = d["people"][g["p"]]
            b.add("goal", key=m["id"], n=n, side=side[g["team"]], person_id=reg.person(name=p["name"], tm=g["p"][5:] if g["p"].startswith("tm:p:") else None,
                  key=("manita", g["p"]), evidence="SPEC §0.18"), name=p["name"], minute=g["min"], kind="o" if g["own"] else "p" if g["pen"] else "")
    return b.write(con)


def lineups(con, reg: Register) -> dict:
    """World Cups 2006-2022 and Euros 2008-2024: who started and who came on (data/static/intl_lineups.json, SPEC §0.10). The file has no scores."""
    d, out = json.loads((STATIC / "intl_lineups.json").read_text(encoding="utf-8")), {}
    nation = lambda n: reg.team(name=NATION.get(n, n), kind="national")
    for src, source, comp in (("wc", "fjelstul_lineups", "NAT.WC"), ("euro", "wikipedia_en_euro", "NAT.EC")):
        b = Batch(source)
        for m in d["matches"]:
            if m["src"] != src:
                continue
            key = f"{comp}|{m['date']}|{m['home']}|{m['away']}"
            starts = [sum(1 for x in m["lineups"][t] if x["start"]) for t in ("home", "away")]
            b.add("match", key=key, comp=comp, season=str(m["year"]), date=m["date"], home_id=nation(m["home"]), away_id=nation(m["away"]), home_name=m["home"], away_name=m["away"],
                  status="played", goals_told="none", lineup_told="complete" if starts == [11, 11] else "partial")
            for n, t in enumerate(("home", "away")):
                for x in m["lineups"][t]:
                    who = reg.person(name=x["name"], dob=x.get("dob"), tm=x["id"][5:] if x["id"].startswith("tm:p:") else None, key=("manita", x["id"]), evidence="SPEC §0.10")
                    b.add("lineup", key=key, side=n, person_id=who, name=x["name"], role="start" if x["start"] else "bench", number=x.get("num"), position=x.get("pos"), used=True)
        out[source] = b.write(con)
    return out


def load(con, reg: Register) -> dict:
    return {"transfermarkt": transfermarkt(con, reg), "wikipedia_it_clubs": italian_clubs(con, reg), "fjelstul_worldcup": world_cups(con, reg), "international_results": euros(con, reg), **lineups(con, reg)}

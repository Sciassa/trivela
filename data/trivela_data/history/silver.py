"""club_history.json -> the canonical model (SPEC §0.17). Every fact enters once:

- the matches Transfermarkt already has (its competitions, from 2012/13) are not loaded a second time: there the file is
  the other witness (`agreement`), not a second copy;
- a player with a Transfermarkt id on his Wikidata item is the canonical player of that id, one of the World Cup file with
  the same name and date of birth is that player; everybody else is a new canonical player of provider `itwiki`;
- a side that is not a followed club (a foreign or minor opponent) is known by the label the article gives, nothing more;
- only the goals nobody disputes are events; the disputes are rows of meta.data_conflicts, with both readings;
- `matches.url` is the revision of the article the match was read from; `match_events._src_key` its place in the page.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict

from ..platform import ids, perimeter
from ..platform.paths import STAGING
from ..platform.util import temp_table
from . import comps, facts
from .build import norm
from .clubs import BY_KEY

SID, PROV = "wikipedia_it_clubs", "itwiki"
TM_COMPS = {"IT1": "IT1", "CIT": "CIT", "SCI": "SCI", "CL": "CL", "EL": "EL", "ECL": "UCOL", "USC": "USC"}
MODERN = 2012
STATUS = {"1": "complete", "2": "complete", "t": "complete", "a": "awarded", "i": "scorers_incomplete", "x": "scorers_disputed"}


def in_transfermarkt(m: dict) -> bool:
    return m["c"] in TM_COMPS and int(m["s"][:4]) >= MODERN


def check_men(d: dict) -> None:
    """Men's first teams only: the clubs are the reviewed list of clubs.py, no article or competition of women's or youth
    football, and every linked person is a man on Wikidata (people.py marks the others `no`)."""
    bad = [p["title"] for v in d["pages"].values() for p in v.values() if perimeter.looks_womens(p["title"])]
    bad += [k for k in d["pages"] if k not in BY_KEY]
    no = {v["q"] for v in d["links"].values() if v.get("no") and v.get("q")}
    bad += [p for p in d["people"] if p in no]
    if bad:
        raise ValueError(f"club_history.json: outside the men's perimeter: {bad[:5]}")


def load(con, d: dict, version: str, ts: str, wc: dict | None = None) -> dict[str, int]:
    check_men(d)
    con.execute(f"delete from meta.entity_external_ids where evidence_source = '{SID}'")
    con.execute(f"delete from meta.data_conflicts where conflict_id like '{PROV}:%'")
    ms = [m for m in d["matches"] if not in_transfermarkt(m)]
    anchors = {(t, x): c for t, x, c in con.execute("""select entity_type, external_id, canonical_entity_id from meta.entity_external_ids
        where provider_id = 'transfermarkt' and mapping_status = 'anchor' and entity_type in ('player', 'team', 'competition')""").fetchall()}
    # people of the World Cup file: same name and date of birth, one candidate only
    cup: dict[tuple, set[str]] = defaultdict(set)
    for p, v in (wc or {"people": {}})["people"].items():
        if not p.startswith("tm:p:") and v.get("dob") and not v.get("amb"):
            cup[(norm(v["name"]), v["dob"])].add(ids.canonical_id("player", "fjelstul", v["fid"]))
    used = sorted({g[1] for m in ms for g in m["g"]})
    player, xw = {}, []
    tm_n = Counter(v["tm"] for v in d["people"].values() if v.get("tm"))
    for p in used:
        v = d["people"][p]
        same = cup.get((norm(v["n"]), v.get("dob")), set())
        if v.get("tm") and tm_n[v["tm"]] == 1 and ("player", v["tm"]) in anchors:
            player[p], st, conf = anchors[("player", v["tm"])], "candidate", 0.95
        elif len(same) == 1:
            player[p], st, conf = next(iter(same)), "candidate", 0.9
        else:
            player[p], st, conf = ids.canonical_id("player", PROV, p), "anchor", 1.0
        xw.append((player[p], "player", p, conf, st))
    new = {p for (cid, _, p, _, st) in xw if st == "anchor"}
    label: dict[str, Counter] = defaultdict(Counter)
    for m in ms:
        label[m["hk"]][m["h"]] += 1
        label[m["ak"]][m["a"]] += 1
    team = {}
    for k in sorted(label):
        c = BY_KEY.get(k)
        if c and c.tm and ("team", str(c.tm)) in anchors:
            team[k], st = anchors[("team", str(c.tm))], "candidate"
        else:
            team[k], st = ids.canonical_id("team", PROV, k), "anchor"
        xw.append((team[k], "team", k, 1.0, st))
    codes = sorted({m["c"] for m in ms})
    comp = {}
    for c in codes:
        tm = TM_COMPS.get(c)
        known = tm and ("competition", tm) in anchors
        comp[c] = anchors[("competition", tm)] if known else ids.canonical_id("competition", PROV, c)
        xw.append((comp[c], "competition", c, 1.0, "candidate" if known else "anchor"))
    seasons = sorted({m["s"] for m in ms})
    season = {s: ids.canonical_id("season", PROV, s) for s in seasons}
    xw += [(season[s], "season", s, 1.0, "anchor") for s in seasons]
    match = {m["id"]: ids.canonical_id("match", PROV, m["id"]) for m in ms}
    xw += [(match[m["id"]], "match", m["id"], 1.0, "anchor") for m in ms]
    temp_table(con, "_xw", "cid varchar, et varchar, ext varchar, conf double, st varchar", xw, STAGING)
    con.execute(f"""insert into meta.entity_external_ids select cid, et, '{PROV}', ext, null, null, conf, st, '{SID}', '{ts}', '{ts}'
                    from _xw order by et, ext""")
    temp_table(con, "_co", "cid varchar, code varchar, name varchar, type varchar, n bigint",
               [(comp[c], c, *comps.COMPS[c], i) for i, c in enumerate(codes)], STAGING)
    con.execute(f"""insert into silver.competitions (competition_id, code, name, type, _source, _version, _src_row)
                    select cid, code, name, type, '{SID}', '{version}', n from _co order by n""")
    temp_table(con, "_se", "sid varchar, label varchar, y integer, n bigint",
               [(season[s], f"{s[:4]}/{s[7:]}", int(s[:4]), i) for i, s in enumerate(seasons)], STAGING)
    con.execute(f"insert into silver.seasons select sid, label, y, y + 1, '{SID}', '{version}', n from _se order by n")
    names = {k: BY_KEY[k].name if k in BY_KEY else min(label[k], key=lambda x: (-label[k][x], x)) for k in label}
    temp_table(con, "_te", "tid varchar, kind varchar, name varchar, n bigint",
               [(team[k], "club" if k in BY_KEY else "unknown", names[k], i) for i, k in enumerate(sorted(team))], STAGING)
    con.execute(f"insert into silver.teams select tid, kind, name, null, '{SID}', '{version}', n from _te order by n")
    temp_table(con, "_pl", "pid varchar, name varchar, dob varchar, n bigint",
               [(player[p], d["people"][p]["n"], d["people"][p].get("dob"), i) for i, p in enumerate(used) if p in new], STAGING)
    con.execute(f"""insert into silver.players (player_id, name, date_of_birth, _source, _version, _src_row)
                    select pid, name, try_cast(dob as timestamp), '{SID}', '{version}', n from _pl order by n""")
    rev = {f"{k}:{s}": p["revid"] for k, v in d["pages"].items() for s, p in v.items()}
    rows, events, clash = [], [], []
    for i, m in enumerate(ms):
        status = "score_disputed" if m["st"] == "x" else "date_missing" if not m["d"] else STATUS[m["gs"]]
        note = [x for x in ("aet" if m.get("aet") else "", "pens " + "-".join(map(str, m["pens"])) if m.get("pens") else "") if x]
        rows.append((match[m["id"]], comp[m["c"]], season[m["s"]], m["r"], m["d"], team[m["hk"]], team[m["ak"]], *m["sc"], m["h"], m["a"],
                     comps.COMPS[m["c"]][1], " ".join(note) or None, status,
                     f"https://it.wikipedia.org/w/index.php?oldid={rev[m['src'][0][0]]}", i))
        src = "|".join(f"{p}#{n}" for p, n in m["src"])
        if m["st"] in "xt":
            clash.append((f"{PROV}:{m['id']}:score", "match", match[m["id"]], "score", m["src"][0][0], "-".join(map(str, m["sc"])), m["src"][-1][0],
                          "-".join(map(str, m["sc2"])), "kept apart: feeds nothing" if m["st"] == "x" else "the scorers confirm the first"))
        if m["gs"] in "xt":
            say = lambda gs: "; ".join(f"{g[0]}:{d['people'][g[1]]['n']} {g[2] or '?'}{g[4]}" for g in gs)  # noqa: E731
            clash.append((f"{PROV}:{m['id']}:scorers", "match_events", match[m["id"]], "scorers", m["src"][0][0], say(m["g"]), m["src"][-1][0],
                          say(m["g2"]), "only the goals both tell are events" if m["gs"] == "x" else "the season table confirms the first"))
        for j, (g, sure, alt) in enumerate(facts.goals(m)):
            if sure:
                events.append((f"{m['id']}:g{j}", m["d"], match[m["id"]], g[2], team[(m["hk"], m["ak"])[g[0]]], (m["h"], m["a"])[g[0]], player[g[1]],
                               {"p": "penalty", "o": "own goal"}.get(g[4]), src, len(events)))
    temp_table(con, "_ma", """mid varchar, cid varchar, sid varchar, round varchar, date date, h varchar, a varchar, hs integer, as_ integer, hn varchar,
               an varchar, ctype varchar, note varchar, st varchar, url varchar, n bigint""", rows, STAGING)
    con.execute(f"""insert into silver.matches (match_id, competition_id, season_id, round, date, home_team_id, away_team_id, home_score, away_score,
                    home_team_name, away_team_name, competition_type, result_note, record_status, url, _source, _version, _src_row)
                    select mid, cid, sid, round, date, h, a, hs, as_, hn, an, ctype, note, st, url, '{SID}', '{version}', n from _ma order by n""")
    con.execute(f"""insert into silver.competition_seasons select cid, sid, count(*), min(date), max(date), '{SID}', '{version}'
                    from _ma group by cid, sid order by cid, sid""")
    temp_table(con, "_ev", """eid varchar, date date, mid varchar, minute integer, tid varchar, tname varchar, pid varchar, descr varchar, k varchar,
               n bigint""", events, STAGING)
    con.execute(f"""insert into silver.match_events select '{PROV}:' || eid, date, mid, minute, 'Goals', tid, tname, pid, descr, null, null,
                    '{SID}', '{version}', n, k from _ev order by n""")
    temp_table(con, "_cf", "id varchar, dom varchar, cid varchar, attr varchar, sa varchar, va varchar, sb varchar, vb varchar, res varchar", clash, STAGING)
    con.execute(f"insert into meta.data_conflicts select id, dom, cid, attr, sa, va, sb, vb, res, '{ts}' from _cf order by id")
    for t in ("_xw", "_co", "_se", "_te", "_pl", "_ma", "_ev", "_cf"):
        con.execute(f"drop table {t}")
    return {"matches": len(rows), "match_events": len(events), "players": len(new), "teams": len(team), "seasons": len(seasons),
            "competitions": len(codes), "_conflicts": len(clash), "_excluded_not_men": 0}


def read(path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))

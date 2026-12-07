"""Independent check of the Tiro Secco questions on the national teams (ts_naz_*) and on the awards, against the
tournament sources (Fjelstul World Cup Database for 2006-2022, UEFA files for the Euros 2008-2024); 2026 and the
Transfermarkt-only facts (coaches, caps) against the raw Transfermarkt tables."""
import ast, csv, json, re, sys, unicodedata
from collections import Counter, defaultdict
from trivela_data import verify as V, intl
from trivela_data.paths import PACKS_OUT, ROOT
from trivela_data.tm_core import TM, COUNTRY_IT, norm

t = TM()
tz = V.Tournaments()
rev = {v: k for k, v in COUNTRY_IT.items()}
ALIAS = {"Korea Republic": "South Korea", "IR Iran": "Iran", "USA": "United States", "Côte d'Ivoire": "Ivory Coast",
         "Czechia": "Czech Republic", "Türkiye": "Turkey", "Republic of Ireland": "Ireland", "North Macedonia": "North Macedonia",
         "Bosnia and Herzegovina": "Bosnia-Herzegovina", "Korea, South": "South Korea", "Cote d'Ivoire": "Ivory Coast",
         "Korea, North": "North Korea", "Korea DPR": "North Korea"}
def canon(en): return ALIAS.get(en, en)
def en(it_name): return canon(rev.get(it_name, it_name))
def fold(s): return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()

# matches from the sources: (comp, year) -> list of dict(home, away, hs, as_, pens(h,a)|None, stage, date, stadium, reds)
M = defaultdict(list)
STAGE = {"group stage": "G", "first group stage": "G", "second group stage": "G", "round of 16": "R16", "round of 32": "R32",
         "quarter-finals": "QF", "quarter-final": "QF", "semi-finals": "SF", "semi-final": "SF", "third-place match": "3P", "final": "F"}
for r in csv.DictReader(open(intl.CACHE / "wc" / "matches.csv", encoding="utf-8")):
    y = int(r["tournament_id"][3:])
    if y not in intl.WC_YEARS: continue
    pens = None
    if r["penalty_shootout"] == "1":
        a, b = re.split(r"[–-]", r["score_penalties"]); pens = (int(a), int(b))
    M[("FIWC", y)].append(dict(home=canon(r["home_team_name"]), away=canon(r["away_team_name"]), hs=int(r["home_team_score"]), as_=int(r["away_team_score"]),
                               pens=pens, stage=STAGE.get(r["stage_name"], r["stage_name"]), date=r["match_date"], stadium=r["stadium_name"], reds=None))
UST = {"GROUP_STANDINGS": "G", "ROUND_OF_16": "R16", "QUARTER_FINALS": "QF", "SEMIFINAL": "SF", "FINAL": "F"}
for y in intl.EURO_YEARS:
    for m in csv.DictReader(open(intl.CACHE / "euro" / f"{y}.csv", encoding="utf-8")):
        pens = (int(float(m["home_penalty"])), int(float(m["away_penalty"]))) if m["home_penalty"] else None
        reds = [(rc.get("international_name", "").strip(), rc.get("country_code")) for rc in (ast.literal_eval(m["red_cards"]) if m["red_cards"] else [])]
        M[("EURO", y)].append(dict(home=canon(m["home_team"]), away=canon(m["away_team"]), hs=int(float(m["home_score_total"])), as_=int(float(m["away_score_total"])),
                                   pens=pens, stage=UST.get((m["round"] or "").upper(), "G" if (m["round"] or "").upper().startswith("GROUP") else m["round"]),
                                   date=m["date"][:10], stadium=m.get("stadium_name") or "", reds=reds, codes=(m["home_team_code"], m["away_team_code"])))
def winner(m):
    if m["pens"]: return m["home"] if m["pens"][0] > m["pens"][1] else m["away"]
    return m["home"] if m["hs"] > m["as_"] else m["away"] if m["as_"] > m["hs"] else None
def loser(m):
    w = winner(m); return None if w is None else (m["away"] if w == m["home"] else m["home"])
# goals from the sources: (comp, year) -> list of (date, team_en, id, name)
GL = defaultdict(list)
for comp, y, team, pid, name, ko, pen, date in tz.goals:
    GL[(comp, 2020 if comp == "EURO" and y == 2021 else y)].append((date, canon(team), pid, name))
NAMES = defaultdict(set)
for pid in t.players: NAMES[t.pname(pid)].add(f"tm:p:{pid}")
LU = json.loads((ROOT / "static" / "intl_lineups.json").read_text(encoding="utf-8"))
for m in LU["matches"]:
    for side, lst in m["lineups"].items():
        for p in lst:
            NAMES[p["name"]].add(p["id"])
for pid, v in LU.get("tm_names", {}).items(): NAMES[v["name"]].add(f"tm:p:{pid}")
def ids(name): return NAMES.get(name, set())

res, errs = defaultdict(Counter), defaultdict(list)
def bad(gen, it, why): res[gen]["bad"] += 1; errs[gen].append((it["question"][:120], it["options"], it["correct"], why))
def ok(gen): res[gen]["ok"] += 1
def ed(qn):
    m = re.search(r"(Mondiali|Europei) (\d{4})", qn)
    return ("FIWC" if m.group(1) == "Mondiali" else "EURO"), int(m.group(2))
def stage_of(text):
    for w, st in (("terzo posto", "3P"), ("semifinale", "SF"), ("quarti", "QF"), ("ottavi", "R16"), ("sedicesimi", "R32"), ("girone", "G"), ("finale", "F")):
        if w in text: return st
    return None
def match_of(key, h_it, a_it, text=""):
    h, a = en(h_it), en(a_it)
    c = [m for m in M[key] if {m["home"], m["away"]} == {h, a}]
    st = stage_of(text)
    if len(c) > 1 and st: c = [m for m in c if m["stage"] == st]
    return c

items = json.loads((PACKS_OUT / "games" / "tiro_secco.json").read_text())
AW = json.loads((ROOT / "static" / "awards.json").read_text(encoding="utf-8")) if (ROOT / "static" / "awards.json").exists() else None
for it in items:
    gen = it["generator"].split("@")[0]
    if not (gen.startswith("ts_naz") or gen in ("ts_pallone_oro", "ts_scarpa_oro")): continue
    qn, o, k = it["question"], it["options"], it["correct"]
    right, wrong = o[k], [x for i, x in enumerate(o) if i != k]
    try:
        if gen in ("ts_naz_gol", "ts_naz_presenze"):
            col = "international_goals" if gen == "ts_naz_gol" else "international_caps"
            val = {}
            for nm in o:
                ps = [p_ for p_ in t.players if t.pname(p_) == nm and t.known(p_)]
                vs = {r[0] for r in t.q(f"select {col} from players where player_id in ({','.join(map(str, ps)) or 0})")}
                if len(vs) != 1: val = None; break
                val[nm] = vs.pop() or 0
            if not val or max(val, key=val.get) != right or sorted(val.values())[-1] == sorted(val.values())[-2]: bad(gen, it, val); continue
            ok(gen); continue
        if gen in ("ts_pallone_oro", "ts_scarpa_oro"):
            from trivela_data import awards
            raw = awards.load_raw()
            kind = "pallone" if gen == "ts_pallone_oro" else "scarpa"
            y = int(re.search(r"(\d{4})", qn).group(1)) + (1 if kind == "scarpa" else 0)
            rows = [r for k_, lst in raw.items() if kind in k_.lower() or (kind == "pallone" and "ballon" in k_.lower()) or (kind == "scarpa" and "shoe" in k_.lower()) for r in lst]
            win = {str(r.get("tm")) for r in rows if r.get("year") and int(str(r["year"])[:4]) == y}
            if not win: res[gen]["no raw row"] += 1; errs[gen].append((qn, list(raw)[:3], rows[:1])); continue
            rp = {x[5:] for x in ids(right) if x.startswith("tm:p:")}
            if not rp & win or any({x[5:] for x in ids(w)} & win for w in wrong): bad(gen, it, win); continue
            ok(gen); continue
        key = ed(qn)
        src = key[1] <= 2024 and key in M
        if gen == "ts_naz_ct":
            # Transfermarkt only: the coach of every game of that team in the edition
            team = next(int(e[5:]) for e in it["entities"] if e.startswith("tm:c:"))
            year = key[1]
            names = {r[0] for r in t.q(f"""select case when home = {team} then hman else aman end from gm where comp = '{key[0]}' and {team} in (home, away)
                      and (season = {year - 1} or season = {year} and comp = 'EURO' and {year} = 2020 or (comp = 'EURO' and season = {year - 1}))""")}
            if names != {right} or right in wrong: bad(gen, it, names); continue
            ok(gen); continue
        if not src:
            res[gen]["tm-only (2026)"] += 1; continue
        ms = M[key]
        if gen in ("ts_naz_campione", "ts_naz_finalista", "ts_naz_terzo", "ts_naz_stadio"):
            f = next(m for m in ms if m["stage"] == ("3P" if gen == "ts_naz_terzo" else "F"))
            exp = {"ts_naz_campione": winner(f), "ts_naz_terzo": winner(f), "ts_naz_finalista": loser(f)}.get(gen)
            if gen == "ts_naz_stadio":
                res[gen]["eyeball"] += 1; errs[gen].append((qn, o, right, f["stadium"])); continue
            if en(right) != exp or any(en(w) == exp for w in wrong): bad(gen, it, exp); continue
            ok(gen); continue
        if gen == "ts_naz_attacco":
            team = Counter()
            for m in ms: team[m["home"]] += m["hs"]; team[m["away"]] += m["as_"]
            top = team.most_common(2)
            if top[0][1] == top[1][1] or en(right) != top[0][0]: bad(gen, it, top); continue
            ok(gen); continue
        if gen == "ts_naz_capocannoniere":
            if "autogol" not in qn: bad(gen, it, "definition"); continue
            c = Counter(g[2] for g in GL[key])
            if None in c: bad(gen, it, "unmatched scorers in the source"); continue
            top = c.most_common(2)
            if top[0][1] == top[1][1] or top[0][0] not in ids(right): bad(gen, it, top); continue
            ok(gen); continue
        if gen == "ts_naz_tripletta":
            per = Counter((g[0], g[2]) for g in GL[key])
            hats = {p for (d, p), n in per.items() if n >= 3}
            if not ids(right) & hats or any(ids(w) & hats for w in wrong) or any(not ids(w) for w in wrong): bad(gen, it, "hat-tricks"); continue
            ok(gen); continue
        if gen == "ts_naz_vittima":
            pl = ids(re.search(r"ha segnato (.*) (?:ai|agli) ", qn).group(1))
            opp = set()
            for d, team, pid, name in GL[key]:
                if pid in pl:
                    m = next(x for x in ms if x["date"] == d and team in (x["home"], x["away"]))
                    opp.add(m["away"] if m["home"] == team else m["home"])
            if opp != {en(right)}: bad(gen, it, opp); continue
            ok(gen); continue
        if gen in ("ts_naz_rigori",):
            def m_of(lbl):
                a, b = re.match(r"(.*?)-(.*) \(", lbl).groups()
                c = match_of(key, a, b, lbl); return c[0] if len(c) == 1 else None
            r = m_of(right)
            if not r or not r["pens"] or any((m_of(w) is None or m_of(w)["pens"]) for w in wrong): bad(gen, it, "pens"); continue
            ok(gen); continue
        if gen.startswith("ts_naz_risultato") or gen.startswith("ts_naz_marcatore") or gen == "ts_naz_gol_finale":
            mm = re.search(r"(?:in |\()?([^,(]+?)-([^,()]+?)[,)]", qn)
            if gen == "ts_naz_gol_finale":
                mm = re.search(r"\((.+?)-(.+?)\)", qn)
            elif gen.startswith("ts_naz_marcatore"):
                mm = re.search(r"in (.+?)-(.+?), ", qn)
            else:
                mm = re.match(r"(.+?)-(.+?), ", qn)
            c = match_of(key, mm.group(1), mm.group(2), "finale" if gen == "ts_naz_gol_finale" else qn)
            if len(c) != 1: bad(gen, it, ("match?", mm.groups())); continue
            m = c[0]
            if gen.startswith("ts_naz_risultato"):
                h_it = mm.group(1)
                score = (m["hs"], m["as_"]) if en(h_it) == m["home"] else (m["as_"], m["hs"])
                if right != f"{score[0]}-{score[1]}" or right in wrong: bad(gen, it, score); continue
                ok(gen); continue
            sc = {g[2] for g in GL[key] if g[0] == m["date"] and g[1] in (m["home"], m["away"])}
            if None in sc: bad(gen, it, "unmatched scorer"); continue
            if not ids(right) & sc: bad(gen, it, ("right", right)); continue
            w2 = [w for w in wrong if not ids(w) or ids(w) & sc]
            if w2: bad(gen, it, ("wrong", w2)); continue
            ok(gen); continue
        if gen in ("ts_naz_percorso", "ts_naz_eliminata"):
            team = en(re.search(r"(?:arrivat[oa]|arrivati|eliminato) (?:il |la |lo |l'|i |gli |le )?(.+?) (?:ai|agli) ", qn).group(1))
            games = sorted([m for m in ms if team in (m["home"], m["away"])], key=lambda m: m["date"])
            last = games[-1]
            if gen == "ts_naz_eliminata":
                if last["stage"] in ("G", "F") or en(right) != winner(last): bad(gen, it, (last["stage"], winner(last))); continue
                ok(gen); continue
            reached = {"G": "Fuori ai gironi", "R32": "Fuori ai sedicesimi", "R16": "Fuori agli ottavi", "QF": "Fuori ai quarti", "SF": "Fuori in semifinale",
                       "3P": "Fuori in semifinale"}.get(last["stage"])
            if last["stage"] == "F": reached = "Campione" if winner(last) == team else "Finalista sconfitta"
            if right != reached: bad(gen, it, reached); continue
            ok(gen); continue
        if gen == "ts_naz_espulso":
            if key[0] != "EURO": res[gen]["tm-only (WC cards)"] += 1; continue
            reds = {fold(n) for m in ms for n, cc in m["reds"]}
            def is_red(nm): return any(fold(nm).split()[-1] == fold(r).split()[-1] for r in reds)
            if not is_red(right) or any(is_red(w) for w in wrong): bad(gen, it, sorted(reds)[:8]); continue
            ok(gen); continue
        if gen == "ts_naz_titolare":
            team = re.search(r"titolare (?:del |della |dello |dell'|di )?(.+?) nella finale", qn).group(1)
            fm = [x for x in LU["matches"] if x["comp"] == key[0] and x["year"] in (key[1], 2021 if key[1] == 2020 else key[1]) and x.get("round", "").lower() in ("final", "finale")]
            starters = set()
            for x in LU["matches"]:
                if x["comp"] == key[0] and x["year"] in (key[1], 2021) and (x.get("stage") or x.get("round") or "").lower().startswith("final"):
                    for side, lst in x["lineups"].items():
                        starters |= {p["id"] for p in lst if p["start"]}
            if not starters: res[gen]["no source final"] += 1; continue
            if not ids(right) & starters or any(ids(w) & starters for w in wrong): bad(gen, it, "starters"); continue
            ok(gen); continue
        if gen == "ts_naz_giovane":
            import datetime as dt
            first = {}
            for d, team, pid, name in GL[key]:
                if pid is None: first = None; break
                first[pid] = min(first.get(pid, d), d)
            if first is None: bad(gen, it, "unmatched scorer"); continue
            age = {}
            for pid, d in first.items():
                dob = t.players.get(int(pid[5:]), {}).get("dob") if pid.startswith("tm:p:") else None
                if not dob: age = None; break
                age[pid] = (dt.date.fromisoformat(d) - dob).days
            if age is None: bad(gen, it, "dob"); continue
            order = sorted(age, key=age.get)
            if order[0] not in ids(right) or age[order[1]] - age[order[0]] < 1: bad(gen, it, [(t.pname(int(x[5:])), age[x]) for x in order[:2]]); continue
            ok(gen); continue
        res[gen]["unhandled"] += 1
    except Exception as e:  # noqa: BLE001
        bad(gen, it, ("exception", repr(e)[:150]))

for gen in sorted(res):
    print(gen, dict(res[gen]))
    for e in errs[gen][: int(sys.argv[1]) if len(sys.argv) > 1 else 4]:
        print("   ", e)

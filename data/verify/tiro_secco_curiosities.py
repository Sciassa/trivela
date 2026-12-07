"""Independent check of the Tiro Secco curiosities (gen_quiz): the right option is true, every wrong option is
certainly false on complete data. Facts from the raw tables; TM only for the wording of labels."""
import json, re, sys, datetime as dt
from collections import Counter, defaultdict
from trivela_data.paths import PACKS_OUT
from trivela_data.tm_core import TM, IN_COMP, OF_COMP, COMP_IT, WEEKDAYS, season_label
from trivela_data import managers as managers_mod
from trivela_data.verify import Facts

t = TM()
f = Facts()
q = lambda s: f.db.execute(s).fetchall()  # noqa: E731
GM = {g["gid"]: g for g in t.games()}
RAW = {}
for gid, comp, season, d, home, away, hg, ag, rnd, ref, st, hman, aman in q(
        """select game_id, competition_id, cast(season as int), date, home_club_id, away_club_id, home_club_goals, away_club_goals,
           round, referee, stadium, home_club_manager_name, away_club_manager_name from games"""):
    RAW[int(gid)] = dict(comp=comp, season=season, date=d, home=int(home), away=int(away), hg=hg, ag=ag, round=rnd or "",
                         referee=ref, stadium=st, hman=hman, aman=aman)
for gid, g in GM.items():
    if gid not in RAW:
        RAW[gid] = dict(comp=g["comp"], season=int(g["season"]), date=g["date"], home=g["home"], away=g["away"], hg=g["hg"], ag=g["ag"],
                        round=g["round"] or "", referee=g["referee"], stadium=g["stadium"], hman=g["hman"], aman=g["aman"])
# full competition-seasons (no game missing), computed here
per, count, finals = defaultdict(Counter), Counter(), set()
for gid, g in RAW.items():
    k = (g["comp"], g["season"]); per[k][g["home"]] += 1; per[k][g["away"]] += 1; count[k] += 1
    if g["round"].strip().lower() == "final":
        finals.add(k)
L5 = ("IT1", "GB1", "ES1", "L1", "FR1")
FULL = {}
for k, cl in per.items():
    n = len(cl)
    if k == ("FR1", 2019):
        FULL[k] = count[k] == 279  # stopped by the pandemic
    elif k[0] in L5:
        FULL[k] = count[k] == n * (n - 1) and all(v == 2 * (n - 1) for v in cl.values())
    elif k[0] == "CL":
        FULL[k] = k in finals and count[k] == (119 if k[1] == 2019 else 189 if k[1] >= 2024 else 125)
    else:
        FULL[k] = k in finals
# dates on which a game of comp may be missing or incomplete: comp -> set(date) ; whole seasons when not full
COMP_SEASONS = defaultdict(set)
for (c, s) in per:
    COMP_SEASONS[c].add(s)
def season_span(c, s):
    ds = [g["date"] for g in RAW.values() if g["comp"] == c and g["season"] == s]
    return min(ds), max(ds)
UNSURE_DATES = defaultdict(set)  # comp -> dates where some game may be missing or have incomplete goals
for (c, s), ok in FULL.items():
    if not ok:
        a, b = season_span(c, s)
        end = dt.date(s + 1, 7, 31)
        d0 = a if c in L5 else b + dt.timedelta(days=1)  # a cup missing its last rounds: unsure only after its last game
        while d0 <= end:
            UNSURE_DATES[c].add(d0); d0 += dt.timedelta(days=1)
NOTFULL_DATES = {c: set(v) for c, v in UNSURE_DATES.items()}
NOTFULL_DATES = defaultdict(set, NOTFULL_DATES)
for gid, g in RAW.items():
    if gid not in f.goal_ok:
        UNSURE_DATES[g["comp"]].add(g["date"])
# a complete season covers every day from 1 July (no league or Champions League game falls between two seasons)
FIRST = {c: dt.date(min(s for s in COMP_SEASONS[c] if FULL.get((c, s))), 7, 1) if any(FULL.get((c, s)) for s in COMP_SEASONS[c]) else dt.date(2100, 1, 1) for c in COMP_SEASONS}

# goal events with minutes and own goals
EV = defaultdict(list)  # gid -> [(minute, club, pid, own)]
for gid, minute, club, pid, descr in q("select game_id, minute, club_id, player_id, description from game_events where type = 'Goals'"):
    EV[int(gid)].append((int(minute), int(club), int(pid) if pid is not None else None, "own-goal" in (descr or "").lower()))
STARTERS = defaultdict(set); BENCH = defaultdict(set)
for gid, pid, club, typ in q("select game_id, player_id, club_id, type from game_lineups"):
    (STARTERS if typ == "starting_lineup" else BENCH)[int(gid)].add(int(pid))
SUBIN = defaultdict(dict)  # gid -> pid -> minute
for gid, pin, minute in q("select game_id, player_in_id, minute from game_events where type = 'Substitutions' and player_in_id is not null"):
    SUBIN[int(gid)][int(pin)] = min(int(minute), SUBIN[int(gid)].get(int(pin), 999))
REDS = defaultdict(dict)  # gid -> pid -> minute
for gid, pid, minute, descr in q("select game_id, player_id, minute, description from game_events where type = 'Cards' and player_id is not null"):
    d = (descr or "").lower()
    if "red card" in d or "second yellow" in d:
        REDS[int(gid)][int(pid)] = min(int(minute), REDS[int(gid)].get(int(pid), 999))
DOB = {int(p): (d.date() if hasattr(d, "date") else d) for p, d in q("select player_id, date_of_birth from players where date_of_birth is not null")}
LAST = {int(p): (l or "") for p, l in q("select player_id, last_name from players")}
# scored: pid -> [(date, comp, gid, club, n)]
SC = defaultdict(list)
for gid, c in f.goals.items():
    if gid not in RAW:
        continue
    for (pid, club), n in c.items():
        SC[pid].append((RAW[gid]["date"], RAW[gid]["comp"], gid, club, n))
# goal events in incomplete games too (a player who scored there scored)
SC_ANY = defaultdict(set)
for gid, lst in EV.items():
    for m, club, pid, own in lst:
        if pid and not own and gid in RAW:
            SC_ANY[pid].add((RAW[gid]["date"], RAW[gid]["comp"]))
PLAYED = defaultdict(set)  # pid -> gids on the pitch (complete reports) ; plus appearances as a second opinion
for gid, s in f.on.items():
    for pid, club in s:
        PLAYED[pid].add(gid)
for gid, s in f.app.items():
    for pid, club in s:
        PLAYED[pid].add(gid)

NAMES = defaultdict(set)
for pid in set(t.players) | set(getattr(t, "lu_names", {})):
    NAMES[t.pname(pid)].add(pid)

TITLE = defaultdict(list)
for g in GM.values():
    TITLE[(t.label(g), t.ctx(g))].append(g["gid"])
    TITLE[(t.label(g), g["date"])].append(g["gid"])
MONTHS_IT = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
def parse_date(s):
    m = re.match(r"(\d+)º? (\w+) (\d{4})", s)
    return dt.date(int(m.group(3)), MONTHS_IT.index(m.group(2)) + 1, int(m.group(1)))
def game_in(text):
    """The game named in a question: «Label (ctx)»."""
    for m in re.finditer(r"\(((?:[^()]|\([^()]*\))*\d{4}(?:[^()]|\([^()]*\))*)\)", text):
        words = text[:m.start()].rstrip().split(" ")
        for i in range(len(words)):
            gids = TITLE.get((" ".join(words[i:]), m.group(1)))
            if gids:
                return gids[0] if len(gids) == 1 else None
    return None
def comp_of(it):
    return next(e[5:] for e in it["entities"] if e.startswith("comp:"))
def pid_ent(it):
    return [int(e[5:]) for e in it["entities"] if e.startswith("tm:p:")]

MD = {n: dt.date.fromisoformat(v["dob"]) for n, v in managers_mod.load().items()}

res = defaultdict(Counter)
errs = defaultdict(list)
def bad(gen, it, why):
    res[gen]["bad"] += 1
    errs[gen].append((it["question"][:140], it["options"], it["correct"], why))
def ok(gen):
    res[gen]["ok"] += 1

def scored_on_day(pid, day, comp):
    return any(d == day and c == comp for d, c, *_ in SC[pid]) or (day, comp) in SC_ANY[pid]

items = json.loads((PACKS_OUT / "games" / "tiro_secco.json").read_text())
for it in items:
    gen = it["generator"].split("@")[0]
    o, k = it["options"], it["correct"]
    right, wrong = o[k], [x for i, x in enumerate(o) if i != k]
    qn = it["question"]
    try:
        if gen == "ts_arbitro":
            gid = game_in(qn)
            if gid is None: bad(gen, it, "game?"); continue
            ref = RAW[gid]["referee"]
            if ref != right or ref in wrong: bad(gen, it, ("ref", ref)); continue
            ok(gen)
        elif gen == "ts_stadio":
            m = re.search(r"in casa (.*) del (\d+ \w+ \d{4})", qn)
            gid = next((g for g in TITLE.get((m.group(1), parse_date(m.group(2))), [])), None)
            if gid is None or RAW[gid]["stadium"] != right: bad(gen, it, ("stadium", gid and RAW[gid]["stadium"])); continue
            ok(gen)
        elif gen == "ts_panchina":
            m = re.search(r"panchina (?:del|della|dello|dell'|di) ?(.*?) in (.*) del (\d+ \w+ \d{4})", qn)
            gids = TITLE.get((m.group(2), parse_date(m.group(3))), [])
            if len(gids) != 1: bad(gen, it, "game?"); continue
            g = RAW[gids[0]]; club = int(next(e[5:] for e in it["entities"] if e.startswith("tm:c:")))
            man = g["hman"] if club == g["home"] else g["aman"]
            if man != right or man in wrong: bad(gen, it, ("man", man)); continue
            ok(gen)
        elif gen == "ts_compleanno":
            comp = comp_of(it); age = int(re.search(r"suo (\d+)° compleanno", qn).group(1))
            if comp == "CL" and "qualificazioni escluse" not in qn: bad(gen, it, "CL without «qualificazioni escluse»"); continue
            def ok_bd(pid):
                dob = DOB.get(pid)
                try: bd = dob.replace(year=dob.year + age)
                except (ValueError, AttributeError): return None
                return bd
            rp = [p for p in NAMES[right] if (b := ok_bd(p)) and scored_on_day(p, b, comp)]
            if not rp: bad(gen, it, "right not proven"); continue
            problem = None
            for w in wrong:
                cands = [p for p in NAMES[w] if any(RAW.get(g, {}).get("comp") == comp for g in PLAYED[p])]
                if not cands: problem = (w, "never played the comp"); break
                for p in cands:
                    b = ok_bd(p)
                    if b is None: problem = (w, "no dob"); break
                    if b < FIRST[comp] or b > dt.date(2026, 7, 6) or b in UNSURE_DATES[comp]: problem = (w, "date not covered", b); break
                    if scored_on_day(p, b, comp): problem = (w, "scored too", b); break
            if problem: bad(gen, it, problem); continue
            ok(gen)
        elif gen == "ts_festa":
            comp = comp_of(it); y = int(re.search(r"del (\d{4})\?", qn).group(1))
            FE = {"Santo Stefano": (12, 26), "Capodanno": (1, 1), "29 febbraio": (2, 29), "San Silvestro": (12, 31), "Ferragosto": (8, 15),
                  "Epifania": (1, 6), "Ognissanti": (11, 1), "25 aprile": (4, 25), "Primo maggio": (5, 1), "vigilia di Natale": (12, 24)}
            md = next(v for kk, v in FE.items() if kk in qn); day = dt.date(y, *md)
            if day in UNSURE_DATES[comp]: bad(gen, it, "date not covered"); continue
            if not any(scored_on_day(p, day, comp) for p in NAMES[right]): bad(gen, it, "right not proven"); continue
            w2 = [w for w in wrong if any(scored_on_day(p, day, comp) for p in NAMES[w])]
            if w2: bad(gen, it, ("wrong scored", w2)); continue
            ok(gen)
        elif gen == "ts_due_maglie":
            comp = comp_of(it); season = int(re.search(r"(\d{4})/\d{2}\?", qn).group(1))
            if not FULL.get((comp, season)): bad(gen, it, "season not full"); continue
            gids = [g for g, r in RAW.items() if r["comp"] == comp and r["season"] == season]
            gset = set(gids)
            def clubs(pid): return {club for g in gids for (p, club), n in f.goals[g].items() if p == pid}
            def clubs_any(pid): return {cl for g in gids for (m, cl, p, own) in EV[g] if p == pid and not own}
            def played_clubs(pid): return {c for g in gids for (p, c) in (f.on[g] | f.app[g]) if p == pid}
            def surely_one(pid):
                sc = clubs_any(pid)
                if len(sc) > 1: return False
                others = played_clubs(pid) - sc
                return all(g in f.goal_ok for g in gids for c in others if c in (RAW[g]["home"], RAW[g]["away"]))
            if not any(len(clubs(p)) >= 2 for p in NAMES[right]): bad(gen, it, "right not proven"); continue
            w2 = [w for w in wrong if not all(surely_one(p) for p in NAMES[w])]
            if w2: bad(gen, it, ("wrong", w2)); continue
            ok(gen)
        elif gen == "ts_gemelli":
            gid = game_in(qn)
            if gid is None: bad(gen, it, "game?"); continue
            def pair(s):
                a, b = s.split(" e ", 1)
                return [(x, y) for x in NAMES[a] for y in NAMES[b] if x in STARTERS[gid] and y in STARTERS[gid]]
            rp = pair(right)
            if not rp or not any(DOB.get(x) and DOB.get(x) == DOB.get(y) for x, y in rp): bad(gen, it, "right"); continue
            w2 = [w for w in wrong if not pair(w) or any(DOB.get(x) is None or DOB.get(y) is None or DOB[x] == DOB[y] for x, y in pair(w))]
            if w2: bad(gen, it, ("wrong", w2)); continue
            ok(gen)
        elif gen == "ts_giorno":
            comp = comp_of(it); club = int(next(e[5:] for e in it["entities"] if e.startswith("tm:c:")))
            season = int(re.search(r"(\d{4})/\d{2} che", qn).group(1))
            day = next(i for i, w in enumerate(WEEKDAYS) if qn.endswith(f"di {w}?"))
            if not FULL.get((comp, season)): bad(gen, it, "season not full"); continue
            games = [g for g in GM.values() if g["comp"] == comp and g["season"] == season and club in (g["home"], g["away"])]
            on = [g for g in games if RAW[g["gid"]]["date"].weekday() == day]
            if len(on) != 1 or t.label(on[0]) != right: bad(gen, it, ("on day", [t.label(g) for g in on])); continue
            ok(gen)
        elif gen == "ts_gol_autogol":
            gid = game_in(qn)
            if gid is None or gid not in f.goal_ok: bad(gen, it, "game?"); continue
            def both(pid):
                ev = [e for e in EV[gid] if e[2] == pid]
                return any(e[3] for e in ev) and any(not e[3] for e in ev)
            if not any(both(p) for p in NAMES[right]): bad(gen, it, "right"); continue
            w2 = [w for w in wrong if any(both(p) for p in NAMES[w])]
            if w2: bad(gen, it, ("wrong", w2)); continue
            ok(gen)
        elif gen == "ts_rosso_lampo":
            gid = game_in(qn)
            k_ = 1 if "un minuto" in qn else int(re.search(r"espulso (\d+) minuti", qn).group(1))
            def lampo(pid): return pid in SUBIN[gid] and pid in REDS[gid] and REDS[gid][pid] - SUBIN[gid][pid] == k_
            if gid is None or not any(lampo(p) for p in NAMES[right]): bad(gen, it, "right"); continue
            # the wrong options: never sent off in that game (any minute)
            w2 = [w for w in wrong if any(p in REDS[gid] for p in NAMES[w])]
            if w2: bad(gen, it, ("wrong sent off too", w2)); continue
            ok(gen)
        elif gen == "ts_omonimi":
            gid = game_in(qn)
            if gid is None: bad(gen, it, "game?"); continue
            g = RAW[gid]
            sides = defaultdict(set)
            for (pid, club) in [(p, c) for (p, c) in f.on[gid]]:
                pass
            st = defaultdict(set)
            for gid2, pid, club in [(gid, p, c) for p, c in []]:
                pass
            import unicodedata
            fold = lambda x: unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower().strip()  # noqa: E731
            for pid, club in t.q(f"select pid, club from lu where gid = {gid} and starter"):
                for x in {LAST.get(int(pid)) or "", t.surname(int(pid))}:
                    if x: st[int(club)].add(fold(x))
            shared = st[g["home"]] & st[g["away"]]
            if fold(right) not in shared: bad(gen, it, ("right", shared)); continue
            w2 = [w for w in wrong if fold(w) in shared]
            if w2: bad(gen, it, ("wrong", w2)); continue
            ok(gen)
        elif gen == "ts_panchinari":
            comp = comp_of(it)
            def subs_scored(lbl):
                cands = [g for g in GM.values() if t.label(g) == lbl and g["comp"] == comp and season_label(g["season"]) in qn]
                if len(cands) != 1: return None
                gid = cands[0]["gid"]
                if gid not in f.goal_ok or gid not in f.lu_ok: return None
                return len({e[2] for e in EV[gid] if not e[3] and e[2] in SUBIN[gid] and e[2] not in STARTERS[gid]})
            r = subs_scored(right)
            if r is None or r < 3: bad(gen, it, ("right", r)); continue
            w2 = [(w, subs_scored(w)) for w in wrong if subs_scored(w) is None or subs_scored(w) >= 3]
            if w2: bad(gen, it, ("wrong", w2)); continue
            ok(gen)
        elif gen in ("ts_primo_gol", "ts_tripletta", "ts_mai_gol"):
            comp = comp_of(it)
            if comp == "CL" and "qualificazioni escluse" not in qn: bad(gen, it, "CL without «qualificazioni escluse»"); continue
            pid = pid_ent(it)[0]
            mine = sorted(x for x in SC[pid] if x[1] == comp)
            # every game of comp the player could have played: all must be complete and present
            seasons_needed = sorted({RAW[g]["season"] for g in PLAYED[pid] if RAW.get(g, {}).get("comp") == comp})
            dob = DOB.get(pid)
            debut_cov = dob and dob.year + 15 >= FIRST[comp].year  # too young to have played before the dataset starts
            if gen == "ts_tripletta" and "tra il 2012/13" in qn:
                debut_cov = True
            if not debut_cov: bad(gen, it, "history before the dataset"); continue
            holes = [g for g in PLAYED[pid] if RAW.get(g, {}).get("comp") == comp and g not in f.goal_ok]
            unfull = [s for s in seasons_needed if not FULL.get((comp, s))]
            if gen == "ts_primo_gol":
                first = mine[0] if mine else None
                if not first: bad(gen, it, "no goal"); continue
                holes = [g for g in holes if RAW[g]["date"] <= first[0]]
                unfull = [s for s in unfull if (season_span(comp, s)[0] if comp in L5 else season_span(comp, s)[1]) <= first[0]]
                g = RAW[first[2]]; opp = g["away"] if first[3] == g["home"] else g["home"]
                same_day = [x for x in mine if x[0] == first[0]]
                if t.club(opp) != right or len(same_day) > 1: bad(gen, it, ("first", t.club(opp))); continue
                if t.club(opp) in wrong: bad(gen, it, "dup"); continue
            elif gen == "ts_tripletta":
                big = [x for x in mine if x[4] >= 3]
                if len(big) != 1: bad(gen, it, ("big", len(big))); continue
                g = RAW[big[0][2]]; opp = g["away"] if big[0][3] == g["home"] else g["home"]
                if t.club(opp) != right: bad(gen, it, ("opp", t.club(opp))); continue
                n = big[0][4]
                if ("unica tripletta" in qn and n != 3) or ("poker" in qn and n != 4): bad(gen, it, ("n", n)); continue
            else:
                if mine or any(c == comp for d, c in SC_ANY[pid]): bad(gen, it, "scored"); continue
                if pid in NAMES.get(right, ()) is False: bad(gen, it, "name"); continue
                for w in wrong:
                    if not any(any(c == comp for d, c, *_ in SC[p]) for p in NAMES[w]): bad(gen, it, ("wrong never scored?", w)); break
                else:
                    pass
            if holes or unfull: bad(gen, it, ("coverage", len(holes), unfull)); continue
            ok(gen)
        elif gen == "ts_rimonta":
            comp = comp_of(it); club = int(it["entities"][1][5:]) if False else None
            cids = [int(e[5:]) for e in it["entities"] if e.startswith("tm:c:")]
            season = int(re.search(r"(\d{4})/\d{2}(?: \(qualificazioni escluse\))?:", qn).group(1))
            if not FULL.get((comp, season)): bad(gen, it, "season not full"); continue
            if comp == "CL" and "qualificazioni escluse" not in qn: bad(gen, it, "CL without «qualificazioni escluse»"); continue
            # which of the two clubs is the subject: the one named «il X» in the question
            subj = next(c for c in cids if f" {t.il(c)} ha vinto" in qn)
            res_ = {}
            unsure = False
            for g in GM.values():
                if g["comp"] != comp or g["season"] != season or subj not in (g["home"], g["away"]):
                    continue
                gid = g["gid"]
                if gid not in f.goal_ok: unsure = True; continue
                ev = sorted(e for e in EV[gid])
                mins = Counter(e[0] for e in ev)
                home = subj == g["home"]
                won = (g["fh"] > g["fa"]) if home else (g["fa"] > g["fh"])
                if not won or g["pens"]: continue
                # the order of goals inside one minute is unknown: the deficit at its worst and at its best
                def deficit(opp_first):
                    h = a = worst = 0
                    for m in sorted(mins):
                        evs = [e for e in ev if e[0] == m]
                        evs.sort(key=lambda e: (e[1] == subj) if opp_first else (e[1] != subj))
                        for _m, cl, p, own in evs:
                            if cl == g["home"]: h += 1
                            else: a += 1
                            worst = max(worst, (a - h) if home else (h - a))
                    return worst
                hi, lo = deficit(True), deficit(False)
                opp = g["away"] if home else g["home"]
                if lo >= 2: res_[t.club(opp)] = True
                elif hi >= 2: res_[t.club(opp)] = None
            if unsure: bad(gen, it, "season unsure"); continue
            if res_ != {right: True}: bad(gen, it, ("comebacks", res_)); continue
            ok(gen)
        elif gen == "ts_allenatore_compleanno":
            comp = comp_of(it)
            if comp == "CL" and "qualificazioni escluse" not in qn: bad(gen, it, "CL without «qualificazioni escluse»"); continue
            def wins_on_bd(man, strict):
                out, unsure = [], False
                b = MD.get(man)
                for g in GM.values():
                    if g["comp"] != comp or (g["date"].month, g["date"].day) != (b.month, b.day):
                        continue
                    r = RAW[g["gid"]]
                    if man not in (r["hman"], r["aman"]):
                        continue
                    mine, theirs = (g["fh"], g["fa"]) if r["hman"] == man else (g["fa"], g["fh"])
                    if g["pens"]: unsure = True
                    elif mine > theirs: out.append(g)
                return out, unsure
            if right not in MD or not wins_on_bd(right, True)[0]: bad(gen, it, "right"); continue
            problem = None
            for w in wrong:
                if w not in MD: problem = (w, "no dob"); break
                wins, unsure = wins_on_bd(w, True)
                b = MD[w]
                # any game on his birthday without a manager recorded, or a missing game
                gaps = [g for g in RAW.values() if g["comp"] == comp and (g["date"].month, g["date"].day) == (b.month, b.day)
                        and (not g["hman"] or not g["aman"])]
                days = {dt.date(y, b.month, b.day) for y in range(2012, 2027) if not (b.month == 2 and b.day == 29 and y % 4)}
                miss = [d for d in days if d in NOTFULL_DATES[comp]]
                if wins or unsure or gaps or miss: problem = (w, len(wins), unsure, len(gaps), sorted(miss)[:2]); break
            if problem: bad(gen, it, problem); continue
            ok(gen)
        elif gen == "ts_allenatori_gemelli":
            def pr(s):
                a, b = s.split(" e ", 1)
                return a, b
            a, b = pr(right)
            if a not in MD or b not in MD or (MD[a].month, MD[a].day) != (MD[b].month, MD[b].day): bad(gen, it, "right"); continue
            w2 = [w for w in wrong if (x := pr(w)) and (x[0] not in MD or x[1] not in MD or (MD[x[0]].month, MD[x[0]].day) == (MD[x[1]].month, MD[x[1]].day))]
            if w2: bad(gen, it, ("wrong", w2)); continue
            ok(gen)
        else:
            continue
    except Exception as e:  # noqa: BLE001
        bad(gen, it, ("exception", repr(e)[:120]))

for gen in sorted(res):
    print(gen, dict(res[gen]))
    for e in errs[gen][: int(sys.argv[1]) if len(sys.argv) > 1 else 4]:
        print("   ", e)

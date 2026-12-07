"""Independent check of the rare records of the Tiro Secco (gen_anomalie): the right option holds the record in the
stated window; every wrong option certainly never did, on complete data for every game he could have played."""
import json, re, sys, datetime as dt
from collections import Counter, defaultdict
from trivela_data.paths import PACKS_OUT
from trivela_data.tm_core import TM
from trivela_data.verify import Facts

t = TM()
f = Facts()
q = lambda s: f.db.execute(s).fetchall()  # noqa: E731
L5 = ("IT1", "GB1", "ES1", "L1", "FR1")
G = {}
for gid, comp, season, d, home, away, rnd in q("""select game_id, competition_id, cast(season as int), date, home_club_id, away_club_id, round
                                                  from games where home_club_goals is not null"""):
    G[int(gid)] = dict(comp=comp, season=season, date=d, home=int(home), away=int(away), round=rnd or "")
per, count, finals = defaultdict(Counter), Counter(), set()
for gid, g in G.items():
    k = (g["comp"], g["season"]); per[k][g["home"]] += 1; per[k][g["away"]] += 1; count[k] += 1
    if g["round"].strip().lower() == "final": finals.add(k)
FULL = {}
for k, cl in per.items():
    n = len(cl)
    if k == ("FR1", 2019): FULL[k] = count[k] == 279
    elif k[0] in L5: FULL[k] = count[k] == n * (n - 1) and all(v == 2 * (n - 1) for v in cl.values())
    elif k[0] == "CL": FULL[k] = k in finals and count[k] == (119 if k[1] == 2019 else 189 if k[1] >= 2024 else 125)
    else: FULL[k] = k in finals
LAST_DAY = defaultdict(lambda: dt.date(1900, 1, 1))
for g in G.values():
    LAST_DAY[(g["comp"], g["season"])] = max(LAST_DAY[(g["comp"], g["season"])], g["date"])

EV = defaultdict(list)
for gid, minute, club, pid, descr in q("select game_id, minute, club_id, player_id, description from game_events where type = 'Goals'"):
    EV[int(gid)].append((int(minute), int(club), int(pid) if pid is not None else None, "own-goal" in (descr or "").lower()))
STARTERS = defaultdict(set)
LINE_DAY = {}
for gid, pid, club, typ, pos in q("select game_id, player_id, club_id, type, position from game_lineups"):
    if typ == "starting_lineup": STARTERS[int(gid)].add(int(pid))
    LINE_DAY[(int(gid), int(pid))] = pos
SUBIN = defaultdict(dict)
for gid, pin, minute in q("select game_id, player_in_id, minute from game_events where type = 'Substitutions' and player_in_id is not null"):
    SUBIN[int(gid)][int(pin)] = min(int(minute), SUBIN[int(gid)].get(int(pin), 999))
REDS = defaultdict(dict)
for gid, pid, minute, descr in q("select game_id, player_id, minute, description from game_events where type = 'Cards' and player_id is not null"):
    d = (descr or "").lower()
    if "red card" in d or "second yellow" in d:
        REDS[int(gid)][int(pid)] = min(int(minute), REDS[int(gid)].get(int(pid), 999))
# cards agree between events and appearance rows, per game. Convention of the rows: a second yellow is two yellow
# cards and no red card; of the events: «Yellow card» + «Second yellow»; «Red card» only for a straight red
ev_y, ev_r, app_y, app_r = Counter(), Counter(), Counter(), Counter()
for gid, descr in q("select game_id, description from game_events where type = 'Cards'"):
    d = (descr or "").lower()
    if "second yellow" in d or "yellow card" in d: ev_y[int(gid)] += 1
    elif "red card" in d: ev_r[int(gid)] += 1
for gid, y, r in q("select game_id, sum(yellow_cards), sum(red_cards) from appearances group by 1"):
    app_y[int(gid)] = int(y or 0); app_r[int(gid)] = int(r or 0)
CARDS_OK = {gid for gid in G if ev_r[gid] == app_r[gid] and ev_y[gid] == app_y[gid]}
POS = {int(p): (sp, pos) for p, sp, pos in q("select player_id, sub_position, position from players")}
def line_today(pid):
    sp, pos = POS.get(pid, (None, None))
    return pos
# the games a player may have played: reports, appearance rows, events
INV = defaultdict(set)
for gid, s in f.on.items():
    for p, c in s: INV[p].add(gid)
for gid, s in f.app.items():
    for p, c in s: INV[p].add(gid)
for gid, lst in EV.items():
    for m, c, p, own in lst:
        if p: INV[p].add(gid)
for gid, s in SUBIN.items():
    for p in s: INV[p].add(gid)
for gid, s in REDS.items():
    for p in s: INV[p].add(gid)

# club of a player per game, any source
CLUB_IN = defaultdict(set)  # (pid, comp, season) -> clubs
for gid, s in list(f.on.items()) + list(f.app.items()):
    g = G.get(gid)
    if g:
        for p, c in s: CLUB_IN[(p, g["comp"], g["season"])].add(c)
for gid, pid, club in q("select game_id, player_id, club_id from game_lineups"):  # the bench says the club too
    g = G.get(int(gid))
    if g: CLUB_IN[(int(pid), g["comp"], g["season"])].add(int(club))
for gid, pid, club in q("select game_id, player_id, club_id from game_events where player_id is not null"):
    g = G.get(int(gid))
    if g and club is not None: CLUB_IN[(int(pid), g["comp"], g["season"])].add(int(club))
side = defaultdict(Counter)
for gid, s in f.app.items():
    for p, c in s: side[gid][c] += 1
KNOWN_XI = set(f.lu_ok) | {gid for gid, g in G.items() if side[gid][g["home"]] >= 11 and side[gid][g["away"]] >= 11}
BY_SEASON = defaultdict(list)
for gid, g in G.items(): BY_SEASON[(g["comp"], g["season"])].append(gid)
def relevant(pid, comp, w0, w1):
    games = {g for g in INV[pid] if G.get(g) and G[g]["comp"] == comp and w0 <= G[g]["season"] <= w1}
    for s_ in range(w0, w1 + 1):
        cl = CLUB_IN.get((pid, comp, s_), set())
        for g in BY_SEASON[(comp, s_)]:
            if g not in KNOWN_XI and (not cl or cl & {G[g]["home"], G[g]["away"]}):
                games.add(g)
    return games
from trivela_data.tm_core import season_label
GM_BY_LABEL = defaultdict(list)
for g in t.games():
    GM_BY_LABEL[t.label(g)].append(g["gid"])
AST_EV = defaultdict(list)
for gid, pid, descr in q("select game_id, player_assist_id, description from game_events where type = 'Goals' and player_assist_id is not null"):
    if "own-goal" not in (descr or "").lower(): AST_EV[int(gid)].append(int(pid))
AST_ROW = defaultdict(dict)
for gid, pid, n in q("select game_id, player_id, assists from appearances where assists > 0"):
    AST_ROW[int(gid)][int(pid)] = int(n)
NAMES = defaultdict(set)
for pid in set(t.players) | set(getattr(t, "lu_names", {})):
    NAMES[t.pname(pid)].add(pid)
DEF = {"Defender"}; ATT = {"Attack"}; GK = {"Goalkeeper"}

def window(qn):
    m = re.search(r"stagioni (\d{4})/\d{2}–(\d{4})/\d{2}", qn) or re.search(r"tra il (\d{4})/\d{2} e il (\d{4})/\d{2}", qn)
    return int(m.group(1)), int(m.group(2))

def holds(kind, pid, gid):
    """Does the record hold for pid in game gid? (None when the data cannot say)"""
    ev = [e for e in EV[gid] if e[2] == pid]
    goals = sum(1 for e in ev if not e[3])
    if kind[0] == "goals":  # (goals, n, as_sub)
        _, n, as_sub = kind
        if as_sub:
            return goals >= n and pid in SUBIN[gid] and pid not in STARTERS[gid]
        return goals >= n
    if kind[0] == "own_and_goal":
        return goals >= 1 and any(e[3] for e in ev)
    if kind[0] == "flash":
        lim = kind[1]
        if pid not in SUBIN[gid] or pid in STARTERS[gid]: return False
        s = SUBIN[gid][pid]
        return any(not e[3] and 0 <= e[0] - s <= lim for e in ev)
    if kind[0] == "sub_red":
        lim = kind[1]
        if pid not in SUBIN[gid] or pid in STARTERS[gid] or pid not in REDS[gid]: return False
        return 0 <= REDS[gid][pid] - SUBIN[gid][pid] < lim
    if kind[0] == "early_red":
        lim = kind[1]
        return pid in STARTERS[gid] and pid in REDS[gid] and REDS[gid][pid] <= lim
    raise ValueError(kind)

def data_ok(kind, gid):
    if kind[0] in ("goals",) and not kind[2]:
        return gid in f.goal_ok
    if kind[0] == "own_and_goal":
        return gid in f.goal_ok
    if kind[0] in ("goals", "flash"):
        return gid in f.goal_ok and gid in f.lu_ok
    return gid in f.lu_ok and gid in CARDS_OK

res, errs = defaultdict(Counter), defaultdict(list)
def bad(gen, it, why):
    res[gen]["bad"] += 1; errs[gen].append((it["question"][:150], it["options"], it["correct"], why))

items = json.loads((PACKS_OUT / "games" / "tiro_secco.json").read_text())
for it in items:
    gen = it["generator"].split("@")[0]
    if not gen.startswith("an_"):
        continue
    qn, o, k = it["question"], it["options"], it["correct"]
    right, wrong = o[k], [x for i, x in enumerate(o) if i != k]
    comp = next(e[5:] for e in it["entities"] if e.startswith("comp:"))
    if comp == "CL" and "qualificazioni escluse" not in qn:
        bad(gen, it, "CL without «qualificazioni escluse»"); continue
    if gen == "an_tre_espulsi":
        def reds_by_team(gid):
            c = Counter()
            for pid, m in REDS[gid].items():
                club = next((cl for (p_, cl) in f.on[gid] | f.app[gid] if p_ == pid), None)
                c[club] += 1
            return c
        def find(label):
            lab, when = label.rsplit(" · ", 1)
            out = []
            for g in GM_BY_LABEL.get(lab, []):
                gg = G[g]
                if gg["comp"] == comp and (season_label(gg["season"]) == when or str(gg["date"].year) == when):
                    out.append(g)
            return out
        rg = find(right)
        if len(rg) != 1 or max(reds_by_team(rg[0]).values() or [0]) < 3 or rg[0] not in CARDS_OK: bad(gen, it, ("right", rg)); continue
        w2 = [w for w in wrong if len(find(w)) != 1 or find(w)[0] not in CARDS_OK or max(reds_by_team(find(w)[0]).values() or [0]) >= 3]
        if w2: bad(gen, it, ("wrong", w2)); continue
        res[gen]["ok"] += 1; continue
    if gen == "an_andata_ritorno":
        w0, w1 = window(qn)
        def pairs(pid):
            by = defaultdict(list)
            for g in INV[pid]:
                gg = G.get(g)
                if gg and gg["comp"] == comp and w0 <= gg["season"] <= w1:
                    for (p_, cl) in f.on[g]:
                        if p_ == pid: by[gg["season"]].append((g, cl, gg["home"], gg["away"]))
            for se, lst in by.items():
                for x in lst:
                    for y in lst:
                        if x[0] != y[0] and x[1] != y[1] and {x[2], x[3]} == {y[2], y[3]} == {x[1], y[1]}:
                            return True
            return False
        pid = next(int(e[5:]) for e in it["entities"] if e.startswith("tm:p:"))
        if not pairs(pid): bad(gen, it, "right"); continue
        problem = None
        for w in wrong:
            for p in [p for p in NAMES[w] if any(G.get(g, {}).get("comp") == comp for g in INV[p])] or [None]:
                if p is None: problem = (w, "never in comp"); break
                games = relevant(p, comp, w0, w1)
                if any(g not in f.lu_ok for g in games): problem = (w, "incomplete line-ups"); break
                if pairs(p): problem = (w, "did it too"); break
                if [s_ for s_ in range(w0, w1 + 1) if not FULL.get((comp, s_))]: problem = (w, "season not full"); break
            if problem: break
        if problem: bad(gen, it, problem); continue
        res[gen]["ok"] += 1; continue
    if gen == "an_portiere_assist":
        w0, w1 = window(qn)
        def assists(pid):
            n_ev = n_row = 0; holes = False
            for g in relevant(pid, comp, w0, w1):
                n_ev += sum(1 for x in AST_EV[g] if x == pid); n_row += AST_ROW[g].get(pid, 0)
                if g not in f.goal_ok or g not in f.lu_ok: holes = True
            return n_ev, n_row, holes
        pid = next(int(e[5:]) for e in it["entities"] if e.startswith("tm:p:"))
        e_, r_, _h = assists(pid)
        if e_ < 1 or r_ < 1 or line_today(pid) != "Goalkeeper": bad(gen, it, ("right", e_, r_)); continue
        problem = None
        for w in wrong:
            for p in [p for p in NAMES[w] if any(G.get(g, {}).get("comp") == comp for g in INV[p])] or [None]:
                if p is None: problem = (w, "never in comp"); break
                e_, r_, h_ = assists(p)
                if line_today(p) != "Goalkeeper" or e_ or r_ or h_: problem = (w, e_, r_, h_, line_today(p)); break
            if problem: break
        if problem: bad(gen, it, problem); continue
        res[gen]["ok"] += 1; continue
    w0, w1 = window(qn)
    kind, role = {
        "an_portiere_gol": (("goals", 1, False), GK), "an_difensore_tripletta": (("goals", 3, False), DEF),
        "an_difensore_doppietta": (("goals", 2, False), DEF), "an_poker": (("goals", 4, False), ATT),
        "an_panchina_tripletta": (("goals", 3, True), None), "an_autogol_e_gol": (("own_and_goal",), None),
        "an_gol_lampo_2": (("flash", 2), None), "an_subentrato_espulso_5": (("sub_red", 5), None),
        "an_subentrato_espulso_10": (("sub_red", 10), None), "an_espulso_presto_5": (("early_red", 5), None),
        "an_espulso_presto_10": (("early_red", 10), None)}[gen]
    in_w = lambda gid: G.get(gid) and G[gid]["comp"] == comp and w0 <= G[gid]["season"] <= w1  # noqa: E731
    pid = int(it["entities"][[i for i, e in enumerate(it["entities"]) if e.startswith("tm:p:")][0]][5:])
    hit = [g for g in INV[pid] if in_w(g) and holds(kind, pid, g)]
    if not hit:
        bad(gen, it, ("right not found", right)); continue
    if role and line_today(pid) not in role:
        bad(gen, it, ("right role", line_today(pid))); continue
    if role and not all(LINE_DAY.get((g, pid)) is None or (LINE_DAY.get((g, pid)) or "") in ("Goalkeeper",) or True for g in hit):
        pass
    problem = None
    for w in wrong:
        pids = [p for p in NAMES[w] if any(G.get(g, {}).get("comp") == comp for g in INV[p])]
        if not pids: problem = (w, "never in the comp"); break
        for p in pids:
            if role and line_today(p) not in role:
                problem = (w, "not of the role", line_today(p)); break
            games = list(relevant(p, comp, w0, w1))
            if any(holds(kind, p, g) for g in games):
                problem = (w, "did it too"); break
            holes = [g for g in games if not data_ok(kind, g)]
            if holes:
                problem = (w, "incomplete games", len(holes), G[holes[0]]["season"]); break
            seasons = {G[g]["season"] for g in games}
            missing = [s_ for s_ in range(w0, w1 + 1) if not FULL.get((comp, s_))]
            if missing:
                problem = (w, "season with missing games", missing); break
            # seasons of the window he may have played without a single record of it (no line-ups at all)
            nolu = [s_ for s_ in range(w0, w1 + 1) if not any(gg in f.lu_ok for gg in BY_SEASON[(comp, s_)])]
            if nolu and kind[0] != "goals" and kind[0] != "own_and_goal":
                problem = (w, "window seasons without line-ups", nolu); break
        if problem: break
    if problem:
        bad(gen, it, problem); continue
    res[gen]["ok"] += 1

for gen in sorted(res):
    print(gen, dict(res[gen]))
    for e in errs[gen][: int(sys.argv[1]) if len(sys.argv) > 1 else 4]:
        print("   ", e)

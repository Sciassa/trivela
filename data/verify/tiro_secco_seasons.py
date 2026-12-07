"""Independent check of the season families of the Tiro Secco (gen_seasons, gen_valore): campioni, confronto, scheda,
valore della rosa. Facts from the raw tables; TM only for names."""
import json, re, sys, datetime as dt
from collections import Counter, defaultdict
from trivela_data.paths import PACKS_OUT
from trivela_data.tm_core import TM, COMP_IT, OF_COMP, IN_COMP, POS_IT, season_label, nat_it
from trivela_data.verify import Facts

t = TM(); f = Facts()
q = lambda s: f.db.execute(s).fetchall()  # noqa: E731
L5 = ("IT1", "GB1", "ES1", "L1", "FR1")
G = {}
for gid, comp, season, d, home, away, hg, ag, rnd in q("""select game_id, competition_id, cast(season as int), date, home_club_id, away_club_id,
        home_club_goals, away_club_goals, round from games where home_club_goals is not null and competition_id in ('IT1','GB1','ES1','L1','FR1')"""):
    G[int(gid)] = dict(comp=comp, season=season, date=d, home=int(home), away=int(away), hg=int(hg), ag=int(ag), round=rnd or "")
BY = defaultdict(list)
for gid, g in G.items(): BY[(g["comp"], g["season"])].append(gid)
def full(c, s):
    gs = BY[(c, s)]; cl = Counter([G[g]["home"] for g in gs] + [G[g]["away"] for g in gs]); n = len(cl)
    return len(gs) == n * (n - 1) and all(v == 2 * (n - 1) for v in cl.values())
AST = defaultdict(Counter)  # gid -> (pid, club) assists from goal events
for gid, aid, club, descr in q("select game_id, player_assist_id, club_id, description from game_events where type = 'Goals' and player_assist_id is not null"):
    if "own-goal" not in (descr or "").lower(): AST[int(gid)][(int(aid), int(club))] += 1
ROW_AST = defaultdict(Counter)  # (comp, season) -> pid -> assists in the appearance rows
ROW_Y = defaultdict(Counter)
for gid, pid, a, y in q("select game_id, player_id, assists, yellow_cards from appearances"):
    g = G.get(int(gid))
    if g:
        ROW_AST[(g["comp"], g["season"])][int(pid)] += int(a or 0)
        ROW_Y[(g["comp"], g["season"])][int(pid)] += int(y or 0)
EV_Y = defaultdict(Counter)
for gid, pid, descr in q("select game_id, player_id, description from game_events where type = 'Cards' and player_id is not null"):
    g = G.get(int(gid)); d = (descr or "").lower()
    if g and ("yellow card" in d or "second yellow" in d):
        EV_Y[(g["comp"], g["season"])][int(pid)] += 1
STARTERS = defaultdict(dict)
for gid, pid, club, pos in q("select game_id, player_id, club_id, position from game_lineups where type = 'starting_lineup'"):
    STARTERS[int(gid)][int(pid)] = (int(club), pos)
SUBOUT = defaultdict(set)
for gid, pid in q("select game_id, player_id from game_events where type = 'Substitutions'"):
    SUBOUT[int(gid)].add(int(pid))
REDS = defaultdict(set)
for gid, pid, descr in q("select game_id, player_id, description from game_events where type = 'Cards' and player_id is not null"):
    d = (descr or "").lower()
    if "red card" in d or "second yellow" in d: REDS[int(gid)].add(int(pid))

def stats(c, s, goals_only=False):
    """pid -> club -> [games, goals, assists] from complete reports; None if the season is not complete."""
    gs = BY[(c, s)]
    if not full(c, s) or any((g not in f.lu_ok and not goals_only) or g not in f.goal_ok for g in gs):
        return None
    out = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    for g in gs:
        for (p, cl) in f.on[g]: out[p][cl][0] += 1
        for (p, cl), n in f.goals[g].items():
            if (p, cl) in f.on[g]: out[p][cl][1] += n
        for (p, cl), n in AST[g].items():
            if (p, cl) in f.on[g]: out[p][cl][2] += n
    return out
def tot(st, p, i): return sum(v[i] for v in st.get(p, {}).values())
def table(c, s):
    tab = defaultdict(lambda: [0, 0, 0])
    for g in BY[(c, s)]:
        x = G[g]; h, a = x["home"], x["away"]
        tab[h][1] += x["hg"]; tab[h][2] += x["ag"]; tab[a][1] += x["ag"]; tab[a][2] += x["hg"]
        tab[h][0] += 3 if x["hg"] > x["ag"] else 1 if x["hg"] == x["ag"] else 0
        tab[a][0] += 3 if x["ag"] > x["hg"] else 1 if x["hg"] == x["ag"] else 0
    return tab
CLUB = {}
for c in {G[g]["home"] for g in G}: CLUB[t.club(c)] = CLUB.get(t.club(c), set()) | {c}
NAMES = defaultdict(set)
for pid in t.players: NAMES[t.pname(pid)].add(pid)
def pids(name, st): return [p for p in NAMES[name] if p in st]
SEASON_RE = re.compile(r"(\d{4})/\d{2}")
COMP_OF_NAME = {v: k for k, v in COMP_IT.items()}

res, errs = defaultdict(Counter), defaultdict(list)
def bad(gen, it, why): res[gen]["bad"] += 1; errs[gen].append((it["question"][:120], it["options"], it["correct"], why))

def unique_top(vals, right_ids, wrong_ids):
    """right holds the strictly highest value among everybody; wrong options are lower."""
    if not right_ids: return "right?"
    r = max(vals.get(p, 0) for p in right_ids)
    others = [v for p, v in vals.items() if p not in right_ids]
    if others and max(others) >= r: return ("not alone at the top", r, max(others))
    return None

items = json.loads((PACKS_OUT / "games" / "tiro_secco.json").read_text())
for it in items:
    gen = it["generator"].split("@")[0]
    if not (gen.startswith("stg_") or gen.startswith("ts_confronto") or gen in ("ts_scheda", "ts_valore_rosa")):
        continue
    qn, o, k = it["question"], it["options"], it["correct"]
    right, wrong = o[k], [x for i, x in enumerate(o) if i != k]
    comp = next(e[5:] for e in it["entities"] if e.startswith("comp:"))
    m = SEASON_RE.search(qn) or SEASON_RE.search(json.dumps(it.get("card", {})))
    season = int(m.group(1))
    c, s = comp, season
    try:
        if gen in ("stg_campione", "stg_attacco", "stg_difesa"):
            if not full(c, s): bad(gen, it, "not full"); continue
            tab = table(c, s)
            i = {"stg_campione": 0, "stg_attacco": 1, "stg_difesa": 2}[gen]
            vals = {cl: (v[i] if i < 2 else -v[i]) for cl, v in tab.items()}
            e = unique_top(vals, CLUB.get(right, set()) & set(tab), None)
            if e: bad(gen, it, e); continue
            if gen == "stg_campione":
                # point deductions: the recorded final place must say first as well
                last = max(G[g]["date"] for g in BY[(c, s)])
                pos = {r[0]: r[1] for r in q(f"""select home_club_id, home_club_position from games where competition_id = '{c}' and cast(season as int) = {s} and date >= DATE '{last}' - interval 3 day
                        union all select away_club_id, away_club_position from games where competition_id = '{c}' and cast(season as int) = {s} and date >= DATE '{last}' - interval 3 day""")}
                if not any(pos.get(cl) == 1 for cl in CLUB[right]): bad(gen, it, ("recorded place", [pos.get(cl) for cl in CLUB[right]])); continue
            res[gen]["ok"] += 1
        elif gen == "stg_club_posizione":
            tab = table(c, s)
            club = int(next(e[5:] for e in it["entities"] if e.startswith("tm:c:")))
            pts = sorted((v[0] for v in tab.values()), reverse=True)
            place = pts.index(tab[club][0]) + 1
            if pts.count(tab[club][0]) != 1 or f"{place}°" != right or not full(c, s): bad(gen, it, ("place", place)); continue
            res[gen]["ok"] += 1
        elif gen in ("stg_capocannoniere", "stg_assist", "stg_club_marcatore", "stg_club_presenze", "stg_club_assist", "ts_confronto_gol",
                     "ts_confronto_assist"):
            st = stats(c, s, goals_only=gen in ("stg_capocannoniere", "stg_club_marcatore", "ts_confronto_gol"))
            if st is None: bad(gen, it, "season not complete"); continue
            if gen in ("stg_capocannoniere", "stg_club_marcatore", "ts_confronto_gol"):
                # scorers only: every goal event of the season, whoever is on the line-ups
                st = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
                for g in BY[(c, s)]:
                    for (p, cl), n in f.goals[g].items(): st[p][cl][1] += n
            club = None
            if gen.startswith("stg_club"):
                club = int(next(e[5:] for e in it["entities"] if e.startswith("tm:c:")))
            i = 0 if gen == "stg_club_presenze" else 2 if "assist" in gen else 1
            vals = {p: (by[club][i] if club else sum(v[i] for v in by.values())) for p, by in st.items() if club is None or club in by}
            if i == 2:
                # assists: a player's two counts (events, appearance rows) must agree to count; anyone could reach with the higher
                hi = {p: max(v, ROW_AST[(c, s)][p]) for p, v in vals.items()} if club is None else dict(vals)
                if club is not None:
                    for p in vals:
                        if tot(st, p, 2) != ROW_AST[(c, s)][p]: hi[p] = vals[p] + max(0, ROW_AST[(c, s)][p] - tot(st, p, 2))
            rp = pids(right, st)
            if gen.startswith("ts_confronto"):
                cand = {p: vals.get(p, 0) for nm in o for p in pids(nm, st)}
                if i == 2 and any(tot(st, p, 2) != ROW_AST[(c, s)][p] for p in cand): bad(gen, it, "assists of an option uncertain"); continue
                if any(len(pids(nm, st)) != 1 for nm in o): bad(gen, it, "names"); continue
                e = unique_top(cand, set(rp), None)
            else:
                if i == 2:
                    e = unique_top(hi, set(rp), None)
                    if not e and any(tot(st, p, 2) != ROW_AST[(c, s)][p] for nm in o for p in pids(nm, st)): e = "assists of an option uncertain"
                else:
                    e = unique_top(vals, set(rp), None)
            if e: bad(gen, it, e); continue
            res[gen]["ok"] += 1
        elif gen == "ts_confronto_gialli":
            if not full(c, s): bad(gen, it, "not full"); continue
            cand = {}
            for nm in o:
                ps = [p for p in NAMES[nm] if p in EV_Y[(c, s)] or p in ROW_Y[(c, s)]]
                if len(ps) != 1 or EV_Y[(c, s)][ps[0]] != ROW_Y[(c, s)][ps[0]]: cand = None; break
                cand[ps[0]] = EV_Y[(c, s)][ps[0]]
            if cand is None: bad(gen, it, "yellows uncertain"); continue
            e = unique_top(cand, set(NAMES[right]) & set(cand), None)
            if e: bad(gen, it, e); continue
            res[gen]["ok"] += 1
        elif gen == "stg_portiere":
            gs = BY[(c, s)]
            if not full(c, s) or any(g not in f.lu_ok for g in gs): bad(gen, it, "season"); continue
            cs = Counter()
            for g in gs:
                x = G[g]
                for p, (cl, pos) in STARTERS[g].items():
                    if pos == "Goalkeeper" and p not in SUBOUT[g] and p not in REDS[g]:
                        conceded = x["ag"] if cl == x["home"] else x["hg"]
                        if conceded == 0: cs[p] += 1
            e = unique_top(cs, set(NAMES[right]) & set(cs), None)
            if e: bad(gen, it, e); continue
            res[gen]["ok"] += 1
        elif gen == "ts_scheda":
            st = stats(c, s)
            if st is None: bad(gen, it, "season not complete"); continue
            card = it["card"]; n, g_, a = card["stats"]["presenze"], card["stats"]["gol"], card["stats"]["assist"]
            rp = pids(right, st)
            if len(rp) != 1: bad(gen, it, "right name"); continue
            p = rp[0]
            if (tot(st, p, 0), tot(st, p, 1), tot(st, p, 2)) != (n, g_, a) or ROW_AST[(c, s)][p] != a: bad(gen, it, ("right stats", (tot(st, p, 0), tot(st, p, 1), tot(st, p, 2), ROW_AST[(c, s)][p]))); continue
            problem = None
            for w in wrong:
                for q_ in NAMES[w]:
                    if q_ not in st: continue
                    a2 = {tot(st, q_, 2), ROW_AST[(c, s)][q_]}
                    if tot(st, q_, 0) == n and tot(st, q_, 1) == g_ and a in a2: problem = (w, "same card"); break
                if problem: break
            if problem: bad(gen, it, problem); continue
            res[gen]["ok"] += 1
        elif gen == "ts_valore_rosa":
            st = stats(c, s)
            if st is None: bad(gen, it, "season not complete"); continue
            ref = dt.date(s + 1, 1, 1)
            vals = {}
            for p, v, d in q(f"""select player_id, arg_max(market_value_in_eur, date), max(date) from player_valuations
                                 where date <= DATE '{ref}' and market_value_in_eur is not null group by 1"""):
                vals[int(p)] = int(v)
            def squad(cl):
                ps = [p for p, by in st.items() if cl in by]
                return sum(vals.get(p, 0) for p in ps), sum(1 for p in ps if p not in vals), len(ps)
            cl_of = lambda nm: [cl for cl in CLUB.get(nm, set()) if any(cl in by for by in st.values())]  # noqa: E731
            sq = {nm: squad(cl_of(nm)[0]) for nm in o if len(cl_of(nm)) == 1}
            if len(sq) != 4: bad(gen, it, "clubs"); continue
            missing = {nm: v[1] for nm, v in sq.items() if v[1]}
            top = max(sq, key=lambda nm: sq[nm][0])
            if top != right: bad(gen, it, ("top", top)); continue
            if "senza valutazione = 0" not in qn and missing: bad(gen, it, ("players without any valuation", missing)); continue
            res[gen]["ok"] += 1
    except Exception as e:  # noqa: BLE001
        bad(gen, it, ("exception", repr(e)[:150]))

for gen in sorted(res):
    print(gen, dict(res[gen]))
    for e in errs[gen][: int(sys.argv[1]) if len(sys.argv) > 1 else 4]:
        print("   ", e)

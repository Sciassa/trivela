import json
from collections import Counter, defaultdict
from trivela_data import verify as V
from trivela_data.tm_core import TM, nat_it
from trivela_data.paths import PACKS_OUT, ROOT
tm = TM(); f = V.Facts(); tz = V.Tournaments()
u = json.loads((PACKS_OUT / "games" / "incrocio.json").read_text())[0]
crit = u["criteria"]
cid = {c["id"]: i for i, c in enumerate(crit)}
# independent memberships
club_of = defaultdict(set); coach_of = defaultdict(set)
for gid in f.lu_ok:
    g = f.games[gid]
    for pid, club in f.on[gid]:
        club_of[pid].add(club)
        man = g[5] if club == g[2] else g[6] if club == g[3] else None
        if man: coach_of[pid].add(man)
from trivela_data.tm_core import GID_OF
for pid, man in tm.q(f"select p.pid, case when p.club = gm.home then gm.hman else gm.aman end from pres p join gm using(gid) where gm.gid >= {GID_OF}"):
    if man: coach_of[int(pid)].add(man)
wc_goal = {x[3] for x in tz.goals if x[0] == "FIWC"} | {f"tm:p:{p}" for (p,) in tm.q("select g.pid from goal g join gm using(gid) where gm.comp='FIWC' and gm.season=2025 and not g.own")}
euro_goal = {x[3] for x in tz.goals if x[0] == "EURO"}
cl_goal = {f"tm:p:{p}" for gid in f.goal_ok if f.games[gid][0] == "CL" and f.games[gid][1] <= 2024 for (p, c), n in f.goals[gid].items()}  # last complete season: the 2025/26 final is missing
lu = json.loads((ROOT / "static" / "intl_lineups.json").read_text())
wc_play, euro_play = set(), set()
for m in lu["matches"]:
    tgt = wc_play if m["comp"] == "FIWC" else euro_play
    for l in m["lineups"].values():
        tgt |= {p["id"] for p in l if p["start"] or p.get("on")}
    for ids in m.get("played", {}).values():
        tgt |= set(ids)
wc_play |= {f"tm:p:{p}" for (p,) in tm.q("select distinct pid from pres join gm using(gid) where gm.comp='FIWC'")}
soft_ok = defaultdict(set)
if tm.careers.ok:
    for pid, spells in tm.careers.by_player.items():
        for team, *_ in spells: soft_ok[pid].add(team)
def expected(pid_s, pid):
    out = set()
    for c in crit:
        k = c["kind"]; i = cid[c["id"]]
        if k == "club" and int(c["id"][5:]) in club_of[pid]: out.add(i)
        elif k == "nat" and tm.nats(pid) == [c["id"][4:]]: out.add(i)
        elif k == "coach" and c["id"][6:] in coach_of[pid]: out.add(i)
        elif k == "flag":
            key = c["id"][5:]
            v = {"wc_goal": pid_s in wc_goal, "euro_goal": pid_s in euro_goal, "cl_goal": pid_s in cl_goal, "wc_play": pid_s in wc_play,
                 "euro_play": pid_s in euro_play, "mv50": (tm.players.get(pid, {}).get("mv") or 0) >= 50_000_000}[key]
            if v: out.add(i)
    return out
# soft evidence from games without complete line-ups: a goal, coming on, appearance rows in two games of one season
_rows = defaultdict(lambda: defaultdict(set))
for gid, s_ in f.app.items():
    if gid in f.lu_ok or gid not in f.games: continue
    for p_, c_ in s_: _rows[(p_, c_)][f.games[gid][1]].add(gid)
for (p_, c_), by in _rows.items():
    if any(len(gs) >= 2 for gs in by.values()): soft_ok[p_].add(c_)
for gid, p_, c_, d_ in f.db.execute("select game_id, player_id, club_id, description from game_events where type = 'Goals' and player_id is not null").fetchall():
    if int(gid) not in f.lu_ok and "own-goal" not in (d_ or "").lower(): soft_ok[int(p_)].add(int(c_))
for gid, p_, c_ in f.db.execute("select game_id, player_in_id, club_id from game_events where type = 'Substitutions' and player_in_id is not null").fetchall():
    if int(gid) not in f.lu_ok: soft_ok[int(p_)].add(int(c_))
GOAL_EV = defaultdict(set)
for gid, p_, d_ in f.db.execute("select game_id, player_id, description from game_events where type = 'Goals' and player_id is not null").fetchall():
    if "own-goal" not in (d_ or "").lower() and int(gid) in f.games: GOAL_EV[int(p_)].add(int(gid))
bad = Counter(); ex = defaultdict(list); n = 0
for p in u["players"]:
    pid = int(p[0][5:]); n += 1
    hard = set(p[4]); soft = set(p[5]) if len(p) > 5 else set()
    exp = expected(p[0], pid)
    for i in hard - exp: bad[("di troppo", crit[i]["kind"])] += 1; ex[("di troppo", crit[i]["kind"])].append((p[1], crit[i]["label"]))
    for i in exp - hard: bad[("manca", crit[i]["kind"])] += 1; ex[("manca", crit[i]["kind"])].append((p[1], crit[i]["label"]))
    for i in soft:
        if crit[i]["id"] == "flag:cl_goal" and i not in exp:
            # a goal in a Champions League game whose goals do not add up, in the window
            if not any(f.games[g][0] == "CL" and f.games[g][1] <= 2024 and g not in f.goal_ok for g in GOAL_EV.get(pid, ())):
                bad[("morbida non valida", "cl")] += 1
            continue
        if crit[i]["kind"] != "club" or int(crit[i]["id"][5:]) not in soft_ok[pid] or i in exp:
            bad[("morbida non valida", crit[i]["kind"])] += 1; ex[("morbida", crit[i]["kind"])].append((p[1], crit[i]["label"]))
print(n, "giocatori;", dict(bad) or "nessuna differenza")
for k, v in ex.items(): print(k, v[:8])

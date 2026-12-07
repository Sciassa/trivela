import json
from collections import Counter, defaultdict
from trivela_data.paths import PACKS_OUT
from trivela_data.verify import Facts
f = Facts()
u = json.loads((PACKS_OUT / "games" / "incrocio.json").read_text())[0]
crit = u["criteria"]
club_ci = {int(c["id"][5:]): i for i, c in enumerate(crit) if c["kind"] == "club"}
acc = {}
for p in u["players"]:
    acc[int(p[0][5:]) if p[0].startswith("tm:p:") else p[0]] = set(p[4]) | set(p[5] if len(p) > 5 else [])
# evidence of «played for» outside the complete reports: appearance rows (any game), goal/card/sub events
ev = defaultdict(set)   # (pid, club) -> games without complete line-ups that put him on the pitch for the club
rows = defaultdict(lambda: defaultdict(set))
for gid, s_ in f.app.items():
    if gid in f.lu_ok or gid not in f.games: continue
    for pid, club in s_: rows[(pid, club)][f.games[gid][1]].add(gid)
for k, by in rows.items():
    for season, gs in by.items():
        if len(gs) >= 2: ev[k] |= gs
for gid, pid, club, descr in f.db.execute("select game_id, player_id, club_id, description from game_events where player_id is not null and type = 'Goals'").fetchall():
    if int(gid) not in f.lu_ok and "own-goal" not in (descr or "").lower(): ev[(int(pid), int(club))].add(int(gid))
for gid, pid, club in f.db.execute("select game_id, player_in_id, club_id from game_events where type='Substitutions' and player_in_id is not null").fetchall():
    if int(gid) not in f.lu_ok: ev[(int(pid), int(club))].add(int(gid))
miss = Counter(); ex = []
for (pid, club), gids in ev.items():
    if club not in club_ci or pid not in acc: continue
    if club_ci[club] in acc[pid]: continue
    n = len(gids)
    miss["refused, evidence in %s games" % ("1" if n == 1 else "2+")] += 1
    if n >= 2: ex.append((pid, crit[club_ci[club]]["label"], n, sorted({f.games[g][1] for g in gids if g in f.games})[:4]))
print(miss); print(len(ex))
from trivela_data.tm_core import TM
for e in ex[:25]: print(e)

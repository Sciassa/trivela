import json, re
from collections import Counter, defaultdict
from trivela_data.paths import PACKS_OUT
from trivela_data.verify import Facts
from trivela_data.tm_core import COMP_IT, season_label
f = Facts()
q = lambda s: f.db.execute(s).fetchall()
assists = defaultdict(Counter)
for gid, aid, club, descr in q("select game_id, player_assist_id, club_id, description from game_events where type='Goals' and player_assist_id is not null"):
    if "own-goal" in (descr or "").lower(): continue
    assists[int(gid)][(int(aid), int(club))] += 1
IT2C = {v: k for k, v in COMP_IT.items()}
cat = Counter(); bad = []
items = json.loads((PACKS_OUT / "games" / "figurina.json").read_text())
for it in items:
    c = it["card"]; pid = int(c["id"][5:]) if c["id"].startswith("tm:p:") else None
    comp = IT2C[c["competition"]]; season = int(c["season"][:4])
    club = int(next(e[5:] for e in it["entities"] if e.startswith("tm:c:"))) if any(e.startswith("tm:c:") for e in it["entities"]) else None
    gids = f.by_scope[(comp, season)]
    clubs_of = {cl for gid in gids for (p, cl) in f.on[gid] if p == pid}
    if club is None and len(clubs_of) == 1: club = next(iter(clubs_of))
    incomplete = [g for g in gids if g not in f.lu_ok or g not in f.goal_ok]
    n = sum(1 for g in gids if (pid, club) in f.on[g])
    gl = sum(f.goals[g][(pid, club)] for g in gids)
    a = sum(assists[g][(pid, club)] for g in gids)
    st = c["stats"]
    exp = {"presenze": n, "gol": gl, "assist": a}
    if exp != st:
        cat["bad"] += 1; bad.append((c["name"], c["club"], c["competition"], c["season"], st, exp, len(incomplete), clubs_of))
    else: cat["ok"] += 1
print(len(items), cat)
for b in bad[:25]: print(b)

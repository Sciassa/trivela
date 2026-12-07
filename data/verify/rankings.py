import json, sys
from collections import Counter, defaultdict
from trivela_data import verify as V
from trivela_data.tm_core import TM, nat_it
from trivela_data.paths import PACKS_OUT
tm = TM()
nat_of = lambda p: nat_it(tm.players[p]["nat"]) if p in tm.players and tm.players[p]["nat"] else None
f = V.Facts(nat_of=nat_of); gf = V.GoalFacts(f)
cat = defaultdict(Counter); ex = defaultdict(list)
for it in json.loads((PACKS_OUT / "games" / "dischetto.json").read_text()):
    g = it["generator"].split("@")[0]
    try:
        exp = V.expected_rank(f, gf, it, nat_of)
    except V.Unverifiable as e:
        cat[g]["unverifiable"] += 1; ex[g].append((it["title"], str(e))); continue
    if exp is None: cat[g]["skip"] += 1; continue
    errs = V.check_rank(it, exp)
    if errs: cat[g]["bad"] += 1; ex[g].append((it["title"], errs[:4]))
    else: cat[g]["ok"] += 1
for g in sorted(cat): print(g, dict(cat[g]))
print(json.dumps({g: v[:6] for g, v in ex.items()}, ensure_ascii=False, indent=1))

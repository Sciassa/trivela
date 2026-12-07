import json
from collections import Counter, defaultdict
from trivela_data import verify as V
from trivela_data.tm_core import TM
from trivela_data.paths import PACKS_OUT
tm = TM(); f = V.Facts(); gf = V.GoalFacts(f); tz = V.Tournaments()
cat = defaultdict(Counter); ex = defaultdict(list)
for it in json.loads((PACKS_OUT / "games" / "testa_a_testa.json").read_text()):
    g = it["generator"].split("@")[0]
    try: exp = V.expected_chain(f, gf, tz, tm, it)
    except V.Unverifiable as e: cat[g]["unverifiable"] += 1; ex[g].append(str(e)); continue
    errs = V.check_chain(it, exp)
    if errs: cat[g]["bad"] += 1; ex[g].append((it["title"], errs[:3]))
    else: cat[g]["ok"] += 1
for g in sorted(cat): print(g, dict(cat[g]))
for g, v in ex.items(): print(g, v[:3])

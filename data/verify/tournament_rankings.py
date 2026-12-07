import json
from collections import Counter
from trivela_data import verify as V
from trivela_data.tm_core import TM, COUNTRY_IT
from trivela_data.paths import PACKS_OUT
tm = TM(); tz = V.Tournaments()
rev = {v: k for k, v in COUNTRY_IT.items()}
team_en = lambda n: rev.get(n, n)
cat = Counter()
for it in json.loads((PACKS_OUT / "games" / "dischetto.json").read_text()):
    g = it["generator"].split("@")[0]
    if not (g.startswith("dis_naz") or g.startswith("dis_tournament")): continue
    try: exp = V.expected_naz_rank(tz, tm, it, team_en)
    except V.Unverifiable as e: cat["unverifiable"] += 1; print("U", it["title"], e); continue
    errs = V.check_rank(it, exp)
    if errs: cat["bad"] += 1; print("B", it["title"], errs[:4])
    else: cat["ok"] += 1
print(cat)

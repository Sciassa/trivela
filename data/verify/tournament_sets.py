import json
from collections import Counter
from trivela_data import verify as V
from trivela_data.tm_core import COUNTRY_IT
from trivela_data.paths import PACKS_OUT
from trivela_data.tm_core import TM
tm = TM()
tz = V.Tournaments()
print("source goals", len(tz.goals), "unmatched", len(tz.unmatched), Counter((g[0], g[1]) for g in tz.unmatched).most_common(10))
print("sample unmatched", [g[4] for g in tz.unmatched[:15]])
rev = {v: k for k, v in COUNTRY_IT.items()}
team_en = lambda it_name: rev.get(it_name, rev.get(it_name.strip(), it_name))
cat = Counter(); bad = []
for game in ("asta", "decina"):
    for it in json.loads((PACKS_OUT / "games" / f"{game}.json").read_text()):
        if not it["generator"].startswith("set_naz"): continue
        try: exp = V.expected_naz(tz, it, team_en, tm)
        except V.Unverifiable as e: cat["unverifiable"] += 1; bad.append(("U", it["title"], str(e))); continue
        if exp is None: cat["skip:" + it["generator"]] += 1; continue
        got = {m["id"] for m in it["members"]}
        if got == exp: cat["ok"] += 1
        else:
            cat["bad"] += 1
            nm = {m["id"]: m["name"] for m in it["members"]}
            bad.append(("B", it["title"], "mancano " + str(sorted(exp - got)[:5]) + " di troppo " + str(sorted(nm.get(x, x) for x in got - exp)[:5])))
print(cat)
for b in bad: print(b)

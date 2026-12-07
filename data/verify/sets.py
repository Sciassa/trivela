import json, sys
from collections import Counter, defaultdict
from trivela_data import verify as V
from trivela_data.tm_core import TM, nat_it
from trivela_data.paths import PACKS_OUT
tm = TM()
f = V.Facts(nat_of=lambda p: nat_it(tm.players[p]["nat"]) if p in tm.players and tm.players[p]["nat"] else None)
import pickle
cat = defaultdict(Counter); ex = defaultdict(list)
for game in ("asta", "decina"):
    for it in json.loads((PACKS_OUT / "games" / f"{game}.json").read_text()):
        g = it["generator"].split("@")[0]
        try:
            exp = V.expected_set(f, it)
        except V.Unverifiable:
            cat[g]["unverifiable"] += 1; continue
        if exp is None:
            cat[g]["skip"] += 1; continue
        got = {V.pid_of(m["id"]) for m in it["members"]}
        if got == exp: cat[g]["ok"] += 1
        else:
            k = ("missing" if exp - got else "") + ("+extra" if got - exp else "")
            cat[g][k] += 1
            ex[g].append((it["title"], sorted(f.names.get(p, p) for p in exp - got)[:6], sorted(f.names.get(p, p) for p in got - exp)[:6]))
for g in sorted(cat): print(g, dict(cat[g]))
print(json.dumps({g: v[:8] for g, v in ex.items()}, ensure_ascii=False, indent=1))

import json, hashlib
from collections import Counter
from trivela_data.paths import PACKS_OUT, ROOT
from trivela_data.tm_core import TM
t = TM()
items = json.loads((PACKS_OUT / "games" / "stemma.json").read_text())
cr = json.load(open(ROOT / "static" / "crests.json"))
print(type(cr), list(cr)[:3] if isinstance(cr, dict) else cr[:1])
names = Counter(t.club(c) for c in t.q_clubs()) if hasattr(t, "q_clubs") else None
bad = []
byname = {}
for c, in t.q("select club_id from clubs"):
    byname.setdefault(t.club(int(c)), []).append(int(c))
dupn = {n: v for n, v in byname.items() if len(v) > 1}
for it in items:
    cid = int(next(e[5:] for e in it["entities"] if e.startswith("tm:c:")))
    if cid == 11380: bad.append(("buzau", it["options"]))
    o = it["options"]
    if len(set(o)) != 4: bad.append(("dupopt", o))
    if o[it["correct"]] != t.club(cid): bad.append(("name", o[it["correct"]], t.club(cid)))
    for x in o:
        if x in dupn: bad.append(("ambiguous name", x, dupn[x]))
print(len(items), len(bad)); [print(b) for b in bad[:30]]

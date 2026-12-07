import json, difflib, unicodedata, re, hashlib
from collections import Counter, defaultdict
import duckdb
from trivela_data.tm_core import TM_DB
from trivela_data.paths import PACKS_OUT, ROOT
db = duckdb.connect(str(TM_DB), read_only=True)
clubs = {int(c): (n, comp) for c, n, comp in db.execute("select club_id, name, domestic_competition_id from clubs").fetchall()}
def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(fc|cf|ac|as|ssc|sc|afc|sv|vfb|vfl|tsg|rc|rcd|ss|us|ud|cd|sd|ca|real|club|calcio|football|futbol|de|del|1|04|05|1899|1846|1848|1860|1900|1901|1907|1909|1910|1913|04)\b", " ", s)
    return " ".join(s.split())
m = json.load(open(ROOT / "static" / "logos_map.json"))["logos"]
files = Counter(e["file"] for e in m); tms = Counter(e["tm"] for e in m)
print("dup files", [f for f, n in files.items() if n > 1]); print("dup tm", [x for x, n in tms.items() if n > 1])
low = []
for e in m:
    n = clubs.get(e["tm"], ("?", None))[0]
    r = difflib.SequenceMatcher(None, norm(e["team"]), norm(n)).ratio()
    if r < 0.6: low.append((round(r, 2), e["tm"], e["team"], n, e["league_folder"], clubs.get(e["tm"], (0, None))[1]))
print(len(m), "low", len(low))
for x in sorted(low): print(x)

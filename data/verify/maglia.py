import json
from collections import Counter, defaultdict
from trivela_data.paths import PACKS_OUT, ROOT
from trivela_data.tm_core import TM_DB, TEAM_NAT, NAT_ALIAS
import duckdb
db = duckdb.connect(str(TM_DB), read_only=True)
nums = defaultdict(Counter)  # (pid, club, comp, season) -> Counter(number)
for pid, club, comp, season, n in db.execute("""select l.player_id, l.club_id, g.competition_id, cast(g.season as int), try_cast(l.number as int)
        from game_lineups l join games g using(game_id)""").fetchall():
    if n is not None:
        nums[(int(pid), int(club), comp, season)][n] += 1
lu = json.load(open(ROOT / "static" / "intl_lineups.json"))
inat = defaultdict(Counter)  # (id, comp, year, tm_team) -> numbers
for m in lu["matches"]:
    for side, l in m["lineups"].items():
        team = m["tm_home"] if side == "home" else m["tm_away"]
        for p in l:
            if p.get("num"):
                inat[(p["id"], m["comp"], m["year"], team)][p["num"]] += 1
# 2026 group stage: Transfermarkt line-ups
cat = Counter(); bad = []
for it in json.loads((PACKS_OUT / "games" / "maglia.json").read_text()):
    comp = next(e[5:] for e in it["entities"] if e.startswith("comp:"))
    club = int(next(e[5:] for e in it["entities"] if e.startswith("tm:c:")))
    pidtxt = next(e for e in it["entities"] if e.startswith("tm:p:") or e.startswith("x:p:"))
    v = it["answer"]["value"]
    if comp in ("FIWC", "EURO"):
        year = it["yearMin"] if not (comp == "EURO" and it["yearMin"] == 2021) else 2020
        c = inat.get((pidtxt, comp, year, club)) or (nums.get((int(pidtxt[5:]), club, comp, year - 1)) if pidtxt.startswith("tm:p:") else None)
    else:
        c = nums.get((int(pidtxt[5:]), club, comp, it["yearMin"]))
    if not c: cat["unverifiable"] += 1; bad.append(("U", it["question"])); continue
    if set(c) != {v}: cat["bad"] += 1; bad.append(("B", it["question"], v, dict(c)))
    else: cat["ok"] += 1
print(cat)
for b in bad[:20]: print(b)

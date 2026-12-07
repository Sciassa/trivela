import json, re
from collections import Counter, defaultdict
import duckdb
from trivela_data.paths import PACKS_OUT, ROOT
from trivela_data.tm_core import TM_DB
db = duckdb.connect(str(TM_DB), read_only=True)
MESI = {m: i + 1 for i, m in enumerate("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}
def date_of(s):
    d, m, y = s.split()
    return f"{y}-{MESI[m]:02d}-{int(d):02d}"
games = defaultdict(list)
for gid, comp, d, h, a, hg, ag in db.execute("select game_id, competition_id, date, home_club_id, away_club_id, home_club_goals, away_club_goals from games").fetchall():
    games[(str(d)[:10], frozenset((int(h), int(a))))].append((int(gid), comp, int(h), int(a), hg, ag))
lus = defaultdict(dict)  # gid -> club -> {pid: number}
for gid, club, pid, num in db.execute("select game_id, club_id, player_id, try_cast(number as int) from game_lineups where type='starting_lineup'").fetchall():
    lus[int(gid)].setdefault(int(club), {})[f"tm:p:{pid}"] = num
ilu = json.load(open(ROOT / "static" / "intl_lineups.json"))
tally = defaultdict(Counter); so = set()
for gid, club, typ in db.execute("select game_id, club_id, type from game_events where type in ('Goals','Shootout')").fetchall():
    if typ == "Shootout": so.add(int(gid))
    else: tally[int(gid)][int(club)] += 1
ibygid = {m["gid"]: m for m in ilu["matches"] if m["gid"]}
cat = Counter(); bad = []
for it in json.loads((PACKS_OUT / "games" / "formazione.json").read_text()):
    d = date_of(it["date"])
    clubs = [int(t["id"][5:]) for t in it["teams"]]
    cands = games.get((d, frozenset(clubs)), [])
    if len(cands) != 1:
        cat["partita non trovata"] += 1; bad.append(("?", it["title"], it["date"], len(cands))); continue
    gid, comp, h, a, hg, ag = cands[0]
    ok = True
    for t in it["teams"]:
        club = int(t["id"][5:])
        got = {p["id"]: p["number"] for p in t["players"]}
        if gid in ibygid and comp in ("FIWC", "EURO"):
            m = ibygid[gid]
            side = "home" if m.get("tm_home") == club else "away"
            ref = {p["id"]: p["num"] for p in m["lineups"].get(side, []) if p["start"]}
        else:
            ref = lus.get(gid, {}).get(club, {})
        if set(got) != set(ref):
            ok = False; bad.append(("giocatori", it["title"], t["name"], sorted(set(got) ^ set(ref))[:4]))
        elif any(ref[k] is not None and got[k] != ref[k] for k in got):
            ok = False; bad.append(("numeri", it["title"], t["name"], [(k, got[k], ref[k]) for k in got if ref[k] is not None and got[k] != ref[k]][:3]))
    sc = re.search(r" (\d+)-(\d+)(?: \(|$)", it["title"])
    first = it["teams"][0]["id"]
    if sc and "rigori" not in it["title"]:
        x, y = int(sc.group(1)), int(sc.group(2))
        if gid in so:  # the shoot-out is added to the recorded score: the score of the pitch is the goals of the game
            hg, ag = tally[gid][h], tally[gid][a]
        exp = (hg, ag) if int(first[5:]) == h else (ag, hg)
        if (x, y) != tuple(exp):
            ok = False; bad.append(("risultato", it["title"], exp))
    elif not sc:
        ok = False; bad.append(("risultato non leggibile", it["title"]))
    cat["ok" if ok else "bad"] += 1
print(cat)
for b in bad[:15]: print(b)

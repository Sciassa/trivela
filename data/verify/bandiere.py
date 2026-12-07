import json
from collections import Counter, defaultdict
import duckdb
from trivela_data.paths import PACKS_OUT
from trivela_data.tm_core import TM, TM_DB, nat_it
tm = TM()
db = duckdb.connect(str(TM_DB), read_only=True)
MESI = {m: i + 1 for i, m in enumerate("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}
def date_of(s):
    d, m, y = s.split(); return f"{y}-{MESI[m]:02d}-{int(d):02d}"
games = defaultdict(list); byround = defaultdict(list)
for gid, comp, season, rnd, d, h, a in db.execute("select game_id, competition_id, season, round, date, home_club_id, away_club_id from games").fetchall():
    games[(str(d)[:10], comp)].append((int(gid), int(h), int(a), season, rnd))
    byround[(comp, season, rnd)].append((int(gid), int(h), int(a)))
xi = defaultdict(dict)
for gid, club, pid in db.execute("select game_id, club_id, player_id from game_lineups where type='starting_lineup'").fetchall():
    xi[int(gid)].setdefault(int(club), []).append(int(pid))
name2club = {}
for cid, in db.execute("select club_id from clubs").fetchall(): name2club[tm.club(int(cid))] = int(cid)
flags = lambda pids: Counter(nat_it(tm.players[p]["nat"]) if p in tm.players and tm.players[p]["nat"] else None for p in pids)
cat = Counter(); bad = []
for it in json.loads((PACKS_OUT / "games" / "bandiere.json").read_text()):
    comp = next(e[5:] for e in it["entities"] if e.startswith("comp:"))
    club = int(next(e[5:] for e in it["entities"] if e.startswith("tm:c:")))
    g = [x for x in games.get((date_of(it["date"]), comp), []) if club in (x[1], x[2])]
    if len(g) != 1: cat["partita non trovata"] += 1; continue
    gid, h, a, season, rnd = g[0]
    real = xi[gid].get(club, [])
    shown = [int(p["id"][5:]) for p in it["players"]]
    errs = []
    if sorted(real) != sorted(shown): errs.append("titolari diversi")
    for p in it["players"]:
        pid = int(p["id"][5:])
        if p["nat"] != nat_it(tm.players[pid]["nat"]): errs.append(f"{p['name']}: {p['nat']} vs {nat_it(tm.players[pid]['nat'])}")
    target = flags(shown)
    if it["options"][it["correct"]] != it["team"]: errs.append("opzione giusta non è la squadra")
    for i, o in enumerate(it["options"]):
        if i == it["correct"]: continue
        oc = name2club.get(o)
        if oc is None: errs.append(f"squadra sconosciuta {o}"); continue
        for g2, h2, a2 in byround[(comp, season, rnd)]:
            if oc in (h2, a2) and oc in xi[g2] and flags(xi[g2][oc]) == target:
                errs.append(f"anche {o} ha le stesse bandiere")
    if errs: cat["bad"] += 1; bad.append((it["title"], it["date"], errs[:3]))
    else: cat["ok"] += 1
print(cat)
for b in bad[:12]: print(b)

import json
from collections import Counter, defaultdict
from trivela_data.paths import PACKS_OUT
from trivela_data.tm_core import TM, COMP_IT, POS_IT, nat_it
from trivela_data.verify import Facts
t = TM(); f = Facts()
IT2C = {v: k for k, v in COMP_IT.items()}
pos = defaultdict(Counter)
for gid, pid, p in f.db.execute("select game_id, player_id, position from game_lineups where type='starting_lineup' and position is not null and position <> ''").fetchall():
    g = f.games.get(int(gid))
    if g: pos[(g[0], g[1], int(pid))][p] += 1
cat = Counter(); bad = []
for it in json.loads((PACKS_OUT / "games" / "figurina.json").read_text()):
    c = it["card"]; pid = int(c["id"][5:]); comp = IT2C[c["competition"]]; season = int(c["season"][:4])
    cl = dict(x.split(": ", 1) for x in it["clues"])
    club = next(cl2 for g in f.by_scope[(comp, season)] for (p, cl2) in f.on[g] if p == pid)
    pc = pos[(comp, season, pid)]
    role = POS_IT.get(pc.most_common(1)[0][0] if pc else t.players[pid].get("pos"))
    nats = t.nats(pid); nat = nat_it(next(iter(nats))) if len(nats) == 1 else None
    dob = t.players[pid].get("dob")
    errs = []
    if cl["Ruolo"] != role: errs.append(("ruolo", cl["Ruolo"], role))
    if cl["Nazionalità"] != nat: errs.append(("naz", cl["Nazionalità"], nat))
    if cl["Anno di nascita"] != str(dob.year): errs.append(("anno", cl["Anno di nascita"], dob.year))
    if not cl["Squadra"].startswith(t.club(club) + " ("): errs.append(("club", cl["Squadra"], t.club(club)))
    # uniqueness: everyone on the pitch for that club in that comp-season, by role (season), nationality, birth year
    mates = {p for g in f.by_scope[(comp, season)] for (p, c2) in f.on[g] if c2 == club and p != pid}
    twins = []
    for m in mates:
        mp = pos[(comp, season, m)]
        mroles = {POS_IT.get(x) for x in mp} | {POS_IT.get(t.players.get(m, {}).get("pos"))}
        mn = t.nats(m); md = t.players.get(m, {}).get("dob")
        if role in mroles and (not mn or nat_it(next(iter(mn))) == nat) and (md is None or md.year == dob.year):
            twins.append((t.pname(m), mroles, mn, md))
    if twins: errs.append(("gemello", twins))
    if errs: bad.append((c["name"], it["clues"], errs)); cat["bad"] += 1
    else: cat["ok"] += 1
print(cat)
for b in bad[:30]: print(b)

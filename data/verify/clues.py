import json, re
from collections import Counter, defaultdict
from trivela_data.paths import PACKS_OUT
from trivela_data.tm_core import TM, POS_IT, nat_it, fee_label, window_label, clean_club
tm = TM()
P = tm.players
role = lambda p: POS_IT.get(P[p]["pos"], P[p]["pos"]) if p in P else None
nat = lambda p: nat_it(P[p]["nat"]) if p in P and P[p]["nat"] else None
tr = tm.q("select player_id, transfer_date, from_club_id, to_club_id, from_club_name, to_club_name, transfer_fee from transfers where transfer_date is not null")
name = lambda cid, cn: tm.club(cid, cn) if cid else clean_club(cn or "")
# ---- Mercato
by_move = defaultdict(set)
facts = defaultdict(set)
for pid, d, fc, tc, fn, tn, fee in tr:
    if fee and fee >= 1_000_000 and fn and tn:
        f = round(float(fee) / 100_000) * 100_000
        key = (fee_label(f), window_label(d), name(fc, fn), name(tc, tn))
        by_move[key].add(int(pid)); facts[int(pid)].add(key)
cat = Counter(); bad = []
for it in json.loads((PACKS_OUT / "games" / "mercato.json").read_text()):
    c = it["clues"]; pid = int(it["answer"]["ids"][0][5:])
    key = (c[0], c[1], c[4].split(": ", 1)[1], c[5].split(": ", 1)[1])
    errs = []
    if key not in facts[pid]: errs.append("trasferimento non trovato")
    if c[2] != role(pid): errs.append(f"ruolo {c[2]} vs {role(pid)}")
    if c[3] != nat(pid): errs.append(f"nazionalità {c[3]} vs {nat(pid)}")
    others = [o for o in by_move[key] if o != pid and role(o) == c[2] and nat(o) == c[3]]
    if others: errs.append("anche: " + ", ".join(P[o]["name"] for o in others if o in P))
    if errs: cat["bad"] += 1; bad.append((it["answer"]["display"], c, errs))
    else: cat["ok"] += 1
print("mercato", cat); [print(" ", b) for b in bad[:8]]
# ---- Giramondo
steps = defaultdict(set); by_step = defaultdict(set)
for pid, d, fc, tc, fn, tn, fee in tr:
    if tn:
        s = (d.year, name(tc, tn)); steps[int(pid)].add(s); by_step[s].add(int(pid))
cat = Counter(); bad = []
for it in json.loads((PACKS_OUT / "games" / "giramondo.json").read_text()):
    pid = int(it["answer"]["ids"][0][5:])
    st = []; rl = nt = None
    for c in it["clues"]:
        if c.startswith("Ruolo:"):
            m = re.match(r"Ruolo: (.+) · nazionalità: (.+)", c); rl, nt = m.group(1), m.group(2); continue
        for part in c.split("; "):
            y, club = part.split(" ", 1); st.append((int(y), club))
    errs = [f"tappa non trovata {s}" for s in st if s not in steps[pid]]
    if rl is not None and rl != role(pid): errs.append(f"ruolo {rl} vs {role(pid)}")
    if nt is not None and nt != nat(pid): errs.append(f"nazionalità {nt} vs {nat(pid)}")
    cands = set.intersection(*(by_step[s] for s in st)) - {pid} if st else set()
    cands = {o for o in cands if (rl is None or role(o) == rl) and (nt is None or nat(o) == nt)}
    if cands: errs.append("anche: " + ", ".join(P[o]["name"] for o in cands if o in P))
    if errs: cat["bad"] += 1; bad.append((it["answer"]["display"], errs[:3]))
    else: cat["ok"] += 1
print("giramondo", cat); [print(" ", b) for b in bad[:8]]

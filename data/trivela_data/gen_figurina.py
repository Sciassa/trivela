"""Indovina la Figurina (SPEC §4.16): a player card covered up; who is it?

One profile per player with a licensed photo (assets build) and a card (gen_cards). Five clues, each one fills a line of
the card while the photo sharpens (frames from 3x4 to 30x40 pixels, see asset_build.FRAMES):
1. role; 2. nationality (and its flag); 3. the season of the card (the best one in the dataset) and its numbers; 4. the club of that season;
5. year of birth. The name, the real photo and its credit come out only at the reveal.

v28 (SPEC §4.16): the four clues point at one man only. A card is left out when a team-mate who took the field for that
club in that league season could have the same clues: a role he played that season (or the one of his file), the same
nationality or none known, the same year of birth or none known (Boateng and Hummels, Bayern 2017/18).
"""

from __future__ import annotations

from .gen_cards import build, photos
from .gen_seasons import Seasons
from .tm_core import POS_IT, SRC_DATASET, TM, base, nat_it

LABELS = ("Ruolo", "Nazionalità", "Anno di nascita", "Squadra")


def generate(t: TM) -> dict[str, list[dict]]:
    ph = photos()
    s = Seasons(t)
    cards = build(t, [int(k) for k, v in ph.items() if len(v.get("frames", [])) == len(LABELS)], s)
    out = []
    for pid, rec in cards.items():
        c = rec["card"]
        dob = t.players[pid].get("dob")
        if not (c["nat"] and dob and c["photo"]):
            continue  # every clue must be there: a card with a gap would play with four
        if twin(t, s, pid, rec, c, dob.year):
            continue
        st = c["stats"]
        values = (c["role"], c["nat"], str(dob.year), f"{c['club']} ({c['competition']} {c['season']})")
        clues = [f"{k}: {v}" for k, v in zip(LABELS, values)]
        it = base(
            "figurina", pid, year=rec["season"], year_max=rec["last"], fame=t.fame(pid),
            entities=[t.pid(pid), f"comp:{rec['comp']}"], active=[rec["last"]],
            sources=[t.src_player(pid), SRC_DATASET,
                     {"family": "wikimedia", "label": c["credit"], "url": ph[str(pid)].get("page") or "https://commons.wikimedia.org"}],
            script=f"La figurina di {c['name']}: {c['role'].lower()}, {c['nat']}, nato nel {dob.year}. La sua stagione migliore nel "
                   f"dataset: {c['competition']} {c['season']} con il {c['club']}, {st['presenze']} presenze, {st['gol']} gol e "
                   f"{st['assist']} assist.")
        it.update({"clues": clues, "frames": ph[str(pid)]["frames"], "flag": c["flag"], "answer": t.answer(pid), "card": c})
        out.append(it)
    out.sort(key=lambda x: -x["fame"])
    return {"figurina": out}


def twin(t: TM, s: Seasons, pid: int, rec: dict, c: dict, year: int) -> bool:
    """A team-mate of that league season who could have the same four clues."""
    comp, season, club = rec["comp"], rec["season"], rec["club"]
    for m, by_club in s.apx[(comp, season)].items():
        if m == pid or club not in by_club:
            continue
        roles = {POS_IT.get(p) for p in s.role.get((comp, season, m), {})} | {POS_IT.get(t.players.get(m, {}).get("pos"))}
        nats = t.nats(m)
        dob = t.players.get(m, {}).get("dob")
        if (c["role"] in roles or roles <= {None}) and (not nats or nat_it(next(iter(nats))) == c["nat"]) and (dob is None or dob.year == year):
            return True
    return False

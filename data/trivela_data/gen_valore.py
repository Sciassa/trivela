"""Tiro Secco, family «valore» (SPEC §4.1, v16): which of these four clubs had the most valuable squad?

Only the last three seasons of the dataset, only Transfermarkt data. Definitions, written in every question:
- the squad of a club in a league season is every player with at least one league appearance for it that season
  (seasons whose appearance rows are complete only);
- the value of a player is his last Transfermarkt valuation on or before 1 January of the season (mid-season): that is
  his value on that day, however old; a player without any valuation by then counts zero (v28: the question says so);
  a club with more than one player in ten without a valuation is left out;
- the value of the squad is the sum.
The four options are clubs of the same league and season close to each other in that ranking (within eight places), each
one at least 8% below the previous: never the champion against three relegated clubs, never two values almost the same.
"""

from __future__ import annotations

import datetime as dt

from .gen_seasons import Seasons
from .tm_core import COMP_IT, L5, SRC_DATASET, TM, base, fee_label, opts4, season_label

LAST_SEASONS = 3
GAP = 1.08
MISSING_SHARE = 0.10


def generate(t: TM) -> dict[str, list[dict]]:
    s = Seasons(t)
    seasons = sorted({season for (comp, season), ok in s.ok.items() if comp in L5 and ok["apx"]})[-LAST_SEASONS:]
    out = []
    for season in seasons:
        ref = dt.date(season + 1, 1, 1)
        values = {int(pid): (int(v), d) for pid, v, d in t.q(
            """select player_id, arg_max(market_value_in_eur, date), max(date) from player_valuations
               where date <= ? and market_value_in_eur is not null group by 1""", ref)}
        for comp in L5:
            if not s.ok.get((comp, season), {}).get("apx"):
                continue
            squads: dict[int, list[int]] = {}
            for pid, by_club in s.apx[(comp, season)].items():
                for club in by_club:
                    squads.setdefault(club, []).append(pid)
            totals = {}
            for club, pids in squads.items():
                known = [values[p][0] for p in pids if p in values]
                if len(known) < (1 - MISSING_SHARE) * len(pids):
                    continue  # too many players without a recent valuation: the sum would be wrong
                totals[club] = sum(known)
            ranking = sorted(totals, key=lambda c: (-totals[c], c))
            where = f"{COMP_IT[comp]} {season_label(season)}"
            for i, top in enumerate(ranking):
                # walking down the ranking: the next club at least 8% below the last one taken, within the next eight places
                four = [top]
                for c in ranking[i + 1:i + 9]:
                    if len(four) < 4 and totals[four[-1]] >= GAP * totals[c]:
                        four.append(c)
                if len(four) < 4:
                    continue
                o = opts4(t.club(top), [t.club(c) for c in four[1:]], f"valore-{comp}-{season}-{top}")
                if not o:
                    continue
                listing = ", ".join(f"{t.club(c)} {fee_label(totals[c])}" for c in four)
                it = base("ts_valore_rosa", (comp, season, top), year=season, fame=min(100, 40 + max(t.club_weight(c) for c in four) // 20),
                          entities=[f"comp:{comp}", *(t.cid(c) for c in four)], sources=[SRC_DATASET],
                          script=f"Valore della rosa nella {where}: somma dei valori Transfermarkt al 1° gennaio {season + 1} (l'ultima "
                                 f"valutazione fino a quel giorno) dei giocatori scesi in campo in campionato; chi non aveva ancora una "
                                 f"valutazione conta zero. {listing}.")
                it.update({"question": f"{where}: quale di queste squadre aveva la rosa di maggior valore? (Valori Transfermarkt al "
                                       f"1° gennaio {season + 1} dei giocatori scesi in campo in campionato; senza valutazione = 0)",
                           "options": o[0], "correct": o[1], "archetype": 1, "tag": "valore"})
                out.append(it)
    return {"tiro_secco": out}

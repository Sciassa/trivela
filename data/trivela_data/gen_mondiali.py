"""Questions on the men's World Cups 1930–2002 (SPEC §0.16, M02), from data/static/wc_history.json (wc_history.py).

Every generator id starts with `wc_`: generate.py gives these questions an allowance of their own (HIST_CAPS), so they
never take the place of an approved question. What each fact means is kept apart, as the source keeps it:

- squad: called up for the tournament (every edition); it is never «played»;
- played, started, came on: only from 1970 (appearances); a line-up is eleven starters of one team in one match;
- goal: own goals are never the scorer's goals, kicks of a shoot-out are never goals;
- shirt number: only where the source has one (from 1954), for that tournament.

A person the file marks as ambiguous (two people with one name, no date of birth) is never an answer: a list or a
ranking that would need him is left out whole.
"""

from __future__ import annotations

import datetime as dt
import random
from collections import Counter, defaultdict

from . import wc_history
from .gen_lists import ASTA_RANGE, DECINA_RANGE
from .gen_matches import lineup_item
from .gen_players import CLASSIC, GROUP, ROLE_IT, maglia_kind
from .gen_testa import Testa
from .intl import SRC_WC
from .tm_core import COUNTRY_IT, MASC_NATIONS, TM, articled, base, date_it, opts4, ranking

# the names the country table of the dataset does not have (states that no longer exist, or absent from Transfermarkt)
HIST_IT = {"West Germany": "Germania Ovest", "East Germany": "Germania Est", "Soviet Union": "Unione Sovietica",
           "Yugoslavia": "Jugoslavia", "Czechoslovakia": "Cecoslovacchia", "Zaire": "Zaire", "Dutch East Indies": "Indie Orientali Olandesi",
           "Republic of Ireland": "Irlanda", "South Korea": "Corea del Sud", "China": "Cina", "Cuba": "Cuba", "El Salvador": "El Salvador",
           "Kuwait": "Kuwait", "United Arab Emirates": "Emirati Arabi Uniti", "Korea, Japan": "Corea del Sud e Giappone"}
MASC = MASC_NATIONS | {"Zaire", "Kuwait", "El Salvador"}
BIG = {"Italy", "Brazil", "West Germany", "Germany", "Argentina", "France", "England", "Netherlands", "Spain", "Uruguay"}
STAGE_IT = {"final": "finale", "semi-finals": "semifinale", "quarter-finals": "quarti di finale", "round of 16": "ottavi di finale",
            "third-place match": "finale per il terzo posto", "final round": "girone finale", "second group stage": "seconda fase a gironi",
            "group stage": "fase a gironi"}
KO = ("round of 16", "quarter-finals", "semi-finals", "third-place match", "final")
# the group rounds that decided the semi-finalists or the final (1974, 1978, 1982): La Formazione takes their games
# between two great teams (Italia-Brasile 1982), never a first-round group game (SPEC §0.16)
DECIDING_GROUPS = ("second group stage", "final round")
NOTABLE = 55


def it_name(team: str) -> str:
    return HIST_IT.get(team) or COUNTRY_IT.get(team) or team


def di(team: str) -> str:
    name = it_name(team)
    if name in MASC and name not in MASC_NATIONS:
        return "di El Salvador" if name == "El Salvador" else ("dello " if name[0] in "Zz" else "del ") + name
    return articled("di", name, True)


def con(team: str) -> str:
    name = it_name(team)
    if name in MASC and name not in MASC_NATIONS:
        return "con El Salvador" if name == "El Salvador" else ("con lo " if name[0] in "Zz" else "con il ") + name
    return articled("con", name, True)


class Mondiali:
    def __init__(self, t: TM | None = None, data: dict | None = None):
        d = self.d = data or wc_history.load()
        self.t = t
        self.people = d["people"]
        self.T = {x["id"]: x for x in d["tournaments"]}
        self.M = {m["id"]: m for m in d["matches"]}
        self.by_t = defaultdict(list)
        for m in d["matches"]:
            self.by_t[m["t"]].append(m)
        self.goals = defaultdict(list)          # match -> goals in order
        for g in sorted(d["goals"], key=lambda g: (g["m"], g["min"] or 0, g["plus"])):
            self.goals[g["m"]].append(g)
        # goals scored for one's own team: never own goals (they are in the file, credited to the other side)
        self.scored = Counter()                 # (tournament, team, person) -> goals
        for g in d["goals"]:
            if not g["own"]:
                self.scored[(self.M[g["m"]]["t"], g["team"], g["p"])] += 1
        self.apps = d["appearances"]
        self.played = Counter()                 # (tournament, team, person) -> matches played (from 1970)
        self.starts = Counter()
        for mid, sides in self.apps.items():
            for team, lu in sides.items():
                for p in lu:
                    self.played[(self.M[mid]["t"], team, p["p"])] += 1
                    self.starts[p["p"]] += p["start"]
        self.squads = d["squads"]
        self.ts: list[dict] = []
        self.sets: list[dict] = []
        self.dischetto: list[dict] = []
        self.testa: list[dict] = []
        self.set_keys: set[tuple] = set()
        self.rank_keys: set[tuple] = set()
        self._fame()

    # ---- people ---------------------------------------------------------------------------------------------------
    def _fame(self) -> None:
        """How well known a player of those cups is, from what he did there (no Transfermarkt profile to ask): goals,
        starts, tournaments, the great teams, a final, an award. Transfermarkt's own figure where he has one."""
        goals, tours, finals, awards = Counter(), Counter(), set(), set()
        big = set()
        for (t, team, p), n in self.scored.items():
            goals[p] += n
        for teams in self.squads.values():
            for team, sq in teams.items():
                for e in sq:
                    tours[e["p"]] += 1
                    if team in BIG:
                        big.add(e["p"])
        for m in self.d["matches"]:
            if m["stage"] == "final":
                for lu in self.apps.get(m["id"], {}).values():
                    finals |= {p["p"] for p in lu if p["start"]}
                finals |= {g["p"] for g in self.goals[m["id"]] if not g["own"]}
        for x in self.d["tournaments"]:
            awards |= {a["player"] for a in x["awards"]}
        self.fame = {}
        for pid in self.people:
            f = 30 + min(28, 4 * goals[pid]) + min(18, 2 * self.starts[pid]) + 3 * min(3, tours[pid])
            f += (10 if pid in big else 0) + (6 if pid in finals else 0) + (8 if pid in awards else 0)
            if self.t is not None and pid.startswith("tm:p:"):
                f = max(f, self.t.fame(int(pid.split(":")[2])))
            self.fame[pid] = min(95, f)

    def name(self, pid: str) -> str:
        if self.t is not None and pid.startswith("tm:p:"):
            return self.t.pname(int(pid.split(":")[2]))
        return self.people[pid]["name"]

    def sure(self, pids) -> bool:
        """Every one of these people can be an answer: none is marked ambiguous."""
        return all(not self.people[p].get("amb") for p in pids)

    def sure_in_lineup(self, pids) -> bool:
        """In a line-up the place on the pitch names the player: a namesake of another epoch (`homonym`, with his own
        source id and date of birth) is a sure answer there. Never a person without a date of birth, never a shared id."""
        return all(set(self.people[p].get("amb", ())) <= {"homonym"} for p in pids)

    def team_id(self, team: str) -> str:
        return "x:t:" + "".join(c if c.isalnum() else "-" for c in team.lower())

    def ents(self, year_tid: str, *extra: str) -> list[str]:
        return ["comp:FIWC", *extra]

    def ed(self, tid: str) -> str:
        return f"Mondiali {self.T[tid]['year']}"

    def score(self, m: dict) -> str:
        s = f"{it_name(m['home'])}-{it_name(m['away'])} {m['hs']}-{m['as']}"
        if m["pens"]:
            win = m["home"] if m["pens"][0] > m["pens"][1] else m["away"]
            s += f" ({it_name(win)} ai rigori)"
        elif m["et"]:
            s += " dopo i supplementari"
        return s

    def ctx(self, m: dict) -> str:
        # «Mondiale 1982, semifinale»: the label of a match, as for the World Cups from 2006
        return f"Mondiale {self.T[m['t']]['year']}, {STAGE_IT.get(m['stage'], m['stage'])}"

    def ask(self, gen: str, key, year: int, question: str, correct: str, wrong: list[str], *, fame: int, script: str, entities: list[str],
            head: int | None = 6) -> None:
        o = opts4(correct, [w for w in dict.fromkeys(wrong) if w != correct], f"{gen}-{key}", head)
        if not o:
            return
        it = base(gen, key, year=year, fame=fame, entities=entities, sources=[SRC_WC], script=script)
        it.update({"question": question, "options": o[0], "correct": o[1], "archetype": 2, "tag": "nazionali"})
        self.ts.append(it)

    def final_of(self, tid: str) -> dict | None:
        return next((m for m in self.by_t[tid] if m["stage"] == "final"), None)

    # ---- Tiro Secco -----------------------------------------------------------------------------------------------
    def tournaments(self) -> None:
        hosts = [(x["year"], x["host"]) for x in self.d["tournaments"]]
        winners = sorted({x["winner"] for x in self.d["tournaments"]})
        for x in self.d["tournaments"]:
            tid, y = x["id"], x["year"]
            top = x["standings"][:4]
            if x["winner"] != top[0]:
                continue                                    # the two tables of the source must agree
            others = [it_name(n) for n in top[1:]] + [it_name(w) for w in winners if w not in top]
            self.ask("wc_vincitore", tid, y, f"Quale nazionale ha vinto i Mondiali del {y}?", it_name(x["winner"]), others, fame=88, head=5,
                     script=f"Mondiali {y}: prima {it_name(top[0])}, seconda {it_name(top[1])}, terza {it_name(top[2])}.",
                     entities=self.ents(tid, self.team_id(x["winner"])))
            f = self.final_of(tid)
            if f:
                loser = f["away"] if x["winner"] == f["home"] else f["home"]
                self.ask("wc_finalista", tid, y, f"Quale nazionale ha perso la finale dei Mondiali del {y}?", it_name(loser),
                         [it_name(n) for n in top[2:]] + [it_name(w) for w in winners if w not in (loser, x["winner"])], fame=80, head=5,
                         script=f"Finale dei Mondiali {y}: {self.score(f)}.", entities=self.ents(tid, self.team_id(loser)))
            near = [it_name(h) for yy, h in sorted(hosts, key=lambda h: abs(h[0] - y)) if h != x["host"]]
            self.ask("wc_sede", tid, y, f"Quale Paese ha ospitato i Mondiali del {y}?", it_name(x["host"]), near, fame=78, head=5,
                     script=f"I Mondiali del {y} si giocarono in {it_name(x['host'])}; vinse {it_name(x['winner'])}.",
                     entities=self.ents(tid, self.team_id(x["host"])))
            # the manager of the champions, against the managers of the other three of the top four
            ms = x["managers"]
            if len(ms.get(x["winner"], [])) == 1 and all(len(ms.get(n, [])) == 1 for n in top[1:]):
                self.ask("wc_ct", tid, y, f"Chi era il commissario tecnico {di(x['winner'])} campione del mondo nel {y}?",
                         ms[x["winner"]][0], [ms[n][0] for n in top[1:]] + [xx["managers"][xx["winner"]][0] for xx in
                                                                         sorted(self.d["tournaments"], key=lambda xx: (abs(xx["year"] - y), xx["year"]))
                                                                         if xx["id"] != tid and len(xx["managers"].get(xx["winner"], [])) == 1],
                         fame=74, head=5, script=f"Mondiali {y}: {it_name(x['winner'])} campione con {ms[x['winner']][0]} in panchina.",
                         entities=self.ents(tid, self.team_id(x["winner"])))
            for a in x["awards"]:
                # the Golden Boot is the top scorer, already asked by wc_capocannoniere: one question per fact
                if a["award"] != "Golden Ball" or a["shared"] or not self.sure([a["player"]]):
                    continue
                pool = [p for p in self.edition_players(tid) if p != a["player"] and self.sure([p])]
                pool = sorted(pool, key=lambda p: (-self.fame[p], p))
                what = "il Pallone d'oro del torneo (miglior giocatore)"
                self.ask("wc_premio", (tid, a["award"]), y, f"Chi ha vinto {what} ai Mondiali del {y}?", self.name(a["player"]),
                         [self.name(p) for p in pool], fame=max(70, self.fame[a["player"]]), head=6,
                         script=f"Mondiali {y}: {what} a {self.name(a['player'])} ({it_name(a['team'])}).",
                         entities=self.ents(tid, a["player"]))

    def edition_players(self, tid: str) -> list[str]:
        return sorted({e["p"] for sq in self.squads[tid].values() for e in sq})

    def finals(self) -> None:
        """Who scored in a final: against players who were on the pitch (from 1970) or in the two squads and did not.
        Own goals are no one's goal here; a final decided on penalties has its kickers kept out of the wrong options."""
        for tid in self.T:
            f = self.final_of(tid)
            if not f:
                continue
            y = self.T[tid]["year"]
            gs = [g for g in self.goals[f["id"]] if not g["own"]]
            scorers = list(dict.fromkeys(g["p"] for g in gs))
            kickers = {k["p"] for k in self.d["shootout"] if k["m"] == f["id"]}
            if f["id"] in self.apps:
                pool = {p["p"] for lu in self.apps[f["id"]].values() for p in lu}
            else:
                pool = {e["p"] for team in (f["home"], f["away"]) for e in self.squads[tid].get(team, [])}
            pool = [p for p in pool if p not in scorers and p not in kickers and self.sure([p])]
            line = ", ".join(f"{self.name(g['p'])} {g['min']}'" + (" (rig.)" if g["pen"] else "") for g in gs)
            for p in sorted(scorers, key=lambda p: (-self.fame[p], p))[:2]:
                if not self.sure([p]):
                    continue
                wrong = sorted(pool, key=lambda q: (abs(self.fame[q] - self.fame[p]), q))
                self.ask("wc_finale_gol", (tid, p), y, f"Chi ha segnato nella finale dei Mondiali del {y}, {it_name(f['home'])}-{it_name(f['away'])}?",
                         self.name(p), [self.name(q) for q in wrong], fame=max(72, self.fame[p]), head=6,
                         script=f"{self.score(f)}: {line}.", entities=self.ents(tid, self.team_id(f["home"]), self.team_id(f["away"]), p))

    def top_scorers(self) -> None:
        for tid, x in self.T.items():
            y = x["year"]
            tot = Counter()
            for (t, team, p), n in self.scored.items():
                if t == tid:
                    tot[p] += n
            rk = tot.most_common()
            if len(rk) < 4 or rk[0][1] == rk[1][1] or not self.sure([rk[0][0]]):
                continue                                    # a shared first place is not one answer
            best, n = rk[0]
            wrong = [p for p, k in rk[1:] if self.sure([p])][:8]
            self.ask("wc_capocannoniere", tid, y, f"Chi è stato il miglior marcatore dei Mondiali del {y}?", self.name(best),
                     [self.name(p) for p in wrong], fame=max(75, self.fame[best]), head=5,
                     script=f"Mondiali {y}: {self.name(best)} {n} gol; poi " + ", ".join(f"{self.name(p)} {k}" for p, k in rk[1:4]) + ".",
                     entities=self.ents(tid, best))

    def starters(self) -> None:
        """Who started the final (from 1970): against team-mates of the squad who did not start it."""
        for tid in self.T:
            f = self.final_of(tid)
            if not f or f["id"] not in self.apps:
                continue
            y = self.T[tid]["year"]
            for team in (f["home"], f["away"]):
                lu = self.apps[f["id"]].get(team, [])
                xi = [p["p"] for p in lu if p["start"]]
                if len(xi) != 11 or team not in BIG:
                    continue
                bench = [e["p"] for e in self.squads[tid][team] if e["p"] not in xi and self.sure([e["p"]])]
                ranked = sorted(xi, key=lambda p: (-self.fame[p], p))[:2]
                for p in ranked:
                    if not self.sure([p]):
                        continue
                    wrong = sorted(bench, key=lambda q: (abs(self.fame[q] - self.fame[p]), q))
                    self.ask("wc_titolare_finale", (tid, team, p), y,
                             f"Quale di questi giocatori era titolare {di(team)} nella finale dei Mondiali del {y}?", self.name(p),
                             [self.name(q) for q in wrong], fame=max(70, self.fame[p]), head=5,
                             script=f"Titolari {di(team)} nella finale dei Mondiali {y}: " + ", ".join(self.name(q) for q in xi) + ".",
                             entities=self.ents(tid, self.team_id(team), p))

    # ---- lists (L'Asta, La Decina) and rankings (Dal Dischetto) -----------------------------------------------------
    def add_set(self, gen: str, key, title: str, description: str, pids: list[str], years: tuple[int, int], fame: int = 76) -> None:
        pids = sorted(set(pids))
        if not ASTA_RANGE[0] <= len(pids) <= ASTA_RANGE[1] or not self.sure(pids):
            return
        if tuple(pids) in self.set_keys:
            return                                          # the same answers under another title: one question
        mem = sorted(({"id": p, "name": self.name(p)} for p in pids), key=lambda x: x["name"])
        if len({m["name"] for m in mem}) != len(mem):
            return                                          # two members with one name: the list could not be checked
        it = base(gen, key, year=years[0], year_max=years[1], fame=fame, entities=["comp:FIWC", *pids], sources=[SRC_WC],
                  script=f"{len(mem)} risposte valide: {', '.join(m['name'] for m in mem)}.")
        it.update({"title": title, "description": description, "members": mem})
        self.set_keys.add(tuple(pids))
        self.sets.append(it)

    def lists(self) -> None:
        for tid, x in self.T.items():
            y = x["year"]
            f = self.final_of(tid)
            # the eleven who started the final and the semi-finals of the great teams (from 1970)
            for m in sorted(self.by_t[tid], key=lambda m: (m["stage"] != "final", m["id"])):
                if m["stage"] not in ("final", "semi-finals") or m["id"] not in self.apps:
                    continue
                for team in (m["home"], m["away"]):
                    xi = [p["p"] for p in self.apps[m["id"]].get(team, []) if p["start"]]
                    if len(xi) == 11 and team in BIG:
                        rnd = "nella finale" if m["stage"] == "final" else "in semifinale"
                        self.add_set("wc_set_titolari", (m["id"], team), f"I titolari {di(team)} {rnd} dei Mondiali {y}",
                                     f"Gli undici che partirono dall'inizio in {self.score(m)} ({self.ctx(m)}).", xi, (y, y), fame=82)
            # the squad of the champions: called up, whether they played or not
            sq = [e["p"] for e in self.squads[tid].get(x["winner"], [])] if y >= 1958 else []
            self.add_set("wc_set_rosa_campioni", tid, f"I convocati {di(x['winner'])} campione del mondo nel {y}",
                         f"Tutti i giocatori nella rosa {di(x['winner'])} ai Mondiali {y}, anche chi non è mai sceso in campo.", sq, (y, y), fame=80)
            if f:
                loser = f["away"] if x["winner"] == f["home"] else f["home"]
                if loser in BIG and y >= 1970:
                    self.add_set("wc_set_rosa_finalista", tid, f"I convocati {di(loser)} finalista ai Mondiali {y}",
                                 f"Tutti i giocatori nella rosa {di(loser)} ai Mondiali {y}, anche chi non è mai sceso in campo.",
                                 [e["p"] for e in self.squads[tid].get(loser, [])], (y, y), fame=74)
            # every scorer of one edition for a team is rarely eight people: the scorers of the edition's top teams
            sc = sorted({p for (t, team, p), n in self.scored.items() if t == tid and team in x["standings"][:2]}) if y >= 1954 else []
            self.add_set("wc_set_marcatori_finaliste", tid, f"I marcatori delle due finaliste ai Mondiali {y}",
                         f"Chi ha segnato almeno un gol per {it_name(x['standings'][0])} o {it_name(x['standings'][1])} ai Mondiali {y}; "
                         "autogol e rigori della serie finale esclusi.", sc, (y, y), fame=74)
        # the scorers of a great team over a span of editions
        for a, b in ((1970, 2002), (1982, 2002)):
            span = [tid for tid, x in self.T.items() if a <= x["year"] <= b]
            teams = Counter(team for (t, team, p) in self.scored if t in span)
            for team in sorted(teams):
                if team not in BIG:
                    continue
                sc = sorted({p for (t, tm, p) in self.scored if t in span and tm == team})
                ys = sorted(self.T[t]["year"] for t in span if any(tt == t and tm == team for (tt, tm, p) in self.scored))
                if len(ys) < 2:
                    continue
                self.add_set("wc_set_marcatori", (team, a, b), f"Marcatori {di(team)}: Mondiali {ys[0]}–{ys[-1]}",
                             f"Ogni giocatore che ha segnato almeno un gol con la maglia {di(team)} ai Mondiali dal {ys[0]} al {ys[-1]}; "
                             "autogol e rigori della serie finale esclusi.", sc, (ys[0], ys[-1]), fame=78)

    def add_rank(self, gen: str, key, title: str, definition: str, unit: str, values: dict[str, int], years: tuple[int, int],
                 min10: int = 2) -> None:
        rk = ranking([(p, self.name(p), v, None) for p, v in values.items()], max_ties=6)
        if not rk or not self.sure([r["id"] for r in rk]) or len({r["name"] for r in rk}) != len(rk):
            return
        tenth = [r for r in rk if r["rank"] == 10]
        if not tenth or tenth[0]["value"] < min10:
            return
        same = tuple((r["id"], r["value"]) for r in rk)
        if same in self.rank_keys:
            return                                          # two spans of years with the same ranking: one question
        self.rank_keys.add(same)
        top3 = ", ".join(f"{r['name']} ({int(r['value'])})" for r in rk[:3])
        it = base(gen, key, year=years[0], year_max=years[1], fame=76, entities=["comp:FIWC", *(r["id"] for r in rk)], sources=[SRC_WC],
                  script=f"{title}: sul podio {top3}.")
        it.update({"title": title, "definition": definition, "unit": unit, "ranking": rk, "snapshot": f"{years[1]}-12-31",
                   "hint": f"Il 1° ha {int(rk[0]['value'])} {unit}, il 10° ne ha {int(tenth[0]['value'])}."})
        self.dischetto.append(it)

    def rankings(self) -> None:
        for a, b in ((1930, 2002), (1930, 1966), (1970, 2002), (1982, 2002), (1990, 2002)):
            span = {tid for tid, x in self.T.items() if a <= x["year"] <= b}
            tot = Counter()
            for (t, team, p), n in self.scored.items():
                if t in span:
                    tot[p] += n
            self.add_rank("wc_dis_marcatori", (a, b), f"I 10 migliori marcatori: Mondiali {a}–{b}",
                          f"Mondiali {a}–{b}, fasi finali · autogol e rigori della serie finale esclusi", "gol", dict(tot), (a, b), min10=3)
            if a >= 1970:
                apps = Counter()
                for (t, team, p), n in self.played.items():
                    if t in span:
                        apps[p] += n
                self.add_rank("wc_dis_presenze", (a, b), f"I 10 giocatori con più presenze: Mondiali {a}–{b}",
                              f"Partite giocate (da titolare o subentrato) ai Mondiali {a}–{b}, fasi finali", "presenze", dict(apps), (a, b), min10=8)
            for team in sorted(BIG):
                tt, ys = Counter(), set()
                for (t, tm, p), n in self.scored.items():
                    if t in span and tm == team:
                        tt[p] += n
                        ys.add(self.T[t]["year"])
                if len(ys) < 3:
                    continue
                y0, y1 = min(ys), max(ys)
                self.add_rank("wc_dis_marcatori_naz", (team, a, b), f"I 10 migliori marcatori {di(team)}: Mondiali {y0}–{y1}",
                              f"Gol con la maglia {di(team)} ai Mondiali {y0}–{y1} · autogol e rigori della serie finale esclusi", "gol",
                              dict(tt), (y0, y1), min10=2)

    # ---- Testa a Testa ----------------------------------------------------------------------------------------------
    def chains(self) -> None:
        """Higher or lower on World Cup goals, among the best known scorers; chains of nine with no two equal neighbours."""
        tot = Counter()
        for (t, team, p), n in self.scored.items():
            tot[p] += n
        pool = sorted((p for p, n in tot.items() if n >= 2 and self.fame[p] >= 58 and self.sure([p])), key=lambda p: (-self.fame[p], p))
        names = Counter(self.name(p) for p in pool)
        pool = [p for p in pool if names[self.name(p)] == 1]
        r = random.Random("wc-testa-gol")
        used: Counter = Counter()
        seen = set()
        for _ in range(4000):
            if len(self.testa) >= 40:
                break
            free = [p for p in pool if used[p] < 6]
            if len(free) < 27:
                break
            ch, dirs = [r.choice(free)], []
            for step in range(8):
                # the gaps of the game (gen_testa.STEPS): wide at first, closer and closer; never three steps one way
                nxt = [p for p in free if p not in ch and Testa.gap_ok("rel", step, tot[ch[-1]], tot[p])
                       and not (len(dirs) >= 2 and dirs[-1] == dirs[-2] == (tot[p] > tot[ch[-1]]))]
                if not nxt:
                    break
                ch.append(r.choice(nxt))
                dirs.append(tot[ch[-1]] > tot[ch[-2]])
            if len(ch) != 9 or tuple(ch) in seen:
                continue
            ups = dirs
            if all(ups) or not any(ups):
                continue
            seen.add(tuple(ch))
            used.update(ch)
            chain = [{"id": p, "name": self.name(p), "value": tot[p], "label": f"{tot[p]} gol"} for p in ch]
            title = "Gol ai Mondiali (1930–2002)"
            it = base("wc_testa_gol", tuple(ch), year=1930, year_max=2002, fame=round(sum(self.fame[p] for p in ch) / 9),
                      entities=["comp:FIWC", *ch], sources=[SRC_WC], script=f"{title}: " + " · ".join(f"{c['name']} {c['label']}" for c in chain) + ".")
            it.update({"title": title, "definition": "Gol nelle fasi finali dei Mondiali dal 1930 al 2002; autogol e rigori della serie finale esclusi.",
                       "unit": "gol", "chain": chain})
            self.testa.append(it)

    # ---- La Formazione ------------------------------------------------------------------------------------------------
    def formazione(self) -> tuple[list[dict], list[dict]]:
        """The starting elevens of the knockout games from 1970 (the first edition with appearances), and of the games
        between two great teams in the group rounds that decided the semi-finals (DECIDING_GROUPS): exactly eleven
        starters a side, each a sure identity. The shape is not stated: the source gives a generic role, not a system
        of play (docs/data-pipeline/reports/formazione-moduli.md), so `formation` stays empty."""
        out, left = [], []
        for m in self.d["matches"]:
            if m["id"] not in self.apps or not (m["stage"] in KO or (m["stage"] in DECIDING_GROUPS and {m["home"], m["away"]} <= BIG)):
                continue
            y = self.T[m["t"]]["year"]
            teams, why = [], None
            for team in (m["home"], m["away"]):
                lu = [p for p in self.apps[m["id"]].get(team, []) if p["start"]]
                if len(lu) != 11 or len({p["p"] for p in lu}) != 11:
                    why = "not eleven distinct starters"
                elif not self.sure_in_lineup([p["p"] for p in lu]):
                    why = "an ambiguous identity among the starters"
                elif len({self.name(p["p"]) for p in lu}) != 11:
                    why = "two starters with one name"
                pl = [{"id": p["p"], "name": self.name(p["p"]), "num": p["num"], "pos": p["pos"], "fame": self.fame[p["p"]],
                       "notable": self.fame[p["p"]] >= NOTABLE} for p in lu]
                teams.append((self.team_id(team), it_name(team), "", pl))
            big = {m["home"], m["away"]} <= BIG
            if why is None and not big and m["stage"] not in ("final", "semi-finals"):
                why = "not a game between great teams"
            if why is None:
                d = dt.date.fromisoformat(m["date"])
                it = lineup_item("wc_formazione", m["id"], teams, variant=0, seed=m["id"], year=y, fame=90 if big else 78,
                                 entities=["comp:FIWC", teams[0][0], teams[1][0]], sources=[SRC_WC], title=self.score(m), date=date_it(d),
                                 competition=self.ctx(m), script=f"Le formazioni titolari di {self.score(m)} ({self.ctx(m)}, {date_it(d)}).")
                if it:
                    out.append(it)
                    continue
                why = "the two elevens are not balanced, or too few known players"
            left.append({"match": m["id"], "year": y, "game": f"{m['home']}-{m['away']}", "stage": m["stage"], "why": why})
        return out, left

    # ---- La Maglia ----------------------------------------------------------------------------------------------------
    def maglia(self) -> list[dict]:
        """The shirt number of a well-known player at one World Cup, from the squad list of that edition (from 1954: the
        source has no numbers before). A missing number is never a number."""
        out = []
        for tid, teams in self.squads.items():
            y = self.T[tid]["year"]
            for team, sq in teams.items():
                for e in sq:
                    p, num = e["p"], e["num"]
                    group = GROUP.get(e["pos"])
                    if not num or not group or self.fame[p] < 70 or not self.sure([p]):
                        continue
                    kind = maglia_kind(num, group)
                    if kind is None or (num in CLASSIC and group in CLASSIC[num] and num not in (10, 7)):
                        continue
                    name = self.name(p)
                    gen = {"anomala": "wc_maglia_anomala", "pesante": "wc_maglia_pesante"}.get(kind, "wc_maglia_numero")
                    it = base(gen, (tid, team, p), year=y, fame=self.fame[p], entities=["comp:FIWC", self.team_id(team), p], sources=[SRC_WC],
                              script=f"Ai Mondiali {y} {name} ({ROLE_IT[group]}) aveva il numero {num} nella rosa {di(team)}.")
                    it.update({"player": name, "team": it_name(team), "season": f"Mondiali {y}",
                               "question": f"Che numero di maglia aveva {name} {con(team)} ai Mondiali {y}?",
                               "answer": {"kind": "number", "value": num, "display": str(num)}, "role": group})
                    out.append(it)
        # the same player with the same number at several World Cups is one question: the first one
        best: dict[tuple, dict] = {}
        for it in sorted(out, key=lambda x: (x["yearMin"], x["id"])):
            # one person (Matthäus: 10 for West Germany in 1990 and for Germany in 1994), one number
            best.setdefault((next(e for e in it["entities"] if e.startswith(("tm:p:", "x:p:"))), it["answer"]["value"]), it)
        return sorted(best.values(), key=lambda x: (-x["fame"], x["id"]))

    def run(self) -> dict[str, list[dict]]:
        for fn in (self.tournaments, self.finals, self.top_scorers, self.starters, self.lists, self.rankings, self.chains):
            fn()
        formazione, self.left_out = self.formazione()
        decina = [dict(it, id=it["id"] + "d") for it in self.sets if DECINA_RANGE[0] <= len(it["members"]) <= DECINA_RANGE[1]]
        return {"tiro_secco": self.ts, "dischetto": self.dischetto, "decina": decina, "asta": self.sets, "testa_a_testa": self.testa,
                "formazione": formazione, "maglia": self.maglia()}


def generate(t: TM) -> dict[str, list[dict]]:
    return Mondiali(t).run()


if __name__ == "__main__":
    import json
    import sys

    g = Mondiali(TM() if "--tm" in sys.argv else None)
    out = g.run()
    for game, items in out.items():
        print(game, len(items), Counter(it["generator"] for it in items).most_common())
    print("formazioni escluse:", Counter(x["why"] for x in g.left_out).most_common())
    if "-v" in sys.argv:
        for game, items in out.items():
            for it in items[:: max(1, len(items) // 4)][:4]:
                print(game, json.dumps({k: it[k] for k in ("question", "options", "correct", "title", "script") if k in it}, ensure_ascii=False)[:420])

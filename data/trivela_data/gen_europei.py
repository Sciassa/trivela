"""Questions on the men's European Championships 1960–2004 (M04), from data/static/euro_history.json (euro_history.py).

Every generator id starts with `eu_`. The file holds results, scorers, own goals, penalties, shoot-outs and rounds, so:

- there are no line-ups, squads, appearances, shirt numbers or managers, and no question about them;
- an own goal is never the scorer's goal, a kick of a shoot-out is never a goal;
- a team has the name of its day: West Germany is not Germany, the Soviet Union and the CIS are not Russia, and the two
  Yugoslavias (until 1992; the Federal Republic in 2000) are never counted together;
- a wrong option is always a player the source knows as a scorer for one of the teams in question (in another match, or
  in the qualifiers of that edition); who may have taken a kick in the shoot-out of the match is never one;
- a match whose two sources disagree on the scorers feeds no question on them; where only a detail differs (a minute),
  the detail is not shown;
- one fact is one question, and nobody marked `amb` is ever an answer.

No chain for Testa a Testa: with 1–9 goals a player, the last comparison of a chain (10–15% apart) exists only between
Kluivert and Shearer (6 and 7), so every chain would end with the same two names (`possible_last_steps`).
"""

from __future__ import annotations

import datetime as dt
from collections import Counter, defaultdict

from . import euro_history, gen_mondiali
from .euro_history import _same_name
from .gen_lists import ASTA_RANGE, DECINA_RANGE
from .gen_testa import STEPS, Testa
from .tm_core import COUNTRY_IT, MASC_NATIONS, PLURALS, TM, articled, base, date_it, opts4, ranking

SRC_IR = {"family": "international_results", "label": "International football results (martj42, CC0)",
          "url": "https://github.com/martj42/international_results"}
SRC_OF = {"family": "openfootball", "label": "openfootball/euro (turni, supplementari e rigori, CC0)",
          "url": "https://github.com/openfootball/euro"}
NAMES_IT = {**COUNTRY_IT, **gen_mondiali.HIST_IT, "FR Yugoslavia": "Jugoslavia", "CIS": "CSI", "Latvia": "Lettonia"}
BIG = {"Italy", "West Germany", "Germany", "France", "England", "Netherlands", "Spain", "Portugal"}
ROUND_IT = {"final": "finale", "semi-finals": "semifinale", "quarter-finals": "quarti di finale", "third-place match": "finale per il terzo posto"}
MIN_FAME = 55           # who can be the subject of a question (gen_mondiali.NOTABLE)
SAME_LIST = 0.75        # two lists of one kind that share more than this (Jaccard) are one question
# players everybody calls by a name that is not the surname the source gives («Amancio», «Alfonso», «Brylle»). The file
# has no alias for them, so the name on their shirt would be judged wrong: they are never a member of a list that is
# answered in writing, and a list that would need one is left out whole (in the Tiro Secco the options are written out)
OTHER_NAME = {"Amancio Amaro", "Marcelino Martínez", "Daniel Ruiz", "Alfonso Pérez", "Domingos Paciência", "Kenneth Brylle Larsen",
              "João Vieira Pinto"}


def it_name(team: str) -> str:
    return NAMES_IT[team]


def di(team: str) -> str:
    return articled("di", it_name(team), True)


def il(team: str) -> str:
    return articled("il", it_name(team), True)


def verb(team: str, aux: str, participle: str) -> str:
    """«è arrivata», «è arrivato il Portogallo», «sono arrivati i Paesi Bassi»: the verb agrees with the name."""
    name = it_name(team)
    if name in PLURALS:
        return f"{'sono' if aux == 'è' else aux} {participle}i"
    return f"{aux} {participle}{'o' if name in MASC_NATIONS else 'a'}"


class Europei:
    def __init__(self, t: TM | None = None, data: dict | None = None, wc=None):
        d = self.d = data or euro_history.load()
        self.t = t
        self.people = d["people"]
        self.eds = {e["year"]: e for e in d["editions"]}
        self.M = {m["id"]: m for m in d["matches"]}
        self.by_y = defaultdict(list)
        for m in d["matches"]:
            self.by_y[m["year"]].append(m)
        self.goals = defaultdict(list)
        for g in d["goals"]:
            self.goals[g["m"]].append(g)
        self.scored = Counter()                             # (year, team, person) -> goals; never an own goal
        self.in_match = defaultdict(Counter)                # (year, team, person) -> match -> goals
        for g in d["goals"]:
            if not g["own"]:
                k = (self.M[g["m"]]["year"], g["team"], g["p"])
                self.scored[k] += 1
                self.in_match[k][g["m"]] += 1
        self.wc = wc or gen_mondiali.Mondiali(t)
        self._fame()
        self.ts: list[dict] = []
        self.sets: list[dict] = []
        self.dischetto: list[dict] = []
        self.set_keys: set[tuple] = set()
        self.kinds: dict[str, list[set]] = defaultdict(list)
        self.rank_keys: set[tuple] = set()
        self.asked: set[tuple] = set()                      # (person, match): already the answer of «who scored in …»

    # ---- people, teams, matches --------------------------------------------------------------------------------------
    def _fame(self) -> None:
        """How well known a scorer is, from what he did there; the World Cups' figure (gen_mondiali) or Transfermarkt's
        when the same person has a higher one."""
        goals, big, final = Counter(), set(), set()
        for (_, team, p), n in self.scored.items():
            goals[p] += n
            if team in BIG:
                big.add(p)
        for m in self.d["matches"]:
            if m["stage"] == "final":
                final |= {g["p"] for g in self.goals[m["id"]] if not g["own"]}
        self.fame = {}
        for pid in self.people:
            f = 38 + min(32, 7 * goals[pid]) + (8 if pid in big else 0) + (8 if pid in final else 0)
            f = max(f, self.wc.fame.get(pid, 0))
            if self.t is not None and pid.startswith("tm:p:"):
                f = max(f, self.t.fame(int(pid.split(":")[2])))
            self.fame[pid] = min(95, f)

    def name(self, pid: str) -> str:
        if self.t is not None and pid.startswith("tm:p:"):
            return self.t.pname(int(pid.split(":")[2]))
        return self.people[pid]["name"]

    def sure(self, pids) -> bool:
        return all(not self.people[p].get("amb") for p in pids)

    def team_id(self, team: str) -> str:
        return "x:t:" + "".join(c if c.isalnum() else "-" for c in team.lower())

    def ents(self, *extra: str) -> list[str]:
        return ["comp:EURO", *extra]

    def game(self, m: dict) -> str:
        return f"{it_name(m['home'])}-{it_name(m['away'])}"

    def score(self, m: dict) -> str:
        s = f"{self.game(m)} {m['hs']}-{m['as']}"
        if m["pens"]:
            return s + f" ({it_name(m['winner'])} ai rigori)"
        if m["toss"]:
            return s + f" dopo i supplementari ({it_name(m['winner'])} per sorteggio)"
        return s + (" dopo i supplementari" if m["et"] else "")

    def round_it(self, m: dict) -> str:
        if m["stage"] == "group stage":
            return f"girone {m['group']}"
        return "ripetizione della finale" if m["replay"] else ROUND_IT[m["stage"]]

    def of_round(self, m: dict) -> str:
        """«la semifinale degli Europei del 1988», «il girone 1 degli Europei del 1988»: the label of a match."""
        return f"{self.round_it(m)} degli Europei del {m['year']}"

    def when(self, m: dict) -> str:
        return date_it(dt.date.fromisoformat(m["date"]))

    def scorers_known(self, m: dict) -> bool:
        """Both controls agree on who scored (or one of them does not list this match and the edition's tally agrees)."""
        return m["check"]["goals"] != "conflict"

    def line(self, m: dict) -> str:
        """The scorers of a match; the minutes only where the two sources agree on them."""
        full = m["check"]["goals"] in ("ok", "tally")
        out = []
        for g in self.goals[m["id"]]:
            out.append(self.name(g["p"]) + (f" {g['min']}'" if full else "") + (" (rig.)" if g["pen"] else "") + (" (aut.)" if g["own"] else ""))
        return ", ".join(out)

    def ask(self, gen: str, key, year: int, question: str, correct: str, wrong: list[str], *, fame: int, script: str, entities: list[str],
            head: int | None = 6) -> bool:
        o = opts4(correct, [w for w in dict.fromkeys(wrong) if w != correct], f"{gen}-{key}", head)
        if not o:
            return False
        it = base(gen, key, year=year, fame=fame, entities=entities, sources=[SRC_IR, SRC_OF], script=script)
        it.update({"question": question, "options": o[0], "correct": o[1], "archetype": 2, "tag": "nazionali"})
        self.ts.append(it)
        return True

    # ---- Tiro Secco: the editions ------------------------------------------------------------------------------------
    def finals_of(self, y: int) -> list[dict]:
        return [m for m in self.by_y[y] if m["stage"] == "final"]

    def by_goals(self, y: int, teams) -> list[str]:
        """Teams of an edition, the ones that went furthest first: the near misses of «who won»."""
        ko = Counter(x for m in self.by_y[y] if m["stage"] != "group stage" for x in (m["home"], m["away"]))
        gf = Counter()
        for (yy, team, _), n in self.scored.items():
            if yy == y:
                gf[team] += n
        return sorted(teams, key=lambda x: (-ko[x], x not in BIG, -gf[x], x))

    def editions(self) -> None:
        for y, e in self.eds.items():
            final = self.finals_of(y)[-1]
            rest = self.by_goals(y, set(e["teams"]) - {e["winner"]})
            tail = f"Finale degli Europei {y}: {self.score(final)} ({self.when(final)})."
            if final["replay"]:
                first = self.finals_of(y)[0]
                tail = f"Finale degli Europei {y}: {self.score(first)}, poi {self.score(final)} nella ripetizione ({self.when(final)})."
            self.ask("eu_vincitore", y, y, f"Quale nazionale ha vinto gli Europei del {y}?", it_name(e["winner"]), [it_name(x) for x in rest],
                     fame=88, head=5, script=tail, entities=self.ents(self.team_id(e["winner"])))
            self.ask("eu_finalista", y, y, f"Quale nazionale ha perso la finale degli Europei del {y}?", it_name(e["runner_up"]),
                     [it_name(x) for x in self.by_goals(y, set(e["teams"]) - {e["winner"], e["runner_up"]})]
                     # four teams only until 1976: with the loser of the final there are three, the champion of before is the fourth
                     + [it_name(self.eds[z]["winner"]) for z in sorted(self.eds, key=lambda z: (abs(z - y), z))
                        if self.eds[z]["winner"] not in (e["winner"], e["runner_up"])],
                     fame=80, head=5, script=tail, entities=self.ents(self.team_id(e["runner_up"])))
            if len(e["hosts"]) == 1:
                h = e["hosts"][0]
                near = [x["hosts"][0] for x in sorted(self.eds.values(), key=lambda x: (abs(x["year"] - y), x["year"])) if len(x["hosts"]) == 1]
                if y >= 1992:                               # a state that no longer existed would give the answer away
                    near = [x for x in near if x not in ("West Germany", "Yugoslavia")]
                self.ask("eu_sede", y, y, f"Quale Paese ha ospitato la fase finale degli Europei del {y}?", it_name(h),
                         [it_name(x) for x in near if x != h], fame=74, head=5,
                         script=f"La fase finale degli Europei {y} si giocò in {it_name(h)}; "
                                f"{'vinsero' if it_name(e['winner']) in PLURALS else 'vinse'} {il(e['winner'])}.", entities=self.ents(self.team_id(h)))
            if e["third"]:
                m = next(m for m in self.by_y[y] if m["stage"] == "third-place match")
                self.ask("eu_terzo", y, y, f"Chi è arrivato terzo agli Europei del {y}?", it_name(e["third"]),
                         [it_name(x) for x in (e["fourth"], e["runner_up"], e["winner"])], fame=66,
                         script=f"Finale per il terzo posto degli Europei {y}: {self.score(m)}.", entities=self.ents(self.team_id(e["third"])))
            tot = Counter()
            gf = Counter()
            for (yy, team, p), n in self.scored.items():
                if yy == y:
                    tot[p] += n
            for m in self.by_y[y]:
                gf[m["home"]] += m["hs"]
                gf[m["away"]] += m["as"]
            rk = sorted(tot.items(), key=lambda x: (-x[1], x[0]))
            if all(self.scorers_known(m) for m in self.by_y[y]) and rk[0][1] > rk[1][1] and self.sure([rk[0][0]]):
                best, n = rk[0]                              # a shared first place is not one answer
                self.ask("eu_capocannoniere", y, y, f"Chi è stato il miglior marcatore degli Europei del {y}?", self.name(best),
                         [self.name(p) for p in sorted((p for p in tot if p != best and self.sure([p])), key=lambda p: (-tot[p], -self.fame[p], p))],
                         fame=max(75, self.fame[best]), head=5,
                         script=f"Europei {y} (fase finale): {self.name(best)} {n} gol; poi " + ", ".join(f"{self.name(p)} {k}" for p, k in rk[1:4]) + ".",
                         entities=self.ents(best))
            top = gf.most_common()
            if y >= 1980 and top[0][1] > top[1][1]:
                self.ask("eu_attacco", y, y, f"Quale nazionale ha segnato più gol agli Europei del {y} (serie di rigori escluse)?", it_name(top[0][0]),
                         [it_name(x) for x in sorted(gf, key=lambda x: (-gf[x], x))[1:]], fame=70, head=4,
                         script=f"{it_name(top[0][0])}: {top[0][1]} gol nella fase finale degli Europei {y}. Poi "
                                + ", ".join(f"{it_name(x)} ({n})" for x, n in top[1:4]) + ".", entities=self.ents(self.team_id(top[0][0])))
            hats = {p for (yy, team, p), c in self.in_match.items() if yy == y and max(c.values()) >= 3}
            for p in sorted(hats):
                if not self.sure([p]):
                    continue
                c = next(c for (yy, team, q), c in self.in_match.items() if yy == y and q == p)
                ms = [self.M[i] for i, n in sorted(c.items()) if n >= 3]
                pool = [q for q in tot if q not in hats and tot[q] >= 2 and self.sure([q])]
                self.ask("eu_tripletta", (y, p), y, f"Chi ha segnato una tripletta agli Europei del {y}?", self.name(p),
                         [self.name(q) for q in sorted(pool, key=lambda q: (abs(self.fame[q] - self.fame[p]), q))], fame=max(70, self.fame[p]), head=5,
                         script=f"{self.name(p)}: tre gol in " + " e in ".join(f"{self.score(m)} ({self.round_it(m)}, {self.when(m)})" for m in ms) + ".",
                         entities=self.ents(p))

    # ---- Tiro Secco: the matches -------------------------------------------------------------------------------------
    def wrong_scorers(self, m: dict, right: str) -> list[str]:
        """Who did not score in this match: scorers of the two teams in the same edition, or (finals) in its qualifiers;
        then in the edition before, and only then in the one after. The two teams alternate, the team of the answer
        first, so that the answer is never the only one of its team; as famous as the answer first."""
        teams = {m["home"], m["away"]}
        out = {g["p"] for x in self.finals_of(m["year"]) if m["stage"] == "final" for g in self.goals[x["id"]]} | {g["p"] for g in self.goals[m["id"]]}
        names = {self.name(p) for p in out}
        near: dict[str, tuple[int, str]] = {}
        for (y, team, p) in sorted(self.scored):
            d = y - m["year"]
            if team in teams and abs(d) <= 4:
                near[p] = min(near.get(p, (9, team)), (0 if d == 0 else 1 if d < 0 else 2, team))
        if m["stage"] == "final":
            for team in sorted(teams):
                for p in self.d["rivals"].get(str(m["year"]), {}).get(team, []):
                    near[p] = (0, team)
        pool = [p for p in near if p not in out and self.sure([p]) and self.name(p) not in names
                and not any(_same_name(self.people[p]["name"], k) for k in m["kickers"] or [])]
        pool.sort(key=lambda q: (near[q][0], abs(self.fame[q] - self.fame[right]), q))
        mine = next(g["team"] for g in self.goals[m["id"]] if g["p"] == right and not g["own"])
        own, other = [p for p in pool if near[p][1] == mine], [p for p in pool if near[p][1] != mine]
        mixed = [p for pair in zip(own, other) for p in pair]
        return mixed + own[len(other):] + other[len(own):]

    def matches(self) -> None:
        for m in self.d["matches"]:
            y, ko, teams = m["year"], m["stage"] != "group stage", {m["home"], m["away"]}
            italy, final = "Italy" in teams, m["stage"] == "final"
            if not (ko or italy or teams <= BIG):
                continue
            kind = "_italia" if italy else "" if ko else "_gironi"
            ents = self.ents(self.team_id(m["home"]), self.team_id(m["away"]))
            if m["pens"]:
                def lab(x: dict) -> str:
                    return f"{self.game(x)} ({self.round_it(x)})"

                other = [x for x in self.by_y[y] if not x["pens"] and not x["replay"] and lab(x) != lab(m)]
                other.sort(key=lambda x: (x["stage"] != m["stage"], x["stage"] == "group stage", x["hs"] != x["as"], x["id"]))
                self.ask("eu_rigori", m["id"], y, f"Quale di queste partite degli Europei del {y} è finita ai rigori?", lab(m), [lab(x) for x in other],
                         fame=72, head=5, script=f"{self.score(m)}, {self.of_round(m)}: {m['pens'][0]}-{m['pens'][1]} nella serie finale.", entities=ents)
            # the result: never of a shoot-out (the options would give it away) nor of a knockout game that ended level
            if not m["pens"] and not (ko and m["hs"] == m["as"]):
                a, b = m["hs"], m["as"]
                cands = [(a + 1, b), (a, b + 1), (b, a), (a + 1, b + 1), (max(a - 1, 0), b), (a, max(b - 1, 0)), (a + 2, b), (a, b + 2),
                         (max(a - 1, 0), max(b - 1, 0))]
                wrong = [f"{p}-{q}" for p, q in dict.fromkeys(cands) if (p, q) != (a, b) and not (ko and p == q)]
                self.ask("eu_risultato" + kind, m["id"], y, f"{self.game(m)}, {self.of_round(m)}: come è finita"
                         + (" (supplementari compresi)?" if ko else "?"), f"{a}-{b}", wrong, fame=85 if italy else 74 if ko else 66, head=5,
                         script=f"{self.score(m)} ({self.when(m)})." + (f" Gol: {self.line(m)}." if self.scorers_known(m) and a + b else ""),
                         entities=ents)
            # who scored: not when somebody unknown to the source may have taken a kick in the shoot-out
            if not self.scorers_known(m) or (m["pens"] and not m["kickers"]):
                continue
            sc = [p for p in dict.fromkeys(g["p"] for g in self.goals[m["id"]] if not g["own"]) if self.sure([p]) and self.fame[p] >= MIN_FAME]
            sc.sort(key=lambda p: (-self.fame[p], p))
            for p in sc[:2 if final else 1]:
                wrong = [self.name(q) for q in self.wrong_scorers(m, p)]
                what = f"nella {self.of_round(m)}, {self.game(m)}" if final else f"in {self.game(m)}, {self.of_round(m)}"
                if self.ask("eu_finale_gol" if final else "eu_marcatore" + kind, (m["id"], p), y, f"Chi ha segnato {what}?", self.name(p), wrong,
                            fame=max(72, self.fame[p]) if final else self.fame[p], head=4, script=f"{self.score(m)}: {self.line(m)}.",
                            entities=[*ents, p]):
                    self.asked.add((p, m["id"]))

    def journeys(self) -> None:
        """How far a great team went (not the finalists: they have their own questions), who knocked it out, against
        whom a player scored; the coin of Naples."""
        level = {"group stage": 0, "quarter-finals": 1, "semi-finals": 2}
        out_at = ["Fuori ai gironi", "Fuori ai quarti", "Fuori in semifinale", "Finalista sconfitta", "Campione"]
        for y, e in self.eds.items():
            for team in e["teams"]:
                games = [m for m in self.by_y[y] if team in (m["home"], m["away"]) and m["stage"] != "third-place match"]
                last = max(games, key=lambda m: m["date"])
                if team not in BIG or team in (e["winner"], e["runner_up"]):
                    continue
                if y >= 1984:                                # until 1980 there was no group stage followed by semi-finals
                    stages = [s for s in out_at if y >= 1996 or s != "Fuori ai quarti"]
                    right = out_at[level[last["stage"]]]
                    i = stages.index(right)
                    self.ask("eu_percorso", (y, team), y, f"Fin dove {verb(team, 'è', 'arrivat')} {il(team)} agli Europei del {y}?",
                             right, sorted((s for s in stages if s != right), key=lambda s: abs(stages.index(s) - i)), fame=88 if team == "Italy" else 78,
                             head=4, script=f"{it_name(team)} agli Europei {y}: " + "; ".join(f"{self.score(m)} ({self.round_it(m)})" for m in games) + ".",
                             entities=self.ents(self.team_id(team)))
                if last["stage"] != "group stage":
                    by = last["winner"]
                    faced = [x for m in reversed(games) for x in (m["home"], m["away"]) if x not in (team, by)]
                    wrong = [*dict.fromkeys(faced), *(x for x in self.by_goals(y, e["teams"]) if x not in (team, by, *faced))]
                    self.ask("eu_eliminata", (y, team), y, f"Chi ha eliminato {il(team)} agli Europei del {y}?", it_name(by), [it_name(x) for x in wrong],
                             fame=88 if team == "Italy" else 78, head=5, script=f"{self.score(last)}, {self.of_round(last)}.",
                             entities=self.ents(self.team_id(team), self.team_id(by)))
            for (yy, team, p), c in sorted(self.in_match.items()):
                if yy != y or y < 1980 or len(c) != 1 or self.fame[p] < 72 or not self.sure([p]):
                    continue
                m = self.M[next(iter(c))]
                if (p, m["id"]) in self.asked or not all(self.scorers_known(x) for x in self.by_y[y] if team in (x["home"], x["away"])):
                    continue                                 # one fact, one question
                rival = m["away"] if m["home"] == team else m["home"]
                faced = [x for g in self.by_y[y] for x in (g["home"], g["away"]) if team in (g["home"], g["away"]) and x not in (team, rival)]
                self.ask("eu_vittima", (y, p), y, f"Contro quale nazionale ha segnato {self.name(p)} agli Europei del {y}?", it_name(rival),
                         [it_name(x) for x in [*dict.fromkeys(faced), *(x for x in self.by_goals(y, e["teams"]) if x not in (team, rival, *faced))]],
                         fame=self.fame[p], head=4, script=f"{self.name(p)} ({it_name(team)}) segnò agli Europei {y} solo contro {il(rival)}: {self.score(m)}.",
                         entities=self.ents(self.team_id(team), self.team_id(rival), p))
        toss = [m for m in self.d["matches"] if m["toss"]]
        for m in toss:
            other = m["away"] if m["winner"] == m["home"] else m["home"]
            self.ask("eu_monetina", m["id"], m["year"], f"In che modo {il(m['winner'])} eliminò {il(other)} nella semifinale degli Europei del {m['year']}?",
                     "Con il lancio della monetina", ["Ai calci di rigore", "Ai supplementari", "Nella ripetizione della partita"],
                     fame=85, script=f"{self.score(m)}: il regolamento prevedeva il sorteggio, non i rigori ({self.when(m)}).",
                     entities=self.ents(self.team_id(m["home"]), self.team_id(m["away"])))

    # ---- lists (L'Asta, La Decina) and rankings (Dal Dischetto) ------------------------------------------------------
    def writable(self, pids) -> bool:
        return self.sure(pids) and not any(self.people[p]["name"] in OTHER_NAME for p in pids)

    def add_set(self, gen: str, key, title: str, description: str, pids, years: tuple[int, int], fame: int = 74) -> None:
        pids = sorted(set(pids))
        if not ASTA_RANGE[0] <= len(pids) <= ASTA_RANGE[1] or not self.writable(pids) or tuple(pids) in self.set_keys:
            return
        now = set(pids)
        if any(len(now & x) / len(now | x) > SAME_LIST for x in self.kinds[gen]):
            return                                          # a shorter window with nearly the same answers
        mem = sorted(({"id": p, "name": self.name(p)} for p in pids), key=lambda x: x["name"])
        if len({x["name"] for x in mem}) != len(mem):
            return
        it = base(gen, key, year=years[0], year_max=years[1], fame=fame, entities=["comp:EURO", *pids], sources=[SRC_IR, SRC_OF],
                  script=f"{len(mem)} risposte valide: {', '.join(x['name'] for x in mem)}.")
        it.update({"title": title, "description": description, "members": mem})
        self.set_keys.add(tuple(pids))
        self.kinds[gen].append(now)
        self.sets.append(it)

    def lists(self) -> None:
        note = "autogol e rigori della serie finale esclusi."
        ok = {y for y in self.eds if all(self.scorers_known(m) for m in self.by_y[y])}
        for y in sorted(ok):
            mine = Counter()
            for (yy, team, p), n in self.scored.items():
                if yy == y:
                    mine[p] += n
            e = self.eds[y]
            self.add_set("eu_set_doppietta", y, f"Almeno due gol agli Europei {y}",
                         f"Chi ha segnato almeno due gol nella fase finale degli Europei {y}; {note}", [p for p, n in mine.items() if n >= 2], (y, y))
            self.add_set("eu_set_marcatori_edizione", y, f"I marcatori degli Europei {y}",
                         f"Ogni giocatore che ha segnato almeno un gol nella fase finale degli Europei {y}; {note}", mine, (y, y))
            fin = [p for (yy, team, p) in self.scored if yy == y and team in (e["winner"], e["runner_up"])]
            self.add_set("eu_set_marcatori_finaliste", y, f"I marcatori delle due finaliste agli Europei {y}",
                         f"Chi ha segnato almeno un gol per {il(e['winner'])} o {il(e['runner_up'])} nella fase finale degli Europei {y}; {note}", fin, (y, y))
            ko = {g["p"] for m in self.by_y[y] if m["stage"] in ("quarter-finals", "semi-finals", "final") for g in self.goals[m["id"]] if not g["own"]}
            if y >= 1996:
                self.add_set("eu_set_eliminazione", y, f"In gol nella fase a eliminazione diretta degli Europei {y}",
                             f"Chi ha segnato dai quarti di finale in poi agli Europei {y}; {note}", ko, (y, y))
        if ok != set(self.eds):
            return                                          # a list over the whole history needs every edition
        ys = sorted(ok)
        for a, b in ((1960, 2004), (1960, 1988), (1980, 2004), (1992, 2004)):
            span = [y for y in ys if a <= y <= b]
            self.add_set("eu_set_finale", (a, b), f"In gol in una finale degli Europei ({a}–{b})",
                         f"Chi ha segnato in una finale degli Europei dal {a} al {b}, ripetizione del 1968 compresa; {note}".replace(
                             ", ripetizione del 1968 compresa" if a > 1968 else "\0", ""),
                         {g["p"] for y in span for m in self.finals_of(y) for g in self.goals[m["id"]] if not g["own"]}, (a, b), fame=80)
            eds = defaultdict(set)
            for (y, team, p) in self.scored:
                if y in span:
                    eds[p].add(y)
            self.add_set("eu_set_due_edizioni", (a, b), f"In gol in almeno due Europei ({a}–{b})",
                         f"Chi ha segnato nella fase finale di almeno due edizioni degli Europei dal {a} al {b}; {note}",
                         [p for p, v in eds.items() if len(v) >= 2], (a, b), fame=78)
            for team in sorted({team for (_, team, _) in self.scored}):
                played = [y for y in span if team in self.eds[y]["teams"]]
                if len(played) < 2:
                    continue
                y0, y1 = played[0], played[-1]
                self.add_set("eu_set_marcatori", (team, a, b), f"Marcatori {di(team)}: Europei {y0}–{y1}",
                             f"Ogni giocatore che ha segnato almeno un gol con la maglia {di(team)} nelle fasi finali degli Europei dal {y0} al {y1}; {note}",
                             [p for (y, tm, p) in self.scored if y in span and tm == team], (y0, y1), fame=78 if team in BIG else 66)

    def add_rank(self, gen: str, key, title: str, definition: str, values: dict[str, int], years: tuple[int, int]) -> None:
        rk = ranking([(p, self.name(p), v, None) for p, v in values.items()], max_ties=6)
        if not rk or not self.writable([r["id"] for r in rk]) or len({r["name"] for r in rk}) != len(rk):
            return
        tenth = [r for r in rk if r["rank"] == 10]
        if not tenth or tenth[0]["value"] < 2:
            return
        same = tuple((r["id"], r["value"]) for r in rk)
        if same in self.rank_keys:
            return
        self.rank_keys.add(same)
        it = base(gen, key, year=years[0], year_max=years[1], fame=76, entities=["comp:EURO", *(r["id"] for r in rk)], sources=[SRC_IR, SRC_OF],
                  script=f"{title}: sul podio " + ", ".join(f"{r['name']} ({int(r['value'])})" for r in rk[:3]) + ".")
        it.update({"title": title, "definition": definition, "unit": "gol", "ranking": rk, "snapshot": f"{years[1]}-12-31",
                   "hint": f"Il 1° ha {int(rk[0]['value'])} gol, il 10° ne ha {int(tenth[0]['value'])}."})
        self.dischetto.append(it)

    def rankings(self) -> None:
        if not all(self.scorers_known(m) for m in self.d["matches"]):
            return
        ys = sorted(self.eds)
        for i, a in enumerate(ys):
            for b in ys[i + 1:]:
                tot = Counter()
                for (y, _, p), n in self.scored.items():
                    if a <= y <= b:
                        tot[p] += n
                # the whole history, and the windows that end or start with it: not every pair of years
                if (a, b) in ((1960, 2004), (1960, 1988), (1960, 1992), (1980, 2004), (1984, 2004), (1988, 2004), (1996, 2004)):
                    self.add_rank("eu_dis_marcatori", (a, b), f"I 10 migliori marcatori: Europei {a}–{b}",
                                  f"Europei {a}–{b}, fasi finali · autogol e rigori della serie finale esclusi", dict(tot), (a, b))
        for team in sorted({team for (_, team, _) in self.scored}):
            tt, played = Counter(), [y for y in ys if team in self.eds[y]["teams"]]
            for (y, tm, p), n in self.scored.items():
                if tm == team:
                    tt[p] += n
            if len(played) >= 2:
                self.add_rank("eu_dis_marcatori_naz", team, f"I 10 migliori marcatori {di(team)}: Europei {played[0]}–{played[-1]}",
                              f"Gol con la maglia {di(team)} nelle fasi finali degli Europei {played[0]}–{played[-1]} · autogol e rigori della serie "
                              "finale esclusi", dict(tt), (played[0], played[-1]))

    def possible_last_steps(self) -> list[tuple[str, str]]:
        """The pairs of scorers whose totals are close enough for the last comparison of a Testa a Testa chain."""
        tot = Counter()
        for (_, _, p), n in self.scored.items():
            tot[p] += n
        ps = sorted(tot, key=lambda p: (-tot[p], p))
        return [(self.name(a), self.name(b)) for i, a in enumerate(ps) for b in ps[i + 1:] if Testa.gap_ok("rel", len(STEPS) - 1, tot[a], tot[b])]

    def run(self) -> dict[str, list[dict]]:
        for fn in (self.editions, self.matches, self.journeys, self.lists, self.rankings):
            fn()
        decina = [dict(it, id=it["id"] + "d") for it in self.sets if DECINA_RANGE[0] <= len(it["members"]) <= DECINA_RANGE[1]]
        return {"tiro_secco": self.ts, "dischetto": self.dischetto, "decina": decina, "asta": self.sets}


def generate(t: TM) -> dict[str, list[dict]]:
    return Europei(t).run()


if __name__ == "__main__":
    import json
    import sys

    g = Europei(TM() if "--tm" in sys.argv else None)
    out = g.run()
    for game, items in out.items():
        print(game, len(items), Counter(it["generator"] for it in items).most_common())
    print("testa_a_testa: ultimo passo possibile solo tra", g.possible_last_steps())
    if "-v" in sys.argv:
        for game, items in out.items():
            for it in items:
                print(game, json.dumps({k: it[k] for k in ("question", "options", "correct", "title", "description", "script") if k in it},
                                       ensure_ascii=False)[:520])

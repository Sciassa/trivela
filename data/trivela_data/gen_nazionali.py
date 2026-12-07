"""National teams (v17): questions on the World Cups and the Euros, international caps and the great individual awards.

Every game where it makes sense gets a share of them (SPEC §4, v17), never more than a small part of its pack
(`NAT_SHARE` in generate.py):

- Tiro Secco, family «nazionali»: winners and finals, top scorers, hat-tricks, penalty shoot-outs, sendings-off,
  results and scorers of the knockout games, the coaches, the youngest scorer, caps and goals for the national team,
  Ballon d'Or and Golden Shoe (Wikidata, `awards.py`);
- Dal Dischetto: top 10 of the tournaments (all editions together, the World Cups and the Euros together, assists,
  cards, scorers of one national team);
- La Decina and L'Asta: sets of scorers of one national team in one competition;
- Testa a Testa: chains on international caps and goals and on the goals scored in the tournaments.

Only finished editions (World Cups 2006–2026, Euros 2008–2024). The 2026 World Cup is in the Transfermarkt dataset up to
the group stage; its knockout stage comes from openfootball (v26, `openfootball.py`), which has scorers, cards, line-ups
and shoot-outs but no assists and no kind of goal: assists and headers stop at 2022 (`self.full`). Every edition has goals, cards and shoot-outs that add up with the results. A player who retired before
2012 is not in the players' table of the dataset (no name): a question, a ranking or a set is made only when every
player it names is known.
"""

from __future__ import annotations

import random
from collections import Counter, defaultdict

from . import awards, intl
from .gen_lists import ASTA_RANGE, DECINA_RANGE
from .gen_matches import lineup_item
from .intl import SRC_EURO, SRC_WC
from .gen_players import CLASSIC, GROUP, ROLE_IT, maglia_kind
from .gen_testa import Testa
from .tm_core import GID_OF, MASC_NATIONS, PLURALS, SNAPSHOT, SRC_DATASET, TM, age_label, base, date_it, nat_it, opts4, ranking, round_it, season_label

NAT = ("FIWC", "EURO")
NAME = {"FIWC": "Mondiali", "EURO": "Europei"}
KO = ("Round of 32", "Round of 16", "Quarter-Finals", "Semi-Finals", "Third Place Play-Off", "Final")
# the national teams most followed in Italy: their coaches are a question even when they went out early
BIG = {"Italia", "Spagna", "Francia", "Germania", "Inghilterra", "Brasile", "Argentina", "Portogallo", "Paesi Bassi", "Belgio", "Croazia"}
SRC_WIKIDATA = {"family": "wikidata", "label": "Wikidata (albo d'oro, ID Transfermarkt)", "url": "https://www.wikidata.org"}


def ed_year(comp: str, season: int, final_year: int) -> int:
    """The name of the edition: «Euro 2020» was played in 2021."""
    return 2020 if comp == "EURO" and season == 2020 else final_year


class Edition:
    def __init__(self, comp: str, season: int, games: list[dict]):
        self.comp, self.season, self.games = comp, season, sorted(games, key=lambda g: (g["date"], g["gid"]))
        self.final = next(g for g in self.games if g["round"] == "Final")
        self.year = ed_year(comp, season, self.final["date"].year)
        self.real_year = self.final["date"].year

    @property
    def name(self) -> str:  # «Mondiali 2014»
        return f"{NAME[self.comp]} {self.year}"

    @property
    def ai(self) -> str:  # «ai Mondiali 2014»
        return ("ai " if self.comp == "FIWC" else "agli ") + self.name

    @property
    def dei(self) -> str:  # «dei Mondiali 2014»
        return ("dei " if self.comp == "FIWC" else "degli ") + self.name

    @property
    def i(self) -> str:  # «i Mondiali 2014»
        return ("i " if self.comp == "FIWC" else "gli ") + self.name


class Nazionali:
    def __init__(self, t: TM):
        self.t = t
        self.ts: list[dict] = []
        self.dischetto: list[dict] = []
        self.sets: list[dict] = []
        self.testa: list[dict] = []
        by = defaultdict(list)
        for g in t.games("comp in ('FIWC','EURO')"):
            by[(g["comp"], g["season"])].append(g)
        # finished editions only, all goals in order (the 2026 World Cup stops at the group stage)
        self.eds = [Edition(c, s, gs) for (c, s), gs in sorted(by.items())
                    if any(g["round"] == "Final" for g in gs) and all(g["ev_ok"] for g in gs) and t.valid_seasons(c, None, "goal").get(s)]
        # editions with every detail of Transfermarkt (assists, headers); 2026 has openfootball games without them
        self.full = {k for k, e in enumerate(self.eds) if all(g["gid"] < GID_OF for g in e.games)}
        self.G = {g["gid"]: g for e in self.eds for g in e.games}
        self.ed_of = {g["gid"]: e for e in self.eds for g in e.games}
        gids = ",".join(str(g) for g in self.G)
        self.goals = defaultdict(list)  # gid -> [(minute, club, pid, own, pen)]
        for gid, minute, club, pid, own, pen in t.q(f"select gid, minute, club, pid, own, pen from goal where gid in ({gids}) order by gid, minute"):
            self.goals[gid].append((int(minute), int(club), int(pid), bool(own), bool(pen)))
        # shoot-out kickers (SPEC §4.17, v25): "who scored in the final" must not offer Dybala, who scored his kick in 2022
        self.kickers = defaultdict(set)  # gid -> players who took a kick in the shoot-out
        for gid, pid in t.q(f"select gid, pid from ev where gid in ({gids}) and type = 'Shootout' and pid is not null"):
            self.kickers[int(gid)].add(int(pid))
        self.assists = defaultdict(int)  # (edition idx, pid) -> assists
        for gid, pid in t.q(f"select game_id, player_assist_id from game_events where type = 'Goals' and player_assist_id is not null and cast(game_id as bigint) in ({gids})"):
            self.assists[(self.eds.index(self.ed_of[int(gid)]), int(pid))] += 1
        self.reds = defaultdict(list)  # gid -> [(minute, club, pid)]
        for gid, minute, club, pid in t.q(f"select gid, minute, club, pid from red where gid in ({gids})"):
            self.reds[gid].append((int(minute), int(club), int(pid)))
        self.yellows = Counter()  # (edition idx, pid) -> yellow cards
        for gid, pid in t.q(f"select gid, pid from ev where gid in ({gids}) and type = 'Cards' and descr ilike '%yellow%' and descr not ilike 'Second yellow%'"):
            self.yellows[(self.eds.index(self.ed_of[gid]), int(pid))] += 1
        # who played: everybody in an event of the game (goal, card, substitution in or out)
        self.played = defaultdict(set)  # (edition idx, nation) -> players
        self.in_game = defaultdict(set)  # gid -> players
        for gid, club, pid, pin in t.q(f"select gid, club, pid, pin from ev where gid in ({gids}) and club is not null"):
            k = self.eds.index(self.ed_of[gid])
            for p in (pid, pin):
                if p is not None:
                    self.played[(k, int(club))].add(int(p))
                    self.in_game[gid].add(int(p))
        self.aw = awards.trusted(t)

    # ------------------------------------------------------------------ helpers
    def named(self, pids) -> bool:
        return all(self.t.known(p) for p in pids)

    def ents(self, e: Edition, *extra) -> list[str]:
        return [f"comp:{e.comp}", *extra]

    def winner(self, g: dict) -> int | None:
        if g["hg"] == g["ag"]:
            return None
        return g["home"] if g["hg"] > g["ag"] else g["away"]  # raw score: the shoot-out is counted in it

    def loser(self, g: dict) -> int | None:
        w = self.winner(g)
        return None if w is None else (g["away"] if w == g["home"] else g["home"])

    def score(self, g: dict) -> str:
        t = self.t
        s = f"{t.club(g['home'], g['hname'])}-{t.club(g['away'], g['aname'])} {g['fh']}-{g['fa']}"
        return s + (f" ({t.club(self.winner(g))} ai rigori)" if g["pens"] else "")

    def teams(self, g: dict) -> str:
        return f"{self.t.club(g['home'], g['hname'])}-{self.t.club(g['away'], g['aname'])}"

    def scorers(self, g: dict) -> list[int]:
        return [p for _, _, p, own, _ in self.goals[g["gid"]] if not own]

    def ed_goals(self, k: int) -> Counter:
        c = Counter()
        for g in self.eds[k].games:
            c.update(self.scorers(g))
        return c

    def ed_players(self, k: int) -> set[int]:
        return {p for (kk, _), ps in self.played.items() if kk == k for p in ps}

    def peers(self, pid: int, pool, seed) -> list[int]:
        t = self.t
        return t.near_in_fame(t.fame(pid), [p for p in pool if p != pid and t.known(p) and t.is_notable(p)], seed=seed)

    @property
    def same_name(self) -> set[str]:
        if not hasattr(self, "_same_name"):
            c = Counter(self.t.pname(p) for p in self.t.players if self.t.known(p))
            self._same_name = {n for n, k in c.items() if k > 1}
        return self._same_name

    def ask(self, gen: str, key, e: Edition | None, question: str, correct: str, wrong: list[str], *, fame: int, script: str,
            entities: list[str], sources=None, year: int | None = None, head: int | None = 6, archetype: int = 2) -> None:
        # v28: a name two known players share (Pedro, Marquinhos), or two players of the tournament, is never an option
        same = self.same_name | (self.t.homonyms(e.comp) if e else set())
        if correct in same:
            return
        o = opts4(correct, [w for w in wrong if w not in same], f"{gen}-{key}", head)
        if not o:
            return
        y = year or e.real_year
        it = base(gen, key, year=y, fame=fame, entities=entities, sources=sources or [SRC_DATASET], script=script)
        it.update({"question": question, "options": o[0], "correct": o[1], "archetype": archetype, "tag": "nazionali"})
        self.ts.append(it)

    # ------------------------------------------------------------------ Tiro Secco
    def finals(self) -> None:
        t = self.t
        for k, e in enumerate(self.eds):
            f = e.final
            w, l = self.winner(f), self.loser(f)
            semis = [self.loser(g) for g in e.games if g["round"] == "Semi-Finals"]
            quarters = [self.loser(g) for g in e.games if g["round"] == "Quarter-Finals"]
            sc = f"Finale {e.dei}: {self.score(f)} ({f['stadium']}, {date_it(f['date'])})."
            src = [t.src_game(f)]
            self.ask("ts_naz_campione", (e.comp, e.year), e, f"Chi ha vinto {e.i}?", t.club(w), [t.club(c) for c in [l, *semis, *quarters]],
                     fame=95, script=sc, entities=self.ents(e, t.cid(w)), sources=src, head=4)
            self.ask("ts_naz_finalista", (e.comp, e.year), e, f"Quale nazionale ha perso la finale {e.dei}?", t.club(l),
                     [t.club(c) for c in [*semis, *quarters]], fame=88, script=sc, entities=self.ents(e, t.cid(l)), sources=src, head=4)
            # the stadium of the final, among the stadiums of the same edition
            stadia = [g["stadium"] for g in e.games if g["stadium"] and g["stadium"] != f["stadium"]]
            if f["stadium"]:
                self.ask("ts_naz_stadio", (e.comp, e.year), e, f"In quale stadio si è giocata la finale {e.dei}?", f["stadium"],
                         [s for s, _ in Counter(stadia).most_common()], fame=70, script=sc, entities=self.ents(e), sources=src)
            # the scorers of the final
            for p in dict.fromkeys(self.scorers(f)):
                pool = self.played[(k, f["home"])] | self.played[(k, f["away"])]
                pool = {q for q in pool if q not in self.scorers(f)} - self.kickers[f["gid"]]
                if not t.known(p):
                    continue
                self.ask("ts_naz_gol_finale", (e.comp, e.year, p), e, f"Chi ha segnato nella finale {e.dei} ({self.teams(f)})?", t.pname(p),
                         [t.pname(q) for q in self.peers(p, pool, (e.comp, e.year, p))], fame=t.fame(p), script=sc,
                         entities=self.ents(e, t.pid(p)), sources=src)
            # third place (World Cups)
            for g in e.games:
                if g["round"] == "Third Place Play-Off":
                    w3 = self.winner(g)
                    self.ask("ts_naz_terzo", (e.comp, e.year), e, f"Chi è arrivato terzo {e.ai}?", t.club(w3),
                             [t.club(c) for c in [self.loser(g), l, *quarters]], fame=75, head=4,
                             script=f"Finale per il terzo posto {e.dei}: {self.score(g)}.", entities=self.ents(e, t.cid(w3)), sources=[t.src_game(g)])

    def top_scorers(self) -> None:
        t = self.t
        for k, e in enumerate(self.eds):
            goals = self.ed_goals(k)
            best = max(goals.values())
            top = [p for p, n in goals.items() if n == best]
            dfn = "serie di rigori e autogol esclusi"
            if len(top) == 1 and t.known(top[0]):
                p = top[0]
                near = [q for q, _ in sorted(goals.items(), key=lambda x: -x[1]) if q != p and t.known(q)]
                self.ask("ts_naz_capocannoniere", (e.comp, e.year), e, f"Chi ha segnato più gol {e.ai} ({dfn})?", t.pname(p), [t.pname(q) for q in near],
                         fame=t.fame(p), script=f"{t.pname(p)}: {best} gol {e.ai}. Poi " + ", ".join(f"{t.pname(q)} ({goals[q]})" for q in near[:3]) + ".",
                         entities=self.ents(e, t.pid(p)), head=5)
            # the team with most goals
            team = Counter()
            for g in e.games:
                team[g["home"]] += g["fh"]
                team[g["away"]] += g["fa"]
            tb = team.most_common()
            if len(tb) > 4 and tb[0][1] > tb[1][1]:
                c = tb[0][0]
                self.ask("ts_naz_attacco", (e.comp, e.year), e, f"Quale nazionale ha segnato più gol {e.ai} (serie di rigori escluse)?",
                         t.club(c), [t.club(x) for x, _ in tb[1:6]], fame=72, head=5,
                         script=f"{t.club(c)}: {tb[0][1]} gol {e.ai}. Poi " + ", ".join(f"{t.club(x)} ({n})" for x, n in tb[1:4]) + ".",
                         entities=self.ents(e, t.cid(c)))
            # the youngest scorer, when every scorer's birth date is known
            dates = {}
            for g in e.games:
                for p in self.scorers(g):
                    dates.setdefault(p, g["date"])
            if all(t.known(p) and t.players[p]["dob"] for p in dates):
                ages = {p: age_label(t.players[p]["dob"], d) for p, d in dates.items()}
                order = sorted(ages, key=lambda p: ages[p][0])
                y = order[0]
                if ages[order[1]][0] - ages[y][0] >= 60:
                    self.ask("ts_naz_giovane", (e.comp, e.year), e, f"Chi è stato il marcatore più giovane {e.dei}?", t.pname(y),
                             [t.pname(p) for p in order[1:]], fame=t.fame(y), head=6,
                             script=f"{t.pname(y)} segnò il primo gol {e.ai} a {ages[y][1]}. Il secondo più giovane: {t.pname(order[1])} ({ages[order[1]][1]}).",
                             entities=self.ents(e, t.pid(y)))

    def hat_tricks(self) -> None:
        t = self.t
        for k, e in enumerate(self.eds):
            hats = {}
            for g in e.games:
                for p, n in Counter(self.scorers(g)).items():
                    if n >= 3:
                        hats[p] = g
            goals = self.ed_goals(k)
            for p, g in hats.items():
                if not t.known(p):
                    continue
                pool = [q for q, n in goals.items() if q not in hats and n >= 2]
                self.ask("ts_naz_tripletta", (e.comp, e.year, p), e, f"Chi ha segnato una tripletta {e.ai}?", t.pname(p),
                         [t.pname(q) for q in self.peers(p, pool, (e.comp, p))], fame=t.fame(p),
                         script=f"{t.pname(p)}: tre gol in {self.score(g)} ({round_it(g['round'])}, {date_it(g['date'])}).",
                         entities=self.ents(e, t.pid(p)), sources=[t.src_game(g)])

    def knockouts(self) -> None:
        """Shoot-outs; results and a scorer of every knockout game and (v18) of every group game of the great teams,
        and of every game of Italy (its own generators: the national team the players follow most)."""
        t = self.t
        for k, e in enumerate(self.eds):
            ko = [g for g in e.games if g["round"] in KO]
            pens = [g for g in ko if g["pens"]]
            others = [g for g in ko if not g["pens"]]
            for g in pens:
                lab = lambda x: f"{self.teams(x)} ({round_it(x['round'])})"  # noqa: E731
                self.ask("ts_naz_rigori", (e.comp, e.year, g["gid"]), e, f"Quale di queste partite {e.dei} è finita ai rigori?", lab(g),
                         [lab(x) for x in sorted(others, key=lambda x: (x["round"] != g["round"], x["gid"]))], fame=72, head=5,
                         script=f"{self.score(g)}, {round_it(g['round'])} {e.dei}.", entities=self.ents(e, t.cid(g["home"]), t.cid(g["away"])),
                         sources=[t.src_game(g)])
            for g in e.games:
                is_ko = g["round"] in KO
                names = {t.club(g["home"]), t.club(g["away"])}
                italy = "Italia" in names
                if not (is_ko or italy or names & BIG):
                    continue
                kind = "italia" if italy else "" if is_ko else "gironi"
                gen = lambda what: f"ts_naz_{what}" + (f"_{kind}" if kind else "")  # noqa: E731
                rnd = round_it(g["round"])
                fame = 85 if italy else 74 if is_ko else 66
                # the result (no shoot-out: the options would give it away); a knockout game is never a draw
                if not g["pens"] and not (is_ko and g["round"] in ("Round of 32", "Round of 16") and not italy):
                    a, b = g["fh"], g["fa"]
                    cands = [(a + 1, b), (a, b + 1), (b, a), (a + 1, b + 1), (max(a - 1, 0), b), (a, max(b - 1, 0)), (a + 2, b), (a, b + 2),
                             (max(a - 1, 0), max(b - 1, 0))]
                    wrong = [f"{x}-{y}" for x, y in dict.fromkeys(cands) if (x, y) != (a, b) and not (is_ko and x == y)]
                    self.ask(gen("risultato"), (e.comp, e.year, g["gid"]), e,
                             f"{self.teams(g)}, {rnd} {e.dei}: come è finita" + (" (supplementari compresi)?" if is_ko else "?"), f"{a}-{b}", wrong,
                             fame=fame, script=f"{self.score(g)} ({g['stadium']}, {date_it(g['date'])}).",
                             entities=self.ents(e, t.cid(g["home"]), t.cid(g["away"])), sources=[t.src_game(g)], head=5)
                # one scorer of the game (the most famous), against players of the two teams who did not score
                sc = [p for p in dict.fromkeys(self.scorers(g)) if t.known(p)]
                if sc:
                    p = max(sc, key=lambda x: (t.fame(x), -x))
                    pool = (self.played[(k, g["home"])] | self.played[(k, g["away"])]) - set(self.scorers(g)) - self.kickers[g["gid"]]
                    self.ask(gen("marcatore"), (e.comp, e.year, g["gid"]), e, f"Chi ha segnato in {self.teams(g)}, {rnd} {e.dei}?", t.pname(p),
                             [t.pname(q) for q in self.peers(p, pool, (g["gid"], p))], fame=t.fame(p),
                             script=f"{self.score(g)}: " + ", ".join(t.pname(q) + ("" if g["gid"] in t.of_disputed else f" {m}'")
                                                                  for m, _, q, own, _ in self.goals[g["gid"]] if not own and t.known(q)) + ".",
                             entities=self.ents(e, t.pid(p), t.cid(g["home"]), t.cid(g["away"])), sources=[t.src_game(g)])

    def journeys(self) -> None:
        """v18: how far a great team went, who knocked it out, against whom a player scored."""
        t = self.t
        for k, e in enumerate(self.eds):
            teams = {x for g in e.games for x in (g["home"], g["away"])}
            rounds = {g["round"] for g in e.games}
            order = {"Round of 32": 1, "Round of 16": 2, "Quarter-Finals": 3, "Semi-Finals": 4, "Third Place Play-Off": 4, "Final": 5}
            out_at = {0: "fuori ai gironi", 1: "fuori ai sedicesimi", 2: "fuori agli ottavi", 3: "fuori ai quarti", 4: "fuori in semifinale"}
            stages = ["fuori ai gironi", *(["fuori ai sedicesimi"] if "Round of 32" in rounds else []),
                      *(["fuori agli ottavi"] if "Round of 16" in rounds else []), "fuori ai quarti", "fuori in semifinale",
                      "finalista sconfitta", "campione"]
            for c in teams:
                if t.club(c) not in BIG:
                    continue
                games = [g for g in e.games if c in (g["home"], g["away"])]
                last = max(games, key=lambda g: (order.get(g["round"], 0), g["date"]))
                lvl = order.get(last["round"], 0)
                if last["round"] == "Final":
                    reached = "campione" if self.winner(last) == c else "finalista sconfitta"
                else:
                    reached = out_at[lvl]
                i = stages.index(reached)
                near = sorted((s for s in stages if s != reached), key=lambda s: abs(stages.index(s) - i))
                fame = 88 if t.club(c) == "Italia" else 78
                name = t.club(c)
                went = "sono arrivati" if name in PLURALS else "è arrivato" if name in MASC_NATIONS else "è arrivata"
                self.ask("ts_naz_percorso", (e.comp, e.year, c), e, f"Fin dove {went} {t.il(c)} {e.ai}?", reached.capitalize(),
                         [s.capitalize() for s in near], fame=fame, head=3,
                         script=f"{t.club(c)} {e.ai}: " + "; ".join(f"{self.score(g)} ({round_it(g['round'])})" for g in games) + ".",
                         entities=self.ents(e, t.cid(c)))
                # who knocked it out
                # (a lost final is not «knocked out»: ts_naz_finalista asks about it)
                if 1 <= lvl and last["round"] != "Final" and self.winner(last) not in (None, c):
                    w = self.winner(last)
                    faced = [x for g in games for x in (g["home"], g["away"]) if x not in (c, w)]
                    went_far = [x for g in e.games if order.get(g["round"], 0) >= lvl for x in (g["home"], g["away"]) if x not in (c, w)]
                    self.ask("ts_naz_eliminata", (e.comp, e.year, c), e, f"Chi ha eliminato {t.il(c)} {e.ai}?", t.club(w),
                             [t.club(x) for x in dict.fromkeys([*faced, *went_far])], fame=fame, head=5,
                             script=f"{self.score(last)}, {round_it(last['round'])} {e.dei}.", entities=self.ents(e, t.cid(c), t.cid(w)),
                             sources=[t.src_game(last)])
            # against whom a known player scored: one opponent only, the other teams he met as near misses
            vs = defaultdict(set)
            team_of = {}
            for g in e.games:
                for _, club, p, own, _ in self.goals[g["gid"]]:
                    if not own:
                        vs[p].add(g["away"] if club == g["home"] else g["home"])
                        team_of[p] = club
            for p, opp in vs.items():
                if len(opp) != 1 or not t.known(p) or not t.is_notable(p) or t.fame(p) < 70:
                    continue
                c = team_of[p]
                met = [x for g in e.games if c in (g["home"], g["away"]) for x in (g["home"], g["away"]) if x != c and x not in opp]
                if len(set(met)) < 2:
                    continue
                others = [x for x in teams if x != c and x not in opp and x not in met]
                r = random.Random(f"vs-{k}-{p}")
                r.shuffle(others)
                o = next(iter(opp))
                self.ask("ts_naz_vittima", (e.comp, e.year, p), e, f"Contro quale nazionale ha segnato {t.pname(p)} {e.ai}?", t.club(o),
                         [t.club(x) for x in dict.fromkeys([*met, *others])], fame=t.fame(p), head=None,
                         script=f"{t.pname(p)} ({t.club(c)}) segnò {e.ai} solo contro {t.il(o)}.", entities=self.ents(e, t.pid(p), t.cid(o)))

    def sent_off(self) -> None:
        t = self.t
        for k, e in enumerate(self.eds):
            reds = {p: g for g in e.games for _, _, p in self.reds[g["gid"]]}
            pool = [p for p in self.ed_players(k) if p not in reds]
            for p, g in reds.items():
                if not t.known(p) or not t.is_notable(p):
                    continue
                self.ask("ts_naz_espulso", (e.comp, e.year, p), e, f"Chi di questi giocatori è stato espulso {e.ai}?", t.pname(p),
                         [t.pname(q) for q in self.peers(p, pool, (e.comp, e.year, p))], fame=t.fame(p),
                         script=f"{t.pname(p)} espulso in {self.score(g)} ({round_it(g['round'])}, {date_it(g['date'])}).",
                         entities=self.ents(e, t.pid(p)), sources=[t.src_game(g)])

    def coaches(self) -> None:
        t = self.t
        ct = {}  # (edition idx, nation) -> coach (one for the whole tournament)
        for k, e in enumerate(self.eds):
            names = defaultdict(set)
            for g in e.games:
                names[g["home"]].add(g["hman"])
                names[g["away"]].add(g["aman"])
            for c, ns in names.items():
                if len(ns) == 1 and None not in ns:
                    ct[(k, c)] = next(iter(ns))
        for (k, c), name in ct.items():
            e = self.eds[k]
            # the teams that went far (quarter-finals) or that everybody follows: a coach of Togo is not a question
            far = {x for g in e.games if g["round"] in ("Quarter-Finals", "Semi-Finals", "Final") for x in (g["home"], g["away"])}
            if c not in far and t.club(c) not in BIG:
                continue
            same = [n for (kk, cc), n in ct.items() if cc == c and n != name]  # the other coaches of that team: the near misses
            rest = [n for (kk, cc), n in ct.items() if kk == k and cc != c and n != name and (cc in far or t.club(cc) in BIG)]
            r = random.Random(f"ct-{k}-{c}")
            r.shuffle(rest)
            self.ask("ts_naz_ct", (e.comp, e.year, c), e, f"Chi era il commissario tecnico {t.di(c)} {e.ai}?", name, [*dict.fromkeys(same), *rest],
                     fame=80, head=None, script=f"{name} guidava {t.il(c)} {e.ai}.", entities=self.ents(e, t.cid(c)))

    def senior(self) -> set[int]:
        """v28 (SPEC §0.15): players who took the field for a senior national team at a World Cup or a Euro. Transfermarkt's
        `international_caps` counts the player's current national team, which for a young one is the under-21 (Tresoldi:
        24): caps and international goals are used only for these players."""
        if not hasattr(self, "_senior"):
            ids = {int(p) for (p,) in self.t.q("select distinct pid from pres join gm using(gid) where gm.comp in ('FIWC','EURO')")}
            for m in intl.load()["matches"]:
                for lu in m["lineups"].values():
                    ids |= {int(p["id"][5:]) for p in lu if p["id"].startswith("tm:p:") and (p["start"] or p.get("on"))}
                for xs in m.get("played", {}).values():
                    ids |= {int(i[5:]) for i in xs if i.startswith("tm:p:")}
            self._senior = ids
        return self._senior

    def caps(self) -> None:
        """International caps and goals (Transfermarkt, 6 July 2026): who has more among four players of one country."""
        t = self.t
        rows = t.q("""select player_id, international_caps, international_goals, country_of_citizenship from players
                      where international_caps >= 10 and country_of_citizenship is not null""")
        by = defaultdict(list)
        caps, goals = {}, {}
        for pid, c, g, nat in rows:
            pid = int(pid)
            if t.is_notable(pid) and t.fame(pid) >= 60 and pid in self.senior():
                by[t.players[pid]["nat"] if pid in t.players else nat].append(pid)
                caps[pid], goals[pid] = int(c), int(g or 0)
        for nat, pids in by.items():
            if len(pids) < 8:
                continue
            for what, val, unit, lim in (("presenze", caps, "presenze", 30), ("gol", goals, "gol", 10)):
                cand = [p for p in pids if val[p] >= lim]
                r = random.Random(f"caps-{nat}-{what}")
                made = 0
                for p in sorted(cand, key=lambda x: (-t.fame(x), x)):
                    if made >= 4:
                        break
                    # three players of the same country, as famous, each at least 10% below the answer
                    lower = [q for q in cand if q != p and val[q] <= val[p] * 0.9]
                    near = t.near_in_fame(t.fame(p), lower)[:8]
                    if len(near) < 3:
                        continue
                    pick = r.sample(near, 3)
                    vals = sorted([val[q] for q in pick])
                    if any(b - a < max(2, 0.1 * b) for a, b in zip(vals, vals[1:])):
                        continue
                    made += 1
                    q = "più presenze" if what == "presenze" else "segnato più gol"
                    self.ask(f"ts_naz_{what}", (nat, p, what), None, f"Chi ha {q} con la propria nazionale? (Transfermarkt, dati al 6 luglio 2026)",
                             t.pname(p), [t.pname(x) for x in pick], fame=t.fame(p), year=2026, head=None,
                             script="; ".join(f"{t.pname(x)} {val[x]} {unit}" for x in sorted([p, *pick], key=lambda x: -val[x])) + " in nazionale.",
                             entities=["comp:FIWC", "comp:EURO", t.pid(p), *(t.pid(x) for x in pick)])

    def prizes(self) -> None:
        t = self.t
        winners = self.aw["pallone"]
        for y, p in sorted(winners.items()):
            yob = t.players[p]["dob"].year if t.players[p]["dob"] else 1985
            # contemporaries as famous: within five years of age, not the winner of that year
            pool = [q for q in t.notable if q != p and t.players[q]["dob"] and abs(t.players[q]["dob"].year - yob) <= 5
                    and 20 <= y - t.players[q]["dob"].year <= 36 and t.fame(q) >= 85]
            # other winners first: Wikidata winners of other years are of the same standing
            others = [q for yy, q in winners.items() if q != p and abs(yy - y) <= 6]
            wrong = [t.pname(q) for q in dict.fromkeys([*others, *t.near_in_fame(t.fame(p), pool, seed=("bo", y))])]
            self.ask("ts_pallone_oro", y, None, f"Chi ha vinto il Pallone d'oro {y}?", t.pname(p), wrong, fame=95, year=y, head=6,
                     script=f"Pallone d'oro {y}: {t.pname(p)}.", entities=["comp:PREMI", t.pid(p)], sources=[SRC_WIKIDATA, t.src_player(p)])
        for y, p in sorted(self.aw["scarpa"].items()):
            season = y - 1
            goals = {int(a): int(b) for a, b in t.q(f"""select pg.pid, sum(pg.goals) from pg join gm using(gid)
                      where gm.comp in ('IT1','GB1','ES1','L1','FR1') and gm.season = {season} group by 1""")}
            near = [q for q, _ in sorted(goals.items(), key=lambda x: -x[1]) if q != p and t.known(q)][:6]
            self.ask("ts_scarpa_oro", y, None, f"Chi ha vinto la Scarpa d'oro europea della stagione {season_label(season)}?", t.pname(p),
                     [t.pname(q) for q in near], fame=92, year=season, head=5,
                     script=f"Scarpa d'oro {season_label(season)}: {t.pname(p)}, {goals[p]} gol in campionato. Poi " +
                     ", ".join(f"{t.pname(q)} ({goals[q]})" for q in near[:3]) + ".",
                     entities=["comp:PREMI", t.pid(p)], sources=[SRC_WIKIDATA, SRC_DATASET])

    # ------------------------------------------------------------------ Dal Dischetto, La Decina, L'Asta
    def add_rank(self, gen, key, title, definition, unit, values: dict[int, float], *, w, comps, min10=2, max_ties=6) -> None:
        t = self.t
        rows = [(t.pid(p), t.pname(p), v, None) for p, v in values.items()]
        rk = ranking(rows, max_ties=max_ties)
        if not rk or any(not t.known(int(r["id"].split(":")[-1])) for r in rk):
            return
        tenth = [r for r in rk if r["rank"] == 10]
        if not tenth or tenth[0]["value"] < min10:
            return
        top3 = ", ".join(f"{r['name']} ({int(r['value'])})" for r in rk[:3])
        it = base(gen, key, year=w[0], year_max=w[1], fame=72, entities=[*(f"comp:{c}" for c in comps), *(r["id"] for r in rk)],
                  sources=[SRC_DATASET], script=f"{title}: sul podio {top3}.")
        it.update({"title": title, "definition": definition, "unit": unit, "ranking": rk, "snapshot": SNAPSHOT,
                   "hint": f"Il 1° ha {int(rk[0]['value'])} {unit}, il 10° ne ha {int(tenth[0]['value'])}."})
        self.dischetto.append(it)

    def add_set(self, gen, key, title, description, pids, *, w, comps) -> None:
        t = self.t
        n = len(pids)
        if not ASTA_RANGE[0] <= n <= ASTA_RANGE[1] or not self.named(pids):
            return
        mem = sorted(({"id": t.pid(p), "name": t.pname(p)} for p in pids), key=lambda x: x["name"])
        it = base(gen, key, year=w[0], year_max=w[1], fame=72, entities=[*(f"comp:{c}" for c in comps), *(m["id"] for m in mem)],
                  sources=[SRC_DATASET], script=f"{n} risposte valide: {', '.join(m['name'] for m in mem)}.")
        it.update({"title": title, "description": description, "members": mem})
        self.sets.append(it)

    def windows(self):
        """(comps, editions, label): each competition, all its editions or the recent ones; the two together."""
        for comp in NAT:
            eds = [k for k, e in enumerate(self.eds) if e.comp == comp]
            for cut in (0, 1, 2):
                sub = eds[cut:]
                if len(sub) >= 3:
                    a, b = self.eds[sub[0]], self.eds[sub[-1]]
                    yield (comp,), sub, f"{NAME[comp]} {a.year}–{b.year}", (a.real_year, b.real_year)
        both = [k for k, e in enumerate(self.eds) if e.real_year >= 2014]
        ys = [self.eds[k].year for k in both]
        yield NAT, both, f"Mondiali ed Europei {min(ys)}–{max(ys)}", (min(self.eds[k].real_year for k in both), max(self.eds[k].real_year for k in both))

    def lists(self) -> None:
        t = self.t
        for comps, eds, label, w in self.windows():
            tag = "_".join(comps)
            goals, ass, yel = Counter(), Counter(), Counter()
            by_team = defaultdict(lambda: defaultdict(int))  # nation -> scorer -> goals
            for k in eds:
                for g in self.eds[k].games:
                    for _, club, p, own, _ in self.goals[g["gid"]]:
                        if not own:
                            goals[p] += 1
                            by_team[club][p] += 1
                for (kk, p), n in self.assists.items():
                    if kk == k:
                        ass[p] += n
                for (kk, p), n in self.yellows.items():
                    if kk == k:
                        yel[p] += n
            dfn = f"{label}, fasi finali · serie di rigori e autogol esclusi"
            if len(comps) == 2 or len(eds) < sum(1 for e in self.eds if e.comp == comps[0]):
                # all the editions of one competition: already a ranking of gen_lists (dis_tournament_scorers)
                self.add_rank("dis_naz_marcatori", (tag, w), f"I 10 migliori marcatori: {label}", dfn, "gol", dict(goals), w=w, comps=comps, min10=3)
            if all(k in self.full for k in eds):
                self.add_rank("dis_naz_assist", (tag, w), f"I 10 giocatori con più assist: {label}", f"{label}, fasi finali · assist registrati da Transfermarkt",
                              "assist", dict(ass), w=w, comps=comps, min10=2)
            self.add_rank("dis_naz_gialli", (tag, w), f"I 10 giocatori più ammoniti: {label}", f"{label}, fasi finali · ammonizioni (la seconda gialla che espelle esclusa)",
                          "ammonizioni", dict(yel), w=w, comps=comps, min10=2, max_ties=8)
            for club, sc in by_team.items():
                pids = sorted(sc)
                self.add_set("set_naz_marcatori", (tag, w, club), f"Marcatori {t.di(club)}: {label}",
                             f"Ogni giocatore che ha segnato almeno un gol con la maglia {t.di(club)} nelle fasi finali ({label}); autogol esclusi.",
                             pids, w=w, comps=comps)
                self.add_rank("dis_naz_squadra", (tag, w, club), f"I 10 migliori marcatori {t.di(club)}: {label}", dfn, "gol", dict(sc), w=w, comps=comps,
                              min10=1, max_ties=6)

    def lists_more(self) -> None:
        """v18: more sets and rankings on the same tournaments (each a different question, never a copy):
        per window penalty scorers, headers, players sent off; per edition the scorers of the knockout rounds, the
        players with two goals or more, the assists and the bookings; the scorers of both tournaments."""
        t = self.t
        pen_set = {(gid, p) for gid, gl in self.goals.items() for _, _, p, own, pen in gl if pen and not own}
        head = {r for r in t.q("select gid, pid from goal where header and not own")}
        for comps, eds, label, w in self.windows():
            tag = "_".join(comps)
            pens, heads, reds = Counter(), Counter(), set()
            for k in eds:
                for g in self.eds[k].games:
                    for _, _, p, own, pen in self.goals[g["gid"]]:
                        if own:
                            continue
                        if pen:
                            pens[p] += 1
                        if (g["gid"], p) in head:
                            heads[p] += 1
                    reds.update(p for _, _, p in self.reds[g["gid"]])
            self.add_set("set_naz_rigori", (tag, w), f"Hanno segnato su rigore: {label}",
                         f"Ogni giocatore che ha segnato almeno un rigore in partita nelle fasi finali ({label}); le serie di rigori non contano.",
                         sorted(pens), w=w, comps=comps)
            if all(k in self.full for k in eds):
                self.add_set("set_naz_testa", (tag, w), f"Hanno segnato di testa: {label}",
                             f"Ogni giocatore che ha segnato almeno un gol di testa nelle fasi finali ({label}), secondo Transfermarkt.",
                             sorted(heads), w=w, comps=comps)
            self.add_set("set_naz_espulsi", (tag, w), f"Espulsi: {label}",
                         f"Ogni giocatore espulso (rosso diretto o doppia ammonizione) nelle fasi finali ({label}).", sorted(reds), w=w, comps=comps)
            if all(k in self.full for k in eds):
                self.add_rank("dis_naz_testa", (tag, w), f"I 10 giocatori con più gol di testa: {label}", f"{label}, fasi finali · gol di testa secondo Transfermarkt",
                              "gol", dict(heads), w=w, comps=comps, min10=1, max_ties=8)
        for k, e in enumerate(self.eds):
            w = (e.real_year, e.real_year)
            ko, goals = set(), Counter()
            for g in e.games:
                for p in self.scorers(g):
                    goals[p] += 1
                    if g["round"] in KO:
                        ko.add(p)
            self.add_set("set_naz_eliminazione", (e.comp, e.year), f"Marcatori della fase a eliminazione diretta {e.dei}",
                         f"Ogni giocatore che ha segnato dal primo turno a eliminazione diretta alla finale {e.dei}; autogol e serie di rigori esclusi.",
                         sorted(ko), w=w, comps=(e.comp,))
            self.add_set("set_naz_doppietta", (e.comp, e.year), f"Almeno due gol {e.ai}",
                         f"Ogni giocatore che ha segnato almeno due gol {e.ai}; autogol e serie di rigori esclusi.",
                         sorted(p for p, n in goals.items() if n >= 2), w=w, comps=(e.comp,))
            ass = {p: n for (kk, p), n in self.assists.items() if kk == k}
            yel = {p: n for (kk, p), n in self.yellows.items() if kk == k}
            if k in self.full:
                self.add_rank("dis_naz_assist_edizione", (e.comp, e.year), f"I 10 giocatori con più assist {e.ai}", f"{e.name}, assist registrati da Transfermarkt",
                              "assist", ass, w=w, comps=(e.comp,), min10=1, max_ties=8)
            self.add_rank("dis_naz_gialli_edizione", (e.comp, e.year), f"I 10 giocatori più ammoniti {e.ai}", f"{e.name}, ammonizioni (la seconda gialla che espelle esclusa)",
                          "ammonizioni", yel, w=w, comps=(e.comp,), min10=1, max_ties=8)
        # the scorers of both tournaments, from 2014 (v26: the 2026 World Cup is complete, SPEC §0.12)
        wc_y = max(e.real_year for e in self.eds if e.comp == "FIWC")
        eu_y = max(e.real_year for e in self.eds if e.comp == "EURO")
        wc = {p for e in self.eds if e.comp == "FIWC" and e.real_year >= 2014 for g in e.games for p in self.scorers(g)}
        eu = {p for e in self.eds if e.comp == "EURO" and e.real_year >= 2016 for g in e.games for p in self.scorers(g)}
        top = max(wc_y, eu_y)
        self.add_set("set_naz_entrambi", f"2014-{top}", f"In gol sia ai Mondiali sia agli Europei (2014–{top})",
                     f"Ogni giocatore che ha segnato almeno un gol ai Mondiali 2014–{wc_y} e almeno uno agli Europei 2016–{eu_y}; autogol esclusi.",
                     sorted(wc & eu), w=(2014, top), comps=NAT)
        del pen_set

    # ------------------------------------------------------------------ Testa a Testa
    def chains(self) -> None:
        t = self.t
        te = Testa(t)
        rows = t.q("select player_id, international_caps, international_goals from players where international_caps >= 5")
        caps, goals = {}, {}
        for pid, c, g in rows:
            pid = int(pid)
            if t.is_notable(pid) and t.fame(pid) >= 75 and pid in self.senior():
                caps[pid] = int(c)
                if (g or 0) >= 3:
                    goals[pid] = int(g)
        tour = Counter()
        for e in self.eds:
            for g in e.games:
                tour.update(p for p in self.scorers(g) if t.known(p) and t.is_notable(p) and t.fame(p) >= 70)
        stats = [
            ("presenze_naz", "Presenze in nazionale (al 6 luglio 2026)", "Partite giocate con la nazionale maggiore, secondo Transfermarkt (dati al 6 luglio 2026).",
             "presenze", caps, lambda n: f"{n} presenze", 60),
            ("gol_naz", "Gol in nazionale (al 6 luglio 2026)", "Gol segnati con la nazionale maggiore, secondo Transfermarkt (dati al 6 luglio 2026).",
             "gol", goals, lambda n: f"{n} gol", 60),
            ("gol_tornei", f"Gol ai Mondiali e agli Europei ({min(e.year for e in self.eds)}–{max(e.year for e in self.eds)})",
             (f"Gol nelle fasi finali dei Mondiali 2006–{max(e.real_year for e in self.eds if e.comp == 'FIWC')} e degli Europei "
              f"2008–{max(e.real_year for e in self.eds if e.comp == 'EURO')}; serie di rigori e autogol esclusi."),
             "gol", dict(tour), lambda n: f"{n} gol", 40),
        ]
        for stat, title, definition, unit, values, label, want in stats:
            used: dict[int, int] = defaultdict(int)
            r = random.Random(f"testa-naz-{stat}")
            made = tries = 0
            while made < want and tries < want * 30:
                tries += 1
                ch = te.chain(values, "rel", r, used)
                if not ch:
                    continue
                for p in ch:
                    used[p] += 1
                made += 1
                chain = [{"id": t.pid(p), "name": t.pname(p), "value": values[p], "label": label(values[p])} for p in ch]
                it = base(f"testa_{stat}", ("naz", stat, *ch), year=2006, year_max=2026, fame=round(sum(t.fame(p) for p in ch) / len(ch)),
                          entities=["comp:FIWC", "comp:EURO", *(t.pid(p) for p in ch)], sources=[SRC_DATASET],
                          script=f"{title}: " + " · ".join(f"{c['name']} {c['label']}" for c in chain) + ".")
                it.update({"title": title, "definition": definition, "unit": unit, "chain": chain})
                self.testa.append(it)

    # ------------------------------------------------------------------ La Formazione, La Maglia: the 2026 World Cup
    # ------------------------------------------------------------------ v19: the line-ups of the World Cups and the Euros (intl.py)
    def intl_people(self) -> None:
        """Every player of the line-up sources: name, fame (Transfermarkt's, or from his starts in the tournaments)."""
        t = self.t
        self.ilu = intl.load()
        starts, team_of = Counter(), {}
        for m in self.ilu["matches"]:
            for side, lu in m["lineups"].items():
                for p in lu:
                    if p["start"]:
                        starts[p["id"]] += 1
                    team_of[p["id"]] = m[side]
        self.ifame, self.iname = {}, {}
        for pid, n in starts.items():
            big = nat_it(team_of[pid]) in BIG
            proxy = min(85, 35 + 4 * n + (15 if big else 0))
            if pid.startswith("tm:p:"):
                tid = int(pid.split(":")[2])
                self.ifame[pid] = max(t.fame(tid), proxy)
                self.iname[pid] = t.pname(tid)
            else:
                self.ifame[pid] = proxy
                self.iname[pid] = self.ilu["people"][pid]["name"]
        for lu in (lu for m in self.ilu["matches"] for lu in m["lineups"].values()):
            for p in lu:
                self.iname.setdefault(p["id"], self.ilu["people"].get(p["id"], {}).get("name") or p["name"])
                self.ifame.setdefault(p["id"], 35)
        self.gm = {g["gid"]: g for g in t.games("comp in ('FIWC','EURO')")}

    def intl_matches(self, knockout: bool = True):
        """(match, TM game, edition) of the sources with both line-ups, knockout rounds only by default."""
        for m in self.ilu["matches"]:
            g = self.gm.get(m["gid"])
            if not g or len(m["lineups"]) != 2 or (knockout and g["round"] not in KO):
                continue
            yield m, g

    def side_players(self, m: dict, side: str) -> list[dict]:
        return [{"id": p["id"], "name": self.iname[p["id"]], "num": p["num"], "pos": p["pos"], "fame": self.ifame[p["id"]],
                 "notable": self.ifame[p["id"]] >= 55} for p in m["lineups"][side] if p["start"]]

    def intl_formazione(self) -> list[dict]:
        """La Formazione on the knockout games of the World Cups 2006–2022 and the Euros 2008–2024 (v19, user's request):
        until 2012 only games between great teams; from 2014 any knockout game. The five to find are balanced between
        the two sides (gen_matches.lineup_item): a game where one side is far better known is left out."""
        t = self.t
        out = []
        for m, g in self.intl_matches():
            year = int(m["year"])
            names = {t.club(g["home"]), t.club(g["away"])}
            if year <= 2012 and not names <= BIG:
                continue
            teams = []
            for club in (g["home"], g["away"]):
                side = "home" if m.get("tm_home") == club else "away"
                pl = self.side_players(m, side)
                n = Counter(GROUP.get(p["pos"]) for p in pl)
                form = f"{n['DEF']}-{n['MID']}-{n['ATT']}" if n["DEF"] + n["MID"] + n["ATT"] == 10 else ""
                teams.append((t.cid(club), t.club(club), form, pl))
            src = SRC_WC if m["comp"] == "FIWC" else SRC_EURO
            gen = "formazione_mondiale" if m["comp"] == "FIWC" else "formazione_europeo"
            for variant in ((0, 1) if names <= BIG else (0,)):
                it = lineup_item(gen, (g["gid"], variant) if variant else g["gid"], teams, variant=variant, seed=g["gid"], year=g["date"].year,
                                 fame=90 if names <= BIG else 75, entities=[f"comp:{g['comp']}", t.cid(g["home"]), t.cid(g["away"])],
                                 sources=[src, t.src_game(g)], title=self.score(g), date=date_it(g["date"]), competition=t.ctx(g),
                                 script=f"Le formazioni titolari di {self.score(g)} ({t.ctx(g)}, {date_it(g['date'])}).")
                if it:
                    out.append(it)
        return out

    def intl_more(self) -> None:
        """More questions from the line-ups: who started a final; the starting eleven of a great team in a final or a
        semi-final (L'Asta); the shirt number of a known player at a tournament (La Maglia)."""
        t = self.t
        for m, g in self.intl_matches():
            e = self.ed_of.get(g["gid"])
            if not e or g["round"] not in ("Final", "Semi-Finals"):
                continue
            for club in (g["home"], g["away"]):
                if t.club(club) not in BIG:
                    continue
                side = "home" if m.get("tm_home") == club else "away"
                xi = self.side_players(m, side)
                # La Decina / L'Asta: the eleven
                rnd = "nella finale" if g["round"] == "Final" else "in semifinale"
                self.add_set_ids("set_naz_titolari", (g["gid"], club), f"I titolari {t.di(club)} {rnd} {e.dei}",
                                 f"Gli undici che partirono dall'inizio in {self.score(g)} ({t.ctx(g)}).", [p["id"] for p in xi],
                                 w=(g["date"].year, g["date"].year), comps=(g["comp"],), src=SRC_WC if m["comp"] == "FIWC" else SRC_EURO)
                # Tiro Secco: who started the final, against team-mates of the tournament who did not
                if g["round"] != "Final":
                    continue
                starters = {p["id"] for p in xi}
                team_name = m[side]
                mates = {p["id"] for mm in self.ilu["matches"] if mm["year"] == m["year"] and mm["comp"] == m["comp"]
                         for s2, lu in mm["lineups"].items() if mm[s2] == team_name for p in lu if p["id"] not in starters}
                for p in sorted(xi, key=lambda x: -x["fame"])[:3]:
                    wrong = sorted(mates, key=lambda x: (abs(self.ifame[x] - p["fame"]), x))
                    self.ask("ts_naz_titolare", (g["gid"], p["id"]), e, f"Quale di questi giocatori era titolare {t.di(club)} nella finale {e.dei}?",
                             p["name"], [self.iname[x] for x in wrong], fame=p["fame"], head=5,
                             script=f"Titolari {t.di(club)} nella finale {e.dei}: " + ", ".join(x["name"] for x in xi) + ".",
                             entities=self.ents(e, t.cid(club), p["id"]), sources=[SRC_WC if m["comp"] == "FIWC" else SRC_EURO, t.src_game(g)])

    def intl_maglia(self) -> list[dict]:
        """La Maglia: the number of a known player with his national team at one tournament (same in every game)."""
        t = self.t
        nums, role, team = defaultdict(Counter), defaultdict(Counter), {}
        for m in self.ilu["matches"]:
            g = self.gm.get(m["gid"])
            if not g:
                continue
            for side, lu in m["lineups"].items():
                for p in lu:
                    if p["num"]:
                        k = (m["comp"], m["year"], m[side], p["id"])
                        nums[k][p["num"]] += 1
                        if p["start"] and p["pos"] in GROUP:
                            role[k][GROUP[p["pos"]]] += 1
                        team[k] = m["tm_home"] if side == "home" else m["tm_away"]
        out = []
        for (comp, year, tname, pid), c in nums.items():
            if len(c) != 1 or not role[(comp, year, tname, pid)] or self.ifame.get(pid, 0) < 70:
                continue
            (num, n), = c.items()
            group = role[(comp, year, tname, pid)].most_common(1)[0][0]
            kind = maglia_kind(num, group)
            if kind is None or n < 2 or (num in CLASSIC and group in CLASSIC[num] and num not in (10, 7)):
                continue
            club = team[(comp, year, tname, pid)]
            ed = f"{NAME[comp]} {2020 if comp == 'EURO' and year == 2020 else year}"
            ai = ("ai " if comp == "FIWC" else "agli ") + ed
            gen = {"anomala": "maglia_anomala", "pesante": "maglia_pesante"}.get(kind, "maglia_numero") + "@nazionale"
            name = self.iname[pid]
            it = base(gen, (comp, year, club, pid), year=year if not (comp == "EURO" and year == 2020) else 2021, fame=self.ifame[pid],
                      entities=[f"comp:{comp}", t.cid(club), pid], sources=[SRC_WC if comp == "FIWC" else SRC_EURO],
                      script=f"{ai.capitalize()} {name} ({ROLE_IT[group]}) indossava il numero {num} {t.di(club)}.")
            it.update({"player": name, "team": t.club(club), "season": ed, "question": f"Che numero di maglia aveva {name} {t.con(club)} {ai}?",
                       "answer": {"kind": "number", "value": num, "display": str(num)}, "role": group})
            out.append(it)
        # the same player with the same number at several tournaments is one question: the latest one
        best = {}
        for it in sorted(out, key=lambda x: -x["yearMin"]):
            best.setdefault((it["player"], it["team"], it["answer"]["value"]), it)
        return list(best.values())

    def wc2026(self) -> tuple[list[dict], list[dict]]:
        """The only national tournament of the dataset with line-ups (group stage, up to 28 June 2026).

        La Formazione (v18): every game of the World Cup whose two line-ups have five known players to find, and the games
        of the great teams again with a different five.
        La Maglia: the number of a known player at the tournament, the same in every game he played, never banal."""
        t = self.t
        lu_ok = {r[0] for r in t.q("select gid from g_lu_ok")}
        games = [g for g in t.games(f"comp = 'FIWC' and season = 2025 and gid < {GID_OF}") if g["gid"] in lu_ok and g["ev_ok"]]
        formazione = self.intl_formazione()
        # La Maglia
        ids = ",".join(str(g["gid"]) for g in games)
        nums, roles = defaultdict(Counter), defaultdict(Counter)
        for club, pid, num, starter, pos in t.q(f"select club, pid, num, starter, pos from lu where gid in ({ids}) and num is not null"):
            nums[(int(club), int(pid))][int(num)] += 1
            if starter and pos in GROUP:
                roles[(int(club), int(pid))][GROUP[pos]] += 1
        played = defaultdict(int)
        for club, pid in t.q(f"select club, pid from pres where gid in ({ids})"):
            played[(int(club), int(pid))] += 1
        maglia = []
        for (club, pid), c in nums.items():
            if len(c) != 1 or not roles[(club, pid)] or not t.known(pid) or not t.is_notable(pid) or t.fame(pid) < 70:
                continue
            (num, _), = c.items()
            group = roles[(club, pid)].most_common(1)[0][0]
            kind = maglia_kind(num, group)
            if kind is None or played[(club, pid)] < 2 or (num in CLASSIC and group in CLASSIC[num] and num not in (10, 7)):
                continue  # a 4 on a defender is a guess; a 10, a 7 or a number out of its role is a memory
            gen = {"anomala": "maglia_anomala", "pesante": "maglia_pesante"}.get(kind, "maglia_numero") + "@nazionale"
            it = base(gen, ("FIWC", 2026, club, pid), year=2026, fame=t.fame(pid), entities=["comp:FIWC", t.cid(club), t.pid(pid)],
                      sources=[t.src_player(pid), SRC_DATASET],
                      script=f"Ai Mondiali 2026 {t.pname(pid)} ({ROLE_IT[group]}) indossava il numero {num} {t.di(club)}.")
            it.update({"player": t.pname(pid), "team": t.club(club), "season": "Mondiali 2026",
                       "question": f"Che numero di maglia aveva {t.pname(pid)} {t.con(club)} ai Mondiali 2026?",
                       "answer": {"kind": "number", "value": num, "display": str(num)}, "role": group})
            maglia.append(it)
        return formazione, sorted(maglia, key=lambda x: (-x["fame"], x["id"]))

    def add_set_ids(self, gen, key, title, description, ids: list[str], *, w, comps, src) -> None:
        """A set of people given by entity id (line-up sources: some of them are not in Transfermarkt)."""
        n = len(ids)
        if not ASTA_RANGE[0] <= n <= ASTA_RANGE[1]:
            return
        mem = sorted(({"id": i, "name": self.iname[i]} for i in ids), key=lambda x: x["name"])
        it = base(gen, key, year=w[0], year_max=w[1], fame=80, entities=[*(f"comp:{c}" for c in comps), *ids], sources=[src, SRC_DATASET],
                  script=f"{n} risposte valide: {', '.join(m['name'] for m in mem)}.")
        it.update({"title": title, "description": description, "members": mem})
        self.sets.append(it)

    def run(self) -> dict[str, list[dict]]:
        self.intl_people()
        for fn in (self.finals, self.top_scorers, self.hat_tricks, self.knockouts, self.journeys, self.sent_off, self.coaches, self.caps,
                   self.prizes, self.lists, self.lists_more, self.chains):
            fn()
        self.intl_more()
        formazione, maglia = self.wc2026()
        # the same player with the same number at several tournaments (2026 included) is one question: the latest one
        best: dict[tuple, dict] = {}
        for it in sorted(maglia + self.intl_maglia(), key=lambda x: (-x["yearMin"], x["id"])):
            best.setdefault((it["player"], it["team"], it["answer"]["value"]), it)
        maglia = sorted(best.values(), key=lambda x: (-x["fame"], x["id"]))
        decina = [dict(it, id=it["id"] + "d") for it in self.sets if DECINA_RANGE[0] <= len(it["members"]) <= DECINA_RANGE[1]]
        return {"tiro_secco": self.ts, "dischetto": self.dischetto, "decina": decina, "asta": self.sets, "testa_a_testa": self.testa,
                "formazione": formazione, "maglia": maglia}


def generate(t: TM) -> dict[str, list[dict]]:
    return Nazionali(t).run()


if __name__ == "__main__":
    import json
    import sys

    out = generate(TM())
    for g, items in out.items():
        print(g, len(items), Counter(it["generator"] for it in items).most_common())
    if "-v" in sys.argv:
        for it in out["tiro_secco"][:: max(1, len(out["tiro_secco"]) // 40)]:
            print(json.dumps({k: it[k] for k in ("question", "options", "correct")}, ensure_ascii=False))

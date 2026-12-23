"""Questions on the history of the Serie A (SPEC §0.17, M03): scorers counted goal by goal from data/static/club_history.json.

Every generator id starts with `st_`: generate.py gives these questions an allowance of their own (CLUB_HIST_CAPS). What a
question may say:

- only the Serie A with a single table, from 1929/30: the one competition whose expected matches come from outside the source
  (facts.SERIE_A_SIZE). No «of all time», no «in all competitions»: the seasons are always in the text;
- a goal is a goal of the match: own goals, matches awarded by decision, play-offs and the 1945/46 championship (Divisione
  Nazionale) are left out, and the definition says so;
- a number is asked only if it is certain (facts.Totals): every ranking is settled down to its tenth place, every list has
  nobody who might belong to it and is missing.
"""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict

from . import wc_history
from .gen_lists import ASTA_RANGE
from .gen_testa import Testa
from .history import facts
from .history.build import norm as hnorm
from .history.clubs import BY_KEY, CLUBS
from .tm_core import TM, articled, base, norm, opts4, ranking

SRC = {"family": "wikipedia", "label": "Wikipedia in italiano, voci di stagione dei club (CC BY-SA 4.0)",
       "url": "https://it.wikipedia.org/wiki/Serie_A"}
FIRST, LAST = 1929, 2025
RULE = "autogol, spareggi e gare a tavolino esclusi"
SPANS = ((FIRST, LAST), (1946, LAST), (1980, LAST), (1990, LAST), (2000, LAST), (1929, 1959), (1946, 1979), (1960, 1989), (1980, 1999),
         (1950, 1959), (1960, 1969), (1970, 1979), (1980, 1989), (1990, 1999), (2000, 2009), (2010, 2019))
GOAL_STEPS = (100, 75, 60, 50, 40, 30, 25, 20)
MIN_FAME = 60


def season_it(y: int) -> str:
    return f"{y}/{(y + 1) % 100:02d}"


def span_it(a: int, b: int) -> str:
    return f"dal {season_it(a)} al {season_it(b)}"


class Storia:
    def __init__(self, t: TM | None = None, data: dict | None = None):
        self.t, self.d = t, data or facts.load()
        self.people = self.d["people"]
        self.tot = facts.Totals(self.d)
        self.out: dict[str, list[dict]] = defaultdict(list)
        self._identities()
        self.near: dict[str, list[set[str]]] = defaultdict(list)
        self.today: set[str] = set()                                    # surnames of the players of the index
        self.last: dict[str, int] = {}                                  # the last season each man scored in the Serie A
        for (_, y, comp), row in self.tot.rows.items():
            if comp == "IT1":
                for p in row:
                    self.last[p] = max(y, self.last.get(p, 0))
        life = self.tot.total("IT1", FIRST, LAST)
        # how well known a scorer is: his goals in the Serie A (or his standing on Transfermarkt, if higher)
        self.fame = {p: min(92, 34 + round(5.2 * lo ** 0.5)) for p, (lo, hi) in life.items()}
        if t is not None:
            for p in self.fame:
                if self.ids[p].startswith("tm:p:"):
                    self.fame[p] = max(self.fame[p], t.fame(int(self.ids[p].split(":")[2])))

    # ---- people and clubs -------------------------------------------------------------------------------------------
    def _identities(self) -> None:
        """One person, one id across the app, the one it already asks him by: the Transfermarkt profile his Wikidata item
        names, if he is in the index of players; the person of the World Cup file with the same name and date of birth; the
        manager with the same Wikidata item; the profile all the same; else his own Wikidata item. The name is the title of
        his article, or the English label when only that one contains the name he played under (Mancini, for Alessandro
        Faiolhe Amantino); someone neither names is never an answer to write."""
        cup: dict[tuple, set[str]] = defaultdict(set)
        for i, v in wc_history.load()["people"].items():
            if v.get("dob"):
                cup[(hnorm(v["name"]), v["dob"])].add(i)
        bench = json.loads((facts.FILE.parent / "managers.json").read_text(encoding="utf-8"))["people"]
        mids = {norm(n): n for (n,) in self.t.q("""select distinct home_club_manager_name from games where home_club_manager_name is not null
                                                  union select distinct away_club_manager_name from games where away_club_manager_name is not null""")} if self.t else {}
        self.ids, self.names, self.surnames, self.alts, self.unwritten = {}, {}, {}, {}, set()
        for p, v in self.people.items():
            word = (hnorm(v.get("s") or v["n"]).split() or [""])[-1]
            name = next((n for n in (v["n"], v.get("en")) if n and word in hnorm(n).split()), None)
            if name is None:
                self.unwritten.add(p)
                name = v["n"]
            same = set().union(*(cup.get((hnorm(n), v.get("dob")), set()) for n in {v["n"], v.get("en") or v["n"]})) if v.get("dob") else set()
            boss = {mids[x] for x in bench.get(p, {}).get("labels", []) if x in mids}
            tm = int(v["tm"]) if v.get("tm") and self.t is not None and self.t.known(int(v["tm"])) else None
            if tm is not None and tm in self.t.notable:
                self.ids[p], name = f"tm:p:{tm}", self.t.pname(tm)
                self.unwritten.discard(p)
            elif len(same) == 1:
                self.ids[p] = i = next(iter(same))
                name = self.cup_name(i, name)
            elif len(boss) == 1:
                name = next(iter(boss))
                self.ids[p] = TM.mid(name)
                self.unwritten.discard(p)
            elif tm is not None:
                self.ids[p], name = f"tm:p:{tm}", self.t.pname(tm)
                self.unwritten.discard(p)
            else:
                self.ids[p] = f"x:p:{p.lower()}" if p.startswith("Q") else f"x:p:it-{hnorm(p.split(':')[-1]).replace(' ', '-')}"
            self.names[p] = name
            self.alts[p] = [*sorted(same), *sorted(TM.mid(b) for b in boss), *([f"tm:p:{tm}"] if tm is not None else [])]
            self.surnames[p] = v.get("s") or name.split()[-1]
        n = Counter(self.ids.values())
        self.shared = {p for p, i in self.ids.items() if n[i] > 1}      # two items behind one profile: nobody's id
        m = Counter(i for v in self.alts.values() for i in set(v))
        self.alts = {p: [i for i in v if m[i] == 1 and i != self.ids[p] and n[i] == 0] for p, v in self.alts.items()}

    def cup_name(self, i: str, name: str) -> str:
        """An id the app already uses keeps the name it has there."""
        if i.startswith("tm:p:"):
            return self.t.pname(int(i.split(":")[2])) if self.t is not None and self.t.known(int(i.split(":")[2])) else name
        return wc_history.load()["people"][i]["name"]

    def index(self) -> dict[str, dict]:
        """What the index of names must know of the new people: the surname they played under, the other spellings."""
        out = {}
        for p, v in self.people.items():
            if self.ids[p].startswith("x:p:") and p not in self.unwritten:
                out[self.ids[p]] = {"family": self.surnames[p], "aliases": sorted({x for x in (v.get("en"), v["n"]) if x and hnorm(x) != hnorm(self.names[p])})}
        return out

    def ok(self, pids) -> bool:
        """Every one of them can be an answer: a linked article (a real identity), one id, no two with the same name."""
        pids = list(pids)
        return all(p.startswith("Q") and p not in self.shared and p not in self.unwritten for p in pids) and len({hnorm(self.names[p]) for p in pids}) == len(pids)

    def cid(self, key: str) -> str:
        c = BY_KEY[key]
        return f"tm:c:{c.tm}" if c.tm else f"x:c:{key}"

    def club(self, prep: str, key: str) -> str:
        return articled(prep, BY_KEY[key].name)

    def ents(self, clubs=(), pids=()) -> list[str]:
        return ["comp:IT1", *(self.cid(c) for c in clubs), *(self.ids[p] for p in pids)]

    def namesake(self, p: str) -> bool:
        """His surname alone already names a player of today (Weah, Chiesa, Maldini): the judge wants his full name."""
        from .generate import index_norm

        if self.t is None or self.ids[p].startswith("tm:p:") and int(self.ids[p].split(":")[2]) in self.t.notable:
            return False
        if not self.today:
            self.today = {index_norm(self.t.surname(q)) for q in self.t.notable}
        return index_norm(self.surnames[p]) in self.today

    def playable(self, game: str, pids, alike: float) -> bool:
        """Names a player can find: at least half scored in the Serie A from 1970 on, half are known scorers and at most a
        quarter need the full name; and not nearly the list of another question of the same game (shared names over all)."""
        s = set(pids)
        alone = [p for p in s if self.namesake(p)]
        if len(alone) * 4 > len(s):
            return False
        # judged on his full name alone, Enrico Chiesa would also take the «Federico Chiesa» written for his son
        family = Counter(hnorm(self.surnames[p]) for p in s)
        if any(family[hnorm(self.surnames[p])] > 1 for p in alone):
            return False
        if sum(self.last[p] >= 1970 for p in s) * 2 < len(s) or sum(self.fame[p] >= 60 for p in s) * 2 < len(s):
            return False
        if any(len(s & o) / len(s | o) > alike for o in self.near[game]):
            return False
        self.near[game].append(s)
        return True

    # ---- rankings (Dal Dischetto) -------------------------------------------------------------------------------------
    def add_rank(self, gen: str, key, title: str, definition: str, tot: dict[str, tuple[int, int]], w: tuple[int, int], clubs=(), min10: int = 3,
                 fame: int = 76) -> None:
        top = sorted((hi for lo, hi in tot.values()), reverse=True)
        los = sorted((lo for lo, hi in tot.values()), reverse=True)
        if len(top) < 12 or los[9] < min10:
            return
        sure = self.tot.settled(tot, los[9])                # everyone who might stand at the tenth place or above
        if sure is None or not self.ok(sure):
            return
        rk = ranking([(p, self.names[p], n, None) for p, n in sure.items()], max_ties=5, min_len=10)
        if not rk or rk[-1]["rank"] != 10:
            return
        pids = [r["id"] for r in rk]
        if not self.playable("dischetto", pids, 0.6):
            return
        for r in rk:
            r["id"] = self.ids[r["id"]]
        top3 = ", ".join(f"{r['name']} ({r['value']})" for r in rk[:3])
        it = base(gen, key, year=w[0], year_max=w[1], fame=fame, entities=self.ents(clubs, pids), sources=[SRC], script=f"{title}: sul podio {top3}.")
        it.update({"title": title, "definition": definition, "unit": "gol", "ranking": rk, "snapshot": f"{w[1] + 1}-06-30",
                   "hint": f"Il 1° ha {rk[0]['value']} gol, il 10° ne ha {rk[-1]['value']}."})
        self.out["dischetto"].append(it)

    def rankings(self) -> None:
        for a, b in SPANS:
            if self.tot.complete("IT1", a, b):
                self.add_rank("st_dis_serie_a", (a, b), f"I 10 migliori marcatori della Serie A ({span_it(a, b)})",
                              f"Serie A a girone unico, {span_it(a, b)} · {RULE}", self.tot.total("IT1", a, b), (a, b), min10=10, fame=86)
        for c in CLUBS:
            ys = self.tot.years(c.key)
            for a, b in SPANS:
                mine = [y for y in ys if a <= y <= b]
                if len(mine) < 5 or not self.tot.complete("IT1", a, b, c.key):
                    continue
                y0, y1 = mine[0], mine[-1]
                self.add_rank("st_dis_club", (c.key, y0, y1), f"I 10 migliori marcatori {self.club('di', c.key)} in Serie A ({span_it(y0, y1)})",
                              f"Gol in Serie A {self.club('con', c.key)}, {span_it(y0, y1)} · {RULE}",
                              self.tot.total("IT1", y0, y1, (c.key,)), (y0, y1), clubs=(c.key,), min10=5, fame=82 if c.first else 66)
        for y in range(1946, 2012):
            if self.tot.complete("IT1", y, y):
                self.add_rank("st_dis_stagione", y, f"I 10 migliori marcatori della Serie A {season_it(y)}",
                              f"Serie A {season_it(y)} · {RULE}", self.tot.total("IT1", y, y), (y, y), min10=5, fame=60 + (y - 1946) // 4)

    # ---- lists (L'Asta, La Decina) --------------------------------------------------------------------------------------
    def add_set(self, gen: str, key, title: str, description: str, pids, w: tuple[int, int], clubs=(), fame: int = 74) -> None:
        pids = sorted(set(pids))
        if not ASTA_RANGE[0] <= len(pids) <= ASTA_RANGE[1] or not self.ok(pids) or not self.playable("asta", pids, 0.55):
            return
        mem = sorted(({"id": self.ids[p], "name": self.names[p]} for p in pids), key=lambda x: x["name"])
        it = base(gen, key, year=w[0], year_max=w[1], fame=fame, entities=self.ents(clubs, pids), sources=[SRC],
                  script=f"{len(mem)} risposte valide: {', '.join(m['name'] for m in mem)}.")
        it.update({"title": title, "description": description, "members": mem})
        self.out["asta"].append(it)

    def at_least(self, tot: dict[str, tuple[int, int]], n: int) -> list[str] | None:
        """Who has at least n goals; None if somebody might."""
        if any(lo < n <= hi for lo, hi in tot.values()):
            return None
        return [p for p, (lo, _) in tot.items() if lo >= n]

    def lists(self) -> None:
        for a, b in SPANS:
            if self.tot.complete("IT1", a, b):
                tot = self.tot.total("IT1", a, b)
                for n in (200, 150, 125, 100, 75, 60, 50):
                    who = self.at_least(tot, n)
                    if who:
                        self.add_set("st_set_gol_serie_a", (a, b, n), f"Giocatori con almeno {n} gol in Serie A ({span_it(a, b)})", f"Serie A a girone unico · {RULE}.",
                                     who, (a, b), fame=84)
        clubs = [c for c in CLUBS if len(self.tot.years(c.key)) >= 5]
        for c in clubs:
            ys = self.tot.years(c.key)
            for a, b in SPANS:
                mine = [y for y in ys if a <= y <= b]
                if len(mine) < 5 or not self.tot.complete("IT1", a, b, c.key):
                    continue
                y0, y1 = mine[0], mine[-1]
                tot = self.tot.total("IT1", y0, y1, (c.key,))
                done = 0
                for n in GOAL_STEPS:
                    who = self.at_least(tot, n)
                    if who and 8 <= len(who) <= 24 and done < 2:
                        self.add_set("st_set_gol_club", (c.key, y0, y1, n), f"Giocatori con almeno {n} gol {self.club('con', c.key)} in Serie A ({span_it(y0, y1)})",
                                     f"{RULE[0].upper()}{RULE[1:]}.", who, (y0, y1), clubs=(c.key,), fame=80 if c.first else 64)
                        done += 1
        # scorers for both clubs: nobody on the edge (an open goal could add a name)
        first = [c.key for c in CLUBS if c.first]
        tots = {k: self.tot.total("IT1", FIRST, LAST, (k,)) for k in first if self.tot.complete("IT1", FIRST, LAST, k)}
        for i, a in enumerate(first):
            for b in first[i + 1:]:
                if a not in tots or b not in tots:
                    continue
                for n in (1, 5, 10):
                    x, y = tots[a], tots[b]
                    both = [p for p in set(x) & set(y)]
                    if any(min(x[p][1], y[p][1]) >= n > min(x[p][0], y[p][0]) for p in both):
                        continue
                    who = [p for p in both if min(x[p][0], y[p][0]) >= n]
                    if not 8 <= len(who) <= 24:
                        continue
                    what = "Giocatori che hanno segnato" if n == 1 else f"Giocatori con almeno {n} gol"
                    self.add_set("st_set_doppi", (a, b, n), f"{what} in Serie A sia {self.club('con', a)} sia {self.club('con', b)} ({span_it(FIRST, LAST)})",
                                 f"{RULE[0].upper()}{RULE[1:]}.", who, (FIRST, LAST), clubs=(a, b), fame=80)

    # ---- Tiro Secco -----------------------------------------------------------------------------------------------------
    def ask(self, gen: str, key, y: int, question: str, pid: str, wrong: list[str], *, script: str, clubs=()) -> None:
        wrong = [p for p in dict.fromkeys(wrong) if p != pid and self.ok([p, pid])]
        o = opts4(self.names[pid], [self.names[p] for p in wrong], f"{gen}-{key}", 5)
        if not o:
            return
        it = base(gen, key, year=y, fame=self.fame[pid], entities=self.ents(clubs, [pid]), sources=[SRC], script=script)
        it.update({"question": question, "options": o[0], "correct": o[1], "archetype": 2, "tag": "campioni"})
        self.out["tiro_secco"].append(it)

    def best(self, tot: dict[str, tuple[int, int]]) -> tuple[str, list[str]] | None:
        """The one top scorer nobody can share the place with, and the others from the nearest down."""
        rows = sorted(tot.items(), key=lambda kv: (-kv[1][0], kv[0]))
        if len(rows) < 5:
            return None
        p, (lo, hi) = rows[0]
        if lo != hi or any(h >= lo for _, (_, h) in rows[1:]):
            return None
        return p, [q for q, (a, b) in rows[1:] if a == b]

    def quiz(self) -> None:
        for y in range(1946, 2012):
            if not self.tot.complete("IT1", y, y):
                continue
            tot = self.tot.total("IT1", y, y)
            b = self.best(tot)
            if b and self.fame[b[0]] >= MIN_FAME:
                p, rest = b
                line = "; ".join(f"{self.names[q]} {tot[q][0]}" for q in rest[:3])
                self.ask("st_capocannoniere", y, y, f"Chi fu il capocannoniere della Serie A {season_it(y)}?", p, rest[:8],
                         script=f"Serie A {season_it(y)}: {self.names[p]} {tot[p][0]} gol; poi {line}.")
        for c in CLUBS:
            if not c.first:
                continue
            for y in self.tot.years(c.key):
                if not 1960 <= y < 2012 or not self.tot.complete("IT1", y, y, c.key):
                    continue
                tot = self.tot.total("IT1", y, y, (c.key,))
                b = self.best(tot)
                if not b or tot[b[0]][0] < 8 or self.fame[b[0]] < MIN_FAME + 5:
                    continue
                p, rest = b
                rest = sorted(rest[:9], key=lambda q: abs(self.fame[q] - self.fame[p]))
                line = "; ".join(f"{self.names[q]} {tot[q][0]}" for q in sorted(rest, key=lambda q: -tot[q][0])[:3])
                self.ask("st_bomber_club", (c.key, y), y, f"Chi segnò più gol {self.club('con', c.key)} nella Serie A {season_it(y)}?", p, rest,
                         script=f"{c.name} {season_it(y)}, gol in Serie A: {self.names[p]} {tot[p][0]}; {line}.", clubs=(c.key,))

    # ---- Testa a Testa --------------------------------------------------------------------------------------------------
    def chains(self) -> None:
        for a, b, want in ((FIRST, LAST, 24), (1980, LAST, 16)):
            if not self.tot.complete("IT1", a, b):
                continue
            tot = {p: lo for p, (lo, hi) in self.tot.total("IT1", a, b).items() if lo == hi and lo >= 20}
            pool = sorted((p for p in tot if self.fame[p] >= 72 and self.ok([p])), key=lambda p: (-self.fame[p], p))
            names = Counter(hnorm(self.names[p]) for p in pool)
            pool = [p for p in pool if names[hnorm(self.names[p])] == 1]
            r, used, seen, made = random.Random(f"st-testa-{a}-{b}"), Counter(), set(), 0
            for _ in range(6000):
                free = [p for p in pool if used[p] < 4]
                if made >= want or len(free) < 27:
                    break
                ch, dirs = [r.choice(free)], []
                for step in range(8):
                    nxt = [p for p in free if p not in ch and Testa.gap_ok("rel", step, tot[ch[-1]], tot[p])
                           and not (len(dirs) >= 2 and dirs[-1] == dirs[-2] == (tot[p] > tot[ch[-1]]))]
                    if not nxt:
                        break
                    ch.append(r.choice(nxt))
                    dirs.append(tot[ch[-1]] > tot[ch[-2]])
                if len(ch) != 9 or tuple(ch) in seen or all(dirs) or not any(dirs):
                    continue
                seen.add(tuple(ch))
                used.update(ch)
                made += 1
                chain = [{"id": self.ids[p], "name": self.names[p], "value": tot[p], "label": f"{tot[p]} gol"} for p in ch]
                title = f"Gol in Serie A ({span_it(a, b)})"
                it = base("st_testa_gol", (a, b, *ch), year=a, year_max=b, fame=round(sum(self.fame[p] for p in ch) / 9), entities=self.ents((), ch),
                          sources=[SRC], script=f"{title}: " + " · ".join(f"{c['name']} {c['label']}" for c in chain) + ".")
                it.update({"title": title, "definition": f"Gol nella Serie A a girone unico, {span_it(a, b)}; {RULE}.", "unit": "gol", "chain": chain})
                self.out["testa_a_testa"].append(it)

    def run(self) -> dict[str, list[dict]]:
        self.rankings()
        self.lists()
        self.quiz()
        self.chains()
        from .gen_lists import DECINA_RANGE
        self.out["decina"] = [it for it in self.out["asta"] if DECINA_RANGE[0] <= len(it["members"]) <= DECINA_RANGE[1]]
        gone = {it["id"] for it in self.out["decina"]}
        self.out["asta"] = [it for it in self.out["asta"] if it["id"] not in gone]
        return dict(self.out)


INDEX: dict[str, dict] = {}                                 # what generate.build_entities needs to know of the new people
ALTS: dict[str, list[str]] = {}                             # the other ids of the same man (his entry as a manager…)


def settle_ids(packs: dict[str, list[dict]], index: set[str]) -> None:
    """A man the index of names already holds is asked by the id he has there. Montella is a manager in the index and a
    player in the World Cup file, which has given way to him: only the first id lets «Montella» alone be right."""
    to = {i: next(a for a in alts if a in index) for i, alts in ALTS.items() if i not in index and any(a in index for a in alts)}

    def swap(x):
        if isinstance(x, dict):
            return {k: to.get(v, v) if k == "id" and isinstance(v, str) else swap(v) for k, v in x.items()}
        if isinstance(x, list):
            return [to.get(v, v) if isinstance(v, str) else swap(v) for v in x]
        return x

    for items in packs.values():
        for n, it in enumerate(items):
            if it["generator"].startswith("st_"):
                items[n] = swap(it)


def generate(t: TM) -> dict[str, list[dict]]:
    s = Storia(t)
    out = s.run()
    INDEX.clear()
    INDEX.update(s.index())
    ALTS.clear()
    ALTS.update({s.ids[p]: v for p, v in s.alts.items() if v and p not in s.shared})
    return out

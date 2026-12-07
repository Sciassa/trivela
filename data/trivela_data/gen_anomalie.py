"""Tiro Secco, rare records (SPEC §4.1): multiple-choice questions on genuinely rare, counter-intuitive facts.

They used to be a game of their own (L'Anomalia Statistica) and are now one family of Tiro Secco questions, tagged "record".

Every question has one option for which the record is true and three options for which it is false on the same data.
Only events that happen a handful of times per season in the whole of Europe's top flights qualify: a goalkeeper
scoring, an own goal and a goal in the same game, a substitute sent off minutes after coming on, a starter sent off
inside the first minutes, three red cards for one team, a defender's hat-trick, a player who wore both shirts in the
home-and-away games of the same tie. Common events (any substitute scoring, a defender with six goals in a season, a
forward without a goal, 100 games without a red card) were removed because they are not anomalies.

Claims about "never" only rest on seasons where every game has the data they need (goals, line-ups, cards), and the
distractors are checked on the same facts. Missed penalties are not in the dataset (only shoot-out kicks are), so no
question about them is made.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict

from .gen_quiz import Quiz
from .tm_core import IN_COMP, L5, SRC_DATASET, base, date_it, opts4, season_label

COMPS = (*L5, "CL")
POS_LINE = {"Goalkeeper": "Goalkeeper", "Centre-Back": "Defender", "Left-Back": "Defender", "Right-Back": "Defender", "Sweeper": "Defender",
            "Defender": "Defender", "Defensive Midfield": "Midfield", "Central Midfield": "Midfield", "Attacking Midfield": "Midfield",
            "Left Midfield": "Midfield", "Right Midfield": "Midfield", "Midfield": "Midfield", "midfield": "Midfield",
            "Centre-Forward": "Attack", "Second Striker": "Attack", "Left Winger": "Attack", "Right Winger": "Attack", "Attack": "Attack"}
SING = {"Defender": "difensore", "Midfield": "centrocampista", "Attack": "attaccante", "Goalkeeper": "portiere"}
WORD = {1: "un gol", 2: "due gol", 3: "tre gol", 4: "quattro gol"}
# one question per rare event (SPEC §4.2, v10): six variants of the same fact with other company were six times the same
# question, and the second time everybody remembers the answer
MAX_VARIANTS = 1


def cl_note(comp: str) -> str:
    """The dataset has no Champions League qualifiers: claims on the whole competition say so (v28)."""
    return " (qualificazioni escluse)" if comp == "CL" else ""


def span(comp: str, w: tuple[int, int]) -> str:
    return f"stagioni {season_label(w[0])}–{season_label(w[1])}" + (", qualificazioni escluse" if comp == "CL" else "")


def longest_run(ok: dict[int, bool], min_seasons: int) -> tuple[int, int] | None:
    best, run = None, []
    for s in sorted(ok):
        if ok[s]:
            run.append(s)
            if best is None or len(run) > len(best):
                best = list(run)
        else:
            run = []
    return (best[0], best[-1]) if best and len(best) >= min_seasons else None


def triples(ds: list, v: int) -> list[list]:
    """Up to v distinct triples of distractors: disjoint ones when the pool allows, otherwise sliding windows."""
    if len(ds) < 3:
        return []
    stride = 3 if len(ds) >= 3 * v else 1
    return [ds[k * stride:k * stride + 3] for k in range(v) if k * stride + 3 <= len(ds)]


class Anomalie(Quiz):
    def __init__(self, t):
        super().__init__(t)
        q = t.q
        cmp = ",".join(f"'{c}'" for c in COMPS)
        self.cmp = cmp
        self.line = {pid: p["line"] for pid, p in t.players.items()}
        self.subin = {(int(g), int(p)) for g, p in q("select gid, pin from sub")}
        # the role he played on the day, from the line-up (the player's file only has his role today: Llorente, a midfielder
        # in 2020/21, is a full-back now). Substitutes have their bench role.
        self.gline = {(int(g), int(p)): POS_LINE.get(pos) for g, p, pos in q("select gid, pid, pos from lu where pos is not null")}
        # appearances per (pid, comp, season)
        self.apps = defaultdict(int)
        for pid, comp, season, n in q(f"select p.pid, gm.comp, gm.season, count(*) from pres p join gm using(gid) where gm.comp in ({cmp}) group by 1, 2, 3"):
            self.apps[(int(pid), comp, int(season))] += int(n)
        self.seasons_of = defaultdict(set)  # (pid, comp) -> seasons he played
        for (pid, comp, season) in self.apps:
            self.seasons_of[(pid, comp)].add(season)
        # a game's cards are trusted only where the two records agree: card events and the appearance rows give the same totals
        self.cards_ok = {int(r[0]) for r in q("""select gm.gid from gm
            join (select gid, sum(yc) y, sum(rc) r from apx group by 1) a using(gid)
            join (select gid, count(*) filter (where descr ilike '%yellow card%' or descr ilike 'Second yellow%') y,
                         count(*) filter (where descr ilike 'Red card%') r from ev where type = 'Cards' group by 1) e using(gid)
            where a.y = e.y and a.r = e.r""")}
        self.apps_ok = defaultdict(int)  # appearances in games with trusted cards
        ok_ids = ",".join(str(g) for g in self.cards_ok) or "0"
        for pid, comp, season, n in q(f"select p.pid, gm.comp, gm.season, count(*) from pres p join gm using(gid) where gm.comp in ({cmp}) and p.gid in ({ok_ids}) group by 1, 2, 3"):
            self.apps_ok[(int(pid), comp, int(season))] = int(n)
        # assists (v28): from the goal events of complete reports, with the appearance rows as a second count; a claim on
        # assists stands only where the two agree (`gk_assist`)
        self.assists = defaultdict(int)
        for pid, comp, season, n in q(f"""select e.player_assist_id, gm.comp, gm.season, count(*) from game_events e
                join gm on gm.gid = cast(e.game_id as bigint) where gm.ev_ok and e.type = 'Goals' and e.player_assist_id is not null
                and e.description not ilike '%own-goal%' and gm.comp in ({cmp}) group by 1, 2, 3"""):
            self.assists[(int(pid), comp, int(season))] = int(n)
        self.assists_rows = defaultdict(int)
        for pid, comp, season, n in q(f"select a.pid, gm.comp, gm.season, sum(a.assists) from apx a join gm using(gid) where gm.comp in ({cmp}) group by 1, 2, 3"):
            self.assists_rows[(int(pid), comp, int(season))] = int(n or 0)
        self.red_ev = defaultdict(int)  # (pid, comp) -> red cards in the events
        for pid, comp, n in q(f"select r.pid, gm.comp, count(*) from red r join gm using(gid) where gm.comp in ({cmp}) group by 1, 2"):
            self.red_ev[(int(pid), comp)] = int(n)
        # v28 (SPEC §4.2): «never» is proven player by player. Every game of the window in which he may have played (any
        # source names him, or his club played it without a complete report of who took the field) must carry the data
        # the record needs, and the record must not hold in any of them, read on the raw events (incomplete games too)
        self.ev_goals = defaultdict(list)  # gid -> [(minute, club, pid, own)]
        for gid, minute, club, pid, own in q("select gid, minute, club, pid, own from goal0"):
            self.ev_goals[int(gid)].append((int(minute), int(club), int(pid) if pid is not None else None, bool(own)))
        self.sub_min = defaultdict(dict)  # gid -> pid -> minute he came on
        for gid, pid, minute in q("select gid, pin, min(minute) from sub group by 1, 2"):
            self.sub_min[int(gid)][int(pid)] = int(minute)
        self.red_min = defaultdict(dict)  # gid -> pid -> minute of his red card
        for gid, pid, minute in q("select gid, pid, min(minute) from red group by 1, 2"):
            self.red_min[int(gid)][int(pid)] = int(minute)
        self.starter = defaultdict(set)
        for gid, pid in q("select gid, pid from lu where starter"):
            self.starter[int(gid)].add(int(pid))
        self.seen_in = defaultdict(set)  # pid -> games in which any source names him
        self.clubs_in = defaultdict(set)  # (pid, comp, season) -> clubs any source puts him with
        for pid, gid, club in q("""select pid, gid, club from lu union select pin, gid, club from sub union
                                   select pid, gid, club from ev where pid is not null union select pid, gid, club from apx"""):
            g = self.G.get(int(gid))
            if g is None or pid is None:
                continue
            self.seen_in[int(pid)].add(int(gid))
            if club is not None:
                self.clubs_in[(int(pid), g["comp"], g["season"])].add(int(club))
        # who took the field is known: complete line-ups, or appearance rows for eleven players a side
        self.known_xi = set(self.lu_ok) | {int(r[0]) for r in q("""select a.gid from apx a join gm using(gid) group by a.gid, gm.home, gm.away
            having count(*) filter (where a.club = gm.home) >= 11 and count(*) filter (where a.club = gm.away) >= 11""")}
        # seasons in which every game carries the data a claim needs
        apx_games = {int(r[0]) for r in q("select gid from apchk where n >= 22")}
        games_by = defaultdict(list)
        for g in self.G.values():
            games_by[(g["comp"], g["season"])].append(g["gid"])
        self.games_by = games_by
        self.ok = {}
        for comp in COMPS:
            pres = t.valid_seasons(comp, None, "pres")
            goal = t.valid_seasons(comp, None, "goal")
            apxv = {s: all(gid in apx_games for gid in games_by[(comp, s)]) for s in pres}
            self.ok[comp] = {"pres": pres, "goal": goal, "apx": {s: pres[s] and apxv[s] for s in pres},
                            "ast": {s: pres[s] and goal.get(s, False) for s in pres}}

    # ------------------------------------------------------------------ certainty of «never» (v28)
    NEED = {"goal": ("goal",), "sub_goal": ("goal", "lu"), "card": ("lu", "cards"), "pres": ("lu",)}

    def complete(self, gid: int, kind: str) -> bool:
        need = self.NEED[kind]
        return (("goal" not in need or gid in self.goal_ok) and ("lu" not in need or gid in self.lu_ok)
                and ("cards" not in need or gid in self.cards_ok))

    def rec_window(self, comp: str, kind: str) -> tuple[int, int] | None:
        """The seasons a record is asked on: complete competition-seasons (no game missing); for the records that need
        line-ups, only seasons that have them (2012/13 has none)."""
        ok = {}
        for (c, s), gs in self.games_by.items():
            if c != comp:
                continue
            full = self.t.season_full(c, s)
            if kind != "goal":
                full = full and any(g in self.lu_ok for g in gs)
            ok[s] = full
        return longest_run(ok, 5)

    def maybe_played(self, pid: int, gid: int) -> bool:
        g = self.G[gid]
        if gid in self.seen_in.get(pid, ()):
            return True
        if gid in self.known_xi:
            return False
        clubs = self.clubs_in.get((pid, g["comp"], g["season"]), set())
        return not clubs or bool(clubs & {g["home"], g["away"]})

    def never(self, pid: int, comp: str, w: tuple[int, int], kind: str, holds) -> bool:
        """Certainly never: in every game of `comp` in the window he may have played, the data are complete and `holds`
        is false."""
        if not hasattr(self, "_unknown_xi"):
            self._unknown_xi = defaultdict(list)
            for (c, s), gs in self.games_by.items():
                self._unknown_xi[(c, s)] = [g for g in gs if g not in self.known_xi]
        games = {g for g in self.seen_in.get(pid, ()) if self.G[g]["comp"] == comp and w[0] <= self.G[g]["season"] <= w[1]}
        for s in range(w[0], w[1] + 1):
            games |= {g for g in self._unknown_xi.get((comp, s), ()) if self.maybe_played(pid, g)}
        return all(self.complete(g, kind) and not holds(pid, g) for g in games)

    def goals_of(self, pid: int, gid: int) -> int:
        return sum(1 for x in self.ev_goals.get(gid, ()) if x[2] == pid and not x[3])

    def came_on(self, pid: int, gid: int) -> bool:
        return pid in self.sub_min.get(gid, {}) and pid not in self.starter.get(gid, set())

    # ------------------------------------------------------------------ helpers
    def add_an(self, gen: str, key, question: str, correct: str, distractors: list[str], *, year: int, fame: int, script: str,
               entities: list[str], comp: str, sources: list[dict], kind: str) -> bool:
        same = self.t.homonyms(comp)  # v28: a name two players of the competition share is never an option
        if correct in same:
            return False
        o = opts4(correct, [d for d in distractors if d not in same], f"{gen}-{key}")
        if not o:
            return False
        g = gen if comp in ("IT1", "CL") else f"{gen}@estero"
        it = base(g, key, year=year, fame=fame, entities=[f"comp:{comp}", *entities], sources=sources, script=script)
        it.update({"question": question, "options": o[0], "correct": o[1], "archetype": 5, "tag": "record"})
        self.out.append(it)
        return True

    def emit(self, gen: str, key, question: str, correct: str, ds: list[str], v: int, **kw) -> int:
        """One question per distinct triple of distractors (the same rare fact, different company)."""
        n = 0
        for k, trio in enumerate(triples(ds, v)):
            n += self.add_an(gen, (*key, k), question, correct, trio, **kw)
        return n

    def pool(self, pid: int, comp: str, season: int, line: str | None, k: int = 80) -> list[int]:
        """Known players of the same age group who played in the comp around that season (same role when given), as famous
        as the answer: closest in fame first. Three stars around an unknown name gave the answer away (SPEC §4.2, v10)."""
        t = self.t
        yob = (t.players[pid]["dob"] or dt.date(1990, 1, 1)).year
        cand = set()
        for s in (season - 1, season, season + 1):
            cand |= self.season_players.get((comp, s), set())
        cand.discard(pid)
        ok = [p for p in cand if t.is_notable(p) and t.players[p]["dob"] and abs(t.players[p]["dob"].year - yob) <= 6
              and (line is None or self.line.get(p) == line)]
        return t.near_in_fame(t.fame(pid), ok, seed=(pid, comp, line))[:k]

    def window(self, comp: str, kind: str, min_seasons: int = 5):
        return longest_run(self.ok[comp][kind], min_seasons)

    def distractors(self, pid: int, comp: str, season: int, owners: set[int], check, line: str | None = None, n: int = 14,
                    near: set[int] | None = None) -> list[str]:
        """Known players for whom the record is false, as famous as the right answer. Same role (SPEC §4.2, v7.2): a striker
        is never hidden among three goalkeepers; only when a role has too few, any role.

        `near` are the near misses (SPEC §4.2, v10): players who came close to the record without reaching it, e.g. a
        defender with many goals but never two in one game. They come first, so that the wrong options are not
        recognisable as wrong at a glance."""
        t = self.t

        def pick(role: str | None) -> list[str]:
            ds: list[str] = []
            close = [q for q in (near or ()) if q != pid and t.is_notable(q) and (q, comp) in self.seasons_of
                     and (role is None or self.line.get(q) == role)]
            for q in [*t.near_in_fame(t.fame(pid), close, seed=(pid, comp, "near")), *self.pool(pid, comp, season, role)]:
                name = t.pname(q)
                if q not in owners and name not in ds and name not in t.homonyms(comp) and check(q, comp):
                    ds.append(name)
                if len(ds) >= n:
                    break
            return ds

        if line is not None:
            return pick(line)
        same = pick(self.line.get(pid))
        return same if len(same) >= 3 else pick(None)

    def record(self, comp: str, kind: str, holds, good=None):
        """The window of a record and, in it, every game where it holds for each player (raw events). `good(pid, gid)`
        narrows the games that can make the right answer (complete data, the role of the question)."""
        w = self.rec_window(comp, kind)
        if not w:
            return None, {}, {}
        hits = defaultdict(list)
        for s in range(w[0], w[1] + 1):
            for gid in sorted(self.games_by.get((comp, s), ()), key=lambda g: (self.G[g]["date"], g)):
                cands = ({x[2] for x in self.ev_goals.get(gid, ()) if x[2]} | set(self.sub_min.get(gid, {}))
                         | set(self.red_min.get(gid, {})) | self.starter.get(gid, set()))
                for pid in cands:
                    if holds(pid, gid):
                        hits[pid].append(gid)
        best = {}
        for pid, gids in hits.items():
            ok = [g for g in gids if self.complete(g, kind) and (good is None or good(pid, g))]
            if ok and self.t.is_notable(pid):
                best[pid] = ok[0]
        return w, hits, best

    # ------------------------------------------------------------------ goals in a single game
    def multi_goals(self, gen: str, line: str | None, min_goals: int, as_sub: bool, subject: str, what: str, kind: str, v: int) -> None:
        t = self.t
        rk = "sub_goal" if as_sub else "goal"

        def holds(pid: int, gid: int) -> bool:
            return self.goals_of(pid, gid) >= min_goals and (not as_sub or self.came_on(pid, gid))

        def good(pid: int, gid: int) -> bool:
            # the record holds only if he had that role both that day and today (SPEC §4.2, v25)
            return line is None or (self.line.get(pid) == line and self.gline.get((gid, pid)) == line)
        for comp in COMPS:
            w, hits, best = self.record(comp, rk, holds, good)
            if not w:
                continue
            owners = set(hits)  # whoever did it, in any role: never a wrong option
            # near misses: one goal short of the record in their best game (a defender's brace, for a hat-trick)
            near = set()
            if min_goals >= 2:
                for s in range(w[0], w[1] + 1):
                    for gid in self.games_by.get((comp, s), ()):
                        for x in self.ev_goals.get(gid, ()):
                            if x[2] and x[2] not in owners and self.goals_of(x[2], gid) == min_goals - 1 and (not as_sub or self.came_on(x[2], gid)):
                                near.add(x[2])
            check = lambda q, c, w=w: self.never(q, c, w, rk, holds)  # noqa: E731
            for pid, gid in sorted(best.items(), key=lambda kv: (-t.fame(kv[0]), kv[0])):
                g = self.G[gid]
                n = self.goals_of(pid, gid)
                ds = self.distractors(pid, comp, g["season"], owners, check, line, near=near)
                who = f"Quale di questi {subject} {what} {IN_COMP[comp]} ({span(comp, w)})?"
                self.emit(gen, (pid, comp), who, t.pname(pid), ds, v, year=g["date"].year, fame=t.fame(pid), entities=[t.pid(pid)], comp=comp,
                          sources=[t.src_game(g), t.src_player(pid)], kind=kind,
                          script=f"{t.pname(pid)} ({SING.get(self.line.get(pid), 'giocatore')}) ha segnato {WORD.get(n, f'{n} gol')} in {t.label(g)} ({t.ctx(g)}, {g['date'].day}/{g['date'].month}/{g['date'].year}).")

    # ------------------------------------------------------------------ an own goal and a goal in the same game
    def own_and_goal(self, v: int) -> None:
        t = self.t

        def holds(pid: int, gid: int) -> bool:
            ev = [x for x in self.ev_goals.get(gid, ()) if x[2] == pid]
            return any(x[3] for x in ev) and any(not x[3] for x in ev)
        for comp in COMPS:
            w, hits, best = self.record(comp, "goal", holds)
            if not w:
                continue
            owners = set(hits)
            near = set()  # players who scored an own goal in the comp, but never together with a goal of their own
            for s in range(w[0], w[1] + 1):
                for gid in self.games_by.get((comp, s), ()):
                    near |= {x[2] for x in self.ev_goals.get(gid, ()) if x[3] and x[2] and x[2] not in owners}
            check = lambda q, c, w=w: self.never(q, c, w, "goal", holds)  # noqa: E731
            for pid, gid in sorted(best.items(), key=lambda kv: (-t.fame(kv[0]), kv[0])):
                g = self.G[gid]
                ev = [x for x in self.ev_goals[gid] if x[2] == pid]
                gmin = min(x[0] for x in ev if not x[3])
                omin = min(x[0] for x in ev if x[3])
                ds = self.distractors(pid, comp, g["season"], owners, check, near=near)
                q = f"Quale di questi giocatori ha segnato un autogol e un gol per la propria squadra nella stessa partita {IN_COMP[comp]} ({span(comp, w)})?"
                self.emit("an_autogol_e_gol", (pid, comp), q, t.pname(pid), ds, v, year=g["date"].year, fame=t.fame(pid), entities=[t.pid(pid)], comp=comp,
                          sources=[t.src_game(g), t.src_player(pid)], kind="autogol",
                          script=f"{t.pname(pid)} in {t.label(g)} ({t.ctx(g)}, {date_it(g['date'])}): "
                                 + (f"gol per la propria squadra al {gmin}' e autogol al {omin}'." if gmin <= omin else f"autogol al {omin}' e gol per la propria squadra al {gmin}'."))

    # ------------------------------------------------------------------ a substitute who scores at once
    def flash_sub(self, limit: int, v: int) -> None:
        """A substitute who scored within `limit` minutes of coming on (same minute included)."""
        t = self.t

        def holds(pid: int, gid: int) -> bool:
            if not self.came_on(pid, gid):
                return False
            sm = self.sub_min[gid][pid]
            return any(x[2] == pid and not x[3] and 0 <= x[0] - sm <= limit for x in self.ev_goals.get(gid, ()))
        for comp in COMPS:
            w, hits, best = self.record(comp, "sub_goal", holds)
            if not w:
                continue
            owners = set(hits)
            near = set()  # substitutes who scored soon after coming on, but not that soon
            for s in range(w[0], w[1] + 1):
                for gid in self.games_by.get((comp, s), ()):
                    for x in self.ev_goals.get(gid, ()):
                        if x[2] and not x[3] and self.came_on(x[2], gid) and limit < x[0] - self.sub_min[gid][x[2]] <= 15:
                            near.add(x[2])
            near -= owners
            check = lambda q, c, w=w: self.never(q, c, w, "sub_goal", holds)  # noqa: E731
            for pid, gid in sorted(best.items(), key=lambda kv: (-t.fame(kv[0]), kv[0])):
                g = self.G[gid]
                sm = self.sub_min[gid][pid]
                gmin = min(x[0] for x in self.ev_goals[gid] if x[2] == pid and not x[3] and 0 <= x[0] - sm <= limit)
                ds = self.distractors(pid, comp, g["season"], owners, check, near=near)
                q = f"Quale di questi giocatori è entrato dalla panchina e ha segnato entro {limit} minuti dal suo ingresso {IN_COMP[comp]} ({span(comp, w)})?"
                when = "nello stesso minuto" if gmin == sm else f"{gmin - sm} minut{'o' if gmin - sm == 1 else 'i'} dopo"
                self.emit(f"an_gol_lampo_{limit}", (pid, comp), q, t.pname(pid), ds, v, year=g["date"].year, fame=t.fame(pid), entities=[t.pid(pid)], comp=comp,
                          sources=[t.src_game(g), t.src_player(pid)], kind="panchina",
                          script=f"{t.pname(pid)} in {t.label(g)} ({t.ctx(g)}, {date_it(g['date'])}): entrato al {sm}', gol al {gmin}' ({when}).")

    # ------------------------------------------------------------------ cards
    def sub_sent_off(self, lo: int, limit: int, v: int) -> None:
        """A substitute sent off less than `limit` minutes after coming on (the protagonist waited at least `lo` minutes, so the 5 and
        10 minute questions never repeat the same event). Everyone who did it within `limit` minutes is excluded from the distractors."""
        t = self.t

        def holds(pid: int, gid: int) -> bool:
            return self.came_on(pid, gid) and pid in self.red_min.get(gid, {}) and 0 <= self.red_min[gid][pid] - self.sub_min[gid][pid] < limit

        def good(pid: int, gid: int) -> bool:
            return self.red_min[gid][pid] - self.sub_min[gid][pid] >= lo
        for comp in COMPS:
            w, hits, best = self.record(comp, "card", holds, good)
            if not w:
                continue
            owners = set(hits)
            near = set()  # substitutes sent off later in the game
            for s in range(w[0], w[1] + 1):
                for gid in self.games_by.get((comp, s), ()):
                    for pid, rm in self.red_min.get(gid, {}).items():
                        if self.came_on(pid, gid) and limit <= rm - self.sub_min[gid][pid] <= 40:
                            near.add(pid)
            near -= owners
            check = lambda q, c, w=w: self.never(q, c, w, "card", holds)  # noqa: E731
            for pid, gid in sorted(best.items(), key=lambda kv: (-t.fame(kv[0]), kv[0])):
                g = self.G[gid]
                sm, rm = self.sub_min[gid][pid], self.red_min[gid][pid]
                ds = self.distractors(pid, comp, g["season"], owners, check, near=near)
                q = f"Quale di questi giocatori è stato espulso meno di {limit} minuti dopo essere entrato dalla panchina {IN_COMP[comp]} ({span(comp, w)})?"
                self.emit(f"an_subentrato_espulso_{limit}", (pid, comp), q, t.pname(pid), ds, v, year=g["date"].year, fame=t.fame(pid), entities=[t.pid(pid)], comp=comp,
                          sources=[t.src_game(g), t.src_player(pid)], kind="disciplina",
                          script=f"{t.pname(pid)} in {t.label(g)} ({t.ctx(g)}, {date_it(g['date'])}): entrato al {sm}', espulso al {rm}' ({rm - sm} minuti dopo).")

    def early_red(self, lo: int, limit: int, v: int) -> None:
        """A starter sent off within the first `limit` minutes (after minute `lo`, so the 5 and 10 minute questions never repeat an event)."""
        t = self.t

        def holds(pid: int, gid: int) -> bool:
            return pid in self.starter.get(gid, set()) and pid in self.red_min.get(gid, {}) and self.red_min[gid][pid] <= limit

        def good(pid: int, gid: int) -> bool:
            return self.red_min[gid][pid] > lo
        for comp in COMPS:
            w, hits, best = self.record(comp, "card", holds, good)
            if not w:
                continue
            owners = set(hits)
            near = set()  # starters sent off in the first half hour, but not that early
            for s in range(w[0], w[1] + 1):
                for gid in self.games_by.get((comp, s), ()):
                    for pid, m in self.red_min.get(gid, {}).items():
                        if pid in self.starter.get(gid, set()) and limit < m <= 30:
                            near.add(pid)
            near -= owners
            check = lambda q, c, w=w: self.never(q, c, w, "card", holds)  # noqa: E731
            for pid, gid in sorted(best.items(), key=lambda kv: (-t.fame(kv[0]), kv[0])):
                g = self.G[gid]
                m = self.red_min[gid][pid]
                ds = self.distractors(pid, comp, g["season"], owners, check, near=near)
                q = f"Quale di questi giocatori è stato espulso nei primi {limit} minuti di una partita {IN_COMP[comp]}, da titolare ({span(comp, w)})?"
                self.emit(f"an_espulso_presto_{limit}", (pid, comp), q, t.pname(pid), ds, v, year=g["date"].year, fame=t.fame(pid), entities=[t.pid(pid)], comp=comp,
                          sources=[t.src_game(g), t.src_player(pid)], kind="disciplina",
                          script=f"{t.pname(pid)} in {t.label(g)} ({t.ctx(g)}, {date_it(g['date'])}): espulso al {m}' di gioco, scendendo in campo dall'inizio.")

    def three_reds(self, v: int) -> None:
        """Games in which one team finished with three or more players sent off."""
        t = self.t
        per_team = defaultdict(int)
        for gid, club, n in t.q(f"select r.gid, r.club, count(*) from red r join gm on gm.gid = r.gid where gm.comp in ({self.cmp}) group by 1, 2"):
            per_team[(int(gid), int(club))] = int(n)
        worst = defaultdict(int)  # gid -> most reds for one team
        for (gid, club), n in per_team.items():
            worst[gid] = max(worst[gid], n)
        by_comp = defaultdict(list)  # comp -> games with exactly two reds for one team: the closest false options
        for gid, n in worst.items():
            if n == 2 and gid in self.cards_ok:
                by_comp[self.G[gid]["comp"]].append(gid)
        for comp in by_comp:
            by_comp[comp].sort()
        label = lambda g: f"{t.label(g)} · {season_label(g['season']) if g['comp'] in L5 or g['comp'] == 'CL' else g['date'].year}"  # noqa: E731
        for gid in sorted(g for g, n in worst.items() if n >= 3 and g in self.cards_ok):
            g = self.G[gid]
            comp = g["comp"]
            pool = [x for x in by_comp.get(comp, []) if x != gid]
            if len(pool) < 3:
                continue
            # distractors from the seasons closest to the answer (SPEC §4.2, v25): spread over the years, the one recent
            # season among three 2012/13 games gave the answer away
            pool.sort(key=lambda x: (abs(self.G[x]["season"] - g["season"]), (x * 2654435761 + gid) % 1000003))
            ds = [label(self.G[x]) for x in pool[:24]]
            hit = [c for (gg, c), n in per_team.items() if gg == gid and n >= 3][0]
            q = f"In quale di queste partite {IN_COMP[comp]}{cl_note(comp)} una stessa squadra ha finito con almeno tre giocatori espulsi?"
            reds = per_team[(gid, hit)]
            self.emit("an_tre_espulsi", (gid,), q, label(g), ds, v, year=g["date"].year, fame=70, entities=[t.cid(g["home"]), t.cid(g["away"])], comp=comp,
                      sources=[t.src_game(g)], kind="partita",
                      script=f"{t.label(g)} ({t.ctx(g)}, {date_it(g['date'])}): {t.il(hit)} ha chiuso la partita con {reds} giocatori espulsi.")

    # ------------------------------------------------------------------ the same man with both shirts of a double fixture
    def both_legs(self, v: int) -> None:
        t = self.t
        by = defaultdict(list)
        for pid, gid, club, comp, season, h, a in t.q(f"""select p.pid, p.gid, p.club, gm.comp, gm.season, gm.home, gm.away from pres p join gm using(gid)
                                                           where gm.comp in ({self.cmp})"""):
            by[(int(pid), comp, int(season))].append((int(gid), int(club), int(h), int(a)))
        events = {}
        owners = defaultdict(set)
        win = {comp: self.rec_window(comp, "pres") for comp in COMPS}
        for (pid, comp, season), lst in by.items():
            w = win.get(comp)
            if len(lst) < 2 or not w or not w[0] <= season <= w[1]:
                continue
            for i in range(len(lst)):
                for j in range(i + 1, len(lst)):
                    g1, c1, h1, a1 = lst[i]
                    g2, c2, h2, a2 = lst[j]
                    if g1 != g2 and c1 != c2 and {h1, a1} == {h2, a2} and {c1, c2} == {h1, a1}:
                        owners[comp].add(pid)
                        if t.is_notable(pid):
                            first, second = sorted(((self.G[g1]["date"], g1, c1), (self.G[g2]["date"], g2, c2)))
                            # once per player and competition: the question does not name the season
                            events.setdefault((pid, comp), (season, first, second))
        # near misses: players who changed club within the same season of the comp, without meeting their old team
        near = defaultdict(set)
        for (pid, comp, season), lst in by.items():
            if len({c for _g, c, _h, _a in lst}) >= 2:
                near[comp].add(pid)
        # every game of the window he may have played has complete line-ups: a pair hidden in an incomplete one is excluded
        check = lambda q, comp: q not in owners[comp] and self.never(q, comp, win[comp], "pres", lambda p, g: False)  # noqa: E731
        for (pid, comp), (season, (d1, g1, c1), (d2, g2, c2)) in sorted(events.items(), key=lambda kv: (-t.fame(kv[0][0]), kv[0])):
            ds = self.distractors(pid, comp, season, owners[comp], check, near=near[comp])
            ga, gb = self.G[g1], self.G[g2]
            q = (f"Quale di questi giocatori ha giocato per una squadra all'andata e per l'avversaria al ritorno, nelle due partite della stessa stagione "
                 f"tra le stesse due squadre {IN_COMP[comp]} ({span(comp, win[comp])})?")
            self.emit("an_andata_ritorno", (pid, comp), q, t.pname(pid), ds, v, year=season, fame=t.fame(pid), entities=[t.pid(pid)], comp=comp,
                      sources=[t.src_game(ga), t.src_game(gb), t.src_player(pid)], kind="mercato",
                      script=f"{t.pname(pid)} ha giocato {t.con(c1)} in {t.teams(ga)} ({date_it(d1)}) e {t.con(c2)} nel ritorno {t.teams(gb)} ({date_it(d2)}): "
                             f"la stessa sfida con maglie opposte.")

    # ------------------------------------------------------------------ goalkeepers who assisted
    def gk_assist(self, v: int) -> None:
        t = self.t
        ev_ast, row_ast = defaultdict(set), defaultdict(set)  # gid -> players with an assist (events / appearance rows)
        for gid, pid in t.q("""select cast(game_id as bigint), player_assist_id from game_events where type = 'Goals'
                               and player_assist_id is not null and description not ilike '%own-goal%'"""):
            ev_ast[int(gid)].add(int(pid))
        for gid, pid in t.q("select gid, pid from apx where assists > 0"):
            row_ast[int(gid)].add(int(pid))
        holds = lambda p, g: p in ev_ast.get(g, ()) or p in row_ast.get(g, ())  # noqa: E731
        for comp in L5:
            w = self.rec_window(comp, "sub_goal")
            if not w:
                continue
            seasons = range(w[0], w[1] + 1)
            ast, rows, apps = defaultdict(int), defaultdict(int), defaultdict(int)
            for (pid, c, s), n in self.apps.items():
                if c == comp and s in seasons and self.line.get(pid) == "Goalkeeper" and t.is_notable(pid):
                    apps[pid] += n
                    ast[pid] += self.assists.get((pid, c, s), 0)
                    rows[pid] += self.assists_rows.get((pid, c, s), 0)
            # an assist in the goal events and in the appearance rows; none in either for the wrong options
            good = sorted((p for p in apps if ast[p] >= 1 and rows[p] >= 1), key=lambda p: (-t.fame(p), p))
            bad = sorted((p for p in apps if apps[p] >= 30 and ast[p] == 0 and rows[p] == 0 and self.never(p, comp, w, "sub_goal", holds)),
                         key=lambda p: (-t.fame(p), p))
            if len(bad) < 3:
                continue
            for pid in good:
                near = t.near_in_fame(t.fame(pid), bad, seed=(pid, comp))[:14]
                q = f"Quale di questi portieri ha fornito almeno un assist {IN_COMP[comp]}{cl_note(comp)} tra il {season_label(w[0])} e il {season_label(w[1])}?"
                self.emit("an_portiere_assist", (pid, comp, w), q, t.pname(pid), [t.pname(p) for p in near], v, year=w[1], fame=t.fame(pid),
                          entities=[t.pid(pid)], comp=comp, sources=[SRC_DATASET, t.src_player(pid)], kind="portiere",
                          script=f"{t.pname(pid)} ha fornito {ast[pid]} assist {IN_COMP[comp]} dal {season_label(w[0])} al {season_label(w[1])}, da portiere. "
                                 f"Gli altri portieri, con almeno 30 presenze, non ne hanno registrato nessuno.")

    def run(self) -> list[dict]:
        v = MAX_VARIANTS
        self.multi_goals("an_portiere_gol", "Goalkeeper", 1, False, "portieri", "ha segnato un gol", "portiere", v)
        self.multi_goals("an_difensore_tripletta", "Defender", 3, False, "difensori", "ha segnato almeno tre gol in una partita (una tripletta)", "difensore", v)
        self.multi_goals("an_difensore_doppietta", "Defender", 2, False, "difensori", "ha segnato almeno due gol in una singola partita", "difensore", v)
        self.multi_goals("an_panchina_tripletta", None, 3, True, "giocatori", "è entrato dalla panchina e ha segnato almeno tre gol nella stessa partita", "panchina", v)
        self.multi_goals("an_poker", "Attack", 4, False, "attaccanti", "ha segnato almeno quattro gol in una partita", "attaccante", v)
        self.own_and_goal(v)
        self.flash_sub(2, v)
        self.sub_sent_off(0, 5, v)
        self.sub_sent_off(5, 10, v)
        self.early_red(-1, 5, v)
        self.early_red(5, 10, v)
        self.three_reds(v)
        self.both_legs(v)
        self.gk_assist(v)
        return self.out


def generate(t) -> dict[str, list[dict]]:
    return {"tiro_secco": Anomalie(t).run()}

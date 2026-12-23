"""Generate the question packs (SPEC §0.6): Transfermarkt dataset for everything; Wikidata only for managers' birth dates and (v17) the Ballon d'Or and Golden Shoe winners; (v19) the line-ups of the World Cups and the Euros from intl.py (SPEC §0.10).

Writes apps/web/public/data/: manifest.json, entities.json and games/<game_id>.json (loaded on demand by the app).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import unicodedata
from collections import Counter

from . import (
    approved,
    gen_anomalie,
    gen_bandiere,
    gen_europei,
    gen_figurina,
    gen_incrocio,
    gen_lists,
    gen_matches,
    gen_mondiali,
    gen_nazionali,
    gen_players,
    gen_quiz,
    gen_seasons,
    gen_stemma,
    gen_storia,
    gen_testa,
    gen_valore,
    openfootball,
)
from .paths import PACKS_OUT
from .postprocess import finalize
from .tm_core import SEASONS_IT, SNAPSHOT, TM, TM_DATASET, norm, surname_of

GAMES = ["tiro_secco", "mercato", "decina", "dischetto", "formazione", "giramondo", "asta", "maglia", "testa_a_testa", "bandiere", "stemma", "figurina",
         "incrocio"]
MIN_ITEMS = 1000
# visual games (SPEC §0.8): as many questions as licensed assets allow, never padded with copies; their own floor
MIN_ITEMS_VISUAL = {"stemma": 150, "figurina": 300}
CAPS = {"tiro_secco": 3600, "mercato": 2400, "decina": 1400, "dischetto": 1350, "formazione": 1400,
        "giramondo": 1800, "asta": 1500, "maglia": 1500,
        "testa_a_testa": 1800, "bandiere": 1500, "stemma": 2000, "figurina": 2000,
        # L'Incrocio: one universe, the engine draws the grids (SPEC §4.18)
        "incrocio": 1,
        # Tiro Secco: the questions of v10, plus the families added later, each with a cap of its own:
        # the season questions of v15 (gen_seasons); the true-or-false transfers of v14 were removed in v26
        "tiro_secco_scheda": 900, "tiro_secco_campioni": 1200, "tiro_secco_confronto": 600, "tiro_secco_valore": 300,
        # v17: World Cups, Euros, caps and the great awards (gen_nazionali), a family of its own
        "tiro_secco_nazionali": 600}
# M02 (SPEC §0.16): the questions on the World Cups 1930–2002 (generators `wc_…`, gen_mondiali) have an allowance of
# their own in each game, on top of its cap: they never compete with an approved question for a place, and they stay a
# small, measured part of every pack. A game that is not listed takes none.
HIST_CAPS = {"tiro_secco": 180, "decina": 20, "asta": 80, "dischetto": 25, "formazione": 40, "maglia": 80, "testa_a_testa": 40}


# M03 (SPEC §0.17): the questions counted from the club matches since 1929 (generators `st_…`, gen_storia), likewise on top
CLUB_HIST_CAPS = {"tiro_secco": 260, "dischetto": 80, "asta": 90, "decina": 30, "testa_a_testa": 40}


def is_club_history(it: dict) -> bool:
    return it["generator"].startswith("st_")


# M04 (SPEC §0.18): the men's Euros 1960–2004 (generators `eu_…`, gen_europei), likewise on top
EURO_CAPS = {"tiro_secco": 150, "decina": 5, "asta": 20, "dischetto": 5}
# the families that came later, in the order they came: each gives way to those before it, in the index of names too
LATER = ("wc_", "st_", "eu_")


def later(it: dict) -> int:
    """0 for the questions of the game's own generators, then the place of the family in LATER."""
    return next((n for n, x in enumerate(LATER, 1) if it["generator"].startswith(x)), 0)


def is_history(it: dict) -> bool:
    return later(it) > 0


# families of the Tiro Secco kept apart from the v10 cap (tag of the item)
TS_FAMILIES = ("scheda", "campioni", "confronto", "valore", "nazionali")
# v17: the national-team questions of every other game are a small share of its pack, never the bulk of it
NAT_SHARE = 0.15
NAT_COMPS = ("comp:FIWC", "comp:EURO")


def is_national(it: dict) -> bool:
    return any(e in NAT_COMPS for e in it["entities"])


# league filter of the app (protocol LEAGUES): cups count as their league
LEAGUE_BITS = {"IT1": 1, "CIT": 1, "SCI": 1, "GB1": 2, "ES1": 4, "L1": 8, "FR1": 16}
EVENT_GAMES = ("tiro_secco", "mercato", "formazione", "maglia", "bandiere")
PERSON_GAMES = ("giramondo", "figurina")


def eligibility(game: str, items: list[dict]) -> dict[str, int]:
    """For the filter warning of the app (SPEC §3.4, v18): how many questions pass each filter, without downloading the
    packs. Key «mask:year»: the leagues of the item as a bit mask (0 = always eligible) and the latest «from year» it
    still passes (0 = the year filter does not apply), exactly as passesYearFilter / passesLeagueFilter in match.ts."""
    out: dict[str, int] = {}
    for it in items:
        mask = 0
        for e in it["entities"]:
            if e.startswith("comp:"):
                mask |= LEAGUE_BITS.get(e[5:], 0)
        if game in EVENT_GAMES:
            year = it["yearMin"]
        elif game in PERSON_GAMES:
            year = min(it.get("activeYears") or [it["yearMax"]])
        else:
            year = 0
        k = f"{mask}:{year}"
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))


# v25: no kind of question may fill more than this share of the room of a pack (CAPS) (La Decina was 86% «20 appearances» and «all the
# scorers» of one season, the only two kinds with many lists of 14-17 names). Generators with an «@» suffix count together.
GEN_SHARE = {"decina": 0.3}


# v29, zero loss (SPEC §0.14, approved.py): where a pack is full, the approved questions come before new ones
APPROVED: frozenset[str] = frozenset()


def rank(it: dict) -> tuple:
    """Order of the caps: approved questions first, then the most famous; the id breaks ties."""
    return (it["id"] not in APPROVED, -it["fame"], it["id"])


def _round_robin(groups: dict[str, list[dict]], n: int) -> list[dict]:
    groups = {g: list(v) for g, v in groups.items()}
    out: list[dict] = []
    while len(out) < n and any(groups.values()):
        for g in sorted(groups):
            if groups[g] and len(out) < n:
                out.append(groups[g].pop(0))
    return out


def cap(items: list[dict], n: int, share: float | None = None) -> list[dict]:
    """Keep at most n items, round-robin across generators (most famous first) so that variety is preserved.

    v29: the approved questions are chosen first (round-robin among them if they alone exceed n), the new ones fill the
    room that is left; the kept items come out in the plain round-robin order, which does not depend on what was
    approved (the same set gives the same file)."""
    groups: dict[str, list[dict]] = {}
    for it in sorted(items, key=lambda x: (-x["fame"], x["id"])):
        groups.setdefault(it["generator"], []).append(it)
    if share:
        per_kind: dict[str, int] = {}
        limit = int(n * share)
        for g in sorted(groups):
            kind = g.split("@")[0]
            keep = max(0, limit - per_kind.get(kind, 0))
            # split the room of a kind between its variants (Serie A and the other leagues) in proportion
            variants = [h for h in groups if h.split("@")[0] == kind]
            total = sum(len(groups[h]) for h in variants)
            room = round(limit * len(groups[g]) / total) if total > limit else len(groups[g])
            kept = {it["id"] for it in sorted(groups[g], key=rank)[:min(room, keep)]}
            groups[g] = [it for it in groups[g] if it["id"] in kept]
            per_kind[kind] = per_kind.get(kind, 0) + len(groups[g])
    first = {g: [it for it in v if it["id"] in APPROVED] for g, v in groups.items()}
    chosen = {it["id"] for it in _round_robin(first, n)}
    rest = {g: [it for it in v if it["id"] not in chosen] for g, v in groups.items()}
    chosen |= {it["id"] for it in _round_robin(rest, n - len(chosen))}
    return _round_robin({g: [it for it in v if it["id"] in chosen] for g, v in groups.items()}, n)


def dump(path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def collect_ids(x, acc: dict[str, str]) -> None:
    """Every {id, name} / entity answer found in the items: id -> display name."""
    if isinstance(x, dict):
        if x.get("kind") == "entity":
            for i in x.get("ids", []):
                acc.setdefault(i, x.get("display", ""))
        if isinstance(x.get("id"), str) and isinstance(x.get("name"), str) and x["id"].startswith(("tm:", "x:p:")):
            acc.setdefault(x["id"], x["name"])
        for v in x.values():
            collect_ids(v, acc)
    elif isinstance(x, list):
        for v in x:
            collect_ids(v, acc)


# the normalisation of the speller and of the judge (packages/matcher normalize): keep the two equal
INDEX_SPECIAL = {"ø": "o", "ł": "l", "ß": "ss", "đ": "d", "ð": "d", "æ": "ae", "œ": "oe", "ı": "i", "þ": "th", "ŀ": "l"}
INDEX_PARTICLES = frozenset({"di", "de", "del", "della", "dei", "degli", "delle", "da", "dal", "dalla", "dall", "van", "von", "der",
                             "den", "ten", "ter", "te", "lo", "la", "le", "mac", "dos", "das", "do", "du", "el", "al", "st", "san",
                             "santa", "ben", "bin", "abu", "ait", "op"})


def index_norm(text: str) -> str:
    s = "".join(INDEX_SPECIAL.get(c, c) for c in (text or "").lower())
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    s = re.sub(r"['’`´]", "", s)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def index_keys(e: dict) -> set[str]:
    """The keys the judge finds an entity by (matcher buildIndex): full name, aliases, surname."""
    keys = {index_norm(e["name"]), *(index_norm(a) for a in e.get("aliases", []))}
    if e.get("family"):
        keys.add(index_norm(e["family"]))
    else:
        parts = index_norm(e["name"]).split(" ")
        if len(parts) > 1:
            keys.add(next((" ".join(parts[i:]) for i in range(1, len(parts) - 1) if parts[i] in INDEX_PARTICLES), parts[-1]))
    return keys - {""}


def build_entities(t: TM, packs: dict[str, list[dict]]) -> list[dict]:
    """People only (answers are always people or numbers). One entity per Transfermarkt id; exact duplicates are merged.

    M02 review: the judge reads one global index, so a person that only the World Cups 1930–2002 bring could take a
    name away from someone already there («Maldini» alone named Daniel Maldini; with Paolo it would name nobody, and
    «Coutinho» would name the Coutinho of 1962). Such a person enters the index only if none of his keys is already a
    key of another entity; otherwise his questions are judged on his full name (matcher: an id outside the index)."""
    used: dict[str, str] = {}
    collect_ids(packs, used)
    # the first family that names each person (LATER)
    came: dict[str, int] = {}
    for n in range(len(LATER), -1, -1):
        who: dict[str, str] = {}
        collect_ids({g: [it for it in items if later(it) == n] for g, items in packs.items()}, who)
        came |= dict.fromkeys(who, n)
    ents: dict[str, dict] = {}
    seen_people: dict[tuple, str] = {}
    for pid in sorted(set(t.notable) | {int(i.split(":")[2]) for i in used if i.startswith("tm:p:")}, key=lambda p: -t.fame(p)):
        eid = t.pid(pid)
        p = t.players.get(pid)
        name = t.pname(pid)
        key = (norm(name), p["dob"] if p else None)
        if p and p["dob"] and key in seen_people and eid not in used:
            continue  # same name and same birth date: a duplicate profile
        seen_people.setdefault(key, eid)
        ents[eid] = {"id": eid, "kind": "person", "name": name, "aliases": [], "fame": t.fame(pid), "family": t.surname(pid)}
    for eid, name in used.items():
        # v19: players of the World Cup and Euro line-ups that Transfermarkt does not have (intl.py), with the source's name
        if eid.startswith("x:p:") and eid not in ents:
            ents[eid] = {"id": eid, "kind": "person", "name": name, "aliases": [], "fame": 50, "family": surname_of(name)}
            if came[eid] == LATER.index("st_") + 1:       # M03: the surname he played under, the spellings of his sources
                ents[eid] |= gen_storia.INDEX.get(eid, {})
        if eid.startswith(("tm:m:", "tm:r:")) and eid not in ents:
            ents[eid] = {"id": eid, "kind": "person", "name": name, "aliases": [], "fame": 55 if eid.startswith("tm:m:") else 25,
                         "family": surname_of(name)}
    notable = {t.pid(p) for p in t.notable}
    place = {i: came.get(i, 0) if i not in notable else 0 for i in ents}
    taken = {k for i, e in ents.items() if not place[i] for k in index_keys(e)}
    for n in range(1, len(LATER) + 1):
        mine = sorted(i for i, x in place.items() if x == n)
        for i in mine:
            if index_keys(ents[i]) & taken:
                del ents[i]
        taken |= {k for i in mine if i in ents for k in index_keys(ents[i])}
    return sorted(ents.values(), key=lambda e: e["id"])


def national_room(game: str, items: list[dict], allowance: int) -> int:
    """World Cups and Euros are national-team questions: with them the nationals stay within NAT_SHARE of the pack (the
    Tiro Secco has its family caps instead)."""
    if game == "tiro_secco":
        return allowance
    nat = sum(1 for it in items if is_national(it))
    return min(allowance, max(0, int((NAT_SHARE * len(items) - nat) / (1 - NAT_SHARE))))


TM_TOTALS = {"ts_naz_gol", "ts_naz_presenze", "testa_gol_naz", "testa_presenze_naz"}  # Transfermarkt profiles, not games


def main(only: list[str] | None = None) -> None:
    """All the packs; with `only`, the same computation but only those packs (and their counts in the manifest) are
    written: after new photos or logos, `--only figurina,stemma` leaves the other games' questions as they are."""
    global APPROVED
    APPROVED = approved.ids()
    t = TM()
    packs: dict[str, list[dict]] = {g: [] for g in GAMES}
    for mod in (gen_quiz, gen_anomalie, gen_valore, gen_matches, gen_lists, gen_players, gen_testa, gen_seasons, gen_bandiere, gen_stemma, gen_figurina,
                gen_nazionali, gen_mondiali, gen_storia, gen_europei, gen_incrocio):
        for game, items in mod.generate(t).items():
            packs[game] += items
    for game, items in packs.items():
        seen: set[str] = set()
        packs[game] = [it for it in items if it["sources"] and not (it["id"] in seen or seen.add(it["id"]))]
    # v26: what counts the knockout stage of the 2026 World Cup also cites openfootball. Not the questions on one game,
    # which cite their own score sheet (`src_game`: Transfermarkt for the group stage), nor the national-team totals of
    # the Transfermarkt profiles, nor the shirts of 2026 (group stage of Transfermarkt only)
    if t.of_gids:
        for game, items in packs.items():
            for it in items:
                if game == "maglia" or it["generator"].split("@")[0] in TM_TOTALS:
                    continue
                if any("tabellino" in s["label"] for s in it["sources"]):
                    continue
                if ((game == "incrocio" or ("comp:FIWC" in it["entities"] and it["yearMax"] >= 2026))
                        and all(s["family"] != "openfootball" for s in it["sources"])):
                    it["sources"] = it["sources"] + [openfootball.SRC_OF]
    packs, report = finalize(packs, {t.pid(p) for p in t.notable})
    # the historical World Cups are taken aside before every cap and share, and come back at the end (HIST_CAPS)
    clubs = {g: [it for it in items if is_club_history(it)] for g, items in packs.items()}
    history = {g: [it for it in items if it["generator"].startswith("wc_")] for g, items in packs.items()}
    euros = {g: [it for it in items if it["generator"].startswith("eu_")] for g, items in packs.items()}
    packs = {g: [it for it in items if not is_history(it)] for g, items in packs.items()}
    # Tiro Secco: its v10 questions keep their own cap; the later families are added on top of them
    fam = {f: [it for it in packs["tiro_secco"] if it.get("tag") == f] for f in TS_FAMILIES}
    packs["tiro_secco"] = [it for it in packs["tiro_secco"] if it.get("tag") not in TS_FAMILIES]
    for g, items in packs.items():
        if g != "tiro_secco":
            nat = [it for it in items if is_national(it)]
            club = [it for it in items if not is_national(it)]
            if g == "maglia":
                # at most two shirts per player (SPEC §4.10): a national shirt only for who has room left
                per = Counter(next(e for e in it["entities"] if e.startswith(("tm:p:", "x:p:"))) for it in club)
                kept = []
                for it in sorted(nat, key=rank):
                    who = next(e for e in it["entities"] if e.startswith(("tm:p:", "x:p:")))
                    if per[who] < 2:
                        per[who] += 1
                        kept.append(it)
                nat = kept
            packs[g] = club + cap(nat, int(CAPS[g] * NAT_SHARE))
    packs = {g: cap(v, CAPS[g], GEN_SHARE.get(g)) for g, v in packs.items()}
    for f, items in fam.items():
        packs["tiro_secco"] += cap(items, CAPS[f"tiro_secco_{f}"])
    for g, items in history.items():
        if g == "maglia":
            # at most two shirts per player in the whole pack (SPEC §4.10), the historical ones included
            per = Counter(next(e for e in it["entities"] if e.startswith(("tm:p:", "x:p:"))) for it in packs[g])
            kept = []
            for it in sorted(items, key=rank):
                who = next(e for e in it["entities"] if e.startswith(("tm:p:", "x:p:")))
                if per[who] < 2:
                    per[who] += 1
                    kept.append(it)
            items = kept
        packs[g] += cap(items, national_room(g, packs[g], HIST_CAPS.get(g, 0)))
    for g, items in clubs.items():
        packs[g] += cap(items, CLUB_HIST_CAPS.get(g, 0))
    gen_storia.settle_ids(packs, {e["id"] for e in build_entities(t, {g: [it for it in v if not is_club_history(it)] for g, v in packs.items()})})
    for g, items in euros.items():
        packs[g] += cap(items, national_room(g, packs[g], EURO_CAPS.get(g, 0)))
    # L'Incrocio counts the grids its universe can give, not the items of its pack (one universe)
    grids = gen_incrocio.estimate_grids(packs["incrocio"][0]) if packs["incrocio"] else 0
    size = lambda g, v: grids if g == "incrocio" else len(v)  # noqa: E731
    short = {g: size(g, v) for g, v in packs.items() if size(g, v) < MIN_ITEMS_VISUAL.get(g, MIN_ITEMS)}
    if short:
        raise SystemExit(f"Giochi sotto le {MIN_ITEMS} domande: {short}")
    if only:
        m = json.loads((PACKS_OUT / "manifest.json").read_text(encoding="utf-8"))
        for game in only:
            dump(PACKS_OUT / "games" / f"{game}.json", packs[game])
            m["counts"][game] = size(game, packs[game])
            m["generators"][game] = len({it["generator"] for it in packs[game]})
            m["filters"][game] = report[game]
            m.setdefault("eligibility", {})[game] = {"0:0": grids} if game == "incrocio" else eligibility(game, packs[game])
        (PACKS_OUT / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({g: m["counts"][g] for g in only}, indent=2))
        return
    entities = build_entities(t, packs)
    for game, items in packs.items():
        dump(PACKS_OUT / "games" / f"{game}.json", items)
    dump(PACKS_OUT / "entities.json", entities)
    # CC BY-SA 4.0 §3(a)(1)(C): the notice must carry the URI of the licence
    CC_BY_SA = "https://creativecommons.org/licenses/by-sa/4.0/"
    manifest = {
        # the version is the fingerprint of the packs (v18): the app asks for games/<id>.json?v=<version>, cached once per update
        "version": hashlib.sha1(json.dumps(packs, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12],
        "generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "snapshot": SNAPSHOT,
        "counts": {k: size(k, v) for k, v in packs.items()},
        "generators": {k: len({it["generator"] for it in v}) for k, v in packs.items()},
        "sources": [
            {"family": "transfermarkt", "label": f"Transfermarkt (dataset dcaribou/transfermarkt-datasets, stagioni {SEASONS_IT})",
             "url": TM_DATASET, "licence": "Dati © Transfermarkt; dataset pubblico, uso non commerciale"},
            {"family": "wikidata", "label": "Wikidata (date di nascita degli allenatori; albo d'oro di Pallone d'oro e Scarpa d'oro; ID Transfermarkt per stemmi e foto)", "url": "https://www.wikidata.org", "licence": "CC0"},
            {"family": "wikimedia", "label": "Wikimedia Commons (stemmi e foto con licenza libera, vedi assets-manifest.json)", "url": "https://commons.wikimedia.org",
             "licence": "per file: CC0, pubblico dominio, CC BY, CC BY-SA"},
            {"family": "openfootball", "label": "openfootball (fase a eliminazione diretta dei Mondiali 2026, verificata su Transfermarkt; controllo dei risultati dei campionati; turni e serie di rigori degli Europei 1960–2004)",
             "url": "https://github.com/openfootball", "licence": "CC0 1.0 (pubblico dominio)"},
            {"family": "fjelstul", "label": "Fjelstul World Cup Database (formazioni dei Mondiali 2006–2022; Mondiali 1930–2002: partite, gol, rose, presenze)", "url": "https://github.com/jfjelstul/worldcup",
             "licence": f"CC BY-SA 4.0 ({CC_BY_SA}), © 2023 Joshua C. Fjelstul, Ph.D. (dati modificati: abbinati a Transfermarkt); le domande che li usano sono CC BY-SA 4.0"},
            {"family": "international_results", "label": "International football results (martj42; Europei maschili 1960–2004: partite, gol, rigori)",
             "url": "https://github.com/martj42/international_results", "licence": "CC0 1.0"},
            {"family": "wikipedia", "label": "Wikipedia in inglese (formazioni degli Europei 2008–2024, revisioni fissate)",
             "url": "https://en.wikipedia.org/wiki/UEFA_European_Championship",
             "licence": (f"CC BY-SA 4.0 ({CC_BY_SA}), autori delle voci di Wikipedia (dati modificati: abbinati a Transfermarkt); "
                         "le domande che li usano sono CC BY-SA 4.0. Voci e revisioni usate: data/static/intl_lineups.json (about.euro.pages) "
                         "nel repository del progetto")},
            {"family": "wikipedia", "label": "Wikipedia in italiano (gol della Serie A dal 1929/30, voci di stagione dei club a revisioni fissate)",
             "url": "https://it.wikipedia.org/wiki/Serie_A",
             "licence": (f"CC BY-SA 4.0 ({CC_BY_SA}), autori delle voci di Wikipedia (dati modificati: tabellini riconciliati fra le voci delle due "
                         "squadre e contati); le domande che li usano sono CC BY-SA 4.0. Voci e revisioni usate: data/static/club_history.json (pages) "
                         "nel repository del progetto")},
            {"family": "football-logos", "label": "luukhopman/football-logos (loghi delle squadre, vedi assets-manifest.json)",
             "url": "https://github.com/luukhopman/football-logos", "licence": "non dichiarata: usati per decisione dell'utente (SPEC §0.8)"},
        ],
        "filters": report,
        "eligibility": {g: {"0:0": grids} if g == "incrocio" else eligibility(g, v) for g, v in packs.items()},
    }
    (PACKS_OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest["counts"], indent=2))
    print(json.dumps(manifest["generators"]), len(entities), "entities")


if __name__ == "__main__":
    import os
    import sys

    # v18: the same dataset must always give the same packs (same ids, same content), or the device history of seen
    # questions goes wrong after every update: Python randomises the order of sets of strings unless the seed is fixed
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, "-m", "trivela_data.generate", *sys.argv[1:]], {**os.environ, "PYTHONHASHSEED": "0"})
    args = sys.argv[1:]
    only = args[args.index("--only") + 1].split(",") if "--only" in args else None
    if only and not set(only) <= set(GAMES):
        raise SystemExit(f"Giochi sconosciuti: {sorted(set(only) - set(GAMES))}")
    main(only)

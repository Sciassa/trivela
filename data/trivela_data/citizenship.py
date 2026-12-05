"""Citizenships from Wikidata (CC0, SPEC §0.14, v28, decision of the user): every nationality a player holds.

The Transfermarkt dataset has one `country_of_citizenship` per player, and none for a few known players (Viviano,
Burak Yilmaz, Albrighton...); dual nationals keep only the first one (Subotic: Germany, though he played for Serbia).
An answer that is right («Italia × Fiorentina: Viviano») must never be refused, so:

- the player is matched by his Transfermarkt ID (P2446), never by name; the country of «country of citizenship» (P27)
  (for «United Kingdom», the home nation of «country for sport», P1532, as Transfermarkt counts England, Scotland...)
  is kept only when it is a country Transfermarkt itself uses (its English name, `WD_NAME` for the few spelt otherwise):
  former states (Yugoslavia, Soviet Union, Serbia and Montenegro) are left out;
- `Citizenship.ok` needs Wikidata to agree with Transfermarkt on at least `MIN_AGREE` of the players both describe
  (the dataset's nationality among Wikidata's; most of the rest are second citizenships, Morocco and the Netherlands,
  Martinique and France): otherwise nothing is used;
- a Wikidata nationality never replaces the dataset's; it fills it only when the dataset and the national-team line-ups
  give none and Wikidata gives exactly one country.

The result is versioned in data/static/wd_citizenship.json so generation is offline and reproducible.
Refresh with:  uv run python -m trivela_data.citizenship
"""

from __future__ import annotations

import datetime as dt
import json
import time

import duckdb

from .managers import sparql
from .paths import CACHE, ROOT

STATIC = ROOT / "static" / "wd_citizenship.json"
RAW = CACHE / "wd_citizenship_raw.json"
RAW_SPORT = CACHE / "wd_country_for_sport_raw.json"
UK_HOME = {"England", "Scotland", "Wales", "Northern Ireland"}
SRC_WD = {"family": "wikidata", "label": "Wikidata: cittadinanze dei giocatori (CC0)", "url": "https://www.wikidata.org"}
MIN_AGREE = 0.95
# Wikidata's English label -> the name Transfermarkt uses for the same country
WD_NAME = {
    "People's Republic of China": "China", "Kingdom of the Netherlands": "Netherlands", "Ivory Coast": "Cote d'Ivoire",
    "South Korea": "Korea, South", "North Korea": "Korea, North", "Bosnia and Herzegovina": "Bosnia-Herzegovina",
    "Czech Republic": "Czech Republic", "Czechia": "Czech Republic", "Republic of Ireland": "Ireland", "Turkey": "Turkey",
    "Türkiye": "Turkey", "Democratic Republic of the Congo": "DR Congo", "Republic of the Congo": "Congo",
    "Cape Verde": "Cape Verde", "The Gambia": "The Gambia", "Gambia": "The Gambia", "North Macedonia": "North Macedonia",
    "Kingdom of Denmark": "Denmark", "Curaçao": "Curacao", "São Tomé and Príncipe": "Sao Tome and Principe",
    "State of Palestine": "Palestine", "Guinea-Bissau": "Guinea-Bissau", "Eswatini": "Eswatini", "East Timor": "Timor-Leste",
    "Federated States of Micronesia": "Micronesia", "Saint Kitts and Nevis": "St. Kitts & Nevis",
    "Saint Lucia": "St. Lucia", "Saint Vincent and the Grenadines": "St. Vincent & Grenadinen", "Antigua and Barbuda": "Antigua and Barbuda",
    "Trinidad and Tobago": "Trinidad and Tobago", "United States of America": "United States", "Russia": "Russia",
}


def refresh(tm_db: str) -> dict:
    db = duckdb.connect(tm_db, read_only=True)
    ids = [str(r[0]) for r in db.execute("select player_id from players order by player_id").fetchall()]
    # every batch is kept as soon as it arrives: an interrupted download resumes where it stopped
    done: dict[str, list[dict]] = json.loads(RAW.read_text(encoding="utf-8")) if RAW.exists() else {}
    for i in range(0, len(ids), 400):
        key = f"{ids[i]}-{len(ids[i:i + 400])}"
        if key in done:
            continue
        vals = " ".join(f'"{p}"' for p in ids[i:i + 400])
        done[key] = sparql(f"""SELECT ?tm ?c ?cl WHERE {{ VALUES ?tm {{ {vals} }}
            ?p wdt:P2446 ?tm ; wdt:P27 ?c . ?c rdfs:label ?cl FILTER(lang(?cl) = "en") }}""")
        RAW.write_text(json.dumps(done), encoding="utf-8")
        time.sleep(1.0)
    by: dict[str, set[str]] = {}
    for r in (r for batch in done.values() for r in batch):
        by.setdefault(r["tm"], set()).add(r["cl"])
    # «United Kingdom» says nothing of England, Scotland, Wales or Northern Ireland: «country for sport» (P1532) does
    uk = sorted((k for k, v in by.items() if "United Kingdom" in v), key=int)
    sport_raw: dict[str, list[dict]] = json.loads(RAW_SPORT.read_text(encoding="utf-8")) if RAW_SPORT.exists() else {}
    for i in range(0, len(uk), 400):
        key = f"{uk[i]}-{len(uk[i:i + 400])}"
        if key in sport_raw:
            continue
        vals = " ".join(f'"{p}"' for p in uk[i:i + 400])
        sport_raw[key] = sparql(f"""SELECT ?tm ?cl WHERE {{ VALUES ?tm {{ {vals} }}
            ?p wdt:P2446 ?tm ; wdt:P1532 ?c . ?c rdfs:label ?cl FILTER(lang(?cl) = "en") }}""")
        RAW_SPORT.write_text(json.dumps(sport_raw), encoding="utf-8")
        time.sleep(1.0)
    sport: dict[str, set[str]] = {}
    for r in (r for batch in sport_raw.values() for r in batch):
        sport.setdefault(r["tm"], set()).add(r["cl"])
    return {"source": "Wikidata P27, P1532 (per il Regno Unito), P2446", "fetched": dt.date.today().isoformat(),
            "players": {k: sorted(v) for k, v in sorted(by.items(), key=lambda kv: int(kv[0]))},
            "uk_sport": {k: sorted(v) for k, v in sorted(sport.items(), key=lambda kv: int(kv[0]))}}


def load() -> dict:
    return json.loads(STATIC.read_text(encoding="utf-8")) if STATIC.exists() else {}


class Citizenship:
    """Wikidata's citizenships in Transfermarkt's country names, and the agreement check."""

    def __init__(self, tm_nat: dict[int, str | None], raw: dict | None = None):
        raw = raw if raw is not None else load()
        known = {n for n in tm_nat.values() if n}
        self.by_player: dict[int, set[str]] = {}
        self.dropped: dict[str, int] = {}
        uk_sport = raw.get("uk_sport") or {}
        for pid, labels in (raw.get("players") or {}).items():
            names = set()
            if "United Kingdom" in labels:  # its home nation, when Wikidata's «country for sport» names one
                labels = [x for x in labels if x != "United Kingdom"] + [x for x in uk_sport.get(pid, []) if x in UK_HOME] or labels
            for lab in labels:
                n = WD_NAME.get(lab, lab)
                if n in known:
                    names.add(n)
                else:
                    self.dropped[lab] = self.dropped.get(lab, 0) + 1
            if names:
                self.by_player[int(pid)] = names
        both = [(pid, n) for pid, n in tm_nat.items() if n and pid in self.by_player]
        agree = sum(1 for pid, n in both if n in self.by_player[pid])
        self.report = {"fetched": raw.get("fetched"), "players": len(self.by_player), "checked": len(both), "agreed": agree}
        self.ok = len(both) > 5000 and agree >= MIN_AGREE * len(both)

    def of(self, pid: int) -> set[str]:
        return self.by_player.get(pid, set()) if self.ok else set()


if __name__ == "__main__":
    from .tm_core import TM_DB

    data = refresh(str(TM_DB))
    STATIC.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(len(data["players"]), "giocatori con almeno una cittadinanza su Wikidata")

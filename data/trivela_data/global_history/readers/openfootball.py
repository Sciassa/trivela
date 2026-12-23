"""openfootball (CC0): results of the five leagues, the cups and the UEFA competitions, season by season, 2026/27 included.

The parser is the platform's (platform/adapters/openfootball.py): a line it does not recognise is counted, never guessed. A fixture without
a score is not a match yet and is left out. Clubs have only a name: they are found with clubs.resolve, or stay clubs of this source."""

from __future__ import annotations

import re

from ...platform.adapters.openfootball import parse_matches
from .. import clubs, comps, pins
from ..store import Batch, Register

SOURCE = "openfootball"
CC = {"ESP": "Spain", "ENG": "United Kingdom", "WAL": "United Kingdom", "SCO": "United Kingdom", "NIR": "United Kingdom", "GER": "Germany", "FRA": "France", "ITA": "Italy", "MCO": "Monaco",
      "UKR": "Ukraine", "SWE": "Sweden", "NED": "Netherlands", "POR": "Portugal", "BEL": "Belgium", "TUR": "Turkey", "RUS": "Russia", "GRE": "Greece", "SUI": "Switzerland", "AUT": "Austria",
      "CZE": "Czechia", "SRB": "Serbia", "CRO": "Croatia", "DEN": "Denmark", "NOR": "Norway", "POL": "Poland", "BLR": "Belarus", "KAZ": "Kazakhstan", "ISR": "Israel", "CYP": "Cyprus",
      "HUN": "Hungary", "ROU": "Romania", "BUL": "Bulgaria", "SVK": "Slovakia", "SVN": "Slovenia", "AZE": "Azerbaijan", "MDA": "Moldova", "FIN": "Finland", "IRL": "Ireland", "LUX": "Luxembourg",
      "LTU": "Lithuania", "LVA": "Latvia", "EST": "Estonia", "GEO": "Georgia", "ARM": "Armenia", "ISL": "Iceland", "FRO": "Faroe Islands", "MLT": "Malta", "GIB": "Gibraltar", "AND": "Andorra",
      "SMR": "San Marino", "LIE": "Liechtenstein", "MKD": "North Macedonia", "MNE": "Montenegro", "ALB": "Albania", "BIH": "Bosnia and Herzegovina", "KOS": "Kosovo"}
FILES = {"italy": ("Italy", {"1-seriea": "ITA.A", "cup": "ITA.CUP"}), "espana": ("Spain", {"1-liga": "ESP.L", "cup": "ESP.CUP"}),
         "deutschland": ("Germany", {"1-bundesliga": "GER.BL", "cup": "GER.CUP"}), "england": ("United Kingdom", {"1-premierleague": "ENG.PL", "facup": "ENG.FAC", "eflcup": "ENG.LC"}),
         "europe": ("France", {"fr1": "FRA.L1", "frcup": "FRA.CUP"}),
         "champions-league": (None, {"cl": "EUR.UCL", "clq": "EUR.UCL", "el": "EUR.UEL", "elq": "EUR.UEL", "conf": "EUR.UECL", "confq": "EUR.UECL"})}


def _file(repo: str, path: str) -> tuple[str, int] | None:
    """(competition, first year) of a file of a repository, None when it is outside the programme."""
    m = re.search(r"(?:^|/)(\d{4})-\d{2}[/_]([a-z0-9-]+)\.txt$", path)
    comp = FILES[repo][1].get(m.group(2)) if m else None
    return (comp, int(m.group(1))) if comp else None


RE_MIDDLE = re.compile(r"^(\s*(?:\d{1,2}[:.]\d{2}\s+)?)(\S.*?)\s{2,}(\d+-\d+(?:\s+(?:pen\.|a\.e\.t\.))?(?:\s+\d+-\d+\s+a\.e\.t\.)?(?:\s+\([^)]*\))?)\s{2,}(\S.*?)(?:\s{2,}(\[[^\]]*\]))?\s*$")


def modern(text: str) -> str:
    """Older files write «home  2-1 (1-0)  away»: the same line in the order of the newer ones («home v away  2-1 (1-0)»)."""
    return "\n".join(RE_MIDDLE.sub(lambda m: f"{m.group(1)}{m.group(2)} v {m.group(4)}  {m.group(3)}{' ' + m.group(5) if m.group(5) else ''}", x) if " v " not in x else x
                     for x in text.splitlines())


def pin(repos: dict[str, str], trees: dict[str, list[str]]) -> None:
    """repos: name -> commit; trees: name -> paths of that commit. Only the files of the programme are pinned."""
    for name, commit in repos.items():
        pins.github(f"openfootball-{name}", f"openfootball/{name}", commit, sorted(f for f in trees[name] if _file(name, f)))


def load(con, reg: Register) -> dict:
    b = Batch(SOURCE)
    bad, names = 0, {}

    def team(raw: str, cc: str | None, country: str | None, y: int) -> str:
        land = CC.get(cc or "", country)
        if (raw, land) not in names:
            q, _ = clubs.resolve(raw, land, y, SOURCE)
            names[raw, land] = reg.team(name=raw, qid=q, tm=clubs.load().get(q or "", {}).get("tm"), key=f"{SOURCE}:{land}:{raw}", country=land)
        return names[raw, land]

    for repo, (country, _) in FILES.items():
        for f in sorted(pins.load()[f"openfootball-{repo}"]["files"]):
            comp, y = _file(repo, f)
            doc = f"{repo}/{f}"
            b.docs[doc] = {**next(d for d in pins.documents(f"openfootball-{repo}") if d["doc"] == f), "source_id": SOURCE, "doc": doc}
            _h, rows, n = parse_matches(modern(pins.path(f"openfootball-{repo}", f).read_text(encoding="utf-8")))
            bad += n
            for r in rows:
                if r["hs"] is None or r["note"] in ("abandoned", "annulled", "cancelled", "postponed"):
                    continue
                ht = r["ht"] or (None, None)
                b.add("match", key=f"{comp}|{r['date']}|{r['home']}|{r['away']}", doc=doc, comp=comp, season=comps.label(comp, y), stage="qualifying" if f.endswith("q.txt") else None, round=r["round"],
                      date=str(r["date"]), home_id=team(r["home"], r["home_cc"], country, y), away_id=team(r["away"], r["away_cc"], country, y), home_name=r["home"], away_name=r["away"],
                      hs=r["hs"], a_s=r["as"], ht_h=ht[0], ht_a=ht[1], aet=True if r["note"] in ("aet", "pen") else None, status="awarded" if r["note"] == "awarded" else "played",
                      goals_told="complete" if r["hs"] + r["as"] == 0 else "none", lineup_told="none")
    out = b.write(con)
    out["unparsed lines"] = bad
    return out

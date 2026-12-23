"""Which competition a match belongs to, and whether it counts (SPEC §0.17): read from the headings of the article.

The perimeter is written here, competition by competition, and never adjusted to make a total come out right:

- `league`, `cup`, `europe`, `intercontinental`: official competitions, they make the all-competition totals of a club;
- `war`: championships of the war years (1943–1945), regional or not recognised as a national title: kept, never summed;
- `minor`: summer cups, friendly tournaments and competitions between a few leagues (Coppa delle Alpi, Anglo-Italian…): kept, never summed.

- `void`: a match stopped and played again: the replay is the match, this one is only kept.

A heading nobody has classified is `unknown`: its matches are kept, reported and never counted.
"""

from __future__ import annotations

import re

# code -> (Italian name, class)
COMPS: dict[str, tuple[str, str]] = {
    "IT1": ("Serie A", "league"), "DN": ("Divisione Nazionale", "league"), "DN46": ("Divisione Nazionale 1945-1946", "league"),
    "IT1P": ("spareggi di Serie A", "league"),
    "IT2": ("Serie B", "league"), "IT3": ("Serie C", "league"), "ITX": ("campionati inferiori", "league"),
    "CIT": ("Coppa Italia", "cup"), "SCI": ("Supercoppa italiana", "cup"), "CONI": ("Coppa CONI", "cup"),
    "CIX": ("Coppa Italia di categoria", "cup"),
    "CL": ("Coppa dei Campioni/Champions League", "europe"), "EL": ("Coppa UEFA/Europa League", "europe"),
    "ECL": ("Conference League", "europe"), "CDC": ("Coppa delle Coppe", "europe"), "FIE": ("Coppa delle Fiere", "europe"),
    "USC": ("Supercoppa UEFA", "europe"), "INT": ("Coppa Intertoto", "europe"), "MIT": ("Coppa dell'Europa Centrale", "europe"),
    "ICC": ("Coppa Intercontinentale", "intercontinental"), "CWC": ("Coppa del mondo per club", "intercontinental"),
    "WAR": ("campionati di guerra", "war"), "MIN": ("coppe minori e tornei amichevoli", "minor"),
    "VOID": ("gare sospese e rigiocate", "void"), "?": ("non classificata", "unknown"),
}
OFFICIAL = ("league", "cup", "europe", "intercontinental")

# tried in order on the heading, then on the article the section points to
RULES: tuple[tuple[str, str], ...] = (
    (r"guerra|alta italia|\bcampionato (romano|toscano|campano|emiliano|lombardo|piemontese|ligure|veneto)|bellico|1943-1944|1944-1945.*(serie|campionat)", "WAR"),
    (r"femminile|primavera|giovanil|juniores|berretti|allievi", "?"),
    (r"amichevol|alpi\b|anglo-?italian|italo-?ingles|amicizia|d'estate|estiv|picchi|citt[aà] di|latina|trofeo|torneo|mundialito|piano karl|"
     r"rappan|mitropa(?! ?cup 19[23])|kirin|memorial|ragioneria|quadrangolare|triangolare|super(?:lega|coppa di lega)|coppa (?:dell[ao] )?lega|audi|"
     r"coppa grasshoppers|coppa delle nazioni|coppa piano", "MIN"),
    (r"europa centrale|mitropa", "MIT"),
    (r"coppa italia (di )?(serie c|serie d|lega pro|dilettanti|semipro)|coppa italia semiprofessionisti", "CIX"),
    (r"supercoppa (italiana|di lega di serie a)|ps5 supercup|ea sports fc supercup", "SCI"),
    (r"\bcoppa italia\b", "CIT"),
    (r"coppa coni", "CONI"),
    (r"supercoppa (uefa|europea)|uefa super ?cup", "USC"),
    (r"conference league", "ECL"),
    (r"europa league|coppa uefa|uefa cup", "EL"),
    (r"champions league|coppa dei campioni|coppa campioni", "CL"),
    (r"coppa delle coppe", "CDC"),
    (r"coppa delle fiere", "FIE"),
    (r"intertoto", "INT"),
    (r"intercontinentale", "ICC"),
    (r"mondo per club|mondiale per club|club world cup|coppa del mondo", "CWC"),
    (r"divisione nazionale.*1945|divisione nazionale 1945|serie mista|girone finale", "DN46"),
    (r"divisione nazionale", "DN"),
    (r"serie a\b", "IT1"),
    (r"serie b\b", "IT2"),
    (r"serie c|lega pro|prima divisione", "IT3"),
    (r"serie d|interregional|quarta serie|eccellenza|promozione|dilettanti", "ITX"),
)


def classify(heads: list[str], see: str | None, season: str) -> str:
    """The code of a match from the headings it stands under, outermost first, then from the «vedi anche» of its section."""
    for h in [*heads, see or ""]:
        low = h.lower().replace("’", "'")
        for pat, code in RULES:
            if re.search(pat, low):
                if code == "MIN" and "mitropa" in low and season < "1941":
                    code = "MIT"
                if code in ("IT1", "DN") and season in ("1943-1944", "1944-1945"):
                    return "WAR"                            # no Serie A was played: the championships of the war
                return "DN46" if code in ("DN", "IT1") and season == "1945-1946" else code
    return "?"


def official(code: str) -> bool:
    return COMPS[code][1] in OFFICIAL


def label(code: str) -> str:
    return COMPS[code][0]

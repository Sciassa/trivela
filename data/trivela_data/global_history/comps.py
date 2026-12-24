"""The competitions of the programme, each with its own identity, and the matches every edition should have.

Competitions that history links are never merged: First Division and Premier League, European Cup and Champions League,
Fairs Cup and UEFA Cup, Intercontinental Cup and Club World Cup are different rows that share a `family`.

`expected` comes from the format of the edition (a double round robin of n clubs is n·(n−1) matches), written here by hand
and independent of the matches of any source; an edition whose number of matches cannot be derived from its format has no
expected number until a list of its rounds is read (cups: `rounds.py`), and its coverage can then never be «complete».
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

LAST = 2025                                  # the last concluded season (2025/26); the current one is CURRENT
CURRENT = 2026


@dataclass(frozen=True)
class Comp:
    code: str
    name: str
    family: str
    country: str
    cls: str                                 # league | cup | supercup | europe | world | national | national_q
    y0: int
    y1: int | None = None                    # None: still played
    note: str = ""


COMPS: tuple[Comp, ...] = (
    Comp("ITA.CH", "Campionato italiano (prima del girone unico)", "ITA1", "Italy", "league", 1897, 1928,
         "Prima Categoria, Prima Divisione, Divisione Nazionale; e la Divisione Nazionale 1945/46"),
    Comp("ITA.A", "Serie A", "ITA1", "Italy", "league", 1929),
    Comp("ITA.CUP", "Coppa Italia", "ITAC", "Italy", "cup", 1922),
    Comp("ITA.SC", "Supercoppa italiana", "ITASC", "Italy", "supercup", 1988),
    Comp("ENG.D1", "Football League First Division", "ENG1", "England", "league", 1888, 1991),
    Comp("ENG.PL", "Premier League", "ENG1", "England", "league", 1992),
    Comp("ENG.FAC", "FA Cup", "FAC", "England", "cup", 1871),
    Comp("ENG.LC", "League Cup", "LC", "England", "cup", 1960),
    Comp("ENG.CS", "Community Shield", "CS", "England", "supercup", 1908),
    Comp("ESP.L", "La Liga", "ESP1", "Spain", "league", 1928),
    Comp("ESP.CUP", "Copa del Rey", "CDR", "Spain", "cup", 1902),
    Comp("ESP.SC", "Supercopa de España", "SESP", "Spain", "supercup", 1982),
    Comp("GER.CH", "Campionato tedesco (prima della Bundesliga)", "GER1", "Germany", "league", 1902, 1962),
    Comp("GER.REG", "Campionati regionali tedeschi", "GER1R", "Germany", "league", 1897, 1962,
         "Gauligen, Oberligen e campionati delle federazioni regionali: il livello più alto prima della Bundesliga"),
    Comp("GER.BL", "Bundesliga", "GER1", "Germany", "league", 1963),
    Comp("GER.CUP", "DFB-Pokal", "DFBP", "Germany", "cup", 1934),
    Comp("GER.SC", "Supercoppa tedesca", "DFLSC", "Germany", "supercup", 1987),
    Comp("FRA.D1", "Division 1", "FRA1", "France", "league", 1932, 2001),
    Comp("FRA.L1", "Ligue 1", "FRA1", "France", "league", 2002),
    Comp("FRA.CUP", "Coupe de France", "CDF", "France", "cup", 1917),
    Comp("FRA.LC", "Coupe de la Ligue", "CDLF", "France", "cup", 1994, 2019),
    Comp("FRA.SC", "Trophée des champions", "TDC", "France", "supercup", 1995, None, "le Challenge des champions 1955–1986 è a parte"),
    Comp("EUR.EC", "Coppa dei Campioni", "EC", "Europe", "europe", 1955, 1991),
    Comp("EUR.UCL", "Champions League", "EC", "Europe", "europe", 1992),
    Comp("EUR.UC", "Coppa UEFA", "UEL", "Europe", "europe", 1971, 2008),
    Comp("EUR.UEL", "Europa League", "UEL", "Europe", "europe", 2009),
    Comp("EUR.UECL", "Conference League", "UECL", "Europe", "europe", 2021),
    Comp("EUR.CWC", "Coppa delle Coppe", "CWC", "Europe", "europe", 1960, 1998),
    Comp("EUR.FC", "Coppa delle Fiere", "ICFC", "Europe", "europe", 1955, 1970),
    Comp("EUR.SC", "Supercoppa UEFA", "USC", "Europe", "supercup", 1972),
    Comp("EUR.IT", "Coppa Intertoto", "ITC", "Europe", "europe", 1995, 2008, "le edizioni UEFA"),
    Comp("WOR.IC", "Coppa Intercontinentale", "IC", "World", "world", 1960, 2004),
    Comp("WOR.CWC", "Mondiale per club", "CWCF", "World", "world", 2000),
    Comp("NAT.WC", "Mondiali", "WC", "World", "national", 1930),
    Comp("NAT.EC", "Europei", "EURO", "Europe", "national", 1960),
    Comp("NAT.WCQ", "Qualificazioni mondiali", "WCQ", "World", "national_q", 1934),
    Comp("NAT.ECQ", "Qualificazioni europee", "EUROQ", "Europe", "national_q", 1960),
    Comp("NAT.NL", "Nations League", "UNL", "Europe", "national_q", 2018),
)
BY_CODE = {c.code: c for c in COMPS}
# Competitions the warehouse also holds because the great clubs played them (lower divisions, minor cups): kept as facts, with codes
# `XXX.n` that belong to no edition of the programme, never counted in its coverage.
SUPPORT = "X"
# competitions named by one calendar year (a final tournament, a one-match cup): the season label is "1994"
YEARLY = {"NAT.WC", "NAT.EC", "NAT.WCQ", "NAT.ECQ", "WOR.IC", "WOR.CWC", "EUR.SC"}
# editions of the competitions not played every year (qualifiers carry the year of their final tournament)
_WC = [1934, 1938, *range(1950, 2027, 4)]
YEARS: dict[str, list[int]] = {"NAT.WCQ": [*_WC, 2030], "NAT.ECQ": list(range(1960, 2025, 4)), "NAT.NL": list(range(2018, 2027, 2)),
                               "WOR.CWC": [2000, *range(2005, 2024), 2025], "ITA.CH": [*range(1897, 1915), *range(1919, 1929), 1945]}


def _spans(*spans: tuple[int, int, int]) -> dict[int, int]:
    return {y: n for a, b, n in spans for y in range(a, b + 1)}


# clubs of every single-table season, by first year of the season; a season that is not here was not played as such
SIZE: dict[str, dict[int, int]] = {
    "ITA.A": _spans((1929, 1933, 18), (1934, 1942, 16), (1946, 1946, 20), (1947, 1947, 21), (1948, 1951, 20), (1952, 1966, 18),
                    (1967, 1987, 16), (1988, 2003, 18), (2004, CURRENT, 20)),
    "ENG.D1": _spans((1888, 1890, 12), (1891, 1891, 14), (1892, 1897, 16), (1898, 1904, 18), (1905, 1914, 20), (1919, 1938, 22),
                     (1946, 1986, 22), (1987, 1987, 21), (1988, 1990, 20), (1991, 1991, 22)),
    "ENG.PL": _spans((1992, 1994, 22), (1995, CURRENT, 20)),
    "ESP.L": _spans((1928, 1933, 10), (1934, 1935, 12), (1939, 1940, 12), (1941, 1949, 14), (1950, 1970, 16), (1971, 1986, 18),
                    (1987, 1994, 20), (1995, 1996, 22), (1997, CURRENT, 20)),
    "GER.BL": _spans((1963, 1964, 16), (1965, 1990, 18), (1991, 1991, 20), (1992, CURRENT, 18)),
    "FRA.D1": _spans((1932, 1932, 20), (1933, 1933, 14), (1934, 1938, 16), (1945, 1945, 18), (1946, 1946, 20), (1947, 1957, 18), (1958, 1962, 20),
                     (1963, 1964, 18), (1965, 1967, 20), (1968, 1969, 18), (1970, 1996, 20), (1997, 2001, 18)),
    "FRA.L1": _spans((2002, 2022, 20), (2023, CURRENT, 18)),
}
# seasons whose format is not a plain double round robin: (matches, why)
SPECIAL: dict[tuple[str, int], tuple[int, str]] = {
    **{("ITA.CH", y): (n, "partite dichiarate dalla voce del campionato") for y, n in
       {1897: 3, 1898: 3, 1899: 9, 1900: 3, 1901: 11, 1902: 5, 1903: 5, 1904: 12, 1905: 12, 1906: 12, 1909: 73, 1910: 86, 1911: 104}.items()},
    ("ITA.CH", 1926): (210, "due gironi da 10 (180) più il girone finale a 6 (30)"),
    ("ITA.CH", 1927): (276, "due gironi da 11 (220) più il girone finale a 8 (56)"),
    ("ITA.CH", 1928): (484, "due gironi da 16 (480), tre finali e lo spareggio Napoli-Lazio"),
    ("ESP.L", 1986): (396, "18 squadre, doppio girone (306) più tre gironi da 6 di playoff (90)"),
    ("FRA.D1", 1932): (181, "due gironi da 10 (180) più la finale"),
    ("FRA.L1", 2019): (279, "stagione chiusa per la pandemia dopo 28 giornate, una gara in meno"),
}
# matches of a yearly final tournament, from its published schedule
FINALS: dict[str, dict[int, int]] = {
    "NAT.WC": {1930: 18, 1934: 17, 1938: 18, 1950: 22, 1954: 26, 1958: 35, 1962: 32, 1966: 32, 1970: 32, 1974: 38, 1978: 38, 1982: 52, 1986: 52,
               1990: 52, 1994: 52, **{y: 64 for y in range(1998, 2023, 4)}, 2026: 104},
    "NAT.EC": {1960: 4, 1964: 4, 1968: 5, 1972: 4, 1976: 4, 1980: 14, 1984: 15, 1988: 15, 1992: 15, 1996: 31, 2000: 31, 2004: 31, 2008: 31, 2012: 31,
               2016: 51, 2020: 51, 2024: 51},
}


def edition_of(comp: str, year: int) -> int:
    """The edition a match of a calendar year belongs to, for competitions of `YEARS` played over several years."""
    return next(y for y in YEARS[comp] if y >= year)


def label(comp: str, y: int) -> str:
    return str(y) if comp in YEARLY else f"{y}/{(y + 1) % 100:02d}"


def expected(comp: str, y: int) -> tuple[int | None, int | None, str]:
    """(clubs, matches, why) of an edition; (None, None, '') when the format alone does not say."""
    n = SIZE.get(comp, {}).get(y)
    if (comp, y) in SPECIAL:
        return n, *SPECIAL[comp, y]
    if n:
        return n, n * (n - 1), f"formato: {n} squadre, andata e ritorno"
    if y in FINALS.get(comp, {}):
        return None, FINALS[comp][y], "calendario della fase finale"
    return None, None, ""


def round_robin(comp: str | None, season: str | None) -> bool:
    """An edition where each pair of clubs meets exactly once on each ground."""
    y = int(season[:4]) if season else 0
    return y in SIZE.get(comp or "", {}) and ((comp, y) not in SPECIAL or (comp, y) == ("FRA.L1", 2019))


def in_season(day: date | None, y: int) -> bool:
    """A date a season that starts in `y` can have: mid June to the end of August of the next year (2020 was played that late)."""
    return day is None or date(y, 6, 15) <= day <= date(y + 1, 8, 31)


def editions() -> list[tuple]:
    out = []
    for c in COMPS:
        known = set(SIZE.get(c.code, {})) | set(FINALS.get(c.code, {}))
        years = sorted(known) or YEARS.get(c.code) or range(c.y0, (c.y1 if c.y1 is not None else CURRENT) + 1)
        for y in years:
            n, m, why = expected(c.code, y)
            state = "current" if y == CURRENT and c.code not in YEARLY else "concluded"
            out.append((c.code, label(c.code, y), y, n, m, why, state, None))
    return out

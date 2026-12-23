"""The clubs of the historical warehouse: men's first teams only, an explicit list by Wikidata item.

A new club is one line here (and its season articles in pages.json, `python -m trivela_data.history titles`): nothing
else in the package names a club. `labels` are the names the season articles give the club, exact strings: a label that
is not listed is an unknown opponent, never matched by similarity.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Club:
    key: str
    name: str
    qid: str
    tm: str | None                      # Transfermarkt id (Wikidata P7223)
    labels: tuple[str, ...] = ()
    first: bool = False                 # followed in every competition; the others only in their Serie A seasons


def _c(key: str, name: str, qid: str, tm: str | None, *labels: str, first: bool = False) -> Club:
    return Club(key, name, qid, tm, tuple(dict.fromkeys((name, *labels))), first)


CLUBS: tuple[Club, ...] = (
    _c("roma", "Roma", "Q2739", "12", first=True),
    _c("lazio", "Lazio", "Q2609", "398", first=True),
    _c("juventus", "Juventus", "Q1422", "506", "Juventus Cisitalia", "Juventus-Cisitalia", first=True),
    _c("inter", "Inter", "Q631", "46", "Ambrosiana", "Ambrosiana-Inter", "Internazionale", first=True),
    _c("milan", "Milan", "Q1543", "5", "Milano", first=True),
    _c("napoli", "Napoli", "Q2641", "6195", "Napoli Soccer", first=True),
    _c("fiorentina", "Fiorentina", "Q2052", "430", "Florentia Viola", first=True),
    _c("torino", "Torino", "Q2768", "416", "Torino FIAT", "Torino Fiat", "Talmone Torino", first=True),
    _c("atalanta", "Atalanta", "Q1886", "800", first=True),
    _c("bologna", "Bologna", "Q1893", "1025", first=True),
    _c("parma", "Parma", "Q2693", "130", first=True),
    _c("sampdoria", "Sampdoria", "Q1457", "1038", first=True),
    _c("genoa", "Genoa", "Q2074", "252", "Genova 1893", "Genova", first=True),
    _c("sampierdarenese", "Sampierdarenese", "Q2311455", None, "Liguria", "Associazione Calcio Liguria"),
    _c("andrea_doria", "Andrea Doria", "Q1528913", None),
    _c("alessandria", "Alessandria", "Q16348", "2721"),
    _c("ancona", "Ancona", "Q289029", "1388", "Anconitana"),
    _c("ascoli", "Ascoli", "Q6630", "408"),
    _c("avellino", "Avellino", "Q298217", "2331"),
    _c("bari", "Bari", "Q6641", "332"),
    _c("benevento", "Benevento", "Q652516", "4171"),
    _c("brescia", "Brescia", "Q6651", "19"),
    _c("cagliari", "Cagliari", "Q1900", "1390"),
    _c("carpi", "Carpi", "Q610621", "4102"),
    _c("casale", "Casale", "Q16334", "4147"),
    _c("catania", "Catania", "Q2018", "1627"),
    _c("catanzaro", "Catanzaro", "Q501372", "4097"),
    _c("cesena", "Cesena", "Q6664", "1429"),
    _c("chievo", "Chievo", "Q2037", "862", "ChievoVerona", "Chievo Verona"),
    _c("como", "Como", "Q1120838", "1047"),
    _c("cremonese", "Cremonese", "Q759482", "2239"),
    _c("crotone", "Crotone", "Q6690", "4083"),
    _c("empoli", "Empoli", "Q6703", "749"),
    _c("foggia", "Foggia", "Q139399", "704", "Foggia & Incedit", "Foggia Incedit"),
    _c("frosinone", "Frosinone", "Q845043", "8970"),
    _c("lecce", "Lecce", "Q13391", "1005"),
    _c("lecco", "Lecco", "Q944876", "5514"),
    _c("legnano", "Legnano", "Q289289", "4550"),
    _c("livorno", "Livorno", "Q6767", "1210"),
    _c("lucchese", "Lucchese", "Q298333", "1253"),
    _c("mantova", "Mantova", "Q430993", "2581", "Ozo Mantova"),
    _c("messina", "Messina", "Q29390", "1104", "ACR Messina"),
    _c("modena", "Modena", "Q8408", "1385"),
    _c("monza", "Monza", "Q289482", "2919"),
    _c("novara", "Novara", "Q8416", "6692"),
    _c("padova", "Padova", "Q8428", "3037"),
    _c("palermo", "Palermo", "Q2674", "458", "Palermo-Juventina", "Palermo-Juve"),
    _c("perugia", "Perugia", "Q16344", "839"),
    _c("pescara", "Pescara", "Q2710", "2921"),
    _c("piacenza", "Piacenza", "Q459794", "1408"),
    _c("pisa", "Pisa", "Q289613", "4172"),
    _c("pistoiese", "Pistoiese", "Q1279917", "1307"),
    _c("pro_patria", "Pro Patria", "Q777337", "4146"),
    _c("pro_vercelli", "Pro Vercelli", "Q8455", "26789"),
    _c("reggiana", "Reggiana", "Q289707", "5621"),
    _c("reggina", "Reggina", "Q8476", "1386"),
    _c("salernitana", "Salernitana", "Q847587", "380"),
    _c("sassuolo", "Sassuolo", "Q8603", "6574"),
    _c("siena", "Siena", "Q2756", "1387"),
    _c("spal", "SPAL", "Q13385", "2722", "S.P.A.L."),
    _c("spezia", "Spezia", "Q8615", "3522"),
    _c("ternana", "Ternana", "Q8623", "1103"),
    _c("treviso", "Treviso", "Q611222", "2251"),
    _c("triestina", "Triestina", "Q13381", "4271"),
    _c("udinese", "Udinese", "Q2798", "410"),
    _c("varese", "Varese", "Q8633", "4361"),
    _c("venezia", "Venezia", "Q501245", "607", "SerenissimaVenezia", "Venezia-Mestre"),
    _c("verona", "Verona", "Q8639", "276", "Hellas Verona", "H. Verona"),
    _c("vicenza", "Vicenza", "Q8643", None, "Lanerossi Vicenza", "Lanerossi", "L.R. Vicenza", "L.R. Vicenza Virtus", "Vicenza Virtus", "LR Vicenza"),
)
BY_KEY = {c.key: c for c in CLUBS}
BY_QID = {c.qid: c for c in CLUBS}
BY_LABEL = {lab: c.key for c in CLUBS for lab in c.labels}
if len(BY_LABEL) != sum(len(c.labels) for c in CLUBS) or len(BY_KEY) != len(CLUBS) or len(BY_QID) != len(CLUBS):
    raise ValueError("history/clubs.py: a key, an item or a label is used twice")

DERBIES = {("lazio", "roma"): "derby di Roma", ("inter", "milan"): "derby di Milano", ("juventus", "torino"): "derby di Torino",
           ("genoa", "sampdoria"): "derby di Genova"}


def club_of(label: str) -> str | None:
    """The club an article names; «Venezia (1907-1987)» is its label with the years of the company."""
    return BY_LABEL.get(re.sub(r" \((?:\d{4}-\d{4}|\d{4}|calcio)\)$", "", label))

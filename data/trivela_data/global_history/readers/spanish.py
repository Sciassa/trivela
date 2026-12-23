"""The match boxes of the Spanish Wikipedia (`{{Partidos}}`) written as the English ones, so that one parser reads both."""

from __future__ import annotations

import re

MONTHS = {"enero": "January", "febrero": "February", "marzo": "March", "abril": "April", "mayo": "May", "junio": "June", "julio": "July", "agosto": "August", "septiembre": "September", "setiembre": "September",
          "octubre": "October", "noviembre": "November", "diciembre": "December"}
FIELDS = {"local": "team1", "visita": "team2", "resultado": "score", "goleslocal": "goals1", "golesvisita": "goals2", "fecha": "date", "competición": "round", "refe": "referee", "árbitro": "referee", "asistencia": "attendance",
          "estadio": "stadium", "resultado penalti": "penaltyscore", "penalesresultado": "penaltyscore", "prórroga": "aet", "prorroga": "aet"}
GOAL = r"\{\{(?:goal|pengoal|ogoal)[^{}]*\}\}"


def _gol(m: re.Match) -> str:
    name = {"gol": "goal", "goal": "goal", "penalti": "pengoal", "autogol": "ogoal"}[m[1].lower()]
    z = ["o.g." if re.search(r"a\.\s?g|\bag\b|p\.\s?p|propia|autogol", x, re.IGNORECASE) else "pen." if re.search(r"tiros desde el punto|\bp\b|pen", x, re.IGNORECASE) else x.strip() for x in re.sub(r"\[\[([^\[\]|]*)\|[^\[\]]*\]\]", r"\1", m[2] or "").split("|")[1:]]
    return "{{" + name + "".join("|" + x for x in z) + "}}"


def english(text: str) -> str:
    text = re.sub(r"\[\[\s*(?:archivo|imagen|file|image)\s*:[^\[\]]*\]\]", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\{\{\s*small\s*\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}|</?small>", lambda m: m[1] or "", text, flags=re.IGNORECASE)
    t = re.sub(r"\{\{\s*partidos?\s*(?=[|\n])", "{{football box collapsible\n", text, flags=re.IGNORECASE)
    t = re.sub(r"(\|\s*)(" + "|".join(sorted(FIELDS, key=len, reverse=True)) + r")(\s*=)", lambda m: m[1] + FIELDS[m[2].lower()] + m[3], t, flags=re.IGNORECASE)
    t = re.sub(r"\|\s*aet\s*=\s*(?:s[ií]|x|1|sí?)\b", "| aet = yes", t, flags=re.IGNORECASE)
    t = re.sub(r"\{\{\s*fecha\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})\s*\|\s*(\d{4})[^{}]*\}\}", lambda m: f"{int(m[1])} {list(dict.fromkeys(MONTHS.values()))[int(m[2]) - 1]} {m[3]}" if 1 <= int(m[2]) <= 12 else "", t, flags=re.IGNORECASE)
    t = re.sub(r"\b(\d{1,2})\s+de\s+(" + "|".join(MONTHS) + r")\s+(?:de\s+|del\s+)?(\d{4})", lambda m: f"{m[1]} {MONTHS[m[2].lower()]} {m[3]}", t, flags=re.IGNORECASE)
    t = re.sub(r"\(\s*[^()\n]*\{\{\s*asistencia\s*\}\}[^()\n]*\)|\{\{\s*jugador del partido\s*\}\}[^\n]*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\{\{\s*(gol|goal|penalti|autogol)\s*((?:\|(?:[^{}|\[\]]|\[\[[^\[\]]*\]\])*)*)\}\}", _gol, t, flags=re.IGNORECASE)
    # «* {{goal|57}} [[Dani del Pozo]]»: the only man of the line is written after his goals
    return re.sub(r"(?<=[=>\n*])([ \t]*)((?:" + GOAL + r"[ \t,]*)+)(\[\[[^\[\]]+\]\]|[^\[\]{}<>|\n(*]+)(?=[ \t]*(?:<br|\n|$|\||\{\{ama))", lambda m: f"{m[1]}{m[3].strip()} {m[2]}" if re.search(r"[^\W\d_]{2}", m[3]) else m[0], t, flags=re.IGNORECASE)

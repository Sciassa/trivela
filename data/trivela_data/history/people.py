"""Who the linked articles are: article -> Wikidata item -> Transfermarkt id, date of birth, sex (SPEC §0.17).

An identity is a link followed, never a name compared. An article that is not about a male human (a club, a
disambiguation page, a wrong link) is marked and never names a player; a missing article stays a missing article.
"""

from __future__ import annotations

import re
from urllib.parse import quote

from . import wiki

SPARQL = "https://query.wikidata.org/sparql?format=json&query="
STEP = 90
MALE, HUMAN = "Q6581097", "Q5"


def _esc(t: str) -> str:
    return t.replace("\\", "\\\\").replace('"', '\\"')


def _rows(q: str) -> list[dict]:
    from ..assets import polite_get

    r = polite_get(SPARQL + quote(q), ua=wiki.UA)
    return [{k: v["value"].rsplit("/", 1)[-1] if v["type"] == "uri" else v["value"] for k, v in b.items()} for b in r["results"]["bindings"]]


FACTS = """optional{?q wdt:P2446 ?tm} optional{?q wdt:P569 ?dob} optional{?q wdt:P21 ?sex} optional{?q wdt:P31 ?is}"""


def _collect(rows: list[dict], key: str) -> dict[str, dict]:
    got: dict[str, dict] = {}
    for r in rows:
        e = got.setdefault(r[key], {"q": set(), "tm": set(), "dob": set(), "sex": set(), "is": set()})
        for k in e:
            if r.get(k):
                e[k].add(r[k][:10] if k == "dob" else r[k])
    return got


def _entry(e: dict) -> dict:
    """One item per article; a property with two values (two ids, two dates) is no evidence and is left out."""
    if len(e["q"]) != 1:
        return {"no": "more than one item"}
    out = {"q": next(iter(e["q"]))}
    if HUMAN not in e["is"]:
        return out | {"no": "not a person"}
    if e["sex"] and e["sex"] != {MALE}:
        return out | {"no": "not a man"}
    if len(e["tm"]) == 1:
        out["tm"] = next(iter(e["tm"]))
    dob = {d for d in e["dob"] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)}       # an «unknown value» is a random token
    if len(dob) == 1:
        out["dob"] = next(iter(dob))
    return out


def resolve(titles: list[str], known: dict[str, dict] | None = None, save=None) -> dict[str, dict]:
    out = dict(known or {})
    todo = sorted(t for t in set(titles) if t not in out)
    missing = []
    for i in range(0, len(todo), STEP):
        part = todo[i:i + STEP]
        vals = " ".join(f'"{_esc(t)}"@it' for t in part)
        got = _collect(_rows(f"""select ?t ?q ?tm ?dob ?sex ?is where {{ values ?t {{ {vals} }} ?a schema:name ?t;
            schema:isPartOf <https://it.wikipedia.org/>; schema:about ?q. {FACTS} }}"""), "t")
        for t in part:
            if t in got:
                out[t] = _entry(got[t])
            else:
                missing.append(t)
        if save:
            save(out)
        print(f"  people {min(i + STEP, len(todo))}/{len(todo)}, {len(missing)} not an article by that title", flush=True)
    for i in range(0, len(missing), 50):                    # redirects, disambiguation pages, articles that do not exist
        part = missing[i:i + 50]
        ids = wiki.wikidata_ids(part)
        items = sorted({x["qid"] for x in ids.values() if x.get("qid") and not x.get("dis")})
        facts = _collect(_rows(f"select ?q ?tm ?dob ?sex ?is where {{ values ?q {{ {' '.join('wd:' + q for q in items)} }} {FACTS} }}"), "q") if items else {}
        for t in part:
            x = ids.get(t)
            if x is None:
                out[t] = {}                                 # a red link: no article, no item
            elif x.get("dis"):
                out[t] = {"dis": 1, "to": x["title"]}
            elif x.get("qid") in facts:
                out[t] = _entry(facts[x["qid"]] | {"q": {x["qid"]}}) | {"to": x["title"]}
            else:
                out[t] = {"no": "no item", "to": x["title"]}
        if save:
            save(out)
        print(f"  redirects {min(i + 50, len(missing))}/{len(missing)}", flush=True)
    return out


def labels(known: dict[str, dict], save=None) -> None:
    """The English label of every person's item (CC0), kept as `en`: how a name the Italian article transliterates in the
    scholarly way (Andrij Ševčenko) is written elsewhere (Andriy Shevchenko). An alias comes from a source, never from us."""
    todo = sorted({v["q"] for v in known.values() if v.get("q") and not v.get("no") and "en" not in v})
    got: dict[str, str] = {}
    for i in range(0, len(todo), 350):
        part = todo[i:i + 350]
        rows = _rows(f"""select ?q ?l where {{ values ?q {{ {' '.join('wd:' + q for q in part)} }} ?q rdfs:label ?l. filter(lang(?l) = "en") }}""")
        got |= {r["q"]: r["l"] for r in rows}
        for v in known.values():
            if v.get("q") in part:
                v["en"] = got.get(v["q"], "")
        if save:
            save(known)
        print(f"  labels {min(i + 350, len(todo))}/{len(todo)}", flush=True)

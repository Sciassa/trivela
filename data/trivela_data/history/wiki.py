"""Articles of the Italian Wikipedia at pinned revisions, read in batches through the official API.

One request carries up to `BATCH` titles, goes through `assets.polite_get` (a generic User-Agent, a pause between calls,
Retry-After respected) and is cached by revision in data/cache/history/wp (never committed). `pin` records revision and
sha256 of every page read; `text` gives back exactly that revision, or stops.
"""

from __future__ import annotations

import hashlib
import json
import time
from urllib.parse import urlencode

from ..paths import ROOT

API = "https://it.wikipedia.org/w/api.php"
CACHE = ROOT / "cache" / "history" / "wp"
BATCH = 50
# a generic client name: nothing about the project or its owner leaves with a request
UA = "football-history-reader/1.0 (non-commercial; reads pinned revisions in small batches)"
LICENCE = "CC BY-SA 4.0"
ATTRIBUTION = "Wikipedia, contributori di it.wikipedia.org (CC BY-SA 4.0)"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _api(**params) -> dict:
    from ..assets import polite_get

    for _ in range(20):
        r = polite_get(f"{API}?{urlencode({'format': 'json', 'formatversion': 2, 'maxlag': 5, **params})}", ua=UA)
        if (r.get("error") or {}).get("code") != "maxlag":
            break
        time.sleep(15)                                      # the servers are behind: Wikimedia asks bots to wait
    if "error" in r:
        raise RuntimeError(f"Wikipedia API: {r['error']}")
    return r


def _pages(**params) -> tuple[list[dict], dict[str, str]]:
    """Every page of a query with its continuation, and where each asked title led (normalised, redirected)."""
    pages: dict[str, dict] = {}
    led: dict[str, str] = {}
    cont: dict = {}
    while True:
        r = _api(action="query", **params, **cont)
        q = r.get("query", {})
        for k in ("normalized", "redirects"):
            for x in q.get(k, []):
                led[x["from"]] = x["to"]
        for p in q.get("pages", []):
            old = pages.setdefault(p["title"], {})
            for k, v in p.items():
                if k not in old or v:
                    old[k] = v
        cont = r.get("continue") or {}
        if not cont:
            return list(pages.values()), led


def follow(led: dict[str, str], title: str) -> str:
    for _ in range(4):
        if title not in led:
            break
        title = led[title]
    return title


def pin(titles: list[str]) -> dict[str, dict]:
    """{asked title: {title, revid, sha256}} of the current revisions; a page that does not exist is left out."""
    out: dict[str, dict] = {}
    CACHE.mkdir(parents=True, exist_ok=True)
    for i in range(0, len(titles), BATCH):
        part = titles[i:i + BATCH]
        pages, led = _pages(prop="revisions", rvprop="ids|content", rvslots="main", redirects=1, titles="|".join(part))
        by = {p["title"]: p for p in pages}
        for t in part:
            p = by.get(follow(led, t))
            if not p or p.get("missing") or not p.get("revisions"):
                continue
            rev = p["revisions"][0]
            text = rev["slots"]["main"]["content"]
            (CACHE / f"{rev['revid']}.txt").write_text(text, encoding="utf-8")
            out[t] = {"title": p["title"], "revid": rev["revid"], "sha256": digest(text)}
    return out


def fetch_revisions(revids: list[int]) -> None:
    """Fill the cache with pinned revisions (a new runner rebuilds exactly what was approved)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    todo = [r for r in revids if not (CACHE / f"{r}.txt").exists()]
    for i in range(0, len(todo), BATCH):
        pages, _ = _pages(prop="revisions", rvprop="ids|content", rvslots="main", revids="|".join(map(str, todo[i:i + BATCH])))
        for p in pages:
            for rev in p.get("revisions", []):
                (CACHE / f"{rev['revid']}.txt").write_text(rev["slots"]["main"]["content"], encoding="utf-8")


def text(ref: dict) -> str:
    path = CACHE / f"{ref['revid']}.txt"
    if not path.exists():
        fetch_revisions([ref["revid"]])
    body = path.read_text(encoding="utf-8")
    if digest(body) != ref["sha256"]:
        raise RuntimeError(f"Wikipedia revision {ref['revid']} is not the recorded one (sha256)")
    return body


def wikidata_ids(titles: list[str]) -> dict[str, dict]:
    """{asked title: {title, qid}}: the Wikidata item of each article, following redirects (identity by link, not by name)."""
    out: dict[str, dict] = {}
    for i in range(0, len(titles), 50):
        part = titles[i:i + 50]
        pages, led = _pages(prop="pageprops", ppprop="wikibase_item|disambiguation", redirects=1, titles="|".join(part))
        by = {p["title"]: p for p in pages}
        for t in part:
            p = by.get(follow(led, t))
            if p and not p.get("missing"):
                pp = p.get("pageprops", {})
                out[t] = {"title": p["title"], "qid": pp.get("wikibase_item"), **({"dis": True} if "disambiguation" in pp else {})}
    return out


def save_json(path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")

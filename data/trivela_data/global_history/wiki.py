"""Articles of any Wikipedia at pinned revisions: the same discipline as history/wiki.py (batches of 50 titles through the
official API, generic client name, pauses, Retry-After respected, revision and sha256 recorded), for the languages of the programme."""

from __future__ import annotations

import gzip
import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .net import UA
from .store import CACHE, OUT

BATCH = 50
PAUSE = 2.0


def api(lang: str, **params) -> dict:
    url = f"https://{lang}.wikipedia.org/w/api.php"
    body = urllib.parse.urlencode({"format": "json", "formatversion": 2, "maxlag": 5, **params}).encode()
    for n in range(8):
        try:
            req = urllib.request.Request(url, data=body, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=90) as r:
                raw = r.read()
                out = json.loads(gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw)
            if (out.get("error") or {}).get("code") != "maxlag":
                time.sleep(PAUSE)
                if "error" in out:
                    raise RuntimeError(f"{lang}.wikipedia: {out['error']}")
                return out
            wait = 10.0
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            wait = float(e.headers.get("Retry-After") or 0) or 10.0 * (n + 1)
        time.sleep(min(wait, 120))
    raise RuntimeError(f"{lang}.wikipedia keeps asking to wait")


COLLECTIONS = {"league_seasons": "en", "cups_en": "en", "club_seasons_en": "en", "club_seasons_it": "it", "club_seasons_fr": "fr", "club_seasons_ca": "ca",
               "finals_en": "en", "finals_it": "it", "finals_de": "de", "italy_before_1929": "it", "cups_fr": "fr", "cups_es": "es", "club_seasons_es": "es",
               "census_it": "it", "census_de": "de", "census_en": "en"}      # data/history/wiki_<name>.json


class Pages:
    """The pinned articles of one collection: data/history/wiki_<name>.json = {title asked: [title, revid, sha256]}."""

    def __init__(self, name: str, lang: str):
        self.name, self.lang = name, lang
        self.file = OUT / f"wiki_{name}.json"
        self.dir: Path = CACHE / "wiki" / lang
        self.refs: dict[str, list] = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}

    def _store(self, rev: dict) -> str:
        text = rev["slots"]["main"]["content"]
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / f"{rev['revid']}.txt.gz").write_bytes(gzip.compress(text.encode("utf-8"), mtime=0))
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def pin(self, titles: list[str], log=lambda *_: None) -> list[str]:
        """Record the current revision of titles not pinned yet; returns those that do not exist."""
        todo, missing = [t for t in dict.fromkeys(titles) if t not in self.refs], []
        for i in range(0, len(todo), BATCH):
            part = todo[i:i + BATCH]
            pages: dict[str, dict] = {}
            led: dict[str, str] = {}
            cont: dict = {}
            while True:
                r = api(self.lang, action="query", prop="revisions", rvprop="ids|content", rvslots="main", redirects=1, titles="|".join(part), **cont)
                q = r.get("query", {})
                led.update({x["from"]: x["to"] for k in ("normalized", "redirects") for x in q.get(k, [])})
                for p in q.get("pages", []):
                    if p.get("revisions") or p["title"] not in pages:
                        pages[p["title"]] = p
                cont = r.get("continue") or {}
                if not cont:
                    break
            for t in part:
                x = t
                for _ in range(4):
                    x = led.get(x, x)
                p = pages.get(x)
                if p and p.get("revisions"):
                    self.refs[t] = [p["title"], p["revisions"][0]["revid"], self._store(p["revisions"][0])]
                else:
                    missing.append(t)
            self.save()
            log(f"{self.lang}: {i + len(part)}/{len(todo)}")
        return missing

    def save(self) -> None:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text("{\n" + ",\n".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(self.refs.items())) + "\n}\n", encoding="utf-8")

    def restore(self) -> int:
        """Fill the cache with exactly the pinned revisions (a new machine rebuilds the same warehouse); returns how many were missing."""
        todo = [r[1] for r in self.refs.values() if not (self.dir / f"{r[1]}.txt.gz").exists()]
        for i in range(0, len(todo), BATCH):
            for p in api(self.lang, action="query", prop="revisions", rvprop="ids|content", rvslots="main", revids="|".join(map(str, todo[i:i + BATCH]))).get("query", {}).get("pages", []):
                for rev in p.get("revisions", []):
                    self._store(rev)
        return len(todo)

    def text(self, title: str) -> str:
        _t, revid, sha = self.refs[title]
        path = self.dir / f"{revid}.txt.gz"
        if not path.exists():
            self.restore()
        body = gzip.decompress(path.read_bytes()).decode("utf-8")
        if hashlib.sha256(body.encode("utf-8")).hexdigest() != sha:
            raise RuntimeError(f"{self.lang}.wikipedia revision {revid} is not the pinned one")
        return body

    def documents(self, source_id: str) -> list[dict]:
        return [{"source_id": source_id, "doc": f"{self.lang}:{k}", "title": v[0], "ref": str(v[1]), "sha256": v[2]} for k, v in sorted(self.refs.items())]


class Items:
    """Article -> Wikidata item, following redirects: data/history/items_<lang>.json. Identity by link, not by name."""

    def __init__(self, lang: str):
        self.lang = lang
        self.file = OUT / f"items_{lang}.json"
        self.items: dict[str, str | None] = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}

    def get(self, title: str) -> str | None:
        return self.items.get(title[:1].upper() + title[1:].replace("_", " "))

    def add(self, titles: list[str], log=lambda *_: None) -> list[str]:
        """Look up titles not known yet; returns those without an item (no article, or a disambiguation page)."""
        todo = [t for t in dict.fromkeys(x[:1].upper() + x[1:].replace("_", " ") for x in titles) if t not in self.items]
        for i in range(0, len(todo), BATCH):
            part = todo[i:i + BATCH]
            r = api(self.lang, action="query", prop="pageprops", ppprop="wikibase_item|disambiguation", redirects=1, titles="|".join(part))["query"]
            led = {x["from"]: x["to"] for k in ("normalized", "redirects") for x in r.get(k, [])}
            by = {p["title"]: p.get("pageprops", {}) for p in r.get("pages", [])}
            for t in part:
                x = t
                for _ in range(4):
                    x = led.get(x, x)
                pp = by.get(x, {})
                self.items[t] = None if "disambiguation" in pp else pp.get("wikibase_item")
            self.save()
            log(f"{self.lang} items: {i + len(part)}/{len(todo)}")
        return [t for t in todo if not self.items[t]]

    def save(self) -> None:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text("{\n" + ",\n".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v)}" for k, v in sorted(self.items.items())) + "\n}\n", encoding="utf-8")

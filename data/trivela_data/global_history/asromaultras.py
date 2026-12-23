"""asromaultras.org: one page for each match of AS Roma since 1927. Download only; the reader is readers/asroma.py.

The site declares no licence for its match sheets (only its images are offered, for non-commercial use) and does not forbid automated reading:
there is no robots.txt. The owner of the project decided on 23/12/2026 to read it. What comes from here is `verify_only`: it stays in the local
warehouse, never in a package of the games, a release or this repository, which keeps only page names and checksums.

`python -m trivela_data.global_history.asromaultras` reads (it can stop and start again), `… asromaultras pin` records what has been read, `… status` says what became of each page.

One request at a time with a pause; no pictures; what is already here is not asked again; a site that keeps refusing is left alone."""

from __future__ import annotations

import gzip
import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from .net import UA
from .store import CACHE, OUT

SITE = "https://www.asromaultras.org/"
DIR: Path = CACHE / "asromaultras"
FILE = OUT / "asromaultras.json"               # {page: sha256}
TRIED: Path = DIR / "tried.json"               # {page: [last answer, times]} of the pages that did not come, kept from one reading to the next
ENOUGH = 6                                     # times a page is asked, over all the readings; a 404 is asked once
PAUSE, REST, GIVE_UP = 2.5, 120.0, 12          # about one connection in five is dropped by the server at any speed: the page is asked again on the next turn
RE_LINK = re.compile(r"""href\s*=\s*["']?([^"'\s>#]+\.html?)""", re.IGNORECASE)
RE_MATCH = re.compile(r"^\d{4}[A-Za-z][\w%.-]*\.html?$")      # 7273RomaNapoli.html
RE_SEASON = re.compile(r"^(?:\d\d-\d\d|stagione\d\d-\d\d|3637|1942|1983)\.html$")
NOT_MEN = re.compile(r"femminil|women|donne", re.IGNORECASE)


def links(page: str) -> list[str]:
    """The pages of the site a page links to, without the address and in the order of the page."""
    out = []
    for x in RE_LINK.findall(page):
        x = html.unescape(re.sub(r"^https?://(?:www\.)?asromaultras\.org/", "", x, flags=re.IGNORECASE)).removeprefix("./")
        if "/" not in x and ":" not in x and not NOT_MEN.search(x):
            out.append(x)
    return list(dict.fromkeys(out))


def path(page: str) -> Path:
    return DIR / f"{page}.gz"


def text(page: str) -> str:
    raw = gzip.decompress(path(page).read_bytes())
    declared = re.search(rb"charset\s*=\s*[\"']?([\w-]+)", raw[:3000])
    for enc in ("utf-8", declared.group(1).decode() if declared else "cp1252", "cp1252"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("cp1252", "replace")


class Refused(RuntimeError):
    pass


class Reader:
    def __init__(self, log=print):
        self.pins: dict[str, str] = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
        self.failed: dict[str, str] = {}
        self.tried: dict[str, list] = json.loads(TRIED.read_text(encoding="utf-8")) if TRIED.exists() else {}
        self.row = 0
        self.log = log

    def get(self, page: str) -> bool:
        if path(page).exists():
            self.pins.setdefault(page, hashlib.sha256(gzip.decompress(path(page).read_bytes())).hexdigest())
            return True
        if (t := self.tried.get(page)) and (t[0] == "404" or t[1] >= ENOUGH):
            self.failed[page] = t[0]
            return False
        try:
            with urllib.request.urlopen(urllib.request.Request(SITE + page, headers={"User-Agent": UA}), timeout=25) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            self.missed(page, str(e.code))
            time.sleep(PAUSE)
            if e.code in (401, 403, 429, 503):              # the site says no: longer and longer pauses, then stop
                self.refused(REST)
            return False
        except OSError as e:
            self.missed(page, type(getattr(e, "reason", e)).__name__)
            self.refused(PAUSE)
            return False
        self.row = 0
        self.failed.pop(page, None)
        self.tried.pop(page, None)
        DIR.mkdir(parents=True, exist_ok=True)
        path(page).write_bytes(gzip.compress(raw, mtime=0))
        self.pins[page] = hashlib.sha256(raw).hexdigest()
        time.sleep(PAUSE)
        return True

    def missed(self, page: str, why: str) -> None:
        self.failed[page] = why
        self.tried[page] = [why, self.tried.get(page, [why, 0])[1] + 1]
        DIR.mkdir(parents=True, exist_ok=True)
        TRIED.write_text(json.dumps(self.tried, indent=0), encoding="utf-8")

    def refused(self, wait: float) -> None:
        self.row += 1
        if self.row >= GIVE_UP:
            raise Refused(f"{self.row} refusals in a row: stopped")
        time.sleep(wait * self.row if wait == REST else wait)

    def save(self) -> None:
        FILE.write_text(json.dumps(dict(sorted(self.pins.items())), indent=0) + "\n", encoding="utf-8")


def fetch(log=print) -> dict:
    r = Reader(log)
    try:
        r.get("campionati.html")
        seasons = [x for x in links(text("campionati.html")) if RE_SEASON.match(x)]
        for _ in range(3):
            for s in seasons:
                r.get(s)
        pages = list(dict.fromkeys(x for s in seasons if path(s).exists() for x in links(text(s)) if RE_MATCH.match(x)))
        log(f"{len(seasons)} seasons, {len(pages)} match pages")
        for turn in range(3):
            for n, x in enumerate(pages, 1):
                r.get(x)
                if n % 50 == 0:
                    log(f"turn {turn + 1}: {n}/{len(pages)}, not read {len(r.failed)}")
            if all(v == "404" for v in r.failed.values()):
                break
    except Refused as e:
        log(str(e))
    log(f"pages here {len(r.pins)}, not read {len(r.failed)}: {dict(sorted(r.failed.items())[:20])}")
    return r.failed


def status() -> dict[str, int]:
    """What became of every match page the season pages link to: nothing is retried for ever, nothing is given up without a name."""
    from .readers.asroma import flat, read

    seasons = [x for x in links(text("campionati.html")) if RE_SEASON.match(x)]
    tried = json.loads(TRIED.read_text(encoding="utf-8")) if TRIED.exists() else {}
    out = dict.fromkeys(("match pages", "read, with a match sheet", "read, a friendly", "read, without a sheet or not understood", "not found (404)", "the site refuses (401, 403, 429, 503)", "connection dropped, to be asked again",
                         "connection dropped too many times", "not asked yet", "season pages not read"), 0)
    out["season pages not read"] = sum(not path(s).exists() for s in seasons)
    for x in dict.fromkeys(x for s in seasons if path(s).exists() for x in links(text(s)) if RE_MATCH.match(x)):
        out["match pages"] += 1
        why, times = tried.get(x, (None, 0))
        if path(x).exists():
            t = flat(text(x))
            k = "read, with a match sheet" if read(x, t) else "read, a friendly" if re.search("amichevole", x + t[:400], re.IGNORECASE) else "read, without a sheet or not understood"
        else:
            k = ("not asked yet" if not why else "not found (404)" if why == "404" else "the site refuses (401, 403, 429, 503)" if why in ("401", "403", "429", "503")
                 else "connection dropped, to be asked again" if times < ENOUGH else "connection dropped too many times")
        out[k] += 1
    return out


def pin() -> int:
    """Write the checksums of the pages read so far. A step of its own: a reading that lasts hours must not keep changing a versioned file."""
    r = Reader()
    for f in sorted(DIR.glob("*.gz")):
        r.get(f.name.removesuffix(".gz"))
    r.save()
    return len(r.pins)


if __name__ == "__main__":
    print(pin(), "pages pinned") if sys.argv[1:] == ["pin"] else print(status()) if sys.argv[1:] == ["status"] else fetch(lambda s: print(s, flush=True))

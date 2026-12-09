"""Source adapters, in ingestion order: Transfermarkt first (its ids anchor the canonical entities), then the
crosswalk and the sources that link to those anchors."""

from __future__ import annotations

from pathlib import Path


def ADAPTERS(*, tm_file: Path | None = None, reep_dir: Path | None = None, of_dirs: dict | None = None,
             evaluation: bool = False) -> list:
    from .bokamosho import BokamoshoEuro
    from .commercial import ApiFootball, OpenMatchday, Sportmonks
    from .openfootball import OpenFootball
    from .reep import Reep
    from .static import static_adapters
    from .statsbomb import StatsBomb
    from .transfermarkt import Transfermarkt
    of_dirs = of_dirs or {}
    from ...paths import CACHE
    out = [Transfermarkt(local_file=tm_file, cache_dir=CACHE / "tm"), *static_adapters(), BokamoshoEuro(), Reep(local_dir=reep_dir),
           OpenFootball("openfootball_leagues", of_dirs.get("openfootball_leagues")),
           OpenFootball("openfootball_world", of_dirs.get("openfootball_world"))]
    if evaluation:
        out.append(StatsBomb())
    # disabled ones are listed so that every run records them as `skipped` with the reason
    out += [ApiFootball(), Sportmonks(), OpenMatchday()]
    return out

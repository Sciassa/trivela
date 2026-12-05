"""Club careers from Wikidata (SPEC §0.13, v26): only spells with at least one game, matched by Transfermarkt IDs,
checked against Transfermarkt before use."""

import json

import pytest

from trivela_data import careers as C
from trivela_data.tm_core import TM_DB

DATA = C.ROOT.parent / "apps" / "web" / "public" / "data" / "games"
needs_db = pytest.mark.skipif(not TM_DB.exists(), reason="Transfermarkt dataset not downloaded")

TONI, JUVENTUS = 5980, 506
KEIRRISON, BARCELONA = 68821, 131
BECAO, MILAN = 410158, 5


def test_static_copy_keeps_only_spells_with_games():
    raw = C.load()
    assert raw["fetched"] and len(raw["spells"]) > 20000
    for pid, team, start, end, apps in raw["spells"]:
        assert isinstance(pid, int) and isinstance(team, int) and isinstance(start, int)
        assert end is None or isinstance(end, int)
        assert apps >= 0


@pytest.fixture(scope="module")
def careers():
    from trivela_data.tm_core import TM
    return TM().careers


@needs_db
def test_careers_agree_with_transfermarkt(careers):
    """Since 2013, at the clubs of the dataset, the spells of Wikidata of the well-known players must be games or
    transfers of Transfermarkt (the rest are moves the transfers table misses, checked by hand in v26)."""
    r = careers.report
    assert careers.ok, r
    assert r["checked"] > 5000 and r["agreed"] >= C.MIN_AGREE * r["checked"]
    # on every player, well known or not, Wikidata is not good enough: that is why only the well-known count
    import duckdb
    everyone = C.Careers(duckdb.connect(str(TM_DB), read_only=True))
    assert not everyone.ok


@needs_db
def test_known_cases(careers):
    """Toni played for Juventus in 2011 (missing from the transfers); reserve sides and plain mistakes stay out:
    Keirrison never played for Barcelona (0 games), Becão never played for Milan (no games recorded)."""
    assert JUVENTUS in careers.clubs(TONI)
    assert BARCELONA not in careers.clubs(KEIRRISON)
    assert MILAN not in careers.clubs(BECAO)
    assert all(s[3] >= 1 and s[1] <= C.LAST_START for v in careers.by_player.values() for s in v)


def _load(g):
    p = DATA / f"{g}.json"
    if not p.exists():
        pytest.skip("packs not generated")
    d = json.loads(p.read_text(encoding="utf-8"))
    return d if isinstance(d, list) else d["items"]


def test_incrocio_counts_wikidata_careers_as_soft_answers():
    """L'Incrocio: «played for Juventus» accepts Luca Toni, but only as a soft answer (a club known only from Wikidata
    never makes a grid valid and is never shown as a solution); the universe cites Wikidata."""
    u = _load("incrocio")[0]
    assert any(s["family"] == "wikidata" for s in u["sources"])
    juve = next(k for k, c in enumerate(u["criteria"]) if c["id"] == f"club:{JUVENTUS}")
    toni = next(p for p in u["players"] if p[0] == f"tm:p:{TONI}")
    assert juve not in toni[4] and juve in toni[5]
    soft = [p for p in u["players"] if len(p) > 5]
    assert len(soft) > 300
    for p in soft:
        assert not set(p[4]) & set(p[5])
        assert all(u["criteria"][c]["kind"] in ("club", "nat") for c in p[5])  # v28: unconfirmed citizenships too (SPEC §0.14)

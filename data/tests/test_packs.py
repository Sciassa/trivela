"""Invariants of the generated packs (apps/web/public/data). Run after `python -m trivela_data.generate`."""

import json
import re
from collections import Counter
from pathlib import Path

import pytest
from PIL import Image

from trivela_data.postprocess import is_show_case
from trivela_data.tm_core import articled, clean_club, fee_label, season_label

DATA = Path(__file__).resolve().parents[2] / "apps" / "web" / "public" / "data"
GAMES = ["tiro_secco", "mercato", "decina", "dischetto", "formazione", "giramondo", "asta", "maglia", "testa_a_testa", "bandiere"]
# visual games (SPEC §0.8): as many questions as the licensed assets allow, with a floor of their own
VISUAL = {"stemma": 150, "figurina": 300}
PUBLIC = DATA.parent
FREE = {"cc0", "pd", "cc-by", "cc-by-sa"}
pytestmark = pytest.mark.skipif(not (DATA / "manifest.json").exists(), reason="packs not generated")


def load(game):
    return json.loads((DATA / "games" / f"{game}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("game", GAMES)
def test_at_least_1000_new_questions_with_sources(game):
    items = load(game)
    assert len(items) >= 1000
    assert len({it["id"] for it in items}) == len(items)
    assert all(it["sources"] and it["script"] for it in items)
    assert not any(is_show_case(it) for it in items)


def test_tiro_secco_has_four_distinct_options_and_variety():
    items = load("tiro_secco")
    for it in items:
        assert len(it["options"]) == 4 and len(set(it["options"])) == 4 and 0 <= it["correct"] < 4
    assert len({it["generator"].split("@")[0] for it in items}) >= 15


def test_giramondo_is_chronological_and_has_no_repeated_club():
    for it in load("giramondo"):
        entries = [e for c in it["clues"] for e in c.split("; ") if re.match(r"\d{4} ", e)]
        years = [int(e[:4]) for e in entries]
        clubs = [e[5:] for e in entries]
        assert years == sorted(years), it["answer"]["display"]
        assert len(set(clubs)) == len(clubs), it["answer"]["display"]  # first arrival only: no back-and-forth
        assert len(it["clues"]) == 5


def test_league_tags():
    """Every item names the competition it belongs to, so the league filter can work."""
    tagged = {g: sum(1 for it in load(g) if any(e.startswith("comp:") for e in it["entities"])) for g in GAMES}
    # v16: a career too, tagged with the leagues the player really played in (league appearances), never untagged
    assert all(n == len(load(g)) for g, n in tagged.items()), tagged
    leagues = {"IT1", "GB1", "ES1", "L1", "FR1"}
    for lg in leagues:
        enough = [g for g in GAMES if sum(1 for it in load(g) if f"comp:{lg}" in it["entities"]) >= 40 or g in ("giramondo",)]
        assert len(enough) >= 5, (lg, enough)


RARE_ANOMALIES = {"an_portiere_gol", "an_difensore_tripletta", "an_difensore_doppietta", "an_panchina_tripletta", "an_poker", "an_autogol_e_gol",
                  "an_subentrato_espulso_5", "an_subentrato_espulso_10", "an_espulso_presto_5", "an_espulso_presto_10", "an_tre_espulsi",
                  "an_andata_ritorno", "an_portiere_assist", "an_gol_lampo_2"}


def test_wrong_options_are_not_spotted_by_fame():
    """SPEC §4.1, v10: the right answer used to be the one unknown name among three stars (half of the records). The
    wrong options are now as famous as the answer and the answer is the least famous, the most famous or one in between
    about equally often."""
    fame = {e["name"]: e["fame"] for e in json.loads((DATA / "entities.json").read_text(encoding="utf-8"))}
    for tag in ("record", None):
        rank, n = Counter(), 0
        for it in load("tiro_secco"):
            if it.get("tag") != tag:
                continue
            f = [fame.get(o) for o in it["options"]]
            if None in f:
                continue
            n += 1
            rank[sum(1 for v in f if v < f[it["correct"]])] += 1
        assert n >= 300, (tag, n)
        assert all(0.1 <= rank[k] / n <= 0.4 for k in range(4)), (tag, {k: round(v / n, 2) for k, v in rank.items()})


def test_one_question_per_rare_fact():
    """The same record with three other names was the same question: once seen, never hard again."""
    items = [it for it in load("tiro_secco") if it.get("tag") == "record"]
    facts = Counter((it["generator"], next(e for e in it["entities"] if e.startswith("comp:")), it["options"][it["correct"]]) for it in items)
    assert max(facts.values()) == 1, facts.most_common(3)


def test_rare_records_are_part_of_tiro_secco_and_only_genuinely_rare():
    """The old Anomalia game is one family of Tiro Secco questions. Everyday events (a substitute scoring, a forward without a goal) are not records."""
    assert not (DATA / "games" / "anomalia.json").exists()
    items = [it for it in load("tiro_secco") if it.get("tag") == "record"]
    assert len(items) >= 400
    gens = {it["generator"].split("@")[0] for it in items}
    assert gens <= RARE_ANOMALIES, gens - RARE_ANOMALIES
    assert all(it["generator"].startswith("an_") for it in items)
    # the headline records the game promises are all there
    for must in ("an_portiere_gol", "an_autogol_e_gol", "an_subentrato_espulso_5", "an_difensore_tripletta", "an_tre_espulsi", "an_andata_ritorno"):
        assert must in gens, must
    for it in items:
        g = it["generator"].split("@")[0]
        if g == "an_subentrato_espulso_5":
            assert int(re.search(r"\((\d+) minuti dopo\)", it["script"]).group(1)) < 5, it["script"]
        if g == "an_subentrato_espulso_10":
            assert 5 <= int(re.search(r"\((\d+) minuti dopo\)", it["script"]).group(1)) < 10, it["script"]
        if g == "an_espulso_presto_5":
            assert int(re.search(r"espulso al (\d+)'", it["script"]).group(1)) <= 5, it["script"]
        if g == "an_espulso_presto_10":
            assert 5 < int(re.search(r"espulso al (\d+)'", it["script"]).group(1)) <= 10, it["script"]
        if g == "an_tre_espulsi":
            assert int(re.search(r"con (\d+) giocatori espulsi", it["script"]).group(1)) >= 3, it["script"]
        if g == "an_gol_lampo_2":
            m = re.search(r"entrato al (\d+)', gol al (\d+)'", it["script"])
            assert m and 0 <= int(m.group(2)) - int(m.group(1)) <= 2, it["script"]
        if g == "an_autogol_e_gol":
            assert "autogol" in it["script"] and "gol per la propria squadra" in it["script"]


def test_squad_value_questions():
    """SPEC §4.1, v16: «which of these four clubs had the most valuable squad?», last three seasons only, the definition in
    the question, four clubs of the same league and season each at least 8% below the previous, the right one the top."""
    items = [it for it in load("tiro_secco") if it.get("tag") == "valore"]
    assert len(items) >= 120
    seasons = {it["yearMin"] for it in items}
    assert len(seasons) == 3 and max(seasons) - min(seasons) == 2
    for it in items:
        assert "Valori Transfermarkt al 1° gennaio" in it["question"] and "scesi in campo in campionato" in it["question"]
        assert sum(1 for e in it["entities"] if e.startswith("comp:")) == 1 and sum(1 for e in it["entities"] if e.startswith("tm:c:")) == 4
        values = [float(v.replace(",", ".")) for v in re.findall(r" (\d+(?:,\d+)?) mln €", it["script"])]
        assert len(values) == 4 and all(a >= 1.08 * b for a, b in zip(values, values[1:])), it["script"]
        first = re.match(r"(.+?) \d", it["script"].split("in campionato. ")[1]).group(1)
        assert it["options"][it["correct"]] == first, it["script"]  # the right option is the most valuable of the four


def test_formazione_only_iconic_matches():
    """SPEC §4.6, v16: only memorable matches, many different teams; derbies only when they ended 5+ goals or 3+ apart."""
    items = load("formazione")
    kinds = {it["generator"] for it in items}
    assert kinds <= {"formazione_coppa", "formazione_derby", "formazione_vetta", "formazione_punteggio", "formazione_mondiale", "formazione_europeo"}, kinds
    assert len(kinds) == 6
    for it in items:
        comp = it["competition"]
        if it["generator"] == "formazione_coppa":
            assert re.search(r"quarti|semifinale|finale", comp), comp
            assert not re.search(r"girone|giornata|spareggi", comp), comp
            # v25: the round of 16 only in the Champions League (great clubs, or 5+ goals, or 3+ apart: the generator decides)
            if "ottavi" in comp:
                assert comp.startswith("Champions League"), comp
            # Coppa Italia and Conference League only in the final, Europa League from the semi-finals on
            if re.match(r"(Coppa Italia|Conference League)", comp):
                assert re.search(r"\bfinale\b", comp) and "semifinale" not in comp, comp
            if comp.startswith("Europa League"):
                assert "quarti" not in comp, comp
        elif it["generator"] == "formazione_derby":
            a, b = map(int, re.search(r" (\d+)-(\d+)$", it["title"]).groups())
            assert a + b >= 5 or abs(a - b) >= 3, it["title"]
        elif it["generator"] in ("formazione_mondiale", "formazione_europeo"):
            # v19: knockout games of the World Cups 2006–2022 and the Euros 2008–2024 (line-ups from intl.py)
            assert re.match(r"(Mondiale|Europeo) 20\d\d, (ottavi|quarti|semifinale|finale)", comp), comp
        elif it["generator"] == "formazione_punteggio":
            a, b = map(int, re.search(r" (\d+)-(\d+)$", it["title"]).groups())
            assert a + b >= 8 or abs(a - b) >= 6, it["title"]
        else:
            assert "giornata" in comp, comp
    teams = Counter(t["name"] for it in items for t in it["teams"])
    # the big clubs play most of the great nights; the draw rests a club for six matches (SPEC §5.3)
    assert len(teams) >= 120 and max(teams.values()) <= 0.15 * len(items), teams.most_common(3)
    # the five to find are among the best-known starters: never an unknown full-back
    assert all(sum(1 for p in t["players"] if p["hidden"]) == 5 for it in items for t in it["teams"])


def test_dischetto_has_the_new_rankings():
    gens = {it["generator"].split("@")[0] for it in load("dischetto")}
    for g in ("dis_league_reds", "dis_league_subapps", "dis_season_subapps", "dis_league_shirts", "dis_season_old", "dis_tournament_scorers"):
        assert g in gens, g
    shirts = [it for it in load("dischetto") if it["generator"].split("@")[0] == "dis_league_shirts"]
    assert any("Serie A" in it["title"] for it in shirts)
    for it in load("dischetto"):
        assert not any(r["name"].startswith("#") for r in it["ranking"]), it["title"]


def test_mercato_mostly_big_transfers_in_every_league():
    """SPEC §4.3 (v11): transfers of all five leagues, tagged with the leagues of the two clubs at the time; about four in
    five worth 20 million or more (the engine draws the generators 0.78/0.22), the cheaper ones only for known players."""
    items = load("mercato")
    big = [it for it in items if it["generator"] == "mercato"]
    minor = [it for it in items if it["generator"] == "mercato_minore"]
    assert len(big) + len(minor) == len(items) and len(big) >= 900
    millions = lambda it: float(it["clues"][0].split()[0].replace(".", "").replace(",", ".")) if "mln" in it["clues"][0] else 0.0  # noqa: E731
    assert all(millions(it) >= 20 for it in big) and all(millions(it) < 20 for it in minor)
    assert all(it["fame"] >= 80 for it in minor)
    for lg in ("IT1", "GB1", "ES1", "L1", "FR1"):
        assert sum(1 for it in big if f"comp:{lg}" in it["entities"]) >= 150, lg
        assert sum(1 for it in minor if f"comp:{lg}" in it["entities"]) >= 50, lg


def test_testa_a_testa_chains():
    """SPEC §4.11: nine players, one statistic, eight comparisons closer and closer, both ways, never a tie, window declared."""
    from trivela_data.gen_testa import Testa

    items = load("testa_a_testa")
    stats = {it["generator"].split("@")[0] for it in items}
    assert {"testa_gol", "testa_presenze", "testa_altezza", "testa_valore", "testa_cartellino", "testa_eta"} <= stats
    for it in items:
        ch = it["chain"]
        assert len(ch) == 9 and len({c["id"] for c in ch}) == 9
        ups = [b["value"] > a["value"] for a, b in zip(ch, ch[1:])]
        assert any(ups) and not all(ups), it["title"]
        assert not any(ups[k] == ups[k + 1] == ups[k + 2] for k in range(len(ups) - 2)), it["title"]
        kind = {"cm": "cm", "anni": "years"}.get(it["unit"], "rel")
        for step, (a, b) in enumerate(zip(ch, ch[1:])):
            assert a["value"] != b["value"] and Testa.gap_ok(kind, step, a["value"], b["value"]), (it["title"], step, a, b)
        comps = {e for e in it["entities"] if e.startswith("comp:")}
        if it["unit"] in ("gol", "presenze"):
            # a league window, or (v17, national teams) the date of the caps or the editions of the tournaments
            assert re.search(r"\(dal \d{4}/\d{2} al \d{4}/\d{2}\)|\(stagione \d{4}/\d{2}\)|\(al 6 luglio 2026\)|\(\d{4}–\d{4}\)", it["title"]), it["title"]
        assert len(comps) == 1 or comps == set(NAT), comps


def test_no_true_or_false_transfers():
    """v26, decision of the user: the true-or-false transfers are gone from the game."""
    items = load("tiro_secco")
    assert not any(it.get("tag") == "vf" or it["generator"].startswith("ts_vero_falso") or "transfer" in it for it in items)


def test_tiro_secco_season_families():
    """SPEC §4.1, v15: the questions of the old Le Statistiche and La Stagione dei Campioni now live in the Tiro Secco."""
    items = load("tiro_secco")
    fam = Counter(it.get("tag") for it in items)
    assert fam["scheda"] >= 400 and fam["campioni"] >= 1000 and fam["confronto"] >= 300, fam
    # every family of questions is there, so the four questions of a match can all be of a different kind
    assert {"record", "valore", "scheda", "campioni", "confronto", None} <= set(fam)
    assert "nomi" not in fam  # the word games on surnames are gone (v16)
    cards = Counter()
    for it in (x for x in items if x.get("tag") == "scheda"):
        c = it["card"]
        st = c["stats"]
        assert c["scope"] == f"Solo {c['competition']}" and re.fullmatch(r"\d{4}/\d{2}", c["season"])
        assert st["presenze"] >= 20 and c["role"]
        # a season worth remembering: never «20 games, 0 goals»
        assert st["gol"] >= 5 or st["assist"] >= 10 or st["gol"] + st["assist"] >= 14, st
        assert sum(1 for e in it["entities"] if e.startswith("comp:")) == 1
        cards[(c["competition"], c["season"], tuple(st.values()), c["role"], c["nat"])] += 1
    assert max(cards.values()) == 1
    for it in (x for x in items if x.get("tag") == "confronto"):
        # the four values are named in the Copione, all different, the answer first
        vals = [int(v) for v in re.findall(r" (\d+) (?:gol|assist|gialli)", it["script"])]
        assert len(vals) == 4 and len(set(vals)) == 4 and vals == sorted(vals, reverse=True), it["script"]
        assert it["options"][it["correct"]] in it["script"].split(",")[1]
        assert "in campionato" in it["question"]
    gens = {it["generator"].split("@")[0] for it in items if it.get("tag") in ("campioni", "confronto")}
    assert {"stg_campione", "stg_capocannoniere", "stg_assist", "stg_portiere", "stg_attacco", "stg_difesa", "stg_club_marcatore",
            "stg_club_presenze", "stg_club_assist", "stg_club_posizione", "ts_confronto_gol", "ts_confronto_assist", "ts_confronto_gialli"} <= gens
    # the Ligue 1 2019/20 was stopped: its table is not complete, no champion asked
    assert not any(it["generator"].startswith("stg_campione") and "Ligue 1 2019/20" in it["question"] for it in items)


def test_bandiere_lineups():
    """SPEC §4.14: eleven real starters of one side, each with a nationality and a flag file; the team among four."""
    flags = DATA.parent / "flags"
    items = load("bandiere")
    for it in items:
        assert len(it["players"]) == 11 and len({p["id"] for p in it["players"]}) == 11
        assert all(p["flag"] and p["nat"] and p["name"] and (flags / f"{p['flag']}.svg").exists() for p in it["players"])
        assert sum(1 for p in it["players"] if p["y"] == min(q["y"] for q in it["players"])) == 1  # one goalkeeper at the back
        assert len(set(it["options"])) == 4 and it["options"][it["correct"]] == it["team"]
        assert it["formation"] is None or re.fullmatch(r"\d(-\d)+", it["formation"])
    # v16: every club with five seasons in its league, one line-up per club and season: not always the same big six;
    # v18: Serie A, the main focus, up to three per club and season, each with a different mix of flags
    teams = Counter(it["team"] for it in items if it["league"] != "in Serie A")
    assert len(teams) >= 80 and max(teams.values()) <= 14, teams.most_common(3)
    per = Counter((it["team"], it["season"]) for it in items)
    assert all(n <= (3 if it["league"] == "in Serie A" else 1) for it in items for n in [per[(it["team"], it["season"])]])
    mixes = {(it["team"], it["season"], tuple(sorted(p["nat"] for p in it["players"]))) for it in items}
    assert len(mixes) == len(items)
    assert sum(1 for it in items if it["league"] == "in Serie A") >= 500


def test_maglia_asks_for_a_number_and_skips_banal_ones():
    items = load("maglia")
    for it in items:
        assert it["answer"]["kind"] == "number" and 1 <= it["answer"]["value"] <= 99
        assert it["player"] in it["question"]
        v, role = it["answer"]["value"], it["role"]
        assert not (v == 1 and role == "GK") and not (v == 9 and role == "ATT"), it["question"]
    kinds = [it["generator"].split("@")[0] for it in items]
    assert kinds.count("maglia_anomala") >= 120 and kinds.count("maglia_pesante") >= 300
    # the same shirt in five seasons is one question, and nobody fills more than two (Viviano came back match after match)
    shirts = [(it["player"], it["team"], it["answer"]["value"]) for it in items]
    assert len(shirts) == len(set(shirts))
    per_player = Counter(next(e for e in it["entities"] if e.startswith(("tm:p:", "x:p:"))) for it in items)
    assert max(per_player.values()) <= 2, per_player.most_common(3)
    classic = [it for it in items if it["generator"].startswith("maglia_numero") and it["answer"]["value"] < 12]
    assert len(classic) <= 0.08 * len(items)  # plain numbers are the exception


def test_rankings_and_sets():
    for it in load("dischetto"):
        ranks = [r["rank"] for r in it["ranking"]]
        assert ranks == sorted(ranks) and ranks[0] == 1 and len(it["ranking"]) >= 10 and it["hint"]
    assert all(14 <= len(it["members"]) <= 17 for it in load("decina"))
    assert all(8 <= len(it["members"]) <= 30 for it in load("asta"))


def test_formazione_hides_five_per_team():
    for it in load("formazione"):
        for team in it["teams"]:
            assert len(team["players"]) == 11 and sum(p["hidden"] for p in team["players"]) == 5


def test_entities_are_unique_people():
    ents = json.loads((DATA / "entities.json").read_text(encoding="utf-8"))
    assert len({e["id"] for e in ents}) == len(ents)
    manolas = [e for e in ents if "manolas" in e["name"].lower()]
    assert len(manolas) == 1, manolas


def test_helpers():
    assert clean_club("Associazione Sportiva Roma") == "Roma" and clean_club("Inter Milan") == "Inter"
    assert fee_label(20_900_000) == "20,9 mln €" and season_label(2015) == "2015/16"
    assert articled("di", "Inter") == "dell'Inter" and articled("con", "Juventus") == "con la Juventus"
    assert articled("di", "PSG") == "del PSG" and articled("di", "Paesi Bassi", True) == "dei Paesi Bassi"


def test_visual_games_have_their_own_floor_and_no_copies():
    for game, floor in VISUAL.items():
        items = load(game)
        assert len(items) >= floor, (game, len(items))
        assert len({it["id"] for it in items}) == len(items)
        # one question per crest and variant, one profile per player: never the same picture twice to reach a number
        key = (lambda it: (it["original"], it["variant"])) if game == "stemma" else (lambda it: it["card"]["photo"])
        assert len({key(it) for it in items}) == len(items)


def test_assets_are_all_licensed_and_credited():
    """SPEC §0.8: every crest and photo on the site is in the manifest, with its source page and author; a free licence for
    every Commons file, the user's decision for the football-logos club logos."""
    m = json.loads((DATA / "assets-manifest.json").read_text(encoding="utf-8"))
    listed = set()
    logos = json.loads((DATA.parents[3] / "data" / "static" / "logos_map.json").read_text(encoding="utf-8"))
    by_club = {f"tm:c:{r['tm']}": r for r in logos["logos"]}
    assert len(by_club) == len(logos["logos"])  # one logo per club
    for a in m["assets"]:
        assert a["author"] and a["attribution"] and a["licence"]
        for f in a["files"].values():
            assert (PUBLIC / f).exists(), f
            listed.add(f)
        if a["source"].startswith("luukhopman/football-logos"):
            # the user's decision (SPEC §0.8, v16): no licence declared; only club logos, each one in the reviewed table
            assert a["kind"] == "stemma" and a["licence_class"] == "none" and a["subject"] in by_club, a
            assert a["page"].startswith("https://github.com/luukhopman/football-logos/blob/" + logos["commit"])
            assert a["status"].startswith("decisione dell'utente")
            continue
        assert a["licence_class"] in FREE, a
        assert a["page"].startswith("https://commons.wikimedia.org/") and a["wikidata"].startswith("Q")
        assert a["status"].startswith("verificato")
        if a["kind"] == "foto" or len(a["files"]) > 1:
            assert a["modifiable"], a  # a transformed file only from a licence that allows it
    on_disk = {f"{d}/{p.name}" for d in ("crests", "photos") for p in (PUBLIC / d).glob("*")}
    assert on_disk == listed, sorted(on_disk ^ listed)[:5]
    assert m["counts"]["stemmi"] == sum(1 for a in m["assets"] if a["kind"] == "stemma")


def test_stemma_questions():
    """SPEC §4.15: a transformed crest of a licensed file, four clubs, the answer among them, the variants all present."""
    m = json.loads((DATA / "assets-manifest.json").read_text(encoding="utf-8"))
    crest_files = {f for a in m["assets"] if a["kind"] == "stemma" for f in a["files"].values()}
    items = load("stemma")
    for it in items:
        assert it["variant"] in ("notext", "blur", "silhouette")  # no colour bands since v16: too hard
        assert len(set(it["options"])) == 4 and it["options"][it["correct"]] == it["team"]
        assert it["original"] in crest_files and it["credit"]
        assert it["image"] in crest_files and it["image"] != it["original"]
        # the file names never name the club
        assert not any(w.lower() in (it["image"] or "") for w in it["team"].split() if len(w) > 3)
        assert sum(1 for e in it["entities"] if e.startswith("comp:")) == 1
    per = Counter(it["variant"] for it in items)
    assert per["blur"] and per["silhouette"] and not per["colors"], per


def test_figurina():
    """SPEC §4.16 and §14.3: a covered card of a notable player with a licensed photo; four clues (never the season's
    numbers), four frames from coarse to sharp, real numbers only, no rating; the style from objective thresholds; the answer is the player on the card."""
    m = json.loads((DATA / "assets-manifest.json").read_text(encoding="utf-8"))
    photo_files = {a["subject"]: set(a["files"].values()) for a in m["assets"] if a["kind"] == "foto"}
    items = load("figurina")
    labels = ("Ruolo", "Nazionalità", "Anno di nascita", "Squadra")
    for it in items:
        c, pid = it["card"], it["answer"]["ids"][0]
        assert c["id"] == pid and c["name"] == it["answer"]["display"] and it["entities"].count(pid) == 1
        assert set(c) == {"id", "name", "nat", "flag", "club", "role", "season", "competition", "stats", "style", "photo", "credit"}
        assert c["stats"]["presenze"] >= 10 and c["style"] in ("classica", "speciale", "leggendaria")
        assert re.fullmatch(r"\d{4}/\d{2}", c["season"]) and c["credit"]
        assert [x.split(": ")[0] for x in it["clues"]] == list(labels)
        # every picture is a licensed photo of this very player (matched by Transfermarkt id), never named after him
        assert len(it["frames"]) == 4 and set(it["frames"]) | {c["photo"]} <= photo_files[pid]
        surname = it["answer"]["display"].split()[-1].lower()
        assert len(surname) < 5 or not any(surname in f for f in it["frames"] + [c["photo"]])
        assert it["flag"] == c["flag"] and (c["flag"] is None or (PUBLIC / "flags" / f"{c['flag']}.svg").exists())
        assert sum(1 for e in it["entities"] if e.startswith("comp:")) == 1 and it["activeYears"]
    sizes = [Image.open(PUBLIC / f).size for f in items[0]["frames"]]
    assert sizes == sorted(sizes) and sizes[0] == (12, 16) and sizes[-1][0] < 60  # a face shape from the start, never the sharp portrait before the reveal
    styles = Counter(it["card"]["style"] for it in items)
    assert styles["classica"] > 0 and styles["speciale"] > 0 and styles["leggendaria"] > 0, styles


NAT = ("comp:FIWC", "comp:EURO")


def test_national_teams_are_a_small_share_of_every_game():
    """v17: World Cups and Euros in every game where they make sense, never the bulk of a pack."""
    share = {}
    for g in (*GAMES, "stemma", "figurina"):
        items = load(g)
        share[g] = sum(1 for it in items if any(e in NAT for e in it["entities"])) / len(items)
    for g in ("tiro_secco", "decina", "dischetto", "asta", "testa_a_testa", "maglia", "formazione"):
        assert share[g] > 0, (g, share)
    for g in ("mercato", "bandiere", "stemma", "figurina", "giramondo"):
        assert share[g] == 0, (g, share)
    assert all(v <= 0.155 for v in share.values()), share
    fam = Counter(it.get("tag") for it in load("tiro_secco"))
    assert 450 <= fam["nazionali"] <= 600, fam


def test_national_questions_only_on_finished_tournaments_and_known_players():
    """v26 (SPEC §0.12): the 2026 World Cup is complete, its knockout stage from openfootball checked against
    Transfermarkt. Every question that uses it cites openfootball (or is a Transfermarkt total); nothing after 2026.
    Every player named is known to the dataset."""
    names = {e["id"] for e in json.loads((DATA / "entities.json").read_text(encoding="utf-8"))}
    of = lambda it: any(s["family"] == "openfootball" for s in it["sources"])
    for it in load("tiro_secco"):
        if it.get("tag") != "nazionali":
            continue
        if "Mondiali 2026" in it["question"] or "Mondiale 2026" in it["question"]:
            one_game = any("tabellino" in s["label"] for s in it["sources"])
            assert of(it) or one_game or "Transfermarkt, dati al 6 luglio 2026" in it["question"], it["question"]
        if it["generator"] in ("ts_naz_gol", "ts_naz_presenze"):
            assert not of(it), it["id"]
        assert len(set(it["options"])) == 4
        assert all(e in names for e in it["entities"] if e.startswith("tm:p:")), it["id"]
    for g in ("dischetto", "decina", "asta", "testa_a_testa"):
        for it in load(g):
            if any(e in NAT for e in it["entities"]):
                assert it["yearMax"] <= 2026, (g, it["id"], it["yearMax"])
                if "comp:FIWC" in it["entities"] and it["yearMax"] == 2026 and not it["generator"].startswith("testa_presenze") \
                        and not it["generator"].startswith("testa_gol_naz"):
                    assert of(it), (g, it["id"])
    for it in load("maglia") + load("formazione"):
        if any(e in NAT for e in it["entities"]):
            assert 2006 <= it["yearMin"] <= 2026, it["id"]
            assert not of(it), it["id"]


def test_awards_only_trusted_years():
    """Ballon d'Or and Golden Shoe from Wikidata (SPEC §0.9): one winner per year, known to the dataset; no year after
    the dataset snapshot; the Golden Shoe only when the dataset confirms the clear top scorer of the five leagues."""
    items = [it for it in load("tiro_secco") if it["generator"] in ("ts_pallone_oro", "ts_scarpa_oro")]
    assert 8 <= len(items) <= 30
    for it in items:
        assert it["yearMax"] <= 2025
        assert any(s["family"] == "wikidata" for s in it["sources"])
        assert "comp:PREMI" in it["entities"]


def test_manifest_eligibility_for_the_filter_warning():
    """v18: the app warns before a match when the filters leave a game with few questions, without downloading the
    packs: the manifest counts every pack by league mask and «from year»."""
    m = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    for g, n in m["counts"].items():
        el = m["eligibility"][g]
        assert sum(el.values()) == n, g
        assert all(re.fullmatch(r"\d+:\d+", k) for k in el)


def test_editorial_blacklist_is_applied():
    """v18: the questions the author threw out (data/static/blacklist.json) are not in the packs."""
    from trivela_data.postprocess import blacklist

    banned = blacklist()
    for g in (*GAMES, "stemma", "figurina"):
        assert not banned & {it["id"] for it in load(g)}, g


def test_formazione_sides_are_balanced():
    """v19: the five to find of the two sides are about as well known (Spagna–Burundi is not a question): every
    instance hides five players per side, and the national games are knockout games, great teams only until 2012."""
    big = {"Italia", "Spagna", "Francia", "Germania", "Inghilterra", "Brasile", "Argentina", "Portogallo", "Paesi Bassi", "Belgio", "Croazia"}
    for it in load("formazione"):
        assert all(sum(1 for p in tm["players"] if p["hidden"]) == 5 for tm in it["teams"]), it["id"]
        if it["generator"] in ("formazione_mondiale", "formazione_europeo") and it["yearMin"] <= 2012:
            assert {tm["name"] for tm in it["teams"]} <= big, it["title"]


def test_a_list_title_has_one_set_of_answers():
    """v25 (review): two lists with the same title must have the same answers. Transfermarkt calls Turkey both «Turkey» and
    «Türkiye», and «Turkish players of Galatasaray» came out twice with different names (tm_core.NAT_ALIAS)."""
    for game, key in (("decina", "members"), ("asta", "members"), ("dischetto", "ranking")):
        seen = {}
        for it in load(game):
            ans = frozenset(m["id"] for m in it[key])
            assert seen.setdefault(it["title"], ans) == ans, (game, it["title"])


def test_decina_is_not_two_kinds_of_list():
    """v25 (review): no kind of list fills more than 30% of the room of La Decina (generate.GEN_SHARE of CAPS)."""
    from trivela_data.generate import CAPS, GEN_SHARE
    items = load("decina")
    kinds = Counter(it["generator"].split("@")[0] for it in items)
    assert max(kinds.values()) <= GEN_SHARE["decina"] * CAPS["decina"] + 1, kinds.most_common(3)
    assert len(kinds) >= 12, kinds


def test_three_reds_options_come_from_nearby_seasons():
    """v25 (review): one recent season among three 2012/13 games gave the answer away."""
    for it in load("tiro_secco"):
        if it["generator"].split("@")[0] == "an_tre_espulsi":
            years = [int(re.search(r"(\d{4})(?:/\d\d)?$", o).group(1)) for o in it["options"]]
            right = years[it["correct"]]
            assert all(abs(y - right) <= 3 for y in years), it["options"]


def test_shootout_kickers_are_never_wrong_scorers():
    """v25 (review): in «who scored in the 2022 World Cup final» Dybala, who scored his shoot-out kick, was a wrong option."""
    kickers = {"Paulo Dybala", "Gonzalo Montiel", "Leandro Paredes", "Randal Kolo Muani", "Aurélien Tchouaméni", "Kingsley Coman"}
    asked = [it for it in load("tiro_secco") if it["generator"] in ("ts_naz_gol_finale", "ts_naz_marcatore")
             and "Mondiali 2022" in it["question"] and "Argentina-Francia" in it["question"]]
    assert asked
    for it in asked:
        assert not kickers & set(it["options"]), it["options"]


def test_defenders_of_a_record_were_defenders_on_the_day():
    """v25 (review): «which of these defenders scored twice in one game» uses the role of that game (line-up), not today's
    one only. The script names the role he has today and the game: both must say defender."""
    for it in load("tiro_secco"):
        if it["generator"].split("@")[0] in ("an_difensore_doppietta", "an_difensore_tripletta"):
            assert "(difensore)" in it["script"], it["script"]


def test_surnames_keep_their_particle():
    """The speller looks people up by surname (v27): «di francesco» must find Eusebio Di Francesco, a manager whose
    surname the dataset does not give, as well as Federico; «francesco» alone must not."""
    from trivela_data.tm_core import surname_of
    fam = {e["name"]: e.get("family") for e in json.loads((DATA / "entities.json").read_text(encoding="utf-8"))}
    assert fam["Eusebio Di Francesco"] == "Di Francesco" and fam["Federico Di Francesco"] == "Di Francesco"
    assert fam["Roberto De Zerbi"] == "De Zerbi" and fam["Erik ten Hag"] == "ten Hag"
    assert surname_of("Luis de la Fuente") == "de la Fuente" and surname_of("Gian Piero Gasperini") == "Gasperini"


def test_incrocio_headers_have_a_short_name_and_a_caption():
    """v28 (SPEC §4.18): the headers of the grid never wrap: every criterion has a short name of at most 14 characters
    and a caption, no two criteria look the same in a header, and the window of an achievement stays visible."""
    crit = load("incrocio")[0]["criteria"]
    for c in crit:
        assert c.get("short") and c.get("cap"), c["id"]
        assert len(c["short"]) <= 14, c
        assert len(c["cap"]) <= 20, c
        if c["kind"] == "flag" and c["id"] != "flag:mv50":
            assert any(ch.isdigit() for ch in c["cap"]), c  # the window of the fact
    pairs = Counter((c["short"], c["cap"]) for c in crit)
    assert not [p for p, n in pairs.items() if n > 1]


def test_nationality_from_the_national_team_when_the_dataset_has_none():
    """v28: Transfermarkt leaves Quagliarella without a nationality; his Italy line-ups (World Cup 2010, Euro 2008) give
    it, so «Italia × Sampdoria» accepts him in L'Incrocio, and Handanovic leads the Slovenians of Serie A."""
    uni = load("incrocio")[0]
    crit = {c["id"]: k for k, c in enumerate(uni["criteria"])}
    quag = next(p for p in uni["players"] if p[0] == "tm:p:22328")
    assert crit["nat:Italy"] in quag[4] and crit["club:1038"] in quag[4]
    slo = [x for x in load("dischetto") if "nazionalità Slovenia" in x["title"] and "presenze in Serie A" in x["title"]]
    assert slo and all(x["ranking"][0]["name"] == "Samir Handanovic" for x in slo)


def test_euro_played_means_on_the_pitch_not_on_the_bench():
    """v28: the Euro line-ups hold the whole bench. «Ha giocato un Europeo» is who started or came on (the substitution
    events), also in the line-ups kept out of La Formazione for missing a starter (England's, among others)."""
    uni = load("incrocio")[0]
    k = next(i for i, c in enumerate(uni["criteria"]) if c["id"] == "flag:euro_play")
    played = {p[1] for p in uni["players"] if k in p[4]}
    assert {"Fernando Torres", "Juan Mata", "Steven Gerrard", "Wayne Rooney"} <= played
    assert not {"Víctor Valdés", "Morgan De Sanctis"} & played


def test_every_nationality_a_player_holds_and_only_confirmed_ones_are_certain():
    """v28 (SPEC §0.14): nationalities = Transfermarkt + national team + Wikidata citizenships. A Wikidata citizenship is
    certain only when a second source confirms it (nationality, country of birth, national team); otherwise it is a soft
    answer of L'Incrocio, never in a list (Albert Riera is not Slovenian, Aubameyang is Spanish only for Wikidata)."""
    uni = load("incrocio")[0]
    crit = uni["criteria"]

    def nats(name):
        p = next(p for p in uni["players"] if p[1] == name)
        hard = {crit[c]["label"] for c in p[4] if crit[c]["kind"] == "nat"}
        soft = {crit[c]["label"] for c in (p[5] if len(p) > 5 else []) if crit[c]["kind"] == "nat"}
        return hard, soft

    assert nats("Emiliano Viviano")[0] == {"Italia"}  # no nationality in the dataset: Wikidata's only one
    assert {"Italia", "Brasile"} <= nats("Jorginho")[0]
    assert {"Germania", "Serbia"} <= nats("Neven Subotic")[0]  # Transfermarkt: Germany; he played for Serbia
    hard, soft = nats("Pierre-Emerick Aubameyang")
    assert "Spagna" not in hard and "Spagna" in soft
    lists = [x for g in ("decina", "asta", "dischetto") for x in load(g)]
    for x in lists:
        names = {m["name"] for m in x.get("members", []) + x.get("ranking", [])}
        if "nazionalità Slovenia" in x["title"]:
            assert "Albert Riera" not in names
        if "nazionalità Spagna" in x["title"]:
            assert "Pierre-Emerick Aubameyang" not in names

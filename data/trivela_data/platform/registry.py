"""The source registry: every provider the platform knows, with its licence and what Trivela may do with it.

Policy fields (enforced by the pipeline, not only documented):

- `status`: `production` (feeds silver; may feed gold), `crosswalk` (identities only), `evaluation` (silver in a
  sandbox, never gold, never published), `disabled` (adapter refuses to run), `prohibited` (no adapter may exist);
- `mirror_public`: whether the raw files may be copied into the public GitHub release of the warehouse. Only sources
  whose licence clearly allows redistribution (CC0, public domain, CC BY / BY-SA with attribution) are mirrored;
- `requires_agreement`: a written agreement must be recorded in `agreement_ref` before the adapter may run
  (commercial APIs: their terms do not grant publication of the data inside an app);
- `gold_domains`: the domains this source feeds into the game-ready layer. Today only Transfermarkt does, so the
  generators see exactly the data they always saw (PR 38 §2). Changing this is a product decision.

Nothing here is a legal opinion: `licence_notes` records what the source declares and the open questions.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    kind: str                      # dataset | repository | api | repo_static | site
    homepage: str
    licence: str
    licence_url: str
    redistribution: str            # open | attribution | unverified | restricted | prohibited
    mirror_public: bool
    status: str                    # production | crosswalk | evaluation | disabled | prohibited
    cadence: str                   # how often the upstream changes: daily | weekly | monthly | event | static
    domains: tuple[str, ...]
    gold_domains: tuple[str, ...] = ()
    requires_agreement: bool = False
    agreement_ref: str | None = None
    attribution: str = ""
    licence_notes: str = ""
    datasets: tuple[str, ...] = field(default=())
    # hardening: an essential source that cannot be obtained blocks every publication; an optional one falls back to
    # its approved version (or to the data of the last approved release) and is reported
    essential: bool = False
    depends_on: tuple[str, ...] = ()       # re-fetch when one of these changes (their ids anchor this source's links)
    auth: str = "none"                     # how access is authenticated: none | github_token | api_key (secret name)

    def row(self) -> dict:
        d = asdict(self)
        d["domains"] = ",".join(self.domains)
        d["gold_domains"] = ",".join(self.gold_domains)
        d["datasets"] = ",".join(self.datasets)
        d["depends_on"] = ",".join(self.depends_on)
        return d


TM_GOLD = ("players", "teams", "national_teams", "competitions", "countries", "matches", "match_teams", "match_events",
           "lineups", "appearances", "player_valuations", "player_transfers")

SOURCES: dict[str, Source] = {s.id: s for s in (
    Source("transfermarkt", "Transfermarkt datasets (dcaribou/transfermarkt-datasets)", "dataset",
           "https://github.com/dcaribou/transfermarkt-datasets", "CC0 1.0 declared by the dataset author (Kaggle)",
           "https://www.kaggle.com/datasets/davidcariboo/player-scores", "unverified", False, "production", "weekly",
           ("players", "teams", "competitions", "seasons", "matches", "match_events", "lineups", "appearances",
            "player_valuations", "player_transfers", "national_teams", "countries", "coaches", "referees", "venues"),
           gold_domains=TM_GOLD, datasets=("transfermarkt-datasets.duckdb",), essential=True,
           attribution="Transfermarkt (dataset pubblico dcaribou/transfermarkt-datasets)",
           licence_notes=("The dataset author declares CC0, but the facts are collected from transfermarkt.com, whose "
                          "terms reserve its rights. The two are not assumed equivalent: Trivela keeps the existing use "
                          "(derived question packs) and never re-publishes the raw dataset or its silver/gold tables; "
                          "the public warehouse release stores only its checksum and version.")),
    Source("reep", "Reep Register (withqwerty)", "dataset", "https://www.reep.football/data/", "CC0 1.0",
           "https://creativecommons.org/publicdomain/zero/1.0/", "open", True, "crosswalk", "weekly",
           ("identity",), datasets=("entities", "bridges", "redirects", "overlay_links", "overlay_aliases", "provider_aliases"),
           depends_on=("transfermarkt",),
           attribution="The Reep Register (CC0)",
           licence_notes="Identity register only: bridges are evidence, not independent proof of identity."),
    Source("openfootball_world", "openfootball/world", "repository", "https://github.com/openfootball/world",
           "CC0 1.0 (public domain)", "https://github.com/openfootball/world/blob/master/LICENSE.md", "open", True,
           "production", "weekly", ("competitions", "seasons", "matches", "match_scores"), datasets=("world",),
           attribution="openfootball (CC0)",
           licence_notes="Fixtures and results only; no line-ups or player statistics are assumed."),
    Source("openfootball_leagues", "openfootball/leagues", "repository", "https://github.com/openfootball/leagues",
           "CC0 1.0 (public domain)", "https://github.com/openfootball/leagues/blob/master/LICENSE.md", "open", True,
           "production", "monthly", ("competitions",), datasets=("leagues",), attribution="openfootball (CC0)"),
    Source("openfootball_worldcup", "openfootball/worldcup (2026 knockout stage, existing use)", "repo_static",
           "https://github.com/openfootball/worldcup", "CC0 1.0 (public domain)",
           "https://github.com/openfootball/worldcup", "open", True, "production", "event",
           ("matches", "lineups", "match_events"), datasets=("data/static/openfootball_wc2026.json",), essential=True,
           licence_notes="Already used by the generators (SPEC §0.12) through data/static; registered for provenance."),
    Source("statsbomb_open", "StatsBomb Open Data", "repository", "https://github.com/statsbomb/open-data",
           "StatsBomb Public Data User Agreement", "https://github.com/statsbomb/open-data/blob/master/LICENSE.pdf",
           "restricted", False, "evaluation", "event", ("competitions", "seasons", "matches", "match_events"),
           datasets=("competitions", "matches"), attribution="StatsBomb Open Data",
           licence_notes=("Free use with attribution under StatsBomb's own agreement, not an open licence: kept out of "
                          "the public release and of gold until the redistribution terms are reviewed. Only competition "
                          "and match metadata are ingested by default (events are opt-in).")),
    Source("wikidata_static", "Wikidata (awards, coach birth dates, careers), versioned in data/static", "repo_static",
           "https://www.wikidata.org", "CC0 1.0", "https://www.wikidata.org/wiki/Wikidata:Licensing", "open", True,
           "production", "monthly", ("awards", "coaches", "player_team_history"),
           datasets=("data/static/awards.json", "data/static/managers.json", "data/static/wd_careers.json"), essential=True),
    Source("fjelstul_worldcup", "Fjelstul World Cup Database", "repo_static", "https://github.com/jfjelstul/worldcup",
           "CC BY-SA 4.0", "https://github.com/jfjelstul/worldcup/blob/master/LICENSE", "attribution", True, "production",
           "static", ("lineups", "international_matches", "match_events", "squads", "trophies"),
           datasets=("data/static/intl_lineups.json", "data/static/wc_history.json"), essential=True,
           attribution="Fjelstul World Cup Database (CC BY-SA 4.0), © 2023 Joshua C. Fjelstul, Ph.D."),
    Source("international_results", "International football results (martj42/international_results)", "repo_static",
           "https://github.com/martj42/international_results", "CC0 1.0",
           "https://github.com/martj42/international_results/blob/master/LICENSE", "open", True, "production", "static",
           ("international_matches", "match_events", "trophies"), datasets=("data/static/euro_history.json",), essential=True,
           licence_notes=("Men's full internationals only (README of the source), pinned commit; only the final tournaments of the "
                          "European Championship 1960-2004 are taken (euro_history.EDITIONS). Compiled by its author from "
                          "several sites, Wikipedia and RSSSF among them: not independent of them.")),
    Source("openfootball_euro", "openfootball/euro (rounds, extra time and shoot-outs of the Euros 1960-2004, control)", "repo_static",
           "https://github.com/openfootball/euro", "CC0 1.0", "https://github.com/openfootball/euro/blob/master/LICENSE.md", "open", True,
           "production", "static", ("international_matches",), datasets=("data/static/euro_history.json",), essential=True),
    Source("wikipedia_euro", "Wikipedia in inglese: voci degli Europei 2008-2024 (gironi, eliminazione diretta, finale, rose)",
           "repo_static", "https://en.wikipedia.org", "CC BY-SA 4.0",
           "https://en.wikipedia.org/wiki/Wikipedia:Text_of_the_Creative_Commons_Attribution-ShareAlike_4.0_International_License",
           "attribution", True, "production", "static", ("lineups", "international_matches"),
           datasets=("data/static/intl_lineups.json",), essential=True,
           attribution="Wikipedia, contributori di en.wikipedia.org (CC BY-SA 4.0)",
           licence_notes=("Formazioni, numeri, ruoli della partita, date di nascita e marcatori letti dalle voci a revisioni "
                          "fissate (about.euro.pages di intl_lineups.json, sha256 di ogni pagina). Sostituisce "
                          "bokamosho98/EURO-1960-2024 (nessuna licenza, dati copiati da UEFA.com), tolto nella PR 38.")),
    Source("wikipedia_it_clubs", "Wikipedia in italiano: voci di stagione dei club italiani dal 1927/28 (partite e marcatori)", "repo_static",
           "https://it.wikipedia.org", "CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/deed.it", "attribution", True,
           "production", "static", ("matches", "match_scores", "match_events"), datasets=("data/static/club_history.json",), essential=True,
           attribution="Wikipedia, contributori di it.wikipedia.org (CC BY-SA 4.0)",
           licence_notes=("Tabellini delle voci di stagione a revisioni fissate (pages di club_history.json, sha256 di ogni pagina), letti "
                          "dall'API ufficiale; ogni partita di campionato è raccontata dalle voci delle due squadre, e i disaccordi restano "
                          "scritti. Le tabelle riassuntive servono solo da controllo (SPEC §0.17).")),
    Source("wikimedia_assets", "Wikimedia Commons (crests and photos)", "repo_static", "https://commons.wikimedia.org",
           "per file (CC0, PD, CC BY, CC BY-SA)", "https://commons.wikimedia.org", "attribution", True, "production",
           "monthly", ("assets",), datasets=("data/static/crests.json", "data/static/photos.json"), essential=True),
    Source("football_logos", "luukhopman/football-logos", "repo_static", "https://github.com/luukhopman/football-logos",
           "not declared (user decision, SPEC §0.8)", "", "unverified", False, "production", "static", ("assets",),
           datasets=("data/static/logos_map.json",), essential=True),
    Source("open_matchday", "Open-Matchday (oladeeayo/open-matchday)", "repository",
           "https://github.com/oladeeayo/open-matchday", "non-commercial licence",
           "https://github.com/oladeeayo/open-matchday", "restricted", False, "evaluation", "event", ("matches",),
           licence_notes=("Non-commercial terms: usable only in local evaluation and tests, never in gold, never in a "
                          "public release, unless an authorisation is recorded.")),
    Source("api_football", "API-Football (api-sports.io)", "api", "https://www.api-football.com", "commercial terms",
           "https://www.api-football.com/terms", "restricted", False, "disabled", "daily",
           ("players", "teams", "competitions", "matches", "lineups", "match_events"), requires_agreement=True,
           auth="api_key:API_FOOTBALL_KEY",
           licence_notes=("The terms prohibit reselling and grant no licence to publish the data in apps or sites: the "
                          "adapter stays disabled until a written agreement covering Trivela's use is recorded.")),
    Source("sportmonks", "Sportmonks Football API", "api", "https://www.sportmonks.com", "commercial terms",
           "https://www.sportmonks.com/terms-of-service/", "restricted", False, "disabled", "daily",
           ("players", "teams", "competitions", "matches", "lineups", "match_events"), requires_agreement=True,
           auth="api_key:SPORTMONKS_TOKEN", licence_notes="Disabled until a written agreement covering redistribution inside the app is recorded."),
    # sites that forbid automated access: listed so that nobody adds an adapter for them by mistake (CLAUDE.md, inv. 9)
    Source("sofascore", "Sofascore", "site", "https://www.sofascore.com", "proprietary", "", "prohibited", False,
           "prohibited", "daily", (), licence_notes="No scraping, no private endpoints."),
    Source("flashscore", "Flashscore", "site", "https://www.flashscore.com", "proprietary", "", "prohibited", False,
           "prohibited", "daily", (), licence_notes="No scraping, no private endpoints."),
    Source("diretta", "Diretta.it", "site", "https://www.diretta.it", "proprietary", "", "prohibited", False,
           "prohibited", "daily", (), licence_notes="No scraping, no private endpoints."),
    Source("onefootball", "OneFootball", "site", "https://onefootball.com", "proprietary", "", "prohibited", False,
           "prohibited", "daily", (), licence_notes="No scraping, no private endpoints."),
)}


def gold_source(domain: str) -> str:
    """The source the game-ready layer takes a domain from (one per domain, PR 38 §8)."""
    for s in SOURCES.values():
        if domain in s.gold_domains and s.status == "production":
            return s.id
    raise KeyError(f"no production source feeds gold domain {domain!r}")


def may_run(source_id: str) -> tuple[bool, str]:
    s = SOURCES[source_id]
    if s.status == "prohibited":
        return False, "prohibited: the source forbids automated access"
    if s.status == "disabled":
        return False, "disabled until a written agreement is recorded" if s.requires_agreement else "disabled"
    if s.requires_agreement and not s.agreement_ref:
        return False, "requires a written agreement (agreement_ref)"
    return True, "ok"

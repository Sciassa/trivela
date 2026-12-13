"""Adapters prepared but disabled (PR 38 §5): commercial APIs and non-commercial datasets.

They hold the shape of a future integration (endpoint, key variable, domains) and refuse to run: the registry marks
them `disabled` (API-Football, Sportmonks: their terms grant no licence to publish the data inside the app; enabling
requires a written agreement recorded in `agreement_ref` and a product decision) or `evaluation`
(Open-Matchday: non-commercial terms, local evaluation only). No request is ever sent, no key is read, nothing is
purchased.
"""

from __future__ import annotations

from pathlib import Path

from .base import Adapter, Discovery, FetchResult, SourceNotAllowed


class _Disabled(Adapter):
    key_env = ""
    endpoint = ""

    def discover(self, pin: dict | None = None) -> Discovery:
        self.check_allowed()            # raises for disabled sources
        raise SourceNotAllowed(f"{self.source_id}: not implemented until an agreement is recorded")

    def fetch(self, discovery: Discovery, dest: Path, staging: Path) -> FetchResult:
        raise SourceNotAllowed(self.source_id)

    def load_silver(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        raise SourceNotAllowed(self.source_id)


class ApiFootball(_Disabled):
    source_id = "api_football"
    dataset_id = "v3"
    key_env = "API_FOOTBALL_KEY"
    endpoint = "https://v3.football.api-sports.io"


class Sportmonks(_Disabled):
    source_id = "sportmonks"
    dataset_id = "v3"
    key_env = "SPORTMONKS_TOKEN"
    endpoint = "https://api.sportmonks.com/v3/football"


class OpenMatchday(_Disabled):
    """Non-commercial licence: never part of the scheduled pipeline; a local evaluation would need an explicit
    TRIVELA_EVALUATION=open_matchday and still write only to the sandbox. Not implemented yet."""
    source_id = "open_matchday"
    dataset_id = "repository"

    def check_allowed(self) -> None:
        raise SourceNotAllowed("open_matchday: evaluation-only source (non-commercial terms), not part of the pipeline")

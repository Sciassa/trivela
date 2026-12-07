"""Common contract of the source adapters (PR 38 §5).

An adapter knows one provider and nothing else of the platform's internals:

- `discover()` asks the upstream what its current version is, cheaply (a HEAD, a small manifest, `git ls-remote`),
  without downloading the data;
- `fetch(version, dest, staging)` downloads that version into a new immutable bronze directory (staging first, checksum
  verified, then renamed: a half-written bronze never exists);
- `load_silver(con, bronze, version, ts)` normalises the bronze files into the canonical tables, replacing the rows of
  its own source only (idempotent: loading the same version twice gives the same silver).

The registry decides whether an adapter may run (`registry.may_run`): disabled, prohibited and agreement-bound sources
raise `SourceNotAllowed` before any network access.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .. import registry


class SourceNotAllowed(RuntimeError):
    pass


@dataclass
class Discovery:
    version: str | None               # None: unknown until fetched (the checksum will name the version)
    upstream_ref: str | None = None   # ETag, commit, release tag…
    data_as_of: str | None = None
    upstream_published_at: str | None = None
    extra: dict = field(default_factory=dict)


@dataclass
class FetchResult:
    version: str
    files: dict[str, str]             # relative file name -> sha256
    bytes: int
    data_as_of: str | None = None
    upstream_ref: str | None = None
    upstream_commit: str | None = None
    record_count: int | None = None


class Adapter:
    source_id: str = ""
    dataset_id: str = ""

    @property
    def source(self) -> registry.Source:
        return registry.SOURCES[self.source_id]

    def check_allowed(self) -> None:
        ok, why = registry.may_run(self.source_id)
        if not ok:
            raise SourceNotAllowed(f"{self.source_id}: {why}")

    def discover(self) -> Discovery:  # pragma: no cover - interface
        raise NotImplementedError

    def fetch(self, discovery: Discovery, dest: Path, staging: Path) -> FetchResult:  # pragma: no cover - interface
        raise NotImplementedError

    def load_silver(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:  # pragma: no cover - interface
        raise NotImplementedError

    def open_bronze(self, con, bronze: Path) -> None:
        """Attach bronze files to the connection when the adapter reads them through DuckDB (outside transactions)."""

    def close_bronze(self, con) -> None:
        pass

    @staticmethod
    def delete_source_rows(con, source_id: str, schema: str = "silver") -> None:
        for (t,) in con.execute("select table_name from information_schema.columns where table_schema = ? and "
                                "column_name = '_source' order by 1", [schema]).fetchall():
            con.execute(f'delete from {schema}."{t}" where _source = ?', [source_id])

"""Transfermarkt adapter: the public DuckDB build of dcaribou/transfermarkt-datasets (never the website).

Bronze: the DuckDB file exactly as published, one immutable directory per content checksum. It is never mirrored in
the public release (registry: mirror_public=False): only its version and checksum are.
Silver: every table and column of the dataset, with canonical ids; provider ids go to the crosswalk with status
`anchor`; the original row number (`_src_row`) and record keys (`_src_key`) are kept, so `gold_tm.sql` can rebuild the
original tables value for value and row for row.
"""

from __future__ import annotations

import email.utils
import hashlib
import os
import shutil
from pathlib import Path

import duckdb

from .. import ids
from ..util import download, http_get, sha256_file
from .base import Adapter, Discovery, EmptySource, FetchResult, PinUnavailable

URL = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/transfermarkt-datasets.duckdb"
FILE = "transfermarkt-datasets.duckdb"
P = "transfermarkt"


def _version_of(db: Path) -> tuple[str, str | None]:
    con = duckdb.connect(str(db), read_only=True)
    try:
        commit = con.execute("select commit_hash from version").fetchone()[0]
        as_of = con.execute("select max(date) from games").fetchone()[0]
    finally:
        con.close()
    return commit, (str(as_of) if as_of else None)


def _link_or_copy(src: Path, dest: Path) -> None:
    try:
        os.link(src, dest)                  # same filesystem: no second copy of 200 MB
    except OSError:
        shutil.copyfile(src, dest)


class Transfermarkt(Adapter):
    KEEP_CACHED = 2                      # versions kept in data/cache/tm/versions (the Actions cache restores them)

    source_id = P
    dataset_id = FILE

    def __init__(self, local_file: Path | None = None, cache_dir: Path | None = None):
        # local_file: an already downloaded copy, used instead of the network (offline runs, tests).
        # cache_dir: where the last download is kept with its ETag (data/cache/tm, the same file the legacy pipeline
        # uses; in CI it is restored from the Actions cache). It is reused only when the upstream ETag is unchanged,
        # and it is still checksummed like a download: the cache only saves time, it is never the source of truth.
        self.local_file = local_file
        self.cache_dir = cache_dir

    def _versions(self) -> Path | None:
        return self.cache_dir / "versions" if self.cache_dir else None

    def _cached_for(self, upstream_ref: str) -> Path | None:
        """A cached copy downloaded under this upstream reference (ETag), if any."""
        v = self._versions()
        if not v or not v.exists():
            return None
        key = hashlib.sha256(upstream_ref.encode()).hexdigest()[:16]
        f = v / f"{key}.duckdb"
        return f if f.exists() else None

    def discover(self, pin: dict | None = None) -> Discovery:
        self.check_allowed()
        if self.local_file:
            return Discovery(version=None, upstream_ref=f"local:{self.local_file.name}:{self.local_file.stat().st_size}",
                             extra={"pin": pin})
        with http_get(URL, method="HEAD", timeout=60) as r:
            etag = r.headers.get("ETag", "").strip('"') or None
            lm = r.headers.get("Last-Modified")
            size = r.headers.get("Content-Length")
        published = email.utils.parsedate_to_datetime(lm).isoformat() if lm else None
        ref = f"etag:{etag}" if etag else f"lm:{lm}:{size}"
        if pin and pin.get("upstream_ref") and pin["upstream_ref"] != ref:
            # the approved version is not the one online any more: only a cached copy of it can be used
            if not self._cached_for(pin["upstream_ref"]):
                raise PinUnavailable(f"approved Transfermarkt version {pin['upstream_ref']} is no longer online "
                                     f"(now {ref}) and no cached copy is left")
            return Discovery(version=None, upstream_ref=pin["upstream_ref"], extra={"pin": pin, "online": ref})
        return Discovery(version=None, upstream_ref=ref, upstream_published_at=published, extra={"size": size, "pin": pin})

    def pin(self, discovery: Discovery, fetched: FetchResult) -> dict:
        return {"upstream_ref": discovery.upstream_ref, "sha256": fetched.files[FILE], "commit": fetched.upstream_commit}

    def fetch(self, discovery: Discovery, dest: Path, staging: Path) -> FetchResult:
        self.check_allowed()
        staging.mkdir(parents=True, exist_ok=True)
        tmp_dir = staging / "transfermarkt.fetch"
        shutil.rmtree(tmp_dir, ignore_errors=True)
        tmp_dir.mkdir(parents=True)
        target = tmp_dir / FILE
        pin = (discovery.extra or {}).get("pin") or {}
        reuse = self.local_file or (self._cached_for(discovery.upstream_ref) if discovery.upstream_ref else None)
        if reuse:
            _link_or_copy(reuse, target)
            digest, size = sha256_file(target), target.stat().st_size
        else:
            digest, size = download(URL, target, staging=staging, timeout=1800)
            if self._versions() and discovery.upstream_ref:
                self._store(target, discovery.upstream_ref)
        if pin.get("sha256") and not self.local_file and digest != pin["sha256"]:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            raise PinUnavailable(f"Transfermarkt file checksum {digest[:12]} differs from the approved {pin['sha256'][:12]}")
        commit, as_of = _version_of(target)
        version = f"{commit[:12]}-{digest[:12]}"
        final = dest / version
        if final.exists():                                  # same content already in bronze: keep the existing copy
            shutil.rmtree(tmp_dir)
        else:
            final.parent.mkdir(parents=True, exist_ok=True)
            os.replace(tmp_dir, final)
        return FetchResult(version=version, files={FILE: digest}, bytes=size, data_as_of=as_of,
                           upstream_ref=discovery.upstream_ref, upstream_commit=commit)

    def _store(self, target: Path, upstream_ref: str) -> None:
        v = self._versions()
        v.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(upstream_ref.encode()).hexdigest()[:16]
        tmp = v / f"{key}.part"
        shutil.copyfile(target, tmp)
        os.replace(tmp, v / f"{key}.duckdb")
        (v / f"{key}.ref").write_text(upstream_ref)
        for old in sorted(v.glob("*.duckdb"), key=lambda p: p.stat().st_mtime, reverse=True)[self.KEEP_CACHED:]:
            old.unlink(missing_ok=True)
            old.with_suffix(".ref").unlink(missing_ok=True)

    # ---- silver ---------------------------------------------------------------------------------------------------
    def open_bronze(self, con, bronze: Path) -> None:
        con.execute(f"attach '{bronze / FILE}' as src (read_only)")

    def close_bronze(self, con) -> None:
        con.execute("detach src")

    def load_silver(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        self.delete_source_rows(con, P)
        self._register_ids(con, ts)
        counts = self._load(con, version)
        empty = [t for t in ("matches", "players", "appearances", "match_events", "lineups") if not counts.get(t)]
        if empty:
            raise EmptySource(f"Transfermarkt file without {', '.join(empty)}: refused (the previous data stays)")
        return counts

    @staticmethod
    def _register_ids(con, ts: str) -> None:
        reg = lambda t, sql: ids.register(con, t, P, sql, evidence=P, ts=ts)
        reg("country", """select country_id ext from src.countries union select cast(country_id as varchar) from src.competitions
                          union select country_id from src.national_teams""")
        reg("competition", """select competition_id ext from src.competitions union select competition_id from src.games
            union select domestic_competition_id from src.clubs union select competition_id from src.appearances
            union select current_club_domestic_competition_id from src.players
            union select player_club_domestic_competition_id from src.player_valuations""")
        reg("season", "select season ext from src.games")
        reg("team", """select club_id ext from src.clubs union select national_team_id from src.national_teams
            union select cast(home_club_id as varchar) from src.games union select cast(away_club_id as varchar) from src.games
            union select cast(club_id as varchar) from src.club_games union select cast(opponent_id as varchar) from src.club_games
            union select cast(club_id as varchar) from src.game_events union select cast(club_id as varchar) from src.game_lineups
            union select cast(player_club_id as varchar) from src.appearances union select player_current_club_id from src.appearances
            union select current_club_id from src.players union select current_national_team_id from src.players
            union select cast(current_club_id as varchar) from src.player_valuations
            union select cast(from_club_id as varchar) from src.transfers union select cast(to_club_id as varchar) from src.transfers""")
        reg("player", """select cast(player_id as varchar) ext from src.players
            union select cast(player_id as varchar) from src.appearances union select cast(player_id as varchar) from src.game_lineups
            union select cast(player_id as varchar) from src.game_events union select cast(player_in_id as varchar) from src.game_events
            union select cast(player_assist_id as varchar) from src.game_events
            union select cast(player_id as varchar) from src.player_valuations union select cast(player_id as varchar) from src.transfers""")
        reg("match", """select game_id ext from src.games union select game_id from src.club_games union select game_id from src.game_events
            union select cast(game_id as varchar) from src.game_lineups union select cast(game_id as varchar) from src.appearances""")
        # people and places without a provider id: the name is the external id (same name = same entity, as upstream)
        reg("coach", """select home_club_manager_name ext from src.games union select away_club_manager_name from src.games
            union select own_manager_name from src.club_games union select opponent_manager_name from src.club_games
            union select coach_name from src.clubs union select coach_name from src.national_teams""")
        reg("referee", "select referee ext from src.games")
        reg("venue", "select stadium ext from src.games union select stadium_name from src.clubs")

    @staticmethod
    def _load(con, version: str) -> dict[str, int]:
        v = version.replace("'", "")
        j = lambda t, expr, alias: f"left join idm_{P}_{t} {alias} on {alias}.ext = cast({expr} as varchar)"
        stmts = {
            "countries": f"""insert into silver.countries select n.cid, c.country_name, c.country_code, c.confederation,
                c.total_clubs, c.total_players, c.average_age, c.url, '{P}', '{v}', c.rowid
                from src.countries c {j('country', 'c.country_id', 'n')} order by c.rowid""",
            "competitions": f"""insert into silver.competitions select k.cid, c.competition_code, c.name, c.sub_type, c.type,
                n.cid, c.country_name, c.domestic_league_code, c.confederation, c.total_clubs, c.url, null, null,
                '{P}', '{v}', c.rowid
                from src.competitions c {j('competition', 'c.competition_id', 'k')} {j('country', 'c.country_id', 'n')}
                order by c.rowid""",
            "seasons": f"""insert into silver.seasons select s.cid,
                coalesce(g.season || '/' || lpad(cast((try_cast(g.season as int) + 1) % 100 as varchar), 2, '0'), g.season),
                try_cast(g.season as int), try_cast(g.season as int) + 1, '{P}', '{v}', null
                from (select distinct season from src.games where season is not null) g {j('season', 'g.season', 's')} order by g.season""",
            "coaches": f"""insert into silver.coaches select cid, ext, null, '{P}', '{v}', null from idm_{P}_coach order by ext""",
            "referees": f"""insert into silver.referees select cid, ext, '{P}', '{v}', null from idm_{P}_referee order by ext""",
            "venues": f"""insert into silver.venues select cid, ext, '{P}', '{v}', null from idm_{P}_venue order by ext""",
            "teams": f"""insert into silver.teams
                select t.cid, case when c.club_id is not null then 'club' when n.national_team_id is not null
                       then 'national_team' else 'unknown' end, coalesce(c.name, n.name), n.country_name, '{P}', '{v}', null
                from idm_{P}_team t left join src.clubs c on c.club_id = t.ext
                left join src.national_teams n on n.national_team_id = t.ext order by t.ext""",
            "club_profiles": f"""insert into silver.club_profiles select t.cid, c.club_code, c.name, k.cid, c.total_market_value,
                c.squad_size, c.average_age, c.foreigners_number, c.foreigners_percentage, c.national_team_players,
                vn.cid, c.stadium_seats, c.net_transfer_record, co.cid, c.last_season, c.filename, c.url, '{P}', '{v}', c.rowid
                from src.clubs c {j('team', 'c.club_id', 't')} {j('competition', 'c.domestic_competition_id', 'k')}
                {j('venue', 'c.stadium_name', 'vn')} {j('coach', 'c.coach_name', 'co')} order by c.rowid""",
            "national_team_profiles": f"""insert into silver.national_team_profiles select t.cid, x.name, x.team_code, n.cid,
                x.country_name, x.country_code, x.confederation, x.team_image_url, x.squad_size, x.average_age,
                x.foreigners_number, x.foreigners_percentage, x.total_market_value, co.cid, x.fifa_ranking, x.last_season,
                x.url, '{P}', '{v}', x.rowid
                from src.national_teams x {j('team', 'x.national_team_id', 't')} {j('country', 'x.country_id', 'n')}
                {j('coach', 'x.coach_name', 'co')} order by x.rowid""",
            "players": f"""insert into silver.players select p.cid, x.first_name, x.last_name, x.name, x.last_season, cc.cid,
                x.player_code, x.country_of_birth, x.city_of_birth, x.country_of_citizenship, x.date_of_birth,
                x.sub_position, x.position, x.foot, x.height_in_cm, x.contract_expiration_date, x.agent_name, x.image_url,
                x.international_caps, x.international_goals, nt.cid, x.url, k.cid, x.current_club_name,
                x.market_value_in_eur, x.highest_market_value_in_eur, '{P}', '{v}', x.rowid
                from src.players x {j('player', 'x.player_id', 'p')} {j('team', 'x.current_club_id', 'cc')}
                {j('team', 'x.current_national_team_id', 'nt')} {j('competition', 'x.current_club_domestic_competition_id', 'k')}
                order by x.rowid""",
            "matches": f"""insert into silver.matches select m.cid, k.cid, s.cid, g.round, g.date, h.cid, a.cid,
                g.home_club_goals, g.away_club_goals, g.home_club_position, g.away_club_position, hc.cid, ac.cid, vn.cid,
                g.attendance, r.cid, g.url, g.home_club_formation, g.away_club_formation, g.home_club_name,
                g.away_club_name, g.aggregate, g.competition_type, null, null, null,
                case when g.home_club_goals is null or g.away_club_goals is null then 'no_result' else 'complete' end,
                '{P}', '{v}', g.rowid
                from src.games g {j('match', 'g.game_id', 'm')} {j('competition', 'g.competition_id', 'k')}
                {j('season', 'g.season', 's')} {j('team', 'g.home_club_id', 'h')} {j('team', 'g.away_club_id', 'a')}
                {j('coach', 'g.home_club_manager_name', 'hc')} {j('coach', 'g.away_club_manager_name', 'ac')}
                {j('venue', 'g.stadium', 'vn')} {j('referee', 'g.referee', 'r')} order by g.rowid""",
            "match_teams": f"""insert into silver.match_teams select m.cid, t.cid, x.own_goals, x.own_position, oc.cid, o.cid,
                x.opponent_goals, x.opponent_position, pc.cid, x.hosting, x.is_win, '{P}', '{v}', x.rowid
                from src.club_games x {j('match', 'x.game_id', 'm')} {j('team', 'x.club_id', 't')}
                {j('team', 'x.opponent_id', 'o')} {j('coach', 'x.own_manager_name', 'oc')}
                {j('coach', 'x.opponent_manager_name', 'pc')} order by x.rowid""",
            "match_events": f"""insert into silver.match_events select {ids.sql_canonical('match_event', P, 'x.game_event_id')},
                x.date, m.cid, x.minute, x.type, t.cid, x.club_name, p.cid, x.description, pi.cid, pa.cid,
                '{P}', '{v}', x.rowid, x.game_event_id
                from src.game_events x {j('match', 'x.game_id', 'm')} {j('team', 'x.club_id', 't')}
                {j('player', 'x.player_id', 'p')} {j('player', 'x.player_in_id', 'pi')} {j('player', 'x.player_assist_id', 'pa')}
                order by x.rowid""",
            "lineups": f"""insert into silver.lineups select {ids.sql_canonical('lineup', P, 'x.game_lineups_id')}, x.date,
                m.cid, p.cid, t.cid, x.player_name, x.type, x.position, x.number, x.team_captain,
                '{P}', '{v}', x.rowid, x.game_lineups_id
                from src.game_lineups x {j('match', 'x.game_id', 'm')} {j('player', 'x.player_id', 'p')}
                {j('team', 'x.club_id', 't')} order by x.rowid""",
            "appearances": f"""insert into silver.appearances select {ids.sql_canonical('appearance', P, 'x.appearance_id')},
                m.cid, p.cid, t.cid, ct.cid, x.date, x.player_name, k.cid, x.yellow_cards, x.red_cards, x.goals,
                x.assists, x.minutes_played, '{P}', '{v}', x.rowid, x.appearance_id
                from src.appearances x {j('match', 'x.game_id', 'm')} {j('player', 'x.player_id', 'p')}
                {j('team', 'x.player_club_id', 't')} {j('team', 'x.player_current_club_id', 'ct')}
                {j('competition', 'x.competition_id', 'k')} order by x.rowid""",
            "player_valuations": f"""insert into silver.player_valuations select p.cid, x.date, x.market_value_in_eur,
                x.current_club_name, t.cid, k.cid, '{P}', '{v}', x.rowid
                from src.player_valuations x {j('player', 'x.player_id', 'p')} {j('team', 'x.current_club_id', 't')}
                {j('competition', 'x.player_club_domestic_competition_id', 'k')} order by x.rowid""",
            "player_transfers": f"""insert into silver.player_transfers select
                {ids.sql_canonical('transfer', P, "cast(x.rowid as varchar) || '|' || cast(x.player_id as varchar)")},
                p.cid, x.transfer_date, x.transfer_season, f.cid, t.cid, x.from_club_name, x.to_club_name,
                x.transfer_fee, x.market_value_in_eur, x.player_name, '{P}', '{v}', x.rowid
                from src.transfers x {j('player', 'x.player_id', 'p')} {j('team', 'x.from_club_id', 'f')}
                {j('team', 'x.to_club_id', 't')} order by x.rowid""",
        }
        counts = {}
        for table, sql in stmts.items():
            before = con.execute(f"select count(*) from silver.{table} where _source = '{P}'").fetchone()[0]
            con.execute(sql)
            counts[table] = con.execute(f"select count(*) from silver.{table} where _source = '{P}'").fetchone()[0] - before
        con.execute(f"""insert into silver.competition_seasons select competition_id, season_id, count(*), min(date), max(date),
            '{P}', '{v}' from silver.matches where _source = '{P}' and competition_id is not null
            and season_id is not null group by all order by all""")
        return counts

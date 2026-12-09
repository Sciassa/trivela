"""Game-ready layer (PR 38 §4 GOLD, §13).

`build_tm_compat()` writes gold/transfermarkt_compat.duckdb: the 13 tables the generators read (tm_core.TM), rebuilt
from silver with the same names, columns, types, values and row order as the upstream file. The generators run on it
through TRIVELA_TM_DB without a single change, so the packs they write are byte-identical to the legacy pipeline
(proved by `parity`).

Each domain comes from the single source the registry assigns to it (`registry.gold_source`), today Transfermarkt for
all of them; provider ids are restored from the crosswalk (the `anchor` row of that provider). The file is written
to staging and renamed: a reader never sees a half-built gold.
"""

from __future__ import annotations

import os
from pathlib import Path

from . import registry
from .paths import GOLD_TM, STAGING

# gold table -> (silver table, domain of the registry)
TABLES = {
    "appearances": ("appearances", "appearances"),
    "club_games": ("match_teams", "match_teams"),
    "clubs": ("club_profiles", "teams"),
    "competitions": ("competitions", "competitions"),
    "countries": ("countries", "countries"),
    "game_events": ("match_events", "match_events"),
    "game_lineups": ("lineups", "lineups"),
    "games": ("matches", "matches"),
    "national_teams": ("national_team_profiles", "national_teams"),
    "player_valuations": ("player_valuations", "player_valuations"),
    "players": ("players", "players"),
    "transfers": ("player_transfers", "player_transfers"),
}


def _rx(entity_type: str, provider: str) -> str:
    return (f"(select canonical_entity_id cid, external_id ext from meta.entity_external_ids where entity_type = "
            f"'{entity_type}' and provider_id = '{provider}' and mapping_status = 'anchor')")


def _select(table: str, provider: str) -> str:
    """SELECT rebuilding one Transfermarkt table from silver (provider ids restored, original types and order)."""
    def j(t, col, alias):
        return f"left join {_rx(t, provider)} {alias} on {alias}.cid = x.{col}"
    src = f"silver.{TABLES[table][0]}"
    where = f"where x._source = '{provider}' order by x._src_row"
    if table == "appearances":
        return f"""select x._src_key as appearance_id, cast(m.ext as integer) as game_id, cast(p.ext as integer) as player_id,
            cast(t.ext as integer) as player_club_id, ct.ext as player_current_club_id, x.date, x.player_name,
            k.ext as competition_id, x.yellow_cards, x.red_cards, x.goals, x.assists, x.minutes_played
            from {src} x {j('match', 'match_id', 'm')} {j('player', 'player_id', 'p')} {j('team', 'team_id', 't')}
            {j('team', 'player_current_team_id', 'ct')} {j('competition', 'competition_id', 'k')} {where}"""
    if table == "club_games":
        return f"""select m.ext as game_id, cast(t.ext as integer) as club_id, x.goals as own_goals, x.position as own_position,
            oc.ext as own_manager_name, cast(o.ext as integer) as opponent_id, x.opponent_goals, x.opponent_position,
            pc.ext as opponent_manager_name, x.hosting, x.is_win
            from {src} x {j('match', 'match_id', 'm')} {j('team', 'team_id', 't')} {j('team', 'opponent_id', 'o')}
            {j('coach', 'coach_id', 'oc')} {j('coach', 'opponent_coach_id', 'pc')} {where}"""
    if table == "clubs":
        return f"""select t.ext as club_id, x.club_code, x.name, k.ext as domestic_competition_id, x.total_market_value,
            x.squad_size, x.average_age, x.foreigners_number, x.foreigners_percentage, x.national_team_players,
            vn.ext as stadium_name, x.stadium_seats, x.net_transfer_record, co.ext as coach_name, x.last_season,
            x.source_filename as filename, x.url
            from {src} x {j('team', 'team_id', 't')} {j('competition', 'domestic_competition_id', 'k')}
            {j('venue', 'venue_id', 'vn')} {j('coach', 'coach_id', 'co')} {where}"""
    if table == "competitions":
        return f"""select k.ext as competition_id, x.code as competition_code, x.name, x.sub_type, x.type,
            cast(n.ext as integer) as country_id, x.country_name, x.domestic_league_code, x.confederation, x.total_clubs, x.url
            from {src} x {j('competition', 'competition_id', 'k')} {j('country', 'country_id', 'n')} {where}"""
    if table == "countries":
        return f"""select n.ext as country_id, x.name as country_name, x.code as country_code, x.confederation,
            x.total_clubs, x.total_players, x.average_age, x.url
            from {src} x {j('country', 'country_id', 'n')} {where}"""
    if table == "game_events":
        return f"""select x._src_key as game_event_id, x.date, m.ext as game_id, x.minute, x.type, cast(t.ext as integer) as club_id,
            x.team_name as club_name, cast(p.ext as integer) as player_id, x.description,
            cast(pi.ext as integer) as player_in_id, cast(pa.ext as integer) as player_assist_id
            from {src} x {j('match', 'match_id', 'm')} {j('team', 'team_id', 't')} {j('player', 'player_id', 'p')}
            {j('player', 'player_in_id', 'pi')} {j('player', 'player_assist_id', 'pa')} {where}"""
    if table == "game_lineups":
        return f"""select x._src_key as game_lineups_id, x.date, cast(m.ext as integer) as game_id, cast(p.ext as integer) as player_id,
            cast(t.ext as integer) as club_id, x.player_name, x.type, x.position, x.number, x.team_captain
            from {src} x {j('match', 'match_id', 'm')} {j('player', 'player_id', 'p')} {j('team', 'team_id', 't')} {where}"""
    if table == "games":
        return f"""select m.ext as game_id, k.ext as competition_id, s.ext as season, x.round, x.date,
            cast(h.ext as integer) as home_club_id, cast(a.ext as integer) as away_club_id, x.home_score as home_club_goals,
            x.away_score as away_club_goals, x.home_position as home_club_position, x.away_position as away_club_position,
            hc.ext as home_club_manager_name, ac.ext as away_club_manager_name, vn.ext as stadium, x.attendance,
            r.ext as referee, x.url, x.home_formation as home_club_formation, x.away_formation as away_club_formation,
            x.home_team_name as home_club_name, x.away_team_name as away_club_name, x.aggregate, x.competition_type
            from {src} x {j('match', 'match_id', 'm')} {j('competition', 'competition_id', 'k')} {j('season', 'season_id', 's')}
            {j('team', 'home_team_id', 'h')} {j('team', 'away_team_id', 'a')} {j('coach', 'home_coach_id', 'hc')}
            {j('coach', 'away_coach_id', 'ac')} {j('venue', 'venue_id', 'vn')} {j('referee', 'referee_id', 'r')} {where}"""
    if table == "national_teams":
        return f"""select t.ext as national_team_id, x.name, x.team_code, n.ext as country_id, x.country_name, x.country_code,
            x.confederation, x.team_image_url, x.squad_size, x.average_age, x.foreigners_number, x.foreigners_percentage,
            x.total_market_value, co.ext as coach_name, x.fifa_ranking, x.last_season, x.url
            from {src} x {j('team', 'team_id', 't')} {j('country', 'country_id', 'n')} {j('coach', 'coach_id', 'co')} {where}"""
    if table == "player_valuations":
        return f"""select cast(p.ext as integer) as player_id, x.date, x.market_value_in_eur, x.current_club_name,
            cast(t.ext as integer) as current_club_id, k.ext as player_club_domestic_competition_id
            from {src} x {j('player', 'player_id', 'p')} {j('team', 'current_club_id', 't')}
            {j('competition', 'player_club_domestic_competition_id', 'k')} {where}"""
    if table == "players":
        return f"""select cast(p.ext as integer) as player_id, x.first_name, x.last_name, x.name, x.last_season,
            cc.ext as current_club_id, x.player_code, x.country_of_birth, x.city_of_birth, x.country_of_citizenship,
            x.date_of_birth, x.sub_position, x.position, x.foot, x.height_in_cm, x.contract_expiration_date, x.agent_name,
            x.image_url, x.international_caps, x.international_goals, nt.ext as current_national_team_id, x.url,
            k.ext as current_club_domestic_competition_id, x.current_club_name, x.market_value_in_eur,
            x.highest_market_value_in_eur
            from {src} x {j('player', 'player_id', 'p')} {j('team', 'current_club_id', 'cc')}
            {j('team', 'current_national_team_id', 'nt')} {j('competition', 'current_club_domestic_competition_id', 'k')} {where}"""
    if table == "transfers":
        return f"""select cast(p.ext as integer) as player_id, x.transfer_date, x.transfer_season,
            cast(f.ext as integer) as from_club_id, cast(t.ext as integer) as to_club_id, x.from_team_name as from_club_name,
            x.to_team_name as to_club_name, x.transfer_fee, x.market_value_in_eur, x.player_name
            from {src} x {j('player', 'player_id', 'p')} {j('team', 'from_team_id', 'f')} {j('team', 'to_team_id', 't')} {where}"""
    raise KeyError(table)


def build_tm_compat(con, *, out: Path = GOLD_TM, staging: Path = STAGING) -> dict:
    """`con`: the open warehouse connection (silver and meta); the gold file is attached next to it."""
    staging.mkdir(parents=True, exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = staging / (out.name + ".part")
    tmp.unlink(missing_ok=True)
    con.execute(f"attach '{tmp}' as g")
    counts = {}
    try:
        for table, (_silver, domain) in sorted(TABLES.items()):
            provider = registry.gold_source(domain)
            con.execute(f'create table g."{table}" as {_select(table, provider)}')
            counts[table] = con.execute(f'select count(*) from g."{table}"').fetchone()[0]
        row = con.execute("""select r.upstream_commit from meta.source_releases r join meta.source_watermarks m
            using (source_id, dataset_id, version) where r.source_id = 'transfermarkt'""").fetchone()
        con.execute("create table g.version (commit_hash varchar)")
        con.execute("insert into g.version values (?)", [row[0] if row else None])
        counts["version"] = 1
    finally:
        con.execute("detach g")
    os.replace(tmp, out)
    return counts

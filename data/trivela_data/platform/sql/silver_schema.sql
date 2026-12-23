-- Canonical model of the Trivela Data Platform (PR 38 §4, SILVER). Provider-independent: every key is a Trivela id
-- (`trv:<type>:<hash>`, see platform/ids.py); provider ids live only in meta.entity_external_ids.
-- Every row carries its provenance: _source (registry id), _version (upstream version), _src_row (row number in the
-- original file, so the game-ready layer can rebuild the original order) and, for records that are not entities
-- (events, line-up rows, appearances), _src_key (the provider's own record key).
-- Attribute types follow the richest provider seen so far (Transfermarkt), so nothing is lost when values go
-- through the canonical layer. New providers add rows, never columns of their own.
create schema if not exists silver;

create table if not exists silver.countries (
    country_id varchar not null, name varchar, code varchar, confederation varchar, total_clubs integer,
    total_players integer, average_age float, url varchar,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.competitions (
    competition_id varchar not null, code varchar, name varchar, sub_type varchar, type varchar,
    country_id varchar, country_name varchar, domestic_league_code varchar, confederation varchar,
    total_clubs integer, url varchar, region varchar, aliases varchar,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.seasons (
    season_id varchar not null, label varchar not null, start_year integer, end_year integer,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.competition_seasons (
    competition_id varchar not null, season_id varchar not null, matches bigint, first_date date, last_date date,
    _source varchar not null, _version varchar
);

create table if not exists silver.coaches (
    coach_id varchar not null, name varchar not null, birth_date date,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.referees (
    referee_id varchar not null, name varchar not null,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.venues (
    venue_id varchar not null, name varchar not null,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.teams (
    team_id varchar not null, kind varchar not null,      -- club | national_team | unknown (only referenced)
    name varchar, country varchar,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.club_profiles (
    team_id varchar not null, club_code varchar, name varchar, domestic_competition_id varchar,
    total_market_value float, squad_size integer, average_age float, foreigners_number integer,
    foreigners_percentage float, national_team_players integer, venue_id varchar, stadium_seats integer,
    net_transfer_record varchar, coach_id varchar, last_season varchar, source_filename varchar, url varchar,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.national_team_profiles (
    team_id varchar not null, name varchar, team_code varchar, country_id varchar, country_name varchar,
    country_code varchar, confederation varchar, team_image_url varchar, squad_size integer, average_age float,
    foreigners_number integer, foreigners_percentage float, total_market_value integer, coach_id varchar,
    fifa_ranking integer, last_season varchar, url varchar,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.players (
    player_id varchar not null, first_name varchar, last_name varchar, name varchar, last_season varchar,
    current_club_id varchar, player_code varchar, country_of_birth varchar, city_of_birth varchar,
    country_of_citizenship varchar, date_of_birth timestamp, sub_position varchar, position varchar, foot varchar,
    height_in_cm integer, contract_expiration_date timestamp, agent_name varchar, image_url varchar,
    international_caps integer, international_goals integer, current_national_team_id varchar, url varchar,
    current_club_domestic_competition_id varchar, current_club_name varchar, market_value_in_eur integer,
    highest_market_value_in_eur integer,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.matches (
    match_id varchar not null, competition_id varchar, season_id varchar, round varchar, date date,
    home_team_id varchar, away_team_id varchar, home_score integer, away_score integer,
    home_position integer, away_position integer, home_coach_id varchar, away_coach_id varchar,
    venue_id varchar, attendance integer, referee_id varchar, url varchar, home_formation varchar,
    away_formation varchar, home_team_name varchar, away_team_name varchar, aggregate varchar,
    competition_type varchar,
    ht_home_score integer, ht_away_score integer, result_note varchar,   -- providers that publish them (openfootball)
    -- complete | no_result (listed without a score and without a note) | not_played (cancelled, postponed,
    -- abandoned) | incomplete_score (a shoot-out whose match score the line does not give) | date_inconsistent (the
    -- source dates the match outside its own season) | awarded (score by decision: its goals never count) |
    -- scorers_incomplete | scorers_disputed | score_disputed | date_missing (club_history.json, SPEC §0.17). Only `complete` rows may ever feed a question.
    record_status varchar,
    _source varchar not null, _version varchar, _src_row bigint
);

-- one row per team and match (team perspective)
create table if not exists silver.match_teams (
    match_id varchar not null, team_id varchar, goals integer, position integer, coach_id varchar,
    opponent_id varchar, opponent_goals integer, opponent_position integer, opponent_coach_id varchar,
    hosting varchar, is_win integer,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.match_events (
    event_id varchar not null, date date, match_id varchar, minute integer, type varchar, team_id varchar,
    team_name varchar, player_id varchar, description varchar, player_in_id varchar, player_assist_id varchar,
    _source varchar not null, _version varchar, _src_row bigint, _src_key varchar
);

create table if not exists silver.lineups (
    lineup_id varchar not null, date date, match_id varchar, player_id varchar, team_id varchar,
    player_name varchar, type varchar, position varchar, number varchar, team_captain integer,
    _source varchar not null, _version varchar, _src_row bigint, _src_key varchar
);

create table if not exists silver.appearances (
    appearance_id varchar not null, match_id varchar, player_id varchar, team_id varchar,
    player_current_team_id varchar, date date, player_name varchar, competition_id varchar,
    yellow_cards integer, red_cards integer, goals integer, assists integer, minutes_played integer,
    _source varchar not null, _version varchar, _src_row bigint, _src_key varchar
);

create table if not exists silver.player_valuations (
    player_id varchar, date date, market_value_in_eur integer, current_club_name varchar, current_club_id varchar,
    player_club_domestic_competition_id varchar,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.player_transfers (
    transfer_id varchar not null, player_id varchar, transfer_date date, transfer_season varchar,
    from_team_id varchar, to_team_id varchar, from_team_name varchar, to_team_name varchar,
    transfer_fee decimal(18, 3), market_value_in_eur decimal(18, 3), player_name varchar,
    _source varchar not null, _version varchar, _src_row bigint
);

-- club spells from Wikidata careers (data/static/wd_careers.json): soft evidence, never a ranking (SPEC §0.13)
create table if not exists silver.player_team_spells (
    player_id varchar, team_id varchar, start_year integer, end_year integer, apps integer,
    _source varchar not null, _version varchar, _src_row bigint
);

create table if not exists silver.awards (
    award varchar not null, year integer, player_id varchar, label varchar, wikidata_qid varchar,
    _source varchar not null, _version varchar, _src_row bigint
);

-- trophies: modelled, not populated yet (no licensed source registered for winners of every competition)
create table if not exists silver.trophies (
    trophy_id varchar not null, competition_id varchar, season_id varchar, team_id varchar, stage varchar,
    _source varchar not null, _version varchar, _src_row bigint
);

-- identity aliases from crosswalk sources (Reep provider and overlay aliases): evidence only, not used by the matcher
create table if not exists silver.entity_aliases (
    canonical_entity_id varchar not null, alias varchar not null, alias_kind varchar, language varchar,
    _source varchar not null, _version varchar
);

-- The global football history (docs/history/HISTORICAL_DATA_MODEL.md). Two layers in one file:
--
--   claim.*  what each source says, one row per source and record, never changed by another source;
--   main.*   one row per real match, chosen among its claims by rules that are written down (reconcile.py), with the
--            method and the certainty of the choice; whatever the sources disagree on is also in `conflict`.
--
-- Ids are those of the platform (platform/ids.py). An unknown value is NULL, never 0: `goals = 0` means that a source
-- told every goal of the match and this side has none.
create schema if not exists claim;

create table source(source_id varchar primary key, name varchar, url varchar, version varchar, licence varchar, verdict varchar,
    -- publishable | verify_only: only publishable claims may ever leave the warehouse
    origin varchar,              -- sources of the same origin never count as two witnesses
    attribution varchar, retrieved_at varchar);
create table document(source_id varchar, doc varchar, title varchar, ref varchar, sha256 varchar);

create table competition(comp varchar primary key, name varchar, family varchar, country varchar, class varchar, first_season varchar, last_season varchar, note varchar);
create table edition(comp varchar, season varchar, y integer, teams integer, matches_expected integer, basis varchar, status varchar, note varchar,
    primary key(comp, season));

create table team(team_id varchar primary key, kind varchar, name varchar, country varchar, qid varchar, tm varchar, anchor varchar);
create table team_name(source_id varchar, name varchar, comp_country varchar, team_id varchar, y0 integer, y1 integer, evidence varchar);
create table person(person_id varchar primary key, name varchar, dob date, qid varchar, tm varchar, anchor varchar, basis varchar);
-- one row per external identity; `status` as in platform/ids.py: anchor | bridged | corroborated | ambiguous
create table person_link(person_id varchar, provider varchar, external_id varchar, status varchar, evidence varchar);

create table claim.match(source_id varchar, key varchar, doc varchar, comp varchar, season varchar, stage varchar, round varchar, grp varchar, leg integer,
    date date, kickoff varchar, home_id varchar, away_id varchar, home_name varchar, away_name varchar, neutral boolean,
    hs integer, a_s integer,                       -- the score on the pitch, extra time included, shoot-out excluded
    ht_h integer, ht_a integer, ft_h integer, ft_a integer,   -- half time; end of the 90 minutes, only when told
    aet boolean, pen_h integer, pen_a integer,
    status varchar,                                -- played | awarded | abandoned | void | not_played
    venue varchar, city varchar, referee varchar, attendance integer, coach_h varchar, coach_a varchar, form_h varchar, form_a varchar,
    goals_told varchar,                            -- complete | incomplete | none: whether the scorers told add up to the score
    lineup_told varchar,                           -- complete (11 a side, both) | partial | none
    match_id varchar, primary key(source_id, key));
create table claim.goal(source_id varchar, key varchar, n integer, side integer, person_id varchar, name varchar, minute integer, added integer,
    kind varchar,                                  -- '' | p (penalty) | o (own goal, for the side that gains it)
    assist_id varchar, assist_name varchar);
create table claim.lineup(source_id varchar, key varchar, side integer, person_id varchar, name varchar, role varchar,   -- start | bench
    number integer, position varchar, captain boolean, on_min integer, off_min integer, used boolean);
create table claim.card(source_id varchar, key varchar, side integer, person_id varchar, name varchar, kind varchar, minute integer);  -- Y | Y2 | R
create table claim.kick(source_id varchar, key varchar, n integer, side integer, person_id varchar, name varchar, scored boolean);
create table claim.stat(source_id varchar, key varchar, side integer, stat varchar, value double);
-- aggregates a source publishes for a season (appearances, goals of a player): a control, never turned into events
create table claim.season_player(source_id varchar, doc varchar, team_id varchar, season varchar, comp varchar, person_id varchar, name varchar,
    apps integer, goals integer, yellow integer, red integer);

create table match(match_id varchar primary key, comp varchar, season varchar, y integer, stage varchar, round varchar, grp varchar, leg integer,
    date date, home_id varchar, away_id varchar, neutral boolean, hs integer, a_s integer, ht_h integer, ht_a integer, aet boolean, pen_h integer, pen_a integer,
    status varchar, venue varchar, city varchar, referee varchar, attendance integer,
    n_sources integer, n_origins integer,
    score_state varchar,                           -- agreed (two origins) | single | conflict
    score_source varchar, goal_source varchar, goal_state varchar, lineup_source varchar, card_source varchar, publishable boolean);
-- a goal that two full lists of scorers give to different people: `counted` for the one in the list chosen for the match
create table contested(match_id varchar, person_id varchar, source_id varchar, counted boolean, goals integer);
create table conflict(match_id varchar, field varchar, source_a varchar, value_a varchar, source_b varchar, value_b varchar, decision varchar, reason varchar);

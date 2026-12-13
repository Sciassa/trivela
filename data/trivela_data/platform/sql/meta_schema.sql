-- Metadata management of the Trivela Data Platform (PR 38 §7). Schema `meta` of warehouse/trivela.duckdb.
create schema if not exists meta;

create table if not exists meta.schema_version (
    version integer primary key,
    applied_at varchar not null
);

create table if not exists meta.source_registry (
    id varchar primary key, name varchar, kind varchar, homepage varchar, licence varchar, licence_url varchar,
    redistribution varchar, mirror_public boolean, status varchar, cadence varchar, domains varchar,
    gold_domains varchar, requires_agreement boolean, agreement_ref varchar, attribution varchar,
    licence_notes varchar, datasets varchar, essential boolean, depends_on varchar, auth varchar
);

create table if not exists meta.source_datasets (
    source_id varchar not null, dataset_id varchar not null, description varchar, domains varchar,
    primary key (source_id, dataset_id)
);

-- one row per upstream version ever seen
create table if not exists meta.source_releases (
    source_id varchar not null, dataset_id varchar not null, version varchar not null,
    upstream_ref varchar, upstream_commit varchar, data_as_of varchar, upstream_published_at varchar,
    checksum_sha256 varchar, bytes bigint, first_seen_at varchar not null,
    pin_json varchar,                      -- what pins this exact version again (commit, stamp, ETag + sha256)
    primary key (source_id, dataset_id, version)
);

-- one row per acquisition attempt (successful, unchanged or failed)
create table if not exists meta.source_ingestions (
    ingestion_id varchar primary key, run_id varchar, source_id varchar not null, dataset_id varchar not null,
    version varchar, status varchar not null,  -- ok | unchanged | reused | fallback | failed | skipped
    retrieved_at varchar not null, data_as_of varchar, checksum_sha256 varchar, bytes bigint, record_count bigint,
    bronze_path varchar, licence varchar, error varchar
);

-- last good version per source/dataset (incremental updates)
create table if not exists meta.source_watermarks (
    source_id varchar not null, dataset_id varchar not null, version varchar, checksum_sha256 varchar,
    retrieved_at varchar, data_as_of varchar, published_at varchar,
    primary key (source_id, dataset_id)
);

-- crosswalk: canonical id <-> provider ids (PR 38 §6). The legacy public ids of the app are the Transfermarkt
-- rows of this table (provider 'transfermarkt'), never rewritten.
create table if not exists meta.entity_external_ids (
    canonical_entity_id varchar not null, entity_type varchar not null, provider_id varchar not null,
    external_id varchar not null, valid_from varchar, valid_to varchar,
    match_confidence double not null,      -- 1.0 = the anchor of the canonical id; < 1.0 = derived evidence
    mapping_status varchar not null,       -- anchor | bridged | corroborated | candidate | ambiguous | rejected
    evidence_source varchar not null,      -- the source that asserted the link
    created_at varchar not null, updated_at varchar not null,
    primary key (entity_type, provider_id, external_id)
);

create table if not exists meta.data_conflicts (
    conflict_id varchar primary key, domain varchar, canonical_id varchar, attribute varchar,
    source_a varchar, value_a varchar, source_b varchar, value_b varchar,
    resolution varchar, detected_at varchar
);

create table if not exists meta.data_quality_results (
    run_id varchar not null, check_id varchar not null, domain varchar, severity varchar,  -- error | warning | info
    status varchar not null,  -- pass | warn | fail
    metric double, threshold double, details varchar, checked_at varchar,
    primary key (run_id, check_id)
);

create table if not exists meta.pipeline_runs (
    run_id varchar primary key, started_at varchar, finished_at varchar, status varchar, git_sha varchar,
    steps varchar, retrieved_at varchar, data_as_of varchar, published_at varchar, release_tag varchar
);

create table if not exists meta.coverage (
    run_id varchar, source_id varchar, competition_id varchar, competition_name varchar, country varchar,
    season_label varchar, matches bigint, with_score bigint, with_goal_events bigint, with_any_event bigint,
    with_lineups bigint, appearances bigint, valuations bigint, transfers bigint
);

-- columns added after the first schema (warehouses restored from older releases)
alter table meta.source_registry add column if not exists essential boolean;
alter table meta.source_registry add column if not exists depends_on varchar;
alter table meta.source_registry add column if not exists auth varchar;
alter table meta.source_releases add column if not exists pin_json varchar;

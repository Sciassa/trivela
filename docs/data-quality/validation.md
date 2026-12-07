# Validazione dei dati

Tre livelli di controllo:

1. controlli di qualità sul magazzino (`quality.py`);
2. parità dei dati e dei pacchetti (`parity.py`);
3. test automatici (`data/tests/test_platform.py`, più i test di sempre su pacchetti, carriere e openfootball).

## 1. Controlli di qualità

Ogni controllo scrive una riga in `meta.data_quality_results` e nel rapporto `quality.md`. Le gravità:

- `error`: blocca la run, quindi niente gold pubblicato, niente pacchetti, niente release;
- `apply.*`: blocca solo l'applicazione dei nuovi pacchetti all'app;
- `warning` e `info`: finiscono nel rapporto e nella PR.

| Controllo | Gravità | Cosa verifica |
|---|---|---|
| `ids.canonical_format` | error | ogni ID canonico ha la forma `trv:<tipo>:<16 hex>` |
| `ids.anchor_unique` | error | ogni ID canonico ha una sola ancora (nessuna collisione) |
| `ids.one_transfermarkt_id_per_entity` | error | il gold ha bisogno di esattamente un ID Transfermarkt per entità |
| `ids.transfermarkt_numeric`, `ids.wikidata_qid` | error | gli ID esterni sono validi |
| `ids.ambiguous`, `conflicts.open` | warning | collegamenti ambigui e conflitti, conservati e mai fusi |
| `policy.no_public_mirror_of_restricted` | error | nessuna fonte riservata o non verificata nella release pubblica |
| `policy.gold_only_from_production` | error | il gold viene solo da fonti in produzione |
| `policy.evaluation_not_in_silver` | error | le fonti in valutazione restano nella sandbox |
| `gold.equals_bronze` | error | le 13 tabelle del gold sono identiche al file Transfermarkt (righe, colonne, tipi, hash ordinato) |
| `matches.unresolved_refs.<fonte>` | error per Transfermarkt | partite senza squadra, competizione o data |
| `matches.negative_score.<fonte>` | error | punteggi negativi |
| `matches.result_in_future.<fonte>` | error | risultati con data futura |
| `matches.duplicates.<fonte>` | warning | stessa data e stesse squadre più volte |
| `matches.same_team.<fonte>` | warning | una squadra contro se stessa |
| `matches.date_in_season.<fonte>` | warning | data fuori dalla stagione dichiarata (soglia 0,1%) |
| `events.goals_match_score` | info | squadre-partita i cui eventi gol non tornano con il risultato (1,9%: i generatori le scartano già, invariante 1) |
| `lineups.eleven_starters` | info | formazioni con almeno 11 titolari (99,6%) |
| `freshness.<fonte>` | warning | età di `data_as_of` (Transfermarkt: 60 giorni; le altre: 400) |
| `ingestion.failures` | warning | ingestioni fallite nella run |
| `apply.snapshot_covers_data` | apply | i pacchetti dichiarano «dati al `tm_core.SNAPSHOT`»: un dataset più recente non si applica finché non si spostano insieme la data e i testi (SPEC §0.5) |

## 2. Parità

`parity.dataset_parity` confronta il gold con il bronze tabella per tabella. `parity.output_parity` confronta i pacchetti generati con la baseline e, domanda per domanda, con i pacchetti committati. Ogni differenza ha una classe:

| Classe | Quando | Effetto |
|---|---|---|
| `identical` | stessi byte | — |
| `normalization` | cambia solo il manifest (orologio, contatori) | nessuno |
| `additive` | domande, entità o ID nuovi, nulla tolto | si applica, la PR mostra il conteggio |
| `new_information` | stessi ID, contenuto diverso (dati più recenti) | si applica, la PR mostra quante domande cambiano |
| `suspect` | domande o entità tolte entro la tolleranza (5% per gioco, 2% delle entità) | si applica, ma la PR elenca un campione delle tolte da rileggere |
| `regression` | pacchetto mancante, campo sparito, famiglia di ID pubblici sparita, rimozioni oltre la tolleranza, tabella del gold diversa dal bronze | **blocca** |

## 3. Test

| Test | Cosa garantisce |
|---|---|
| `test_scraping_targets_are_prohibited_and_have_no_adapter` | nessun adattatore per i siti vietati |
| `test_commercial_and_non_commercial_sources_refuse_to_run` | API-Football, Sportmonks e Open-Matchday rifiutano prima di qualsiasi richiesta |
| `test_restricted_sources_are_never_mirrored_and_gold_is_transfermarkt_only` | regole del registro |
| `test_canonical_ids_are_deterministic_and_equal_in_python_and_sql` | la formula degli ID è la stessa in Python e in SQL |
| `test_register_is_idempotent_and_keeps_existing_ids` | il crosswalk non riscrive mai un collegamento esistente |
| `test_openfootball_parser_*` | punteggi, supplementari, rigori, partite assegnate, annullate o sospese, date senza anno o numeriche, nessuna partita attaccata a una data sconosciuta |
| `test_gold_rebuilds_the_transfermarkt_tables_exactly` | un file con lo schema esatto della baseline e valori limite (NULL, `-1`, decimali, timestamp) passa da silver a gold identico (gira in CI, senza rete) |
| `test_built_warehouse_gold_matches_the_baseline_dataset` | il gold del magazzino locale è identico alla baseline (salta se il magazzino non c'è) |
| `test_committed_app_data_matches_the_baseline` | `apps/web/public/data` cambia solo insieme alla baseline; gli ID legacy `tm:p:`/`x:p:` ci sono |
| `test_parity_classifies_identical_suspect_and_regression` | classificazione della parità |
| `test_release_archives_are_deterministic_and_verified` | archivi deterministici, checksum, Transfermarkt mai nel bronze pubblico |

## Verifica della migrazione (PR 38)

- Magazzino ricostruito da zero (`rm -rf data/warehouse && … run`): 10 fonti ingerite e 3 saltate per regola (API-Football, Sportmonks, Open-Matchday).
- `gold.equals_bronze`: le 13 tabelle sono identiche.
- Pacchetti generati dal gold: **identici byte per byte** a quelli di `main`, per tutti i 13 giochi e per `entities.json`; il manifest differisce solo in `generatedAt`.
- 0 controlli bloccanti.

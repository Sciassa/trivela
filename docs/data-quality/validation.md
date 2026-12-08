# Validazione dei dati

Tre livelli di controllo:

1. controlli di qualità sul magazzino (`quality.py`);
2. parità dei dati e dei pacchetti (`parity.py`);
3. test automatici (`data/tests/test_platform.py`, più i test di sempre su pacchetti, carriere e openfootball).

## 1. Controlli di qualità

Ogni controllo scrive una riga in `meta.data_quality_results` e nel rapporto `quality.md`. Le gravità:

- `error`: blocca la run, quindi niente gold pubblicato, niente pacchetti, niente release;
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
| `matches.incomplete_records.<fonte>` | info | partite senza risultato, non giocate, con punteggio incompleto o datate fuori dalla stagione: marcate in `record_status`, mai corrette o indovinate |
| `matches.record_status_set.<fonte>` | error | ogni partita del silver ha uno stato; solo quelle `complete` possono alimentare domande |

## 2. Parità a perdita zero

Il confronto avviene sempre contro la baseline **approvata**: quella su `main` (`TRIVELA_APPROVED_REF`), mai quella che la candidate stessa propone. Una baseline candidata viaggia nella PR e diventa approvata solo con il merge.

Ci sono tre livelli di confronto:

- `parity.dataset_parity` confronta il gold con il bronze, tabella per tabella;
- `parity.domain_parity` confronta i conteggi di dominio della nuova versione di Transfermarkt con quelli approvati: possono crescere, mai calare;
- `parity.output_parity` confronta i pacchetti con la baseline e, domanda per domanda, con i pacchetti committati.

| Classe | Quando | Effetto |
|---|---|---|
| `identical` | stessi byte | — |
| `normalization` | cambia solo il manifest (orologio, contatori) | nessuno |
| `additive` | domande, entità o ID nuovi; nulla tolto, nulla cambiato | si propone nella PR |
| `new_information` | domande esistenti con contenuto cambiato | si propone, con il conteggio e un campione degli ID cambiati |
| `approved_removal` | rimozioni, tutte coperte da un'eccezione valida | si propone |
| `regression` | **anche una sola** domanda, entità o conteggio di dominio tolti senza eccezione; un pacchetto, un campo o una famiglia di ID scomparsi; un gold diverso dal bronze | **blocca**: niente release approvata |

**Eccezioni** (`data/baseline/exceptions.json`):

- elencano ogni ID tolto con il motivo;
- valgono solo per la baseline indicata in `base_baseline_sha256`: non si riusano per rimozioni future;
- la candidate le propone con il segnaposto «DA COMPILARE» e intitola la PR «[RICHIEDE MOTIVAZIONI]»;
- un motivo vale solo se è scritto a mano e documenta la perdita: almeno cinque parole, mai il segnaposto, mai una frase generica (`parity.valid_reason`, `GENERIC_REASONS`);
- diventano valide solo con il merge.

Il test `test_no_question_lost_against_the_approved_baseline_of_the_default_branch` le ricontrolla in CI.

**Data dichiarata:** il manifest dei pacchetti deve dichiarare la data dell'ultima partita dei dati da cui sono stati generati (`pipeline.check_snapshot`), altrimenti la corsa si blocca.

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
| `test_parity_blocks_the_loss_of_a_single_question`, `…_single_entity` | una sola domanda o entità in meno blocca |
| `test_removal_passes_only_with_an_exception_bound_to_the_approved_baseline` | eccezioni esplicite, legate alla baseline, con motivo |
| `test_changed_questions_are_reported_not_silent`, `test_a_new_question_is_additive` | modifiche riportate, aggiunte libere |
| `test_a_shrinking_domain_blocks_unless_approved` | conteggi di dominio |
| `test_no_question_lost_against_the_approved_baseline_of_the_default_branch` | i dati committati contro la baseline di `main` |
| `test_platform_lifecycle.py` | watermark che non avanzano su errore, fonti vuote rifiutate, fallback e riuso, versioni fissate, stato approvato, candidate solo prerelease, release approvata «latest», upload corrotto cancellato, pulizia delle sole candidate, round trip del pacchetto, date ricavate dai dati, aggiornamento dei file statici (errore, risposta parziale, fatti nuovi, nessuna novità), record incompleti marcati |
| `test_release_archives_are_deterministic_and_verified` | archivi deterministici, checksum, Transfermarkt mai nel bronze pubblico |

## Verifica della migrazione (PR 38)

- Magazzino ricostruito da zero (`rm -rf data/warehouse && … run`): 10 fonti ingerite e 3 saltate per regola (API-Football, Sportmonks, Open-Matchday).
- `gold.equals_bronze`: le 13 tabelle sono identiche.
- Pacchetti generati dal gold: **identici byte per byte** a quelli di `main`, per tutti i 13 giochi e per `entities.json`; il manifest differisce solo in `generatedAt`.
- 0 controlli bloccanti.

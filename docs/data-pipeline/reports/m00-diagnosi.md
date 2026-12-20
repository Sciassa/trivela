# M00 — Diagnosi della pipeline bloccata (dicembre 2026)

Stato al 20 dicembre 2026. Branch `fix/m00-data-pipeline`.

## Sintomo

Dopo la prima release approvata (`data-20260706-9534094253`, 13 dicembre) tutte le sette esecuzioni giornaliere di `data-platform.yml` sono fallite con `BLOCKED: quality: gold.equals_bronze (12)`. Dal 18 dicembre compare anche `reep/register failed: HTTPError: HTTP Error 404: Not Found`.

## Causa effettiva

Il blocco **non** dipende da Reep. Le due cose sono indipendenti: il blocco c'è dal 14 dicembre, il 404 di Reep dal 18.

1. Un runner nuovo ripristina i metadati dell'ultima release approvata (`release.restore_meta`): watermark delle fonti, storico e **crosswalk** (231.026 collegamenti che hanno Transfermarkt come fonte).
2. Transfermarkt non è nella release pubblica (licenza: `mirror_public=False`), quindi le sue righe del silver **non** tornano.
3. `pipeline.ingest_one` scarica il file, vede che la versione è la stessa del watermark e chiede a `_has_rows` se i dati ci sono già. `_has_rows` cercava righe nel silver e, in mancanza, contava i collegamenti del crosswalk: li trovava (ripristinati al punto 1) e rispondeva sì.
4. Transfermarkt veniva segnato `unchanged`, il silver restava vuoto e il gold di compatibilità veniva costruito con le dodici tabelle a zero righe.
5. `gold.equals_bronze` confrontava il gold vuoto con il bronze e segnalava, correttamente, tutte e dodici le tabelle: `appearances`, `club_games`, `clubs`, `competitions`, `countries`, `game_events`, `game_lineups`, `games`, `national_teams`, `player_valuations`, `players`, `transfers`.

Il controllo ha fatto il suo lavoro: ha impedito che una candidate costruita sul nulla arrivasse a una PR. Prima del 13 dicembre il difetto non poteva vedersi, perché non esisteva una release approvata da ripristinare.

## Riproduzione

Da magazzino vuoto (`data/warehouse` rimosso), con la sola cache del file Transfermarkt che anche il runner ripristina e con la release approvata scaricata da GitHub:

| | codice di `main` | codice corretto |
|---|---|---|
| esito | `BLOCKED: quality: gold.equals_bronze (12)` | candidate costruita |
| Transfermarkt | `unchanged`, 0 partite nel silver | `ok`, 88.958 partite |
| gold | 12 tabelle vuote | identico al bronze |
| domande | — | 20.895, identiche alla baseline |

Gli artifact delle run fallite non sono scaricabili da questo ambiente (host bloccato dal proxy): la diagnosi poggia sui log delle run e sulla riproduzione locale, che dà lo stesso messaggio e gli stessi due errori di Reep.

## Correzione

`_has_rows` (in `trivela_data/platform/pipeline.py`): i dati di una fonte sono le sue righe nel silver. Il crosswalk conta solo per una fonte che non scrive altro, dichiarata con `crosswalk_only = True` (oggi solo Reep). `gold.equals_bronze` non è stato toccato.

Difetto collegato, trovato durante le prove: una fonte riusata dalla release registrava come numero di record righe più collegamenti (openfootball_leagues: 403 caricati, 803 contati). Quel numero sarebbe entrato nello stato approvato, e la prossima versione vera sarebbe stata rifiutata come «meno record dell'approvato». Ora il riuso conserva il conteggio del caricamento originale.

## Reep

- `https://data.reep.football/releases/latest.json` e il manifest della release fissata (`releases/2026-11-23.1/release.json`) rispondono 404.
- Il sito indica come release corrente ancora la `2026-11-23.1` e offre gli scarichi sotto `/downloads/…`, che al momento rispondono 503 («Selected public release is unavailable»).
- È quindi un'indisponibilità dell'origine (migrazione o guasto), non un nostro URL sbagliato da correggere oggi: il nuovo indirizzo non dà ancora dati.
- La pipeline si comporta come previsto per una fonte facoltativa: prova la versione più recente, poi quella approvata, poi riprende i collegamenti dall'ultima release approvata, alla **stessa versione**, e la segna `fallback` nel riepilogo con il motivo. Non carica dati vuoti e non dichiara aggiornata la fonte. Senza una release da cui riprenderla, la run si blocca.
- Da fare quando Reep tornerà: verificare il nuovo schema degli indirizzi e aggiornare l'adattatore (attività piccola, separata).

## Prove eseguite

| Scenario | Come | Esito |
|---|---|---|
| Difetto con il codice precedente | test `test_links_restored_from_a_release_are_not_rows_of_the_source` sul codice di `main`; run completa da magazzino vuoto | fallisce / bloccata, come su GitHub |
| Stesso scenario con il codice corretto | stesso test; run completa da magazzino vuoto | passa / candidate costruita |
| Aggiornamento con variazioni valide | run completa `candidate --prepare-release`: openfootball_world `779121b5fadc` → `93418aaeb775` | candidate, parità `identical`, cambia solo `data/state/approved.json` |
| Aggiornamento senza variazioni | seconda run da magazzino vuoto sullo stato appena proposto | «nothing to propose», `changed=False`, nessun pacchetto |
| Fonte indisponibile | Reep reale (404) e test `test_a_source_that_is_gone_upstream_…` | `fallback` alla versione approvata; blocco se non c'è da dove riprenderla |
| Dati incompatibili o corrotti | test esistenti (checksum, fonte vuota, meno record, gold diverso dal bronze) | invariati e verdi |
| Identificatori canonici e pacchetti | parità della run: 20.895 domande, 7.778 entità, impronta dei pacchetti invariata | nessuna differenza |

Nessuna prova ha pubblicato release o aperto PR: le run locali si fermano prima di `publish`.

## Dopo il merge

La prima esecuzione giornaliera troverà la versione nuova di openfootball e aprirà la PR `dati/aggiornamento`, che cambia solo `data/state/approved.json`. È il comportamento voluto; i pacchetti dei giochi non cambiano.

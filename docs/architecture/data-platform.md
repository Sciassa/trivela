# Piattaforma dati di Trivela

La piattaforma dati prende i dati calcistici da più fonti e li conserva, li controlla e li rende tracciabili. Poi li passa ai generatori delle domande **senza cambiarne il comportamento**: oggi i pacchetti generati dalla piattaforma sono identici byte per byte a quelli di prima.

Il codice sta in `data/trivela_data/platform/`; il magazzino locale in `data/warehouse/`, che non va mai nel repository.

## Perché

Prima i generatori leggevano direttamente il file DuckDB di Transfermarkt in `data/cache/tm/`. Andava bene, ma:

- **una sola fonte, senza storia:** se il file cambiava o spariva, non restava traccia di cosa c'era prima né di quando era stato scaricato;
- **nessuna identità indipendente:** gli ID erano quelli di Transfermarkt, quindi un'altra fonte non poteva aggiungersi senza riscrivere tutto;
- **nessun controllo sistematico:** né sulla qualità né sulla parità tra un aggiornamento e il successivo.

## Strati

```
fonti ──► BRONZE ──► SILVER ──► GOLD ──► generatori (invariati) ──► apps/web/public/data
          (copie     (modello   (tabelle     │
          immutabili canonico,  pronte per   └─ gate: qualità + parità
          per        ID trv:,   i giochi)
          versione)  provenienza)
```

| Strato | Dove | Contenuto | Regole |
|---|---|---|---|
| **Bronze** | `warehouse/bronze/<fonte>/<versione>/` | i file così come la fonte li pubblica | immutabile; una cartella per versione; si scrive in `_staging` e si rinomina solo dopo la verifica del checksum; si tengono le ultime 2 versioni |
| **Silver** | `warehouse/trivela.duckdb`, schema `silver` | modello canonico indipendente dal fornitore ([canonical-data-model.md](canonical-data-model.md)) | ogni riga porta `_source`, `_version`, `_src_row` (e `_src_key` per i record); ogni adattatore sostituisce solo le righe della propria fonte (idempotente) |
| **Sandbox** | stesso file, schema `sandbox` | fonti in valutazione (StatsBomb) | mai in gold, mai nella release pubblica |
| **Meta** | stesso file, schema `meta` | registro delle fonti, versioni, ingestioni, watermark, crosswalk degli ID, conflitti, qualità, copertura, run | [canonical-data-model.md](canonical-data-model.md#meta) |
| **Gold** | `warehouse/gold/transfermarkt_compat.duckdb` | le 13 tabelle che i generatori leggono, ricostruite dal silver con nomi, colonne, tipi, valori e ordine originali | ogni dominio viene da una sola fonte (`registry.gold_source`): oggi Transfermarkt per tutti |

## Come i generatori restano invariati

`tm_core.TM` apre il file indicato da `TRIVELA_TM_DB` (se la variabile non c'è, apre il solito `data/cache/tm/transfermarkt-datasets.duckdb`). La piattaforma la imposta sul file gold.

`generate` scrive nella cartella indicata da `TRIVELA_PACKS_OUT`, che per la piattaforma è una copia di lavoro in `warehouse/export/app-data`. Sono le uniche due modifiche al codice esistente, e senza le variabili il comportamento è quello di prima.

Il gold è uguale al bronze, tabella per tabella. Lo verifica un hash che dipende dall'ordine delle righe (`sum(hash(rowid, riga))`), più conteggi, colonne e tipi. Siccome la generazione è deterministica (SPEC §16), da dati uguali escono pacchetti uguali.

## Comandi

Si lanciano da `data/`, con `uv run python -m trivela_data.platform <comando>`; i dettagli sono in [operations.md](../data-pipeline/operations.md).

| Comando | Cosa fa |
|---|---|
| `discover` | chiede a ogni fonte la sua versione, senza scaricare |
| `ingest` | scarica nel bronze ciò che è cambiato e ricarica il silver |
| `build` | ricostruisce il gold |
| `quality` | controlli di qualità, compreso gold contro bronze ([validation.md](../data-quality/validation.md)) |
| `coverage` | matrice di copertura |
| `generate` | i generatori esistenti sul gold, nella copia di lavoro |
| `parity` | confronta la copia di lavoro con la baseline committata |
| `apply` | copia la copia di lavoro in `apps/web/public/data`, solo se i controlli sono passati |
| `baseline` | riscrive `data/baseline/` (solo con `--accept`, dopo aver letto il rapporto di parità) |
| `release` / `restore` | pubblicano e ripristinano su GitHub Releases ([rollback.md](../data-pipeline/rollback.md)) |
| `run` | tutto in ordine, fermandosi al primo blocco |

## Automazione

`.github/workflows/data-platform.yml` gira ogni giorno, sostituisce il vecchio workflow mensile e fa questo:

1. ripristina i metadati dell'ultima release (crosswalk, watermark, storia);
2. chiede le versioni alle fonti e si ferma se nulla è cambiato;
3. altrimenti esegue `run --apply`;
4. aggiorna la baseline se i pacchetti cambiano;
5. fa girare i test dei dati;
6. pubblica la release, verificando i checksum;
7. apre o aggiorna la PR `dati/aggiornamento-quotidiano`.

Non fa mai push su `main`.

## Archiviazione

L'archiviazione è gratuita, fuori dal PC dell'utente e fuori dalla storia di git. I dettagli sono in [operations.md](../data-pipeline/operations.md#archiviazione).

| Cosa | Dove | Perché |
|---|---|---|
| Metadati, crosswalk, rapporti, copia dei dati dell'app | GitHub Release `data-<data>-<run>`, con un checksum per ogni file | gratuito, senza limite di spazio complessivo, ogni file sotto i 2 GiB, persistente |
| Bronze delle fonti aperte (Reep, openfootball, file statici CC0/CC BY) | GitHub Release `bronze-<fonte>-<versione>`, una volta per versione | la copia resta anche se la fonte sparisce |
| Transfermarkt, StatsBomb | **non ripubblicati**: si registrano solo versione e checksum; la copia primaria è quella della fonte; la cache di Actions serve solo ad accelerare | licenza non chiarita (vedi [licensing.md](../data-sources/licensing.md)) |
| Magazzino di lavoro | `data/warehouse/` (ignorato da git) | si ricostruisce sempre dalle fonti e dalla release |

Valutati e scartati:

- **Git LFS:** la quota gratuita di spazio e di banda mensile è limitata e oltre si paga; inoltre i puntatori resterebbero nella storia del repository e ogni clone o build scaricherebbe centinaia di MB;
- **artifact di Actions:** scadono, al massimo dopo 90 giorni;
- **cache di Actions:** 10 GB, con eviction dopo 7 giorni senza uso; non può essere l'unica copia di niente.

## Limiti noti

- Il gold copre solo i domini di Transfermarkt. Le altre fonti (openfootball world, Reep) arricchiscono silver, crosswalk e copertura, ma **non entrano nelle domande**: farle entrare è una decisione di prodotto (SPEC §0.5, filtri dei 5 campionati invariati).
- Il dataset Transfermarkt pubblico è fermo al **6 luglio 2026**: è la data dell'ultima partita nel file. Le domande dichiarano questa data (`tm_core.SNAPSHOT`). Se arriva un dataset più recente, il controllo `apply.snapshot_covers_data` impedisce di applicare i nuovi pacchetti finché qualcuno non sposta `SNAPSHOT` e le date nei testi (SPEC §0.5, v11.1).
- Le carriere Wikidata, i premi e le date di nascita degli allenatori restano file versionati in `data/static/`. La piattaforma li registra con checksum e provenienza e li carica nel silver, ma il loro aggiornamento resta manuale, con i comandi di sempre.

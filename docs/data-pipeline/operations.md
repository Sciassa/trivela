# Operazioni

Tutti i comandi si lanciano da `data/`: `uv run python -m trivela_data.platform <comando>`.

## Run completa in locale

```bash
uv run python -m trivela_data.platform run
```

La run:

1. chiede a ogni fonte la sua versione;
2. scarica solo ciò che è cambiato, nel bronze;
3. ricarica il silver;
4. ricostruisce il gold;
5. esegue i controlli di qualità e la matrice di copertura;
6. rigenera i pacchetti nella copia di lavoro `warehouse/export/app-data`;
7. li confronta con la baseline.

Non tocca `apps/web/public/data` a meno di aggiungere `--apply`, e non pubblica nulla a meno di aggiungere `--release`. I rapporti finiscono in `warehouse/reports/<run>/`: `summary.md`, `quality.md`, `parity.md`, `coverage.md` e i rispettivi `.json`.

Opzioni utili senza rete, o con copie già scaricate (che vengono comunque verificate):

| Opzione | Effetto |
|---|---|
| `--tm-file ../data/cache/tm/transfermarkt-datasets.duckdb` | usa il file Transfermarkt locale |
| `--reep-dir <cartella con latest.json, release.json e i Parquet>` | i checksum vengono verificati su `release.json` |
| `--of-world-dir`, `--of-leagues-dir <clone>` | usa cloni locali di openfootball |
| `--evaluation` | fa girare anche le fonti in valutazione (StatsBomb), solo nella sandbox |
| `--force` | ricarica anche ciò che non è cambiato |

Tempi misurati su questo dataset:

| Passo | Tempo |
|---|---|
| Transfermarkt, dal bronze al silver | circa 25 s |
| Reep | circa 20 s |
| openfootball | circa 10 s |
| gold | circa 10 s |
| generazione | circa 50 s |
| run completa da zero | circa 2 min |

## Aggiornamento quotidiano (GitHub Actions)

`.github/workflows/data-platform.yml` parte alle 03:23 UTC, oppure a mano con «Run workflow» (opzione «ricostruisci anche se nessuna fonte è cambiata»). I passi:

1. **cache:** ripristina dalla cache di Actions il file Transfermarkt, solo come acceleratore;
2. **ripristino:** `restore --meta` carica i metadati dell'ultima release `data-…` (crosswalk, watermark, storia);
3. **scoperta:** `discover --exit-code`; se nessuna fonte è cambiata (codice 3) il job finisce;
4. **run:** `run --apply` copia i nuovi pacchetti in `apps/web/public/data` solo se qualità e parità non bloccano e se la data dichiarata dalle domande copre i dati (`apply.snapshot_covers_data`);
5. **baseline:** se i pacchetti sono cambiati, `baseline --accept` e `node tools/flags.mjs`;
6. **test:** `uv run pytest`;
7. **pubblicazione:** `release`, che crea una prerelease, riscarica e verifica i checksum, poi pubblica; carica una volta per versione anche il bronze delle fonti aperte e applica la retention;
8. **pull request:** se i pacchetti sono cambiati, apre o aggiorna la PR `dati/aggiornamento-quotidiano`, con riepilogo, parità, qualità e copertura nella descrizione;
9. **rapporti:** li carica come artifact per 30 giorni.

Il workflow non fa mai push su `main`: la PR va riletta e unita a mano.

**Idempotenza:**

- una fonte che non è cambiata non si riscarica (watermark);
- una versione già nel bronze non si riscrive;
- ogni adattatore sostituisce solo le proprie righe silver;
- la stessa versione dei dati dà gli stessi pacchetti (generazione deterministica, SPEC §16).

**Errori:**

- un'ingestione fallita si registra (`failed`) e lascia intatti il silver e il watermark precedenti;
- se fallisce Transfermarkt non si ricostruisce nulla;
- un controllo bloccante ferma la run prima della generazione o dell'applicazione;
- ogni download ha un timeout e 4 tentativi con attese crescenti (429/5xx/rete).

## Archiviazione

| Tipo | Contenuto | Retention |
|---|---|---|
| Release `data-<YYYYMMDD>-<run>` | `meta-*.parquet` (crosswalk, registro, versioni, ingestioni, watermark, conflitti, qualità, run, copertura), `silver-open-*.parquet` (solo fonti aperte), `app-data.tar.gz`, i rapporti e `release-manifest.json` (sha256 di ogni file, versioni delle fonti, `retrieved_at`, `data_as_of`) | ultime 30 |
| Release `bronze-<fonte>-<versione>` | file grezzi delle fonti con `mirror_public` | ultime 3 versioni per fonte |

Transfermarkt e StatsBomb non vengono mai caricati.

Ogni file di una release resta sotto i 2 GiB: il più grande è `bridges.parquet` di Reep, circa 260 MB. GitHub non pone limiti allo spazio totale delle release.

## Comandi singoli

| Comando | Uso |
|---|---|
| `discover` | versioni a monte confrontate con i watermark, senza scaricare |
| `ingest [--source X] [--strict]` | `--strict` esce con un errore se un'ingestione fallisce |
| `build` | ricostruisce il gold |
| `quality` | esce con 1 se un controllo bloccante fallisce |
| `coverage` | matrice di copertura |
| `generate [--out DIR]` | genera nella copia di lavoro o nella cartella indicata |
| `parity [--packs DIR]` | esce con 1 se c'è una regressione |
| `apply [--run-id R]` | con `--run-id` rifiuta se i controlli di quella run non sono passati |
| `baseline --accept [--tm-db FILE] [--note TESTO]` | vedi [baseline.md](baseline.md) |
| `release [--dry-run] [--tag T] [--no-prune]` | `--dry-run` prepara e verifica il pacchetto in `warehouse/export/<run>` senza pubblicare |
| `restore [--tag T] [--meta] [--app-data]` | vedi [rollback.md](rollback.md) |

## Il vecchio percorso

`pnpm data:sync` e `pnpm data:generate` funzionano come prima: leggono `data/cache/tm` e scrivono in `apps/web/public/data`. Restano utili per le sessioni a mano, per esempio dopo un cambio dei generatori. La piattaforma produce gli stessi pacchetti.

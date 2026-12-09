# Baseline

`data/baseline/` contiene la fotografia oggettiva dei dati e dei pacchetti con cui la piattaforma si confronta. Ci sono due file:

- `baseline.json`, con questi campi:
  - `dataset`: per ognuna delle 13 tabelle Transfermarkt, righe, colonne con i tipi e un hash del contenuto che dipende dall'ordine; c'è anche il commit della fonte;
  - `domains`: conteggi per dominio (vedi sotto);
  - `static_inputs`: sha256 dei file in `data/static`;
  - `outputs`: per ogni pacchetto sha256, byte, domande, hash degli ID, campi e generatori; inoltre `entities.json` (ID, famiglie di ID, campi), il manifest senza il suo orologio e le famiglie di ID pubblici (`tm:p`, `x:p`, `comp`, `club`, `coach`…);
- `ids.json.gz`: l'elenco degli ID di tutte le domande e di tutte le entità (gzip deterministico). Serve a dire quali domande sparirebbero con un aggiornamento.

## Baseline iniziale (PR 38)

Dataset Transfermarkt: commit `e44f186d6f06dd8452aaf54c7921ba66c961f637`, dati fino al 6 luglio 2026.

| Dominio | Valore |
|---|---|
| giocatori | 50.149 |
| squadre citate | 3.317 |
| club | 796 |
| nazionali | 124 |
| partite | 88.958 |
| competizioni | 65 |
| stagioni | 18 |
| competizione-stagioni | 630 |
| presenze | 1.894.350 |
| gol | 247.803 |
| cartellini | 381.753 |
| sostituzioni | 631.339 |
| eventi | 1.274.469 |
| righe di formazione | 3.179.016 |
| partite con formazioni | 81.197 |
| valutazioni | 656.301 |
| trasferimenti | 175.165 |
| righe squadra-partita | 177.916 |
| allenatori citati | 7.050 |
| arbitri citati | 3.135 |
| stadi citati | 2.968 |
| Paesi | 124 |

Uscite:

- 13 pacchetti, con 20.890 domande in tutto;
- 7.778 entità;
- 13.593 ID pubblici distinti, nelle famiglie `tm:p`, `tm:c`, `tm:m`, `tm:r`, `x:p`, `comp`, `club`, `coach`, `nat`, `flag`.

Test eseguiti prima della migrazione, su `main` (tree identico):

| Test | Esito |
|---|---|
| `uv run pytest` | 59 passati |
| `pnpm typecheck` | ok |
| `pnpm test` | 151 passati |

## Baseline approvata e baseline candidata

La baseline **approvata** è quella su `main`. Una candidate ne propone una nuova nella sua PR, insieme ai pacchetti e a `data/state/approved.json`; fino al merge il confronto si fa sempre con quella di `main` (`TRIVELA_APPROVED_REF=origin/main`). La scrittura è idempotente: se i fatti sono gli stessi, il file non cambia.

## Come cambia

La baseline cambia solo con:

```bash
uv run python -m trivela_data.platform baseline --accept --note "…"
```

e solo **dopo aver letto il rapporto di parità**. Il workflow quotidiano lo fa da solo insieme ai nuovi pacchetti, nella stessa PR: la revisione della PR è la revisione della baseline. Le rimozioni richiedono in più `data/baseline/exceptions.json` ([validation.md](../data-quality/validation.md)).

Il test `test_committed_app_data_matches_the_baseline` impedisce che `apps/web/public/data` cambi senza la baseline.

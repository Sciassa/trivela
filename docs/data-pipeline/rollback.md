# Rollback

## 1. Annullare questa piattaforma (PR 38)

La PR aggiunge codice e non cambia i dati dell'app: i pacchetti sono identici a prima. Per tornare indietro:

```bash
git revert <commit di merge della PR 38>
```

Il revert:

- toglie `data/trivela_data/platform/`, `data/baseline/`, `docs/` della piattaforma e `.github/workflows/data-platform.yml`;
- ripristina `.github/workflows/data-update.yml`, l'aggiornamento mensile di prima;
- annulla le due righe in `tm_core.py` e `paths.py` (gli override `TRIVELA_TM_DB` e `TRIVELA_PACKS_OUT`, che senza variabili d'ambiente non cambiano nulla).

Le release già pubblicate si possono lasciare (non disturbano) o cancellare da GitHub.

## 2. Annullare un aggiornamento dei dati

Ogni aggiornamento dei pacchetti arriva come PR (`dati/aggiornamento-quotidiano`):

- **non ancora unita:** basta chiuderla;
- **già unita:**

```bash
git revert <commit di merge>
```

In alternativa si ripristinano i dati dell'app da una release precedente, con verifica dei checksum:

```bash
cd data && uv run python -m trivela_data.platform restore --tag data-20261207-abc123 --app-data
uv run python -m trivela_data.platform baseline --accept --note "rollback a data-20261207-abc123"
```

`restore --app-data` riscarica la release, verifica lo sha256 di ogni file con `release-manifest.json` e sostituisce `apps/web/public/data` in modo atomico (cartella nuova, poi rename). Poi si committano `apps/web/public/data` e `data/baseline`.

## 3. Ripristinare il magazzino

Il magazzino (`data/warehouse/`) si ricostruisce sempre dalle fonti. Per conservare ID, watermark e storia:

```bash
uv run python -m trivela_data.platform restore --meta          # ultima release, oppure --tag …
uv run python -m trivela_data.platform run
```

Se una fonte aperta non è più raggiungibile, la sua versione resta nella release `bronze-<fonte>-<versione>`:

1. scaricala con `gh release download bronze-<fonte>-<versione>`;
2. passala all'adattatore, per esempio con `--reep-dir`, `--of-world-dir` o `--of-leagues-dir`.

## 4. Quando la release stessa è corrotta

La pubblicazione è atomica:

1. i file vanno in una prerelease;
2. ognuno viene riscaricato e confrontato con il manifest;
3. solo dopo la release diventa pubblica.

Se un checksum non torna, la prerelease si cancella e la run fallisce. Una release già pubblicata e poi danneggiata viene rifiutata da `restore`, perché i checksum non tornano: si usa la release precedente (`--tag`).

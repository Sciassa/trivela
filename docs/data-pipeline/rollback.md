# Rollback

## 1. Annullare questa piattaforma (PR 38)

La PR aggiunge codice e non cambia i dati dell'app: i pacchetti sono identici a prima. Per tornare indietro:

```bash
git revert <commit di merge della PR 38>
```

Il revert:

- toglie `data/trivela_data/platform/`, `data/baseline/`, `docs/` della piattaforma e `.github/workflows/data-platform.yml`;
- ripristina `.github/workflows/data-update.yml`, l'aggiornamento mensile di prima, e `ci.yml` com'era;
- annulla le modifiche a `tm_core.py`, `paths.py` e ai generatori: gli override `TRIVELA_TM_DB` e `TRIVELA_PACKS_OUT`, che senza variabili d'ambiente non cambiano nulla, e le date ricavate dai dati, che con il dataset attuale danno gli stessi testi;
- toglie `data/state/approved.json`.

Le release già pubblicate si possono lasciare (non disturbano) o cancellare da GitHub.

## 2. Annullare un aggiornamento dei dati

Ogni aggiornamento dei pacchetti arriva come PR (`dati/aggiornamento`):

- **non ancora unita:** basta chiuderla;
- **già unita:**

```bash
git revert <commit di merge>
```

In alternativa si ripristinano i dati dell'app da una release precedente, con verifica dei checksum:

```bash
cd data && uv run python -m trivela_data.platform restore --tag data-20260706-abc123 --app-data
uv run python -m trivela_data.platform baseline --accept --note "rollback a data-20260706-abc123"
```

`restore --app-data` riscarica la release, verifica lo sha256 di ogni file con `release-manifest.json` e sostituisce `apps/web/public/data` in modo atomico (cartella nuova, poi rename). Poi si committano `apps/web/public/data`, `data/baseline` e l'`approved-state.json` della stessa release (copiato in `data/state/approved.json`). È l'unico caso in cui si lancia un comando a mano, ed è facoltativo: chiudere la PR o fare `git revert` bastano per il rollback ordinario. Dopo il merge, il job approve ricostruisce e ripubblica.

## 3. Ripristinare il magazzino

Il magazzino (`data/warehouse/`) si ricostruisce sempre dalle fonti. Per conservare ID, watermark e storia:

```bash
uv run python -m trivela_data.platform restore --meta          # ultima release, oppure --tag …
uv run python -m trivela_data.platform run
```

Se openfootball non è più raggiungibile, la sua versione resta nella release `bronze-<fonte>-<versione>`:

1. scaricala con `gh release download bronze-<fonte>-<versione>`;
2. passala all'adattatore con `--of-world-dir` o `--of-leagues-dir`.

Reep non ha un bronze pubblico (il registro grezzo elenca anche il calcio femminile): i suoi collegamenti e alias maschili restano nel silver delle release approvate e la pipeline li riusa da lì (`reuse_from_release`). I file di `data/static` si recuperano dalla storia di git.

## 4. Quando la release stessa è corrotta

La pubblicazione è riprendibile e verificata ([operations.md](operations.md#pubblicazione-riprendibile-c1)):

1. i file vanno in una bozza, invisibile al pubblico;
2. ognuno viene riscaricato e confrontato con il pacchetto;
3. solo dopo la release diventa pubblica.

Se un checksum non torna, gli asset appena caricati si tolgono dalla bozza e la run fallisce; il tentativo successivo li ricarica. Una release già pubblicata e poi danneggiata viene rifiutata da `restore`, perché i checksum non tornano: si usa la release precedente (`--tag`).

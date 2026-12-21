---
name: manita-quiz-validation
description: Verificare che un cambiamento ai dati o ai generatori di MANITA non rovini i 13 giochi (parità con la baseline, nuove domande, risposte valide, cronologia, alias, varietà, dimensioni). Usare dopo ogni rigenerazione dei pacchetti e prima di accettare una baseline.
---

# Validare le domande

## 1. Confronto prima/dopo (obbligatorio prima di accettare la baseline)

Tenere una copia di `apps/web/public/data` di `main`, rigenerare, poi per ogni gioco contare per ID e per contenuto:

- **perse** e **modificate**: devono essere 0, oppure avere un'eccezione motivata a mano in `data/baseline/exceptions.json`;
- **aggiunte**: tutte del generatore atteso;
- l'ordine delle domande esistenti resta lo stesso.

Il rapporto ufficiale è `warehouse/reports/<run>/parity.md` (`platform/parity.py`: confronto fatto per fatto, non solo per ID). L'Incrocio è un solo universo: contare giocatori, criteri e associazioni, mai «1 domanda». Le griglie teoriche (`estimate_grids`) non sono domande.

## 2. Misure per gioco

Per ogni generatore nuovo annotare: candidate prima dei filtri, dopo i filtri, tolte per ambiguità, per duplicazione, per tetto; pubblicate prima e dopo; KB del pacchetto prima e dopo.

- Tetti: `CAPS`, `NAT_SHARE`, `GEN_SHARE`, `HIST_CAPS` in `generate.py`. Non alzarli per far posto: una famiglia nuova ha una quota propria, così non compete con le domande approvate (`approved.py`).
- Minimi: 1000 domande per gioco, soglie proprie per i giochi visivi (`test_packs.py`).

## 3. Correttezza dei fatti

- **Risposte valide**: ogni membro di una lista e ogni posto di una classifica è un'identità certa; nessun omonimo dentro la stessa lista; un'identità ambigua esclude l'intera domanda.
- **Semantica**: convocato ≠ sceso in campo ≠ titolare; un autogol non è un gol del giocatore; i rigori della serie finale non sono gol; un numero di maglia vale solo per l'edizione in cui è documentato; `0` o vuoto non è un numero.
- **Cronologia**: `yearMin`/`yearMax` coerenti con il fatto; il titolo dichiara competizione e finestra; il filtro anno della tabella SPEC §3.3 continua a valere.
- **Opzioni sbagliate**: plausibili e della stessa fama (`near_in_fame`), mai un'altra risposta giusta (chi ha tirato nella serie di rigori non è un'opzione sbagliata di «chi ha segnato»).
- **Alias e nomi**: i nomi arrivano dalla fonte; le entità nuove entrano in `entities.json` da sole (`build_entities`); il correttore non si tocca.

## 4. Varietà e difficoltà

- `uv run python -m trivela_data.review --game <id>` per un campione; leggere almeno 20 domande nuove per generatore e scartare quelle oscure o banali (`--ban`).
- La distribuzione della fama delle domande esistenti non deve cambiare: le nuove si aggiungono, non sostituiscono.

## 5. Determinismo

Due rigenerazioni sullo stesso dataset danno file identici (`PYTHONHASHSEED=0`, DuckDB a un thread). Mai `random` senza seme, mai ID che dipendono dall'ordine.

## 6. Test

```bash
cd data && TRIVELA_TM_DB=$PWD/warehouse/gold/transfermarkt_compat.duckdb uv run pytest
```

```bash
pnpm typecheck && pnpm test && pnpm build && pnpm e2e
```

- I test di `test_packs.py` e `test_platform*.py` non si indeboliscono.
- Dimensioni: i pacchetti si scaricano a richiesta e non sono nella precache; controllare comunque i KB per gioco e `entities.json`, che le pulsantiere scaricano.

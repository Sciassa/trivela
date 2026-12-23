---
name: manita-historical-reader
description: Aggiungere o correggere un lettore del magazzino storico di MANITA (data/trivela_data/global_history), riconciliare le partite e controllare che nessuna edizione superi le attese e che i benchmark non peggiorino. Usare per ogni fonte storica nuova, per un club o un giocatore che non si collega e per ogni discordanza tra fonti.
---

# Un lettore per la storia del calcio

Prima si fa l'audit della fonte (`manita-source-audit`). Il magazzino è sperimentale: niente pacchetti, baseline, release o PR verso `main` da qui.

## 0. Che cosa leggere

L'ordine lo dà la coda (`docs/history/HISTORICAL_ACQUISITION_QUEUE.csv`), mai la fama di una squadra. Una fonte per tutto un campionato viene prima di quella di un club. `python -m trivela_data.global_history queue-pin` legge le prime voci della coda. Dopo l'integrazione si misura quanti **altri** club ne hanno guadagnato.

## 1. Scrivere il lettore

1. Una riga in `global_history/sources.csv`: licenza, verdetto (`publishable` o `verify_only`) e soprattutto **`origin`**. Due archivi copiati dallo stesso sito hanno la stessa origine: non sono due testimoni.
2. Fissare le versioni: commit in `data/history/pins.json`, voci in `data/history/wiki_<nome>.json` (titolo, revisione, sha256) con `wiki.Pages`. I testi restano in `data/cache/global_history`, mai nel repository.
3. Un modulo in `readers/` con `load(con, reg)`, aggiunto a `build.READERS`. Scrive solo `claim.*` con `store.Batch`, mai le tabelle di un'altra fonte.
4. `goals_told = 'complete'` solo se i marcatori, lato per lato, danno il punteggio; un campo assente è `NULL`, mai 0; formazione completa solo con undici titolari per parte.
5. Persone e club si chiedono sempre a `Register`: ID Transfermarkt, elemento Wikidata del **collegamento** (`wiki.Items`), altrimenti la chiave della fonte. Mai il nome da solo.

Trappole già pagate:
- `_templates` cerca il nome del modello in **qualsiasi grafia**: chiamarlo due volte con maiuscole diverse conta ogni partita due volte.
- Un titolo di sezione («Matches», «Bundesliga») può essere la seconda divisione: il campionato si accetta solo se la partita è nella **griglia** della stagione con lo stesso punteggio.
- Le voci non finite tengono 0–0 come segnaposto: tre punteggi sbagliati e la voce si scarta intera.
- La voce di una divisione può mancare e la pagina mostrare quella inferiore (`league_grids.first_division`).
- Lo stesso club ha più elementi Wikidata (`club_same.csv`) e nomi brevi ambigui (`club_names.csv`, a mano, con il motivo).

## 2. Ricostruire e controllare

```bash
cd data && uv run python -m trivela_data.global_history build
```

```bash
cd data && uv run python -m trivela_data.global_history men
```

```bash
cd data && uv run python -m trivela_data.global_history report
```

`men` va eseguito quando ci sono persone nuove: toglie gli elementi che non sono uomini; dopo si ricostruisce.

```bash
cd data && uv run python -m trivela_data.global_history parity
```

`parity` elenca ciò che è sparito rispetto all'ultima ricostruzione accettata. Una perdita si corregge o si spiega in `data/history/parity_exceptions.csv`; poi `parity --accept`.

## 3. Criteri di accettazione

- **Il censimento non cambia da solo**: `HISTORICAL_CLUB_PARTICIPATIONS.csv` ha 20 club dove il campionato era a 20. Un club nuovo «solo dalle partite» è quasi sempre un'identità sbagliata.

- **Nessuna edizione oltre le attese**: `select comp, season, acquired, expected from coverage where domain = 'result' and acquired > expected` è vuota. Un'eccedenza è quasi sempre un club con due identità, mai una partita in più.
- **Benchmark** (`docs/history/HISTORICAL_BENCHMARKS.md`): chi tornava deve tornare ancora. Un totale più alto del riferimento segnala doppioni; più basso, partite senza marcatori (colonna delle partite aperte) o un giocatore con due identità.
- I conflitti nuovi si leggono: un disaccordo resta scritto, non si sceglie il valore che fa tornare un totale.
- `v_control` confronta i gol contati con le tabelle stagionali: guardare le righe diverse senza partite aperte.
- Due ricostruzioni danno lo stesso contenuto; `uv run pytest tests/test_global_history.py` passa, con un test per ogni regola nuova.

## 4. Una discordanza su un giocatore

1. `stats.total` dice quante partite sono aperte: cercare prima lì.
2. Confrontare stagione per stagione con la tabella della voce (`claim.season_player`), poi partita per partita.
3. Leggere tutte le versioni della partita sospetta; una cronaca dell'epoca vale più di un elenco. Annotare data, risultato, minuto, fonti e certezza in `docs/history/HISTORICAL_GAPS.md`.
4. **Mai aggiungere un gol** per arrivare al totale ufficiale.

## 5. Chiudere

Aggiornare `docs/history/HISTORICAL_PROGRESS.md` (fatto, provato e fallito, prossimo passo), i rapporti generati e il catalogo delle fonti; commit piccoli sul branch `integration/global-football-history`.

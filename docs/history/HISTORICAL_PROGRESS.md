# Registro del programma

Il più recente in alto. Ogni voce dice che cosa è fatto, che cosa è stato provato e non ha funzionato, e il prossimo passo.

## 23 dicembre 2026: H00, H01, H02 e prime integrazioni

**Fatto**
- Branch `integration/global-football-history` da `a88b79b` (contiene #44 e #45). Workflow letti prima del primo push: sul branch gira solo `ci.yml`.
- Pacchetto `trivela_data.global_history`: magazzino a due livelli (dichiarazioni per fonte, partite reali), 37 competizioni con partite attese dal formato, riconciliazione, matrice, viste, benchmark, comandi `fetch`, `build`, `report`, `men`, `query`.
- Fonti integrate: ciò che la piattaforma aveva già; Football League (Elvidge, Fjelstul); griglie di Wikipedia dei cinque campionati; openfootball; qualificazioni e Nations League; coppe dalle voci inglesi; 12.915 voci di stagione dei club in inglese, italiano e francese; tabelle stagionali dei giocatori; formazioni di Mondiali 2006–2022 ed Europei 2008–2024.
- Identità: club uniti dalle partite giocate contro gli stessi avversari; persone unite dal gol segnato nella stessa partita o dalla stessa nazionale; elementi Wikidata controllati (persona, uomo).

**Provato e non riuscito**
- Contare come partita ogni riquadro di una voce: le voci hanno seconde squadre, giovanili e segnaposto 0–0. Risolto con la griglia e la regola dei tre punteggi.
- Leggere la gara di ritorno dei turni doppi come «casa–trasferta»: nelle voci inglesi il punteggio è sempre dalla parte della prima squadra. Produceva circa 4.000 partite fantasma; ora la somma con il totale fa da controllo.
- Unire i nomi dei club dai soli risultati di una stagione: non basta per le coppe. Risolto con lo stesso avversario nello stesso giorno.
- Cercare una fonte libera di formazioni storiche di campionato in sei lingue, su GitHub, Kaggle, Zenodo e Hugging Face: finora nessuna.
- calcio-seriea.net (connessione chiusa dal sito), BDFutbol (rifiuta i programmi): non insistere.

**Decisioni**
- In un girone all'italiana due squadre si incontrano una volta per campo: due date diverse sono un errore di data, non due partite.
- Una data fuori dalla stagione vale «ignota».
- Due elenchi completi di marcatori che non coincidono lasciano la partita «contesa»: i gol restano contati, ma non sono «certi».

**Prossimo passo**: le finali con le due formazioni (voci tedesche e inglesi), poi Italia prima del 1929. Ordine completo in `GLOBAL_HISTORY_MASTER_PLAN.md`.

## Limiti e costi misurati

| Voce | Misura |
|---|---|
| Magazzino `history.duckdb` | circa 255 MB, ricostruito in poco meno di tre minuti |
| Cache scaricata (voci e file fissati) | non versionata; si rifà con `fetch` |
| File versionati in `data/history` | circa 9,5 MB (revisioni, elementi, tabelle controllate) |
| Memoria per una ricostruzione | circa 3 GB |

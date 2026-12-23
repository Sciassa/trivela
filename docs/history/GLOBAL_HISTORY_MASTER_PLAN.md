# Programma: storia mondiale del calcio

Obiettivo del proprietario: il database più completo possibile della storia del calcio **maschile**, ricostruito da partite, giocatori ed eventi. Le release incrementali sono **sospese** finché il programma non è consolidato.

## Regole di direzione

- Tutto il lavoro sta sul branch `integration/global-football-history`, nato da `feat/m04-europei-storici` (PR #45), che contiene `feat/m03-storico-partite` (PR #44) e `main`. Le due PR restano aperte e intatte.
- `main` non si tocca. Il branch si spinge **senza aprire una PR**: `data-verify.yml` parte solo sulle PR e pubblicherebbe una candidate; `data-platform.yml` e `pages.yml` partono solo da `main`. Sul branch gira solo `ci.yml`, in sola lettura.
- Niente force push, niente riscrittura della storia, niente baseline o stato approvato modificati.
- Il magazzino storico (`data/warehouse/history.duckdb`) non è versionato e non alimenta i giochi.
- Decide il proprietario: domini nuovi, licenze dubbie, pubblicazioni, regole dei giochi, merge, e ogni lacuna da accettare come definitiva.

## Direttiva: tutte le squadre, non le più famose

- Perimetro: i sistemi maschili di Italia, Inghilterra, Spagna, Germania e Francia. Un club straniero entra quando gioca una coppa europea o mondiale con uno di questi; un club di categoria inferiore quando ne incontra uno in coppa. Nessun altro campionato nazionale è un obiettivo.
- Si parte dal **censimento** (`HISTORICAL_CLUB_CENSUS.md`), che non dipende dalle partite acquisite: un club senza dati resta visibile con zero.
- Roma, Manchester United, Barcellona e Saint-Étienne sono stati casi pilota e non hanno precedenza.
- L'ordine del lavoro lo calcola `acquisition.py` dalla matrice (`HISTORICAL_ACQUISITION_PLAN.md`): partite senza marcatori o formazioni che una pagina può completare, contate per **le due** squadre. La fama non entra nel calcolo.
- Una fonte che copre molti club viene prima di una che ne copre uno. Di ogni pagina si leggono anche i dati dell'avversario.
- Priorità: **P0** massimi campionati e competizioni internazionali; **P1** coppe nazionali, supercoppe e coppe europee minori; **P2** stagioni di categoria inferiore dei club passati dalla massima divisione, senza bloccare P0.
- Due società diverse non si sommano mai da sole (`HISTORICAL_CLUB_IDENTITY_AUDIT.md`).

## Tappe

| Tappa | Contenuto | Stato |
|---|---|---|
| H00 | Branch, continuità, workflow verificati | fatto |
| H01 | Inventario delle fonti, con dati scaricati e misurati | primo giro fatto (`HISTORICAL_SOURCE_CATALOG.md`); aperti i siti che la rete blocca |
| H02 | Modello canonico, riconciliazione, matrice | fatto e in uso (`HISTORICAL_DATA_MODEL.md`) |
| H03 | Italia | risultati Serie A completi, marcatori quasi; campionati 1898–1929 integrati dalle voci del campionato (marcatori parziali); da fare: formazioni |
| H04 | Inghilterra | risultati completi; marcatori da completare dopo il 1992 e nelle coppe |
| H05 | Spagna | campionato con risultati quasi completi e marcatori circa a metà; Copa del Rey con 13.024 partite, marcatori in un terzo |
| H06 | Germania | Bundesliga quasi completa; da fare: campionato prima del 1963 |
| H07 | Francia | campionato con risultati quasi completi e marcatori a metà; Coupe de France con 12.560 partite, marcatori in un terzo; formazioni quasi solo del Saint-Étienne |
| H08 | Coppe europee | in gran parte presenti; buchi in Coppa delle Fiere, Coppa delle Coppe, Intertoto |
| H09 | Mondiali, Europei, qualificazioni | risultati e marcatori delle fasi finali completi, formazioni dei Mondiali quasi tutte, degli Europei solo dal 2008; qualificazioni con risultati e marcatori parziali |
| H10 | Coppe nazionali | parziali: numero di partite attese ancora da stabilire per molte edizioni |
| H11 | Stagione 2026/27 | disegno pronto (sotto), non attivato; Bundesliga e Coppa di Germania in un archivio separato, letto a mano (`HISTORICAL_OPENLIGADB.md`) |
| H12 | Identità e carriere | collegamento per gol e partite fatto; restano le persone note solo per nome |
| H13 | Statistiche | viste pronte, benchmark in `HISTORICAL_BENCHMARKS.md` |
| H14 | Che cosa può servire ai 13 giochi | prima valutazione in `HISTORICAL_GAMES.md` |
| H15 | Verifica finale | alla fine |

## Ordine del lavoro che segue

1. **Formazioni.** È il buco più grande. Fatte le finali con le due formazioni (Wikipedia in inglese, italiano e tedesco) e il Mondiale per club 2000–2011 (openfootball, 67 partite). Poi serve una fonte per i campionati: prima del 2012 si è trovato solo il Manchester United. Due decisioni del proprietario ne sbloccano altre (`HISTORICAL_LICENSING.md`, punti 5 e 6).
2. **Coppe inglesi**. Le coppe di Spagna e Francia sono lette; per i marcatori dei due campionati prima del 2008 non c'è un'altra fonte libera nota.
3. **Roma da asromaultras.org**: lettura in corso, solo per verifica (`HISTORICAL_LICENSING.md`, punto 8). Il Barcellona dalle voci catalane è fatto.
4. **Partite attese delle coppe**, edizione per edizione, dal regolamento e dal tabellone: senza, una coppa resta «non verificata».
5. **Coppa delle Fiere 1964–71, Coppa delle Coppe 1972–81, Intertoto 1961–94**, con voci in altre lingue.
6. **Germania prima del 1963**: fasi finali, poi Oberligen.
7. **Marcatori inglesi**: identità dalle rose di Wikidata fatta (`people.fetch`, decisioni in `data/history/squad_names.csv`). Restano senza identità i nomi che Wikidata non ha nella rosa di quel club.
8. Discordanze aperte: elenco in `HISTORICAL_GAPS.md`.

## Stagione corrente senza una PR al giorno

- Le fonti (openfootball, voci della stagione in corso) si leggono con lo stesso lettore e la stessa struttura; ogni lettura fissa revisione e checksum.
- Ogni dominio ha la **propria** freschezza: ultima partita giocata presente nella fonte, non data di modifica del file.
- Le letture vanno in un magazzino sperimentale. Al proprietario arriva **una sola proposta**, a cadenza scelta da lui (per esempio mensile o a fine girone), con il riepilogo delle differenze; mai una PR al giorno.
- Partite aggiunte, corrette o tolte dalla fonte restano distinte: una correzione è una riga nuova con la revisione, non una sovrascrittura.

## Riprendere da una sessione nuova

```bash
git fetch origin integration/global-football-history && git checkout integration/global-football-history
```

```bash
cd data && uv sync && uv run python -m trivela_data.global_history fetch
```

```bash
cd data && uv run python -m trivela_data.global_history build && uv run python -m trivela_data.global_history report
```

Leggere poi `HISTORICAL_PROGRESS.md` (che cosa è stato fatto e provato) e la skill `manita-historical-reader`.

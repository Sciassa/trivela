# Registro del programma

Il più recente in alto. Ogni voce dice che cosa è fatto, che cosa è stato provato e non ha funzionato, e il prossimo passo.

## 23 dicembre 2026: H00, H01, H02 e prime integrazioni

**Fatto**
- Branch `integration/global-football-history` da `a88b79b` (contiene #44 e #45). Workflow letti prima del primo push: sul branch gira solo `ci.yml`.
- Pacchetto `trivela_data.global_history`: magazzino a due livelli (dichiarazioni per fonte, partite reali), 37 competizioni con partite attese dal formato, riconciliazione, matrice, viste, benchmark, comandi `fetch`, `build`, `report`, `men`, `query`.
- Fonti integrate: ciò che la piattaforma aveva già; Football League (Elvidge, Fjelstul); griglie di Wikipedia dei cinque campionati; openfootball; qualificazioni e Nations League; coppe dalle voci inglesi; 12.915 voci di stagione dei club in inglese, italiano e francese; tabelle stagionali dei giocatori; formazioni dei Mondiali dal 1930 (openfootball fino al 1966, Fjelstul dal 1970) e degli Europei 2008–2024; Manchester United partita per partita dal 1886 (solo verifica).
- Ricerca delle fonti: 183 righe nel catalogo, cinque aree (Italia, Inghilterra, Spagna e Francia, Germania ed Europa, archivi di dati).
- Identità: club uniti dalle partite giocate contro gli stessi avversari; persone unite dal gol segnato nella stessa partita o dalla stessa nazionale; elementi Wikidata controllati (persona, uomo).

**Provato e non riuscito**
- Contare come partita ogni riquadro di una voce: le voci hanno seconde squadre, giovanili e segnaposto 0–0. Risolto con la griglia e la regola dei tre punteggi.
- Leggere la gara di ritorno dei turni doppi come «casa–trasferta»: nelle voci inglesi il punteggio è sempre dalla parte della prima squadra. Produceva circa 4.000 partite fantasma; ora la somma con il totale fa da controllo.
- Unire i nomi dei club dai soli risultati di una stagione: non basta per le coppe. Risolto con lo stesso avversario nello stesso giorno.
- Cercare una fonte libera di formazioni storiche di campionato in sei lingue, su GitHub, Kaggle, Zenodo e Hugging Face: trovata solo quella del Manchester United.
- Cercare dati su Harvard Dataverse, OSF e GitLab: i primi due rifiutano o rimandano altrove, il terzo vieta le ricerche automatiche nella sua API. Dodici richieste a GitLab sono partite insieme alla lettura del divieto, poi basta: non ripeterle.
- calcio-seriea.net (connessione chiusa dal sito), BDFutbol (rifiuta i programmi): non insistere.

**Decisioni**
- In un girone all'italiana due squadre si incontrano una volta per campo: due date diverse sono un errore di data, non due partite.
- Le formazioni di una sola squadra contano per le presenze dei suoi giocatori, mai come formazioni della partita.
- Una data fuori dalla stagione vale «ignota».
- Due elenchi completi di marcatori che non coincidono lasciano la partita «contesa»: i gol restano contati, ma non sono «certi».

Ordine completo del lavoro in `GLOBAL_HISTORY_MASTER_PLAN.md`.

## 23 dicembre 2026 (seguito): sei siti, finali, Italia prima del 1929

**Fatto**
- Sei siti autorizzati dal proprietario e letti: DFB (due domini) non usabile, OpenLigaDB e asromaultras.org in attesa di una decisione (`HISTORICAL_LICENSING.md`, 7 e 8), ca.wikipedia utile per il Barcellona. Nessun dato di questi siti è nel magazzino.
- Lettore `finals`: 1.843 letture di finali con i due undici dalle voci in inglese (1.403) e in italiano (440). Le partite con entrambe le formazioni prima del 2012 passano da 802 a 1.925; in tutto da 39.486 a 40.677.
- Lettore `italy_before`: campionati dal 1897/98 al 1928/29, 5.318 partite; prima ce n'erano solo due edizioni. Nomi ambigui decisi in `data/history/italy_before_names.csv`.
- Lettore delle coppe: letti anche i riquadri scritti con `#invoke` (da 27.201 a 33.410).
- Una finale «2022» giocata a gennaio appartiene alla stagione 2021/22; dove il calendario è completo, una riga in più con lo stesso risultato e un giorno vicino è una data sbagliata, non un'altra partita.
- Collegamenti a persone: 523 elementi Wikidata non sono uomini e vengono ignorati.

**Come leggere la matrice**: molte edizioni passano da «manca» a «parziale» per le formazioni perché ora c'è **una** partita, la finale. Contano le partite, non le edizioni.

**Prossimo passo**: finali dalle voci tedesche, Mondiale per club 2000–2011, Barcellona dalle voci catalane.

## 23 dicembre 2026 (seguito): OpenLigaDB in un archivio separato

**Fatto**
- `global_history/openligadb.py`, comandi `fetch-openligadb` (rete: due richieste a OpenLigaDB e le rose da Wikidata) e `openligadb` (ricostruisce archivio e rapporto, pochi secondi). Una lettura nuova prende il posto della precedente.
- 182 partite 2026/27, tutte con ogni marcatore. Le 92 che ha anche il nostro magazzino danno lo stesso risultato, rigori finali compresi.
- Marcatori riconosciuti solo se un solo uomo della rosa di quel club corrisponde al nome; due candidati, o due fonti che indicano uomini diversi, non collegano nessuno.
- Tolte dal magazzino le partite di voci con l'avversario in bianco (4): le ha trovate questo confronto.

**Regole imparate**
- «47» può essere 45+2 e «103» è 90+13: il tempo di gioco lo dice il punteggio all'intervallo e al 90'.
- Il punteggio «dopo i rigori» comprende i gol della partita; i rigori calciati sono elencati tra i gol, e non tutti.

## 23 dicembre 2026 (seguito): voci tedesche, Mondiale per club, Barcellona, Roma

**Fatto**
- Lettore `german_articles`: 369 voci della Wikipedia in tedesco (coppe europee, Coppa di Germania, campionato tedesco prima della Bundesliga). 383 tabellini usati, tutti con undici contro undici; oltre 30.000 risultati. Coppa di Germania da 4.348 a 5.245 partite, campionato prima del 1963 da 512 a 1.228, con il giorno in 1.099 (prima 234).
- Lettore `club_world_cup`: le 67 partite del 2000 e del 2005–2011, tutte con formazioni, marcatori e arbitro.
- Barcellona dalle 128 voci di stagione catalane: partite di Liga con tutti i marcatori da 12.714 a 13.464, con il giorno da 14.261 a 14.867.
- asromaultras.org: scaricatore lento e riprendibile e lettore `asroma`, **solo verifica** (`HISTORICAL_LICENSING.md`, punto 8). Lettura in corso: 3.910 pagine, amichevoli comprese.
- `reconcile.by_day`: la stessa partita con due club diversi (seconda squadra collegata alla prima, due elementi per un club) è una partita sola. Ha tolto anche circa 500 doppioni che c'erano già: Coppa del Re, FA Cup, Coppa UEFA, Europa League.
- `reconcile.by_same_goal`: due nomi interi uguali, senza identificativo, con lo stesso gol allo stesso minuto sono una persona.
- Accordo con le tabelle di stagione dei club: Coppa di Germania dall'86,5% al 94,1%, Bundesliga dal 94,5% al 96,9%, Coppa del Re dal 70,8% all'81,5%, Coppa UEFA dal 91,9% al 95,4%.

**Provato e non riuscito**
- Aggiungere come partite i risultati tedeschi senza giorno: nelle coppe europee creava circa 1.300 doppioni (somme dei due turni, club di oggi al posto di quello di allora). Ora possono solo confermare; aggiungono solo nelle competizioni tedesche e solo se nessun altro parla di quei due club in quella stagione.
- Unire due club perché hanno la stessa partita in due fonti: se una fonte ha entrambi contro quell'avversario, le partite sono due e un giorno è sbagliato (Dinamo Kiev–Barcellona e Dinamo Kiev–Inter 2009, entrambe 1-2).

**Trovato**
- Le voci italiane della Roma hanno giorni sbagliati (Roma–Napoli 1972 di venerdì, Livorno–Roma 1930, Casale–Roma e Roma–Milan 1933): asromaultras.org dà sempre la domenica della giornata. I due giorni restano registrati, nessuno è corretto a mano.

**Prossimo passo**: finire la lettura di asromaultras.org; rose da Wikidata per i marcatori inglesi; marcatori di Spagna e Francia e coppe inglesi.

## 23 dicembre 2026 (seguito): marcatori inglesi e Roma

**Fatto**
- **Identità dei marcatori inglesi** dalle rose di Wikidata (255 club, 74.198 uomini). Un nome diventa una persona solo se in quel club, in quegli anni, corrisponde un uomo solo. Gol di Elvidge con un'identità da 132.261 a 200.788 su 224.265 (dal 59% al 90%); archivio del Manchester United da 9.847 a 16.936 su 17.927.
- Le rose scaricate non sono nel repository; le decisioni sì (`data/history/squad_names.csv`, 31.152 righe): chi ricostruisce senza le rose arriva allo stesso risultato.
- Periodi senza anni su Wikidata: valgono solo se nessun altro con quel nome è mai stato in quel club e se l'uomo aveva tra 15 e 45 anni.
- **Circa 8.350 partite inglesi doppie tolte** (seconda, terza e quarta divisione): dieci club avevano due nomi nelle due fonti (Swansea Town, Clapton Orient, Chesterfield Town, South Shields, Burton Swifts, Ardwick, Walsall Town Swifts, Burton Wanderers, Chester, Wimbledon dopo il 2004). Li ha trovati il confronto delle griglie dei risultati, stagione per stagione. Ora 265 stagioni di divisione su 295 hanno esattamente le partite di Fjelstul, contro 113 prima; le altre sono stagioni che Fjelstul non ha o spareggi.
- **Omonimi per età** (`reconcile.by_age`): un gol segnato prima di nascere è di un altro. Separati i casi in cui una voce collega l'uomo sbagliato (il Merino dell'Osasuna del 1991 non è Mikel Merino, nato nel 1996; Fritz Walter del 1986 non è quello del 1920). Gli anni di nascita delle carriere molto lunghe sono in `data/history/born.csv`.
- **Roma**: 408 partite ufficiali e amichevoli lette da asromaultras.org, 322 collegate a una nostra partita, 305 con le due formazioni. Partite della Roma prima del 2012 con entrambe le formazioni: da 195 a 333 (**solo verifica**, non pubblicabili).

**Regole imparate**
- «Colin Walsh Ian Bowyer» sono due marcatori attaccati: il nome lungo non vale se il resto è un altro uomo dello stesso club.
- Un nome di club può indicare due club in anni diversi (Chester fino al 2010 e dopo, Wimbledon e AFC Wimbledon): si risolve con la stagione.

**Provato e non riuscito**
- Mettere insieme i marcatori di una squadra da una fonte e dell'altra squadra da un'altra: circa 130 partite in tutto. Non vale il rischio.

**Prossimo passo**: continuare la lettura di asromaultras.org (499 pagine su circa 4.000; un comando che riprende da dove era); marcatori di Spagna e Francia e coppe inglesi.

## Limiti e costi misurati

| Voce | Misura |
|---|---|
| Magazzino `history.duckdb` | circa 260 MB, ricostruito in poco meno di tre minuti |
| Cache scaricata (voci e file fissati) | non versionata; si rifà con `fetch` |
| File versionati in `data/history` | circa 9,6 MB (revisioni, elementi, tabelle controllate) |
| Memoria per una ricostruzione | circa 3 GB |
| Riproducibilità | due ricostruzioni complete confrontate tabella per tabella: uguali partite, gol, formazioni, persone, club e matrice; la lettura dei marcatori discordi non aveva un ordine (2 righe di differenza), corretta e riprovata sulle due copie |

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

## 23 dicembre 2026 (seguito): coppe di Spagna e Francia

**Fatto**
- **Lettori nuovi**: `romance_cups` (303 voci francesi e 189 spagnole di coppe e supercoppe, più 275 voci inglesi della Copa del Rey e della Coupe de France), `spanish` (riquadri spagnoli), `french_lineups` (formazioni scritte nelle voci francesi), lingua spagnola nelle voci di stagione dei club (127 voci).

| Competizione | Partite prima | Partite ora | Con tutti i marcatori prima | Ora |
|---|---|---|---|---|
| Coupe de France | 2.425 | 12.560 | 1.786 | 4.039 |
| Copa del Rey | 3.550 | 13.024 | 2.911 | 4.600 |
| Coupe de la Ligue | 804 | 969 | 677 | 852 |
| Ligue 1 | 8.842 | 8.842 | 7.547 | 7.715 |
| Liga | 27.694 | 27.694 | 13.464 | 13.515 |
| Division 1 | 21.666 | 21.666 | 6.030 | 6.077 |

- **Formazioni francesi**: le partite prima del 2012 con i due undici passano da 128 a 1.908, pubblicabili. Quasi tutte vengono dalle voci del Saint-Étienne (1938–2012): è la storia di un club, non del campionato.
- **Identità**: un cognome francese o spagnolo diventa una persona solo se in quella rosa e in quella stagione è uno solo (`Squads.short`); sullo stesso gol concorda con le altre fonti nel 97–98% dei casi. 78 persone divise tra Wikidata e Transfermarkt riunite (`by_bridge`).
- **Calcio femminile trovato e tolto**: due voci di stagione dell'OL Lyonnes erano nell'elenco inglese dal primo giro e davano 10 partite a competizioni maschili. Tolte le voci; ora la ricostruzione si ferma se una squadra femminile compare.
- **Doppioni tolti**: partite scritte al contrario senza giorno, mesi sbagliati, club con due elementi. Zero casi rimasti di risultato rovesciato raccontato da fonti separate.
- **Seconde squadre**: le riserve tedesche collegate alla voce del club contavano come prima squadra.

**Provato e non riuscito**
- Marcatori dei **campionati** di Spagna e Francia prima del 2008: le voci di stagione in spagnolo e francese aggiungono poche decine di partite. Le altre raccolte trovate non sono libere o bloccano la lettura automatica (BDFutbol), e non si aggirano.
- Vietare l'unione di due club solo perché una fonte li ha nella stessa edizione: il PSG ha due elementi e si divideva. La regola giusta è lo stesso giorno.

**Resta aperto**
- Copa del Rey e Coupe de France: molte partite dei primi turni non hanno giorno o marcatori, e il numero di partite attese non è ancora stabilito.
- Una ventina di club sono uniti al loro successore (Halifax Town, Badajoz, Dukla Praga, Union Solingen): elenco e scelta in `HISTORICAL_GAPS.md`.

**Prossimo passo**: coppe inglesi; Roma in lettura; partite attese delle coppe.

## 23 dicembre 2026 (direttiva «tutte le squadre»)

**Fatto**
- **Censimento**: 584 club negli elenchi delle massime divisioni (Italia 179, Inghilterra 65, Spagna 63, Germania 199, Francia 78), 10.302 partecipazioni, lette dove possibile due volte da voci diverse. Un club senza dati resta visibile con zero.
- **Identità**: 41 società distinte dalla loro erede, 10 con due elementi, 2 errori di fonte. 15.608 righe di partita restituite alla società che giocava quell'anno.
- **Matrici per club, equità, registro delle fonti, coda**: `HISTORICAL_CLUB_*.md/.csv`, `HISTORICAL_ACQUISITION_*`. La notorietà non entra nel calcolo; la coda tiene conto di quanto hanno reso le voci già lette.
- **Coppe**: ogni stagione di un club in una coppa nazionale deve finire con una sfida persa o con la coppa vinta (`cup_run`): 9.854 percorsi chiusi su 10.620. Per le coppe UEFA con gironi le partite attese vengono dal regolamento, preliminari a parte: 54 edizioni; in tutto 601 edizioni su 1.281 hanno un numero atteso.
- **Voci lette guidate dalla coda**: 1.969 nuove voci di stagione. I cinque Paesi e le coppe:

| Dato (partite) | Prima | Ora |
|---|---|---|
| Con tutti i marcatori | 245.661 | 246.712 |
| Con i due undici | 43.061 | 43.726 |
| Con l'arbitro | 166.513 | 172.991 |
| Con lo stadio | 189.338 | 197.610 |
| Con gli spettatori | 212.765 | 214.488 |

- **Roma**: 1.186 partite del sito integrate; la formazione arriva anche a 70 avversarie su 81.
- **Riproducibilità**: due ricostruzioni complete confrontate tabella per tabella; uguali, salvo dieci persone tolte in mezzo perché la voce collegata non era di un calciatore uomo. I pareggi fra grafie di un nome ora hanno un ordine fisso.
- **Parità automatica** (`parity`): ogni ricostruzione è confrontata, edizione per edizione e fonte per fonte, con l'ultima accettata (`data/history/warehouse_baseline.json.gz`). I cali di questo giro sono spiegati uno per uno in `parity_exceptions.csv`: doppioni riuniti e discordanze nuove tra fonti.

**Errori trovati e corretti**
- «Welsh League Cup» letta come Coppa di Lega inglese; il Sunderland escluso perché il nome contiene «under».
- Il punteggio dei rigori scritto come risultato da una fonte.
- Partite dei gironi segnate come preliminari (e viceversa): ora decide la data.
- Voci con il nome storico del club («Olympique Gymnaste Club de Nice», «Atlético Aviación») scaricate ma non attribuite.
- Club doppi senza identificatore («Real Madrid» di un elenco senza collegamenti): riuniti solo con nome intero e Paese uguali, mai con due partite nello stesso giorno.

**Resta aperto**
- 12 club senza nessuna partita (10 del campionato italiano prima del 1926, 2 tedeschi).
- Marcatori di First Division, Division 1 francese e Liga prima degli anni Duemila: nessuna fonte libera che copra molti club insieme trovata finora.
- 45 casi di partite prima della fondazione dichiarata e 8 dopo la cessazione, 13 club senza elemento, 102 abbinati per nome: `HISTORICAL_CLUB_IDENTITY_AUDIT.md`.
- Coppa Italia, FA Cup, League Cup e Coupe de France: numero di partite attese non stabilito.

**Prossimo passo**: la coda; Roma in lettura.

## 24 dicembre 2026: 11v11 e controllo della coda

- **11v11.com**: dominio autorizzato e provato. `robots.txt` risponde; la pagina iniziale dà 403 con una verifica anti-bot (Cloudflare). Non si aggira: condizioni d'uso e contenuto restano non letti.
- **La cima della coda era in gran parte finta**: 41 titoli elencati da Wikidata sono rimandi alla pagina del club, non voci di stagione (26 del Barcellona). Il comando `queue-check` li trova e la coda non li conta più; esclusa anche una stagione di una squadra femminile, mai letta.
- La voce catalana sul Leicester 1962/63 è stata aperta: solo totali dei giocatori, nessuna partita.
- **Conseguenza**: le voci di stagione ancora non lette aggiungono pochissimi marcatori (meno di 3 partite per pagina). Per i marcatori storici di Inghilterra, Francia e Spagna serve una fonte nuova.

**Prossimo passo**: finire la Roma; cercare fonti per molti club, a partire dalle voci di stagione dei campionati e dai giornali digitalizzati.

## 24 dicembre 2026: Roma completa, campionati regionali tedeschi

- **Roma**: letta tutta (3.996 pagine, due inesistenti). 3.152 tabellini abbinati a una partita già nota (prima 1.186): in 2.402 la formazione viene da qui, e arriva a 141 avversarie su 162. Partite con i due undici: 43.726 → 44.860. Solo verifica: non va nei giochi.
  - Le date spezzate dagli spazi della grafica («24 marzo 199 1») si leggono solo se il giorno della settimana scritto torna. Una data che non esiste non si corregge.
  - Le persone passano da 190.096 a 206.741: sono in gran parte cognomi di questa fonte non ancora ricondotti a un calciatore, non calciatori nuovi.
- **Un buco che le percentuali non mostravano**: prima del 1963 un club tedesco giocava ogni settimana in un campionato regionale (Gauligen, Oberligen), e il magazzino non ne aveva nessuna partita. Le percentuali della Germania riguardavano la Bundesliga. Ora il rapporto lo dice, con il totale da cercare: circa 112.800 partite secondo le classifiche.
- **Prime 6.800 partite** (`GER.REG`, lettore `german_leagues`) dai tabelloni della Wikipedia tedesca, già fissata per il censimento. Un tabellone entra solo se la classifica della stessa voce lo prova; dieci sono rimasti fuori.
- **Identità**: 62 voci tedesche riuniscono società diverse poi fuse (Kölner BC e Sülz 07 sotto 1. FC Köln). Due righe della stessa classifica sono due club: ora ognuna tiene la sua identità, anche nel censimento.
- **Corretto**: due partite di Coppa di Lega inglese in cui il club risultava avversario di sé stesso.
- **Parità**: 4.146.792 → 4.199.973 fatti, nessuna perdita.
- **Ricerca di fonti nuove** per i marcatori di Inghilterra, Francia e Spagna: tre ricerche, nessun archivio che non fosse già nel catalogo.

**Resta aperto**: circa 106.000 partite regionali tedesche; Oberligen 1948–1963 senza tabelloni in nessuna delle quattro lingue controllate.

## Limiti e costi misurati

| Voce | Misura |
|---|---|
| Magazzino `history.duckdb` | circa 330 MB, ricostruito in circa sei minuti |
| Cache scaricata (voci e file fissati) | non versionata; si rifà con `fetch` |
| File versionati in `data/history` | circa 16 MB (revisioni, elementi, tabelle controllate) |
| Memoria per una ricostruzione | circa 3 GB |
| Riproducibilità | due ricostruzioni complete confrontate tabella per tabella: uguali partite, gol, formazioni, persone, club e matrice; la lettura dei marcatori discordi non aveva un ordine (2 righe di differenza), corretta e riprovata sulle due copie |

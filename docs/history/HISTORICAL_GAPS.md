# Lacune: che cosa manca, perché, che cosa si è provato

Il conteggio per edizione e dominio è in `HISTORICAL_COVERAGE_MATRIX.csv`, il riepilogo in `HISTORICAL_COVERAGE.md`. Qui stanno le ragioni. **Nessuna lacuna è stata accettata come definitiva: decide il proprietario.**

## 1. Lacune grandi, in ordine di peso sui giochi

| Lacuna | Dove | Fonti esaminate | Causa | Che cosa la chiuderebbe |
|---|---|---|---|---|
| **Formazioni dei campionati prima del 2012** | tutti i Paesi; unica eccezione trovata, il Manchester United (solo la sua squadra, solo verifica) | Wikipedia it, en, fr, de, es (zero formazioni nei 79.159 riquadri italiani; circa 1.900 partite francesi, quasi tutte del Saint-Étienne, integrate), openfootball, footballcsv, archivi su GitHub | nessuna fonte libera raggiunta le contiene; esaminate anche le raccolte di dati accademiche (Zenodo, Figshare, Hugging Face; Dryad, Mendeley e Kaggle solo in parte) | asromaultras.org per la Roma dal 1927 (in lettura, solo verifica: per i giochi serve il permesso); siti ufficiali o archivi con permesso scritto; giornali digitalizzati; ENFA per l'Inghilterra (a pagamento) |
| **Marcatori di Liga e Division 1 prima del 2008** | Liga 13.592 partite su 20.785, Division 1 15.589 su 21.666 | articoli di stagione dei club in cinque lingue, spagnolo compreso | solo i club grandi hanno la stagione partita per partita; BDFutbol blocca la lettura automatica | il Barcellona è fatto (128 voci catalane; restano senza marcatori 1958–1975, 1986–1990, 1991–1999 e 2000–2015 in quella lingua); RSSSF solo come verifica |
| **Marcatori della First Division** | la maggior parte delle partite 1888–1992 | Elvidge, articoli dei club | gli articoli completi sono pochi prima del 1960 | altri articoli in inglese, archivi ufficiali |
| **Date di Liga e Division 1** | circa metà delle partite | griglie di Wikipedia (danno il risultato, non il giorno) | la griglia non ha date | calendari di openfootball dove esistono; articoli dei club |
| **Italia prima del 1929** | integrata: 5.318 partite di campionato dal 1897/98 al 1928/29, con tutti i marcatori in 4.049; 1.222 hanno solo il risultato e 47 un elenco incompleto | voci del campionato (calendari e griglie) e 959 voci di stagione dei club su it.wikipedia | i club minori non hanno la voce di stagione; tre edizioni non tornano con il totale dichiarato dalla voce e il loro numero atteso resta vuoto: 1912/13 (171 lette con le qualificazioni, 195 dichiarate), 1925/26 (389 contro 385), 1926/27 (210 come da formato, la voce dichiara 218); 8 partite fuori perché calendario e griglia si contraddicono | giornali digitalizzati, altri almanacchi con permesso |
| **Germania 1903–1963** | fase nazionale: 57 partite su 775 con marcatori prima del 1948. Campionati regionali: 6.800 risultati su circa 112.800 partite (Gauligen 23%, Oberligen 7%, prima del 1933 1%), nessun marcatore; nessuna voce ha il tabellone delle Oberligen dopo il 1948 | de, it, en, fr | i tabellini non sono pubblicati | nessuna fonte libera trovata: il DFB riserva i contenuti all'uso privato |
| **Coppa delle Fiere 1964–71, Coppa delle Coppe 1972–81** | marcatori | Wikipedia in sei lingue | riquadri senza marcatori in ogni lingua | articoli dei club; RSSSF li ha, ma solo per verifica |
| **Copa del Rey e Coupe de France** | marcatori in un terzo delle partite; giorno in 5.456 partite francesi su 12.560 | voci delle edizioni in inglese, francese e spagnolo, voci dei club | i primi turni hanno solo il risultato | archivi delle federazioni con permesso |
| **Coppa delle Fiere 1955–60** | marcatori di 12 partite su 42 | voci inglesi e francesi (la UEFA 1971/72 è completa) | riquadri senza marcatori | articoli dei club |
| **Intertoto 1961–1994** | tutto | en, it, de | solo classifiche dei gironi | da cercare |
| **Partite attese delle coppe** | coppe nazionali ed europee | – | il numero dipende dal regolamento di ogni edizione | tabella delle attese per edizione, dal regolamento |
| **Statistiche avanzate** | tutte | StatsBomb Open Data (poche competizioni, condizioni proprie) | non esistono dati liberi storici | restano `MISSING` |

### Club uniti al successore

Risolto per i casi noti: `data/history/club_spells.csv` restituisce ogni stagione alla società che giocava (Halifax Town, Accrington, Cesena, Toulouse, Nancy, Troyes, Lleida, Málaga, Badajoz, Burgos, Dukla Praga, Lipsia…), con il motivo di ogni riga. Nessuna partita è stata aggiunta o persa. I casi ancora da guardare sono in `HISTORICAL_CLUB_IDENTITY_CONFLICTS.csv` (stato `OPEN`).

## 2. Partite di campionato mancanti

Con le attese calcolate dal formato, mancano 94 partite: 90 dei playoff della Liga 1986/87 (tre gironi da sei), una della Liga 1979/80 e tre della Division 1. Nessuna edizione ne ha più delle attese.

## 3. Discordanze su giocatori

Nessun gol è stato aggiunto per far tornare un totale.

| Giocatore | Contati | Altri | Partita responsabile | Prove | Certezza |
|---|---|---|---|---|---|
| Amadei | 110 | 111 | Roma–Anconitana 3-0, 20/1/1946, gol dell'80' | le voci e il resoconto dell'epoca danno Krieziu; RSSSF, un tabellino moderno e asromaultras.org (48' e 80' Amadei, 86' Krieziu) danno Amadei | partita alta, autore medio-alta |
| Volk | 104 | 105 | Atalanta–Roma 1-3, 2/6/1929, gol del 31' o 36' | *Il Littoriale* e asromaultras.org (36' Volk) danno Volk, un altro giornale dell'epoca dà Fasanelli | partita alta; autore dubbio per natura |
| Volk | 104 | 106 | anche Roma–Modena 4-0, 8/2/1931, gol del 63' | due gol per il resoconto dell'epoca, tre per la voce del Modena e RSSSF | alta che siano due |
| Montella | 101 | 102 | forse Roma–Vitória Setúbal 7-0, 16/9/1999 | due pagine viste solo in un estratto di ricerca gli danno un secondo gol, quattro no | media |
| Giannini | 74 | 75 | Roma–Ilves Tampere 5-2 (6/11/1991), 1º minuto | la voce italiana dà un autogol di Mattila, quella inglese il gol a Giannini. Il 75 precedente veniva dalla scelta della voce inglese; ora vale l'elenco della voce italiana, con i minuti, e il gol è «conteso». Resta anche una partita aperta del 1988/89 | media: serve una cronaca dell'epoca; nessuna correzione a mano |
| Piola | 272 | 274 | non individuata | sei partite aperte con nove gol senza nome, più altre con marcatori discordi | da studiare |
| Nordahl | 224 | 225 | Milan–Como 1-1 (18/9/1949), Torino–Milan 1-4 (29/11/1953), Milan–Lazio 3-0 (26/12/1954), Genoa–Roma 4-2 (23/2/1958) | le voci delle due squadre si contraddicono: in due partite l'altra versione gli toglie un gol, in due glielo dà | partite alta; quali versioni siano giuste resta aperto |
| Del Piero | 289 | 290 | tra le candidate, la partita aperta | un gol senza marcatore certo in una partita con tre gol senza nome. Il totale precedente (291) contava due volte i due gol della Supercoppa UEFA 1996 | da studiare |
| Henry | 176 | 175 | probabile: Arsenal–Blackburn 7-1, 4/2/2012, settimo gol | tre fonti lo danno a Henry; il totale ufficiale più basso di uno fa pensare a un autogol assegnato dopo. Nessuna fonte letta lo conferma | bassa |
| Rooney (Manchester United) | 252 | 253 | Aston Villa–Manchester United 0-2, 5/1/2008 | la voce della stagione dà un gol a un altro, l'archivio dello United lo dà a Rooney e il suo totale fa 253 | alta |
| Giggs | 169 | 168 | United–Olympiakos 4-0 (1/10/2002), United–Charlton 2-0 (20/11/2004), Arsenal–United 2-4 (1/2/2005) | tre partite con un marcatore diverso tra Wikipedia e l'archivio dello United, il cui totale fa 168 | alta |
| Charlton (Manchester United) | 248 | 249 | tre partite aperte; due dei gol contati sono nella Coppa Anglo-Italiana 1973, che il totale ufficiale non comprende | quindi mancano tre gol, non uno: nell'archivio dello United ci sono tutti e fa 249 | alta |
| Gerd Müller | 364 | 365 | un gol del 1965/66: la tabella della voce ne dà 15, i tabellini 14 | fonti divise anche per 1972/73 e 1978/79 | partita da individuare |
| Messi | 466 | 474 | partite con risultato ma senza marcatori | sette partite aperte con undici gol senza nome | alta |
| Raúl | 170 | 228 | come sopra | 59 partite aperte con 139 gol senza nome | alta |
| Totti in nazionale | 8 | 9 | il nono gol non è in qualificazioni o fasi finali | le amichevoli sono fuori dal perimetro | medio-alta |

Tornano esatti: Totti 307, Pruzzo 138, Džeko 119, Manfredini 104, Balbo 87, Delvecchio 83, Da Costa 79, Cristiano Ronaldo 311 (Liga), Rooney 208 (Premier League), Klose 16 (Mondiali).

**Presenze di Totti**: 671 dalle tabelle contro 786. La differenza è spiegata: tre stagioni senza tabella nella voce (113 presenze) e tre Supercoppe non riportate (3), meno una presenza UEFA in più nel 2000/01.

## 4. Difetti delle fonti trovati e gestiti

- Voci con risultati copiati da un'altra stagione o segnaposto 0–0: tre punteggi diversi dalla griglia e la voce si scarta (71 voci).
- Date di un'altra stagione («10/3/1942» in una voce del 1945/46): una data fuori stagione vale «ignota».
- Campionato di seconda divisione intitolato «Bundesliga» o «Matches»: decide la griglia.
- Elementi Wikidata sbagliati o doppi per lo stesso club: `club_same.csv`, `club_names.csv`.
- Marcatori inglesi ancora senza identità: circa 23.500 gol di Elvidge. Wikidata non ha quell'uomo nella rosa del club, o ne ha due con lo stesso nome (Steve Davis al Burnley, Frank Lampard padre e figlio al West Ham): restano nomi.
- Collegamenti che portano a una donna o a un omonimo: `not_men.json`, controllo su `P21`.
- Transfermarkt etichetta la League Cup 2023/24 come 2022/23 (e l'inizio del 2024/25 come 2023/24): 153 partite. Le altre fonti decidono l'edizione. Nessuna domanda pubblicata cita questa coppa.
- La stessa partita sotto due edizioni o due coppe (Supercoppa UEFA 1996 giocata nel 1997, Supercoppa tedesca sotto «Coppa di Germania»): stessa coppia, stesso giorno e stesso risultato sono una partita sola, e la voce dell'edizione ne decide il nome (`reconcile.one_day`).
- FA Cup 1956/57, terzo turno: Elvidge scrive «Hereford United–Manchester United 3-4», l'archivio dello United «Hartlepools United». Restano due partite finché una terza fonte non decide.

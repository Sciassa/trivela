# PR 38: differenze dei contenuti approvati rispetto a `main`

Rapporto generato dal confronto fatto per fatto (`parity.content_report`) tra i pacchetti di `main` e quelli della PR, con le prove raccolte dalle voci di Wikipedia alle revisioni fissate in `data/static/intl_lineups.json` e dagli eventi Transfermarkt degli Europei (sostituzioni e gol, tabella `game_events`). I dati grezzi sono in `pr38-differenze.json`. Ogni perdita ha un'eccezione in `data/baseline/exceptions.json`, legata ai pacchetti di `main` (`base_packs_sha256`): unire la PR significa accettarle.

## Da approvare (una sola revisione)

Le cinque eccezioni della Maglia della revisione precedente (Trossard 2020, Veloso 2008, El Shaarawy 2024, Piatek 2024, Forsberg 2016) sono già accettate dal proprietario; per Forsberg il motivo ora è il ruolo della partita (LM), non quello della rosa. Restano da accettare, in blocco o voce per voce:

1. **L'Incrocio**: 202 associazioni «ha giocato un Europeo» di giocatori che agli Europei non sono mai scesi in campo (10 escono dall'universo perché era il loro unico criterio). Prove nella prima tabella.
2. **La Formazione**: 81 moduli degli Europei ricontati sui ruoli della partita di Wikipedia, con la stessa regola dei Mondiali. Prove nella seconda tabella.
3. **La Maglia**: 2 domande nuove rispetto alla revisione precedente (Kerkez 2024 e Alexander-Arnold 2024: nella partita erano centrocampisti, quindi il numero non è anomalo). Prove nella terza tabella.

Se una voce non viene accettata, la correzione non è ripristinare la vecchia fonte (licenza non verificabile), ma decidere una regola diversa del gioco.

## Perché cambiano

Gli Europei 2008–2024 venivano da bokamosho98 (dati UEFA, licenza non dichiarata) e ora dalla Wikipedia in inglese (CC BY-SA 4.0). Due differenze della vecchia fonte spiegano quasi tutto:

1. **Formazioni**: bokamosho98 elencava tutti i 23 convocati di ogni partita, distinguendo solo i titolari; chi restava in panchina e chi entrava erano indistinguibili, e il codice li contava tutti come «in campo». Wikipedia elenca i titolari e i sostituti entrati (`{{subon}}`), come il database dei Mondiali (Fjelstul).
2. **Ruoli**: bokamosho98 dava i ruoli UEFA della partita; ora sono i ruoli della riga di quella partita nella voce di Wikipedia (CB, RWB, LM, LW…), con la stessa tabella di conversione dei Mondiali. I ruoli per partita restano la semantica di `main` e dei Mondiali; nessuna delle due fonti riproduce esattamente i ruoli UEFA.

**Controllo indipendente delle sostituzioni**: in 214 partite su 215 il numero di sostituti entrati per Wikipedia è uguale al numero di sostituzioni di Transfermarkt; nell'ultima (Inghilterra-Danimarca 2021) Transfermarkt ha una sostituzione senza giocatore entrante. Nessun sostituto di Wikipedia manca a Transfermarkt. I soli giocatori di Transfermarkt entrati senza collegamento nei dati sono quattro omonimie o traslitterazioni (gemelli Berezutski, Seleznyov, Burak Yılmaz, Miranchuk): non avevano il criterio nemmeno su `main` (punto P2 del rapporto finale).

## L'Incrocio: «Ha giocato un Europeo (2008–2024)» (202 associazioni tolte)

Il criterio (`flag:euro_play`, etichetta «IN CAMPO · EUROPEI 2008–24», SPEC §4.18 «ha giocato un Mondiale o un Europeo») vuol dire essere sceso in campo. Per ognuno dei giocatori qui sotto: la vecchia fonte lo elencava fuori dagli undici; per Wikipedia, in ogni partita, non è titolare né entrato; Transfermarkt non registra sue sostituzioni né gol agli Europei. 10 di loro avevano solo questo criterio ed escono dall'universo; gli altri restano con i criteri che hanno.

| id | giocatore | Europei | partite elencate | Wikipedia | esce dall'universo |
|---|---|---|---|---|---|
| `tm:p:106270` | Florian Kainz | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:107775` | Frederik Rönnow | 2020, 2024 | 10 | convocato, non in distinta 10 | no |
| `tm:p:110864` | Sam Johnstone | 2020 | 2 | convocato, non in distinta 2 | no |
| `tm:p:112822` | Karl-Johan Johnsson | 2020 | 4 | convocato, non in distinta 4 | no |
| `tm:p:120211` | Maksym Koval | 2012 | 3 | convocato, non in distinta 3 | sì |
| `tm:p:120629` | Alphonse Areola | 2024 | 6 | convocato, non in distinta 6 | no |
| `tm:p:121254` | Adam Davies | 2020 | 4 | convocato, non in distinta 4 | no |
| `tm:p:12125` | Stephen Kelly | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:123021` | François Moubandje | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:124884` | Marco Bizot | 2020 | 4 | convocato, non in distinta 4 | no |
| `tm:p:125314` | Pontus Jansson | 2016, 2020 | 7 | convocato, non in distinta 7 | no |
| `tm:p:125714` | Mark Flekken | 2024 | 6 | convocato, non in distinta 6 | no |
| `tm:p:127202` | Matz Sels | 2020, 2024 | 9 | convocato, non in distinta 9 | no |
| `tm:p:12864` | Jaroslav Drobny | 2012 | 4 | convocato, non in distinta 4 | no |
| `tm:p:128931` | Giannis Fetfatzidis | 2012 | 4 | convocato, non in distinta 4 | no |
| `tm:p:129085` | Jores Okore | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:130353` | Hördur Magnússon | 2016 | 5 | convocato, non in distinta 5 | no |
| `tm:p:131758` | Jesse Joronen | 2020 | 3 | convocato, non in distinta 3 | no |
| `tm:p:14178` | David Vaughan | 2016 | 6 | convocato, non in distinta 6 | no |
| `tm:p:146714` | Tomas Koubek | 2016, 2020 | 7 | convocato, non in distinta 7 | no |
| `tm:p:146854` | Wissam Ben Yedder | 2020 | 3 | convocato, non in distinta 3 | no |
| `tm:p:147051` | Yvon Mvogo | 2020, 2024 | 10 | convocato, non in distinta 10 | no |
| `tm:p:1474` | Tim Wiese | 2012 | 5 | convocato, non in distinta 5 | no |
| `tm:p:148153` | Lewis Dunk | 2024 | 7 | convocato, non in distinta 7 | no |
| `tm:p:15052` | Thomas Kahlenberg | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:15164` | Keiren Westwood | 2012, 2016 | 7 | convocato, non in distinta 7 | no |
| `tm:p:156990` | Marco Friedl | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:157509` | Kurt Zouma | 2020 | 3 | convocato, non in distinta 3 | no |
| `tm:p:158623` | Cyrus Christie | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:158810` | Oscar Hiljemark | 2016 | 3 | convocato, non in distinta 3 | no |
| `tm:p:160222` | Uros Spajic | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:160482` | Ivica Ivusic | 2024 | 3 | convocato, non in distinta 2; in panchina, non entrato 1 | no |
| `tm:p:16498` | Ramazan Özcan | 2016 | 1 | convocato, non in distinta 1 | no |
| `tm:p:16810` | Marco Amelia | 2008 | 4 | convocato, non in distinta 4 | no |
| `tm:p:16833` | Ciprian Marica | 2008 | 3 | convocato, non in distinta 3 | no |
| `tm:p:16868` | Alessandro Gamberini | 2008 | 4 | convocato, non in distinta 4 | no |
| `tm:p:1726` | Heiko Westermann | 2008 | 5 | convocato, non in distinta 5 | no |
| `tm:p:175639` | Jonathan Clauss | 2024 | 6 | convocato, non in distinta 6 | no |
| `tm:p:1784` | René Adler | 2008 | 5 | convocato, non in distinta 5 | no |
| `tm:p:179806` | Miha Blazic | 2024 | 4 | convocato, non in distinta 4 | sì |
| `tm:p:182932` | Davy Klaassen | 2020 | 4 | convocato, non in distinta 4 | no |
| `tm:p:186901` | Marek Rodák | 2020, 2024 | 7 | convocato, non in distinta 7 | no |
| `tm:p:187147` | Hjörtur Hermannsson | 2016 | 5 | convocato, non in distinta 5 | sì |
| `tm:p:190280` | Patrik Carlgren | 2016 | 3 | convocato, non in distinta 3 | no |
| `tm:p:19083` | Mikael Antonsson | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:191056` | Brice Samba | 2024 | 6 | convocato, non in distinta 6 | no |
| `tm:p:191217` | Héctor Bellerín | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:196792` | Julian Weigl | 2016 | 6 | convocato, non in distinta 6 | no |
| `tm:p:205849` | Gjoko Zajkov | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:207302` | Sergio Rico | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:207742` | Tom Lockyer | 2020 | 4 | convocato, non in distinta 4 | sì |
| `tm:p:208167` | Dawid Kownacki | 2020 | 2 | convocato, non in distinta 2 | no |
| `tm:p:208772` | Liam Kelly | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:210363` | Mariusz Stępiński | 2016 | 5 | convocato, non in distinta 5 | no |
| `tm:p:21227` | Zdenek Pospech | 2008 | 2 | convocato, non in distinta 2 | no |
| `tm:p:212862` | Álex Remiro | 2024 | 7 | convocato, non in distinta 7 | no |
| `tm:p:21327` | Ron-Robert Zieler | 2012 | 5 | convocato, non in distinta 5 | no |
| `tm:p:215599` | Lukas Klostermann | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:22149` | Jean-François Gillet | 2016 | 5 | convocato, non in distinta 5 | no |
| `tm:p:222805` | Srdjan Babic | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:22318` | Federico Marchetti | 2016 | 5 | convocato, non in distinta 5 | no |
| `tm:p:22491` | Anders Lindegaard | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:225122` | Gonçalo Guedes | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:22628` | Benoît Costil | 2016 | 7 | convocato, non in distinta 7 | no |
| `tm:p:234811` | Rui Silva | 2020 | 4 | convocato, non in distinta 4 | no |
| `tm:p:236400` | Léo Dubois | 2020 | 2 | convocato, non in distinta 2 | no |
| `tm:p:23914` | Lassana Diarra | 2008 | 3 | convocato, non in distinta 3 | no |
| `tm:p:23951` | Steve Mandanda | 2008, 2012, 2016, 2020 | 18 | convocato, non in distinta 18 | no |
| `tm:p:240414` | Alex Meret | 2020, 2024 | 11 | convocato, non in distinta 11 | no |
| `tm:p:242078` | Ales Mateju | 2020 | 2 | convocato, non in distinta 2 | no |
| `tm:p:24284` | Alexandros Tzorvas | 2008, 2012 | 7 | convocato, non in distinta 7 | no |
| `tm:p:246291` | Diego Llorente | 2020 | 5 | convocato, non in distinta 5 | no |
| `tm:p:24636` | Paul McShane | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:247555` | Edimilson Fernandes | 2020 | 2 | convocato, non in distinta 2 | no |
| `tm:p:247915` | Jonas Omlin | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:249994` | José Sá | 2024 | 5 | convocato, non in distinta 5 | no |
| `tm:p:251106` | Enes Ünal | 2020 | 2 | convocato, non in distinta 2 | no |
| `tm:p:252345` | Ken Sema | 2020 | 4 | convocato, non in distinta 4 | no |
| `tm:p:256178` | Joe Gomez | 2024 | 7 | convocato, non in distinta 7 | no |
| `tm:p:257474` | Vanja Milinković-Savić | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:257814` | Gregor Kobel | 2020, 2024 | 9 | convocato, non in distinta 9 | no |
| `tm:p:258608` | Elhan Kastrati | 2024 | 3 | convocato, non in distinta 3 | sì |
| `tm:p:258919` | Dean Henderson | 2020, 2024 | 8 | convocato, non in distinta 8 | no |
| `tm:p:2623` | Piotr Trochowski | 2008 | 5 | convocato, non in distinta 5 | no |
| `tm:p:26276` | Michel Vorm | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:268429` | Sandi Lovrić | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:270393` | Robert Skov | 2020 | 5 | convocato, non in distinta 5 | no |
| `tm:p:273152` | Nemanja Maksimovic | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:274694` | Ionuț Nedelcearu | 2024 | 4 | convocato, non in distinta 4 | sì |
| `tm:p:277384` | Martin Valjent | 2020 | 2 | convocato, non in distinta 2 | no |
| `tm:p:278332` | Florian Neuhaus | 2020 | 4 | convocato, non in distinta 4 | no |
| `tm:p:28335` | Christophe Jallet | 2016 | 7 | convocato, non in distinta 7 | no |
| `tm:p:2857` | Eldin Jakupovic | 2008 | 3 | convocato, non in distinta 3 | no |
| `tm:p:286047` | Guglielmo Vicario | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:291417` | Ferland Mendy | 2024 | 6 | convocato, non in distinta 6 | no |
| `tm:p:298583` | Eray Cömert | 2020 | 4 | convocato, non in distinta 4 | no |
| `tm:p:308552` | Jordan Larsson | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:313094` | Jordan Lotomba | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:315121` | Justin Bijlow | 2024 | 6 | convocato, non in distinta 6 | no |
| `tm:p:31514` | Markus Suttner | 2016 | 1 | convocato, non in distinta 1 | no |
| `tm:p:316125` | Ben Chilwell | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:322655` | Flavius Daniliuc | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:328784` | Robin Koch | 2020, 2024 | 9 | convocato, non in distinta 9 | no |
| `tm:p:33027` | Tim Krul | 2012, 2020 | 7 | convocato, non in distinta 7 | no |
| `tm:p:33195` | Jan Mucha | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:335721` | Ben White | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:342389` | Anders Dreyer | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:34285` | Stelios Malezas | 2012 | 4 | convocato, non in distinta 4 | sì |
| `tm:p:34542` | Marek Suchy | 2012, 2016 | 6 | convocato, non in distinta 6 | no |
| `tm:p:345458` | Sebastian Walukiewicz | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:34553` | Ivan Vargic | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:346890` | Noah Okafor | 2024 | 5 | convocato, non in distinta 5 | no |
| `tm:p:35208` | Marcel Schmelzer | 2012 | 5 | convocato, non in distinta 5 | no |
| `tm:p:35242` | Beto | 2012 | 5 | convocato, non in distinta 5 | no |
| `tm:p:35564` | Fernando Llorente | 2012 | 6 | convocato, non in distinta 6 | no |
| `tm:p:357003` | Martin Erlić | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:357119` | Ibrahima Konaté | 2024 | 6 | convocato, non in distinta 6 | no |
| `tm:p:357796` | Domagoj Bradarić | 2020 | 3 | convocato, non in distinta 3 | no |
| `tm:p:357992` | Raoul Bellanova | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:360518` | Teun Koopmeiners | 2020 | 2 | convocato, non in distinta 2 | no |
| `tm:p:361260` | Ozan Kabak | 2020 | 3 | convocato, non in distinta 3 | no |
| `tm:p:365877` | Matthew Smith | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:369684` | Rasmus Nissen Kristensen | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:371371` | Marash Kumbulla | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:373876` | Robert Ivanov | 2020 | 3 | convocato, non in distinta 3 | sì |
| `tm:p:382478` | Cédric Zesiger | 2024 | 5 | convocato, non in distinta 5 | no |
| `tm:p:386446` | Alessandro Buongiorno | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:391766` | Marco Grüll | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:395928` | Marco Pašalić | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:400536` | Mads Hermansen | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:403151` | Robert Sánchez | 2020 | 6 | convocato, non in distinta 6 | no |
| `tm:p:40687` | Mathieu Valbuena | 2012 | 4 | convocato, non in distinta 4 | no |
| `tm:p:42413` | Darron Gibson | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:427568` | Aaron Ramsdale | 2020, 2024 | 8 | convocato, non in distinta 8 | no |
| `tm:p:429915` | Maxim De Cuyper | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:435228` | Ardian Ismajli | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:44227` | Ivan Kelava | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:44420` | Stefan Radu | 2008 | 3 | convocato, non in distinta 3 | no |
| `tm:p:45672` | Kevin Trapp | 2020 | 4 | convocato, non in distinta 4 | no |
| `tm:p:46405` | Lovre Kalinic | 2016, 2020 | 8 | convocato, non in distinta 8 | no |
| `tm:p:465555` | Djordje Petrovic | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:465955` | Marcin Bulka | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:47659` | Costel Pantilimon | 2016 | 3 | convocato, non in distinta 3 | no |
| `tm:p:4793` | Steve von Bergen | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:485585` | Ian Maatsen | 2024 | 5 | convocato, non in distinta 5 | no |
| `tm:p:486604` | Vitezslav Jaros | 2024 | 3 | in panchina, non entrato 1; convocato, non in distinta 2 | no |
| `tm:p:48870` | Jonas Lössl | 2020 | 6 | convocato, non in distinta 6 | no |
| `tm:p:496659` | Ben Cabango | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:50219` | Simon Mignolet | 2016, 2020 | 9 | convocato, non in distinta 9 | no |
| `tm:p:503881` | Aster Vranckx | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:509022` | Federico Gatti | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:51977` | Pavao Pervan | 2020 | 4 | convocato, non in distinta 4 | no |
| `tm:p:52469` | Mikel San José | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:525438` | Horațiu Moldovan | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:5293` | Sébastien Squillaci | 2008 | 3 | convocato, non in distinta 3 | no |
| `tm:p:5308` | Cédric Carrasso | 2012 | 4 | convocato, non in distinta 4 | no |
| `tm:p:540056` | Giorgi Gocholeishvili | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:543164` | Rhys Norrington-Davies | 2020 | 3 | convocato, non in distinta 3 | no |
| `tm:p:543727` | Botond Balogh | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:543736` | Krisztofer Horváth | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:544149` | David Zima | 2020, 2024 | 6 | convocato, non in distinta 6 | no |
| `tm:p:55089` | Oliver Baumann | 2024 | 5 | convocato, non in distinta 5 | no |
| `tm:p:55247` | Ádám Bogdán | 2020 | 3 | convocato, non in distinta 3 | no |
| `tm:p:56354` | Andreas Bjelland | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:56818` | Morgan Schneiderlin | 2016 | 7 | convocato, non in distinta 7 | no |
| `tm:p:5825` | Marco Borriello | 2008 | 4 | convocato, non in distinta 4 | no |
| `tm:p:5854` | Sébastien Frey | 2008 | 3 | convocato, non in distinta 3 | no |
| `tm:p:5880` | Morgan De Sanctis | 2008, 2012 | 10 | convocato, non in distinta 10 | no |
| `tm:p:59027` | Roman Bürki | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:59082` | Heinz Lindner | 2016, 2024 | 5 | convocato, non in distinta 5 | no |
| `tm:p:59238` | Marwin Hitz | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:59248` | Miguel Lopes | 2012 | 5 | convocato, non in distinta 5 | no |
| `tm:p:60561` | Anthony Lopes | 2016, 2020 | 11 | convocato, non in distinta 11 | no |
| `tm:p:608172` | Ardon Jashari | 2024 | 5 | convocato, non in distinta 5 | no |
| `tm:p:610190` | Nediljko Labrovic | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:652054` | Martin Vitík | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:672803` | Bertuğ Yıldırım | 2024 | 5 | in panchina, non entrato (data di nascita 2002-01-12 su Wikipedia, 2002-07-12 nella vecchia fonte) 1; convocato, non in distinta 4 | no |
| `tm:p:68183` | David Meyler | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:68864` | Kevin Strootman | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:72462` | Luciano Narsingh | 2012 | 3 | convocato, non in distinta 3 | no |
| `tm:p:72476` | Bernd Leno | 2016, 2020 | 10 | convocato, non in distinta 10 | no |
| `tm:p:728679` | Tomas Rigo | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:73090` | Vid Belec | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:744149` | Adam Wharton | 2024 | 7 | convocato, non in distinta 7 | no |
| `tm:p:74857` | Marc-André ter Stegen | 2016, 2024 | 11 | convocato, non in distinta 11 | no |
| `tm:p:7563` | Andrés Palop | 2008 | 6 | convocato, non in distinta 6 | no |
| `tm:p:75890` | Kristoffer Nordfeldt | 2020 | 4 | convocato, non in distinta 4 | no |
| `tm:p:7589` | Víctor Valdés | 2012 | 6 | convocato, non in distinta 6 | no |
| `tm:p:77259` | Anders Christiansen | 2020 | 1 | convocato, non in distinta 1 | no |
| `tm:p:77757` | Thomas Kaminski | 2020, 2024 | 5 | convocato, non in distinta 5 | no |
| `tm:p:801426` | Tommy Conway | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:810092` | Warren Zaïre-Emery | 2024 | 6 | convocato, non in distinta 6 | no |
| `tm:p:81512` | Christian Kabasele | 2016 | 5 | convocato, non in distinta 5 | no |
| `tm:p:846254` | Petar Ratkov | 2024 | 3 | convocato, non in distinta 3 | no |
| `tm:p:91931` | Denys Boyko | 2016 | 3 | convocato, non in distinta 3 | sì |
| `tm:p:926694` | Arthur Vermeeren | 2024 | 4 | convocato, non in distinta 4 | no |
| `tm:p:93707` | Christian Günter | 2020 | 2 | convocato, non in distinta 2 | no |
| `tm:p:96630` | Ante Coric | 2016 | 4 | convocato, non in distinta 4 | no |
| `tm:p:96754` | Fabio Borini | 2012 | 6 | convocato, non in distinta 6 | no |
| `tm:p:9819` | Ricardo Costa | 2012 | 5 | convocato, non in distinta 5 | no |
| `tm:p:99863` | Pylyp Budkivskyi | 2016 | 3 | convocato, non in distinta 3 | sì |
| `tm:p:99922` | Marc Bartra | 2016 | 4 | convocato, non in distinta 4 | no |

**Associazioni nuove** (52): 48 «ha giocato un Europeo» (partite che bokamosho98 non aveva o giocatori che non collegava) e 4 «ha giocato un Mondiale» (giocatori di Fjelstul ora collegati a Transfermarkt, confermati dagli eventi Transfermarkt della stessa partita). Entra nell'universo Anele Ngcongca (Mondiale 2010).

## La Formazione: moduli degli Europei (81 lati)

Il modulo è contato dai ruoli dei titolari (difensori-centrocampisti-attaccanti). Cambia perché cambiano i ruoli (punto 2). I giocatori da trovare, le squadre e il risultato non cambiano.

È la stessa regola, sulla stessa specie di dato, dei Mondiali già pubblicati su `main` (Fjelstul: il ruolo della riga di ogni partita). Sui 640 lati dei Mondiali: 4-3-3 325, 4-4-2 153, 4-2-4 18, 3-3-4 9. Gli Europei ora si comportano allo stesso modo: un esterno che Wikipedia segna RW/LW conta come attaccante, quindi alcuni moduli sono insoliti (3-3-4, 4-2-4, 3-6-1). Sono state valutate due alternative: il ruolo della rosa del torneo (GK/DF/MF/FW), che però non è il ruolo della partita e cambierebbe la semantica di `main`; e la vecchia fonte, che non è utilizzabile. Il conteggio dei moduli dalle sigle di Wikipedia è un limite comune a Mondiali ed Europei, da affrontare con una fonte dei moduli o con una regola del gioco (P2).

| domanda | partita | squadra | prima | ora | ruoli di Wikipedia (revisione) |
|---|---|---|---|---|---|
| `0129eac28995` | Belgio-Portogallo 1-0 (Europeo 2020, ottavi di finale) | Portogallo | 4-4-2 | 4-3-3 | Rui Patrício GK, Diogo Dalot RB, Rúben Dias CB, Pepe CB, Raphaël Guerreiro LB, João Moutinho CM, João Palhinha CM, Renato Sanches CM, Bernardo Silva RW, Diogo Jota LW, Cristiano Ronaldo CF (1377824622) |
| `0129eac28995` | Belgio-Portogallo 1-0 (Europeo 2020, ottavi di finale) | Belgio | 4-4-2 | 3-4-3 | Thibaut Courtois GK, Toby Alderweireld CB, Jan Vertonghen CB, Thomas Vermaelen CB, Thomas Meunier RM, Youri Tielemans CM, Axel Witsel CM, Thorgan Hazard LM, Kevin De Bruyne RW, Eden Hazard LW, Romelu Lukaku CF (1377824622) |
| `043fe038bd64` | Portogallo-Francia 1-0 (Europeo 2016, finale) | Portogallo | 4-4-2 | 4-2-4 | Rui Patrício GK, Cédric Soares RB, Pepe CB, José Fonte CB, Raphaël Guerreiro LB, William Carvalho DM, Renato Sanches RW, Adrien Silva AM, João Mário LW, Nani CF, Cristiano Ronaldo CF (1383845037) |
| `043fe038bd64` | Portogallo-Francia 1-0 (Europeo 2016, finale) | Francia | 4-3-3 | 4-4-2 | Hugo Lloris GK, Bacary Sagna RB, Samuel Umtiti CB, Laurent Koscielny CB, Patrice Evra LB, Paul Pogba CM, Blaise Matuidi CM, Moussa Sissoko RW, Antoine Griezmann AM, Dimitri Payet LW, Olivier Giroud CF (1377824651) |
| `0e7692095b7c` | Spagna-Francia 2-0 (Europeo 2012, quarti di finale) | Spagna | 4-5-1 | 4-3-3 | Iker Casillas GK, Álvaro Arbeloa RB, Gerard Piqué CB, Sergio Ramos CB, Jordi Alba LB, Xavi RM, Sergio Busquets CM, Xabi Alonso LM, David Silva RF, Cesc Fàbregas CF, Andrés Iniesta LF (1364235460) |
| `0e7692095b7c` | Spagna-Francia 2-0 (Europeo 2012, quarti di finale) | Francia | 5-4-1 | 4-3-3 | Hugo Lloris GK, Anthony Réveillère RB, Adil Rami CB, Laurent Koscielny CB, Gaël Clichy LB, Yann M'Vila DM, Yohan Cabaye CM, Florent Malouda CM, Mathieu Debuchy RW, Franck Ribéry LW, Karim Benzema CF (1346478946) |
| `0e9468d81b2e` | Paesi Bassi-Turchia 2-1 (Europeo 2024, quarti di finale) | Paesi Bassi | 4-2-4 | 4-3-3 | Bart Verbruggen GK, Denzel Dumfries RB, Stefan de Vrij CB, Virgil van Dijk CB, Nathan Aké LB, Jerdy Schouten CM, Xavi Simons CM, Tijjani Reijnders CM, Steven Bergwijn RF, Memphis Depay CF, Cody Gakpo LF (1377824680) |
| `0e9468d81b2e` | Paesi Bassi-Turchia 2-1 (Europeo 2024, quarti di finale) | Turchia | 4-4-2 | 5-4-1 | Mert Günok GK, Kaan Ayhan CB, Samet Akaydin CB, Abdülkerim Bardakcı CB, Mert Müldür RWB, Ferdi Kadıoğlu LWB, Barış Alper Yılmaz RM, Salih Özcan CM, Hakan Çalhanoğlu CM, Kenan Yıldız LM, Arda Güler CF (1377824680) |
| `14aff2603bb5` | Belgio-Italia 1-2 (Europeo 2020, quarti di finale) | Belgio | 4-4-2 | 3-6-1 | Thibaut Courtois GK, Toby Alderweireld CB, Thomas Vermaelen CB, Jan Vertonghen CB, Thomas Meunier RM, Axel Witsel CM, Youri Tielemans CM, Thorgan Hazard LM, Kevin De Bruyne AM, Jérémy Doku AM, Romelu Lukaku CF (1377824622) |
| `1525f4913ed2` | Portogallo-Francia 1-0 (Europeo 2016, finale) | Portogallo | 4-4-2 | 4-2-4 | Rui Patrício GK, Cédric Soares RB, Pepe CB, José Fonte CB, Raphaël Guerreiro LB, William Carvalho DM, Renato Sanches RW, Adrien Silva AM, João Mário LW, Nani CF, Cristiano Ronaldo CF (1383845037) |
| `1525f4913ed2` | Portogallo-Francia 1-0 (Europeo 2016, finale) | Francia | 4-3-3 | 4-4-2 | Hugo Lloris GK, Bacary Sagna RB, Samuel Umtiti CB, Laurent Koscielny CB, Patrice Evra LB, Paul Pogba CM, Blaise Matuidi CM, Moussa Sissoko RW, Antoine Griezmann AM, Dimitri Payet LW, Olivier Giroud CF (1377824651) |
| `199fe7df55c3` | Croazia-Spagna 3-5 (Europeo 2020, ottavi di finale) | Croazia | 4-4-2 | 4-3-3 | Dominik Livaković GK, Josip Juranović RB, Domagoj Vida CB, Duje Ćaleta-Car CB, Joško Gvardiol LB, Marcelo Brozović DM, Luka Modrić CM, Mateo Kovačić CM, Nikola Vlašić RW, Ante Rebić LW, Bruno Petković CF (1377824622) |
| `1b5099dbc45d` | Inghilterra-Slovacchia 2-1 (Europeo 2024, ottavi di finale) | Inghilterra | 4-4-2 | 4-3-3 | Jordan Pickford GK, Kyle Walker RB, John Stones CB, Marc Guéhi CB, Kieran Trippier LB, Kobbie Mainoo CM, Declan Rice CM, Bukayo Saka RW, Jude Bellingham AM, Phil Foden LW, Harry Kane CF (1377824680) |
| `1b5099dbc45d` | Inghilterra-Slovacchia 2-1 (Europeo 2024, ottavi di finale) | Slovacchia | 4-4-2 | 4-3-3 | Martin Dúbravka GK, Peter Pekarík RB, Denis Vavro CB, Milan Škriniar CB, Dávid Hancko LB, Juraj Kucka CM, Stanislav Lobotka CM, Ondrej Duda CM, Ivan Schranz RF, David Strelec CF, Lukáš Haraslín LF (1359465480) |
| `1c1ac2378517` | Svizzera-Italia 2-0 (Europeo 2024, ottavi di finale) | Svizzera | 3-5-2 | 3-4-3 | Yann Sommer GK, Fabian Schär CB, Manuel Akanji CB, Ricardo Rodriguez CB, Michel Aebischer RM, Remo Freuler CM, Granit Xhaka CM, Fabian Rieder LM, Rubén Vargas RF, Breel Embolo CF, Dan Ndoye LF (1377824680) |
| `1f513dcda248` | Germania-Italia 1-1 (Germania ai rigori) (Europeo 2016, quarti di finale) | Germania | 5-3-2 | 4-4-2 | Manuel Neuer GK, Benedikt Höwedes RB, Jérôme Boateng CB, Mats Hummels CB, Jonas Hector LB, Joshua Kimmich RM, Sami Khedira CM, Toni Kroos CM, Mesut Özil LM, Thomas Müller CF, Mario Gómez CF (1377824651) |
| `1f513dcda248` | Germania-Italia 1-1 (Germania ai rigori) (Europeo 2016, quarti di finale) | Italia | 5-3-2 | 3-3-4 | Gianluigi Buffon GK, Andrea Barzagli CB, Leonardo Bonucci CB, Giorgio Chiellini CB, Marco Parolo DM, Stefano Sturaro CM, Emanuele Giaccherini CM, Alessandro Florenzi RW, Mattia De Sciglio LW, Graziano Pellè CF, Éder CF (1377824651) |
| `25d7f987b678` | Inghilterra-Svizzera 1-1 (Inghilterra ai rigori) (Europeo 2024, quarti di finale) | Inghilterra | 4-4-2 | 5-4-1 | Jordan Pickford GK, Kyle Walker CB, John Stones CB, Ezri Konsa CB, Kieran Trippier RWB, Bukayo Saka LWB, Kobbie Mainoo CM, Declan Rice CM, Jude Bellingham AM, Phil Foden AM, Harry Kane CF (1377824680) |
| `25d7f987b678` | Inghilterra-Svizzera 1-1 (Inghilterra ai rigori) (Europeo 2024, quarti di finale) | Svizzera | 3-5-2 | 3-4-3 | Yann Sommer GK, Fabian Schär CB, Manuel Akanji CB, Ricardo Rodriguez CB, Michel Aebischer RM, Remo Freuler CM, Granit Xhaka CM, Fabian Rieder LM, Rubén Vargas RF, Breel Embolo CF, Dan Ndoye LF (1377824680) |
| `3ad08f618175` | Germania-Francia 0-2 (Europeo 2016, semifinale) | Germania | 5-3-2 | 4-3-3 | Manuel Neuer GK, Joshua Kimmich RB, Jérôme Boateng CB, Benedikt Höwedes CB, Jonas Hector LB, Emre Can CM, Bastian Schweinsteiger CM, Mesut Özil RW, Toni Kroos AM, Julian Draxler LW, Thomas Müller CF (1377824651) |
| `3b260147d9f4` | Spagna-Italia 0-0 (Spagna ai rigori) (Europeo 2008, quarti di finale) | Spagna | 4-3-3 | 4-4-2 | Iker Casillas GK, Sergio Ramos RB, Carles Puyol CB, Carlos Marchena CB, Joan Capdevila LB, David Silva RM, Marcos Senna CM, Xavi CM, Andrés Iniesta LM, David Villa CF, Fernando Torres CF (1346476839) |
| `3de3790379d7` | Croazia-Spagna 3-5 (Europeo 2020, ottavi di finale) | Croazia | 4-4-2 | 4-3-3 | Dominik Livaković GK, Josip Juranović RB, Domagoj Vida CB, Duje Ćaleta-Car CB, Joško Gvardiol LB, Marcelo Brozović DM, Luka Modrić CM, Mateo Kovačić CM, Nikola Vlašić RW, Ante Rebić LW, Bruno Petković CF (1377824622) |
| `4c227ff1cf47` | Portogallo-Spagna 0-0 (Spagna ai rigori) (Europeo 2012, semifinale) | Spagna | 4-4-2 | 4-3-3 | Iker Casillas GK, Álvaro Arbeloa RB, Gerard Piqué CB, Sergio Ramos CB, Jordi Alba LB, Xavi CM, Sergio Busquets CM, Xabi Alonso CM, David Silva RF, Álvaro Negredo CF, Andrés Iniesta LF (1346478946) |
| `4ce0f1bb5005` | Francia-Belgio 1-0 (Europeo 2024, ottavi di finale) | Francia | 4-3-3 | 4-4-2 | Mike Maignan GK, Jules Koundé RB, Dayot Upamecano CB, William Saliba CB, Théo Hernandez LB, N'Golo Kanté CM, Aurélien Tchouaméni CM, Adrien Rabiot CM, Antoine Griezmann AM, Marcus Thuram CF, Kylian Mbappé CF (1377824680) |
| `4ce0f1bb5005` | Francia-Belgio 1-0 (Europeo 2024, ottavi di finale) | Belgio | 4-2-4 | 4-3-3 | Koen Casteels GK, Timothy Castagne RB, Wout Faes CB, Jan Vertonghen CB, Arthur Theate LB, Kevin De Bruyne CM, Amadou Onana CM, Yannick Carrasco CM, Loïs Openda RF, Romelu Lukaku CF, Jérémy Doku LF (1377824680) |
| `4dcd598ecb08` | Belgio-Portogallo 1-0 (Europeo 2020, ottavi di finale) | Portogallo | 4-4-2 | 4-3-3 | Rui Patrício GK, Diogo Dalot RB, Rúben Dias CB, Pepe CB, Raphaël Guerreiro LB, João Moutinho CM, João Palhinha CM, Renato Sanches CM, Bernardo Silva RW, Diogo Jota LW, Cristiano Ronaldo CF (1377824622) |
| `4dcd598ecb08` | Belgio-Portogallo 1-0 (Europeo 2020, ottavi di finale) | Belgio | 4-4-2 | 3-4-3 | Thibaut Courtois GK, Toby Alderweireld CB, Jan Vertonghen CB, Thomas Vermaelen CB, Thomas Meunier RM, Youri Tielemans CM, Axel Witsel CM, Thorgan Hazard LM, Kevin De Bruyne RW, Eden Hazard LW, Romelu Lukaku CF (1377824622) |
| `524349458669` | Germania-Spagna 0-1 (Europeo 2008, finale) | Germania | 4-4-2 | 4-3-3 | Jens Lehmann GK, Arne Friedrich RB, Per Mertesacker CB, Christoph Metzelder CB, Philipp Lahm LB, Torsten Frings CM, Thomas Hitzlsperger CM, Bastian Schweinsteiger RW, Michael Ballack AM, Lukas Podolski LW, Miroslav Klose CF (1335641268) |
| `524349458669` | Germania-Spagna 0-1 (Europeo 2008, finale) | Spagna | 4-4-2 | 4-5-1 | Iker Casillas GK, Sergio Ramos RB, Carlos Marchena CB, Carles Puyol CB, Joan Capdevila LB, Marcos Senna DM, Andrés Iniesta RM, Xavi CM, Cesc Fàbregas CM, David Silva LM, Fernando Torres CF (1335641268) |
| `606bb65b21db` | Paesi Bassi-Inghilterra 1-2 (Europeo 2024, semifinale) | Inghilterra | 4-4-2 | 3-6-1 | Jordan Pickford GK, Kyle Walker RB, John Stones CB, Marc Guéhi CB, Kieran Trippier LB, Kobbie Mainoo CM, Declan Rice CM, Bukayo Saka RW, Jude Bellingham AM, Phil Foden LW, Harry Kane CF (1377824680) |
| `606bb65b21db` | Paesi Bassi-Inghilterra 1-2 (Europeo 2024, semifinale) | Paesi Bassi | 4-2-4 | 4-3-3 | Bart Verbruggen GK, Denzel Dumfries RB, Stefan de Vrij CB, Virgil van Dijk CB, Nathan Aké LB, Jerdy Schouten CM, Xavi Simons CM, Tijjani Reijnders CM, Donyell Malen RF, Memphis Depay CF, Cody Gakpo LF (1377824680) |
| `69b10da5766f` | Belgio-Italia 1-2 (Europeo 2020, quarti di finale) | Belgio | 4-4-2 | 3-6-1 | Thibaut Courtois GK, Toby Alderweireld CB, Thomas Vermaelen CB, Jan Vertonghen CB, Thomas Meunier RM, Axel Witsel CM, Youri Tielemans CM, Thorgan Hazard LM, Kevin De Bruyne AM, Jérémy Doku AM, Romelu Lukaku CF (1377824622) |
| `6aa08c411574` | Galles-Danimarca 0-4 (Europeo 2020, ottavi di finale) | Danimarca | 5-2-3 | 3-4-3 | Kasper Schmeichel GK, Andreas Christensen CB, Simon Kjær CB, Jannik Vestergaard CB, Jens Stryger Larsen RM, Pierre-Emile Højbjerg CM, Thomas Delaney CM, Joakim Mæhle LM, Mikkel Damsgaard RF, Kasper Dolberg CF, Martin Braithwaite LF (1377824622) |
| `6aa08c411574` | Galles-Danimarca 0-4 (Europeo 2020, ottavi di finale) | Galles | 4-4-2 | 4-3-3 | Danny Ward GK, Connor Roberts RB, Joe Rodon CB, Ben Davies CB, Chris Mepham LB, Joe Morrell CM, Joe Allen CM, Aaron Ramsey CM, Daniel James RF, Kieffer Moore CF, Gareth Bale LF (1368092745) |
| `6e7152c84af5` | Spagna-Francia 2-0 (Europeo 2012, quarti di finale) | Spagna | 4-5-1 | 4-3-3 | Iker Casillas GK, Álvaro Arbeloa RB, Gerard Piqué CB, Sergio Ramos CB, Jordi Alba LB, Xavi RM, Sergio Busquets CM, Xabi Alonso LM, David Silva RF, Cesc Fàbregas CF, Andrés Iniesta LF (1364235460) |
| `6e7152c84af5` | Spagna-Francia 2-0 (Europeo 2012, quarti di finale) | Francia | 5-4-1 | 4-3-3 | Hugo Lloris GK, Anthony Réveillère RB, Adil Rami CB, Laurent Koscielny CB, Gaël Clichy LB, Yann M'Vila DM, Yohan Cabaye CM, Florent Malouda CM, Mathieu Debuchy RW, Franck Ribéry LW, Karim Benzema CF (1346478946) |
| `6f8fb15b9e4e` | Portogallo-Francia 0-0 (Francia ai rigori) (Europeo 2024, quarti di finale) | Portogallo | 4-4-2 | 4-3-3 | Diogo Costa GK, João Cancelo RB, Pepe CB, Rúben Dias CB, Nuno Mendes LB, João Palhinha CM, Vitinha CM, Bruno Fernandes CM, Bernardo Silva RF, Rafael Leão CF, Cristiano Ronaldo LF (1346493952) |
| `6f8fb15b9e4e` | Portogallo-Francia 0-0 (Francia ai rigori) (Europeo 2024, quarti di finale) | Francia | 4-3-3 | 4-4-2 | Mike Maignan GK, Jules Koundé RB, Dayot Upamecano CB, William Saliba CB, Théo Hernandez LB, N'Golo Kanté CM, Aurélien Tchouaméni CM, Eduardo Camavinga CM, Antoine Griezmann AM, Randal Kolo Muani CF, Kylian Mbappé CF (1377824680) |
| `7515d2d62c2f` | Spagna-Italia 0-0 (Spagna ai rigori) (Europeo 2008, quarti di finale) | Spagna | 4-3-3 | 4-4-2 | Iker Casillas GK, Sergio Ramos RB, Carles Puyol CB, Carlos Marchena CB, Joan Capdevila LB, David Silva RM, Marcos Senna CM, Xavi CM, Andrés Iniesta LM, David Villa CF, Fernando Torres CF (1346476839) |
| `76b087ee73ae` | Spagna-Francia 2-1 (Europeo 2024, semifinale) | Spagna | 3-2-5 | 4-3-3 | Unai Simón GK, Jesús Navas RB, Nacho CB, Aymeric Laporte CB, Marc Cucurella LB, Rodri CM, Fabián Ruiz CM, Lamine Yamal RW, Dani Olmo AM, Nico Williams LW, Álvaro Morata CF (1377824680) |
| `847dfc9a2dc1` | Austria-Turchia 1-2 (Europeo 2024, ottavi di finale) | Turchia | 4-4-2 | 4-3-3 | Mert Günok GK, Mert Müldür RB, Abdülkerim Bardakcı CB, Merih Demiral CB, Ferdi Kadıoğlu LB, İsmail Yüksek CM, Kaan Ayhan CM, Barış Alper Yılmaz RW, Orkun Kökçü AM, Kenan Yıldız LW, Arda Güler CF (1377824680) |
| `847dfc9a2dc1` | Austria-Turchia 1-2 (Europeo 2024, ottavi di finale) | Austria | 4-5-1 | 4-3-3 | Patrick Pentz GK, Stefan Posch RB, Kevin Danso CB, Philipp Lienhart CB, Phillipp Mwene LB, Nicolas Seiwald CM, Marcel Sabitzer CM, Konrad Laimer RW, Christoph Baumgartner AM, Romano Schmid LW, Marko Arnautović CF (1377824680) |
| `858af0962721` | Galles-Belgio 3-1 (Europeo 2016, quarti di finale) | Galles | 5-3-2 | 3-3-4 | Wayne Hennessey GK, James Chester CB, Ashley Williams CB, Ben Davies CB, Chris Gunter RWB, Neil Taylor LWB, Aaron Ramsey CM, Joe Ledley CM, Joe Allen CM, Hal Robson-Kanu CF, Gareth Bale CF (1354051823) |
| `94ea3393e3cc` | Germania-Italia 1-1 (Germania ai rigori) (Europeo 2016, quarti di finale) | Germania | 5-3-2 | 4-4-2 | Manuel Neuer GK, Benedikt Höwedes RB, Jérôme Boateng CB, Mats Hummels CB, Jonas Hector LB, Joshua Kimmich RM, Sami Khedira CM, Toni Kroos CM, Mesut Özil LM, Thomas Müller CF, Mario Gómez CF (1377824651) |
| `94ea3393e3cc` | Germania-Italia 1-1 (Germania ai rigori) (Europeo 2016, quarti di finale) | Italia | 5-3-2 | 3-3-4 | Gianluigi Buffon GK, Andrea Barzagli CB, Leonardo Bonucci CB, Giorgio Chiellini CB, Marco Parolo DM, Stefano Sturaro CM, Emanuele Giaccherini CM, Alessandro Florenzi RW, Mattia De Sciglio LW, Graziano Pellè CF, Éder CF (1377824651) |
| `995cbf9fdca0` | Italia-Austria 2-1 (Europeo 2020, ottavi di finale) | Austria | 4-5-1 | 4-3-3 | Daniel Bachmann GK, Stefan Lainer RB, Aleksandar Dragović CB, Martin Hinteregger CB, David Alaba LB, Xaver Schlager CM, Konrad Laimer CM, Florian Grillitsch CM, Christoph Baumgartner AM, Marcel Sabitzer AM, Marko Arnautović CF (1346489824) |
| `9cc827265e62` | Portogallo-Francia 0-0 (Francia ai rigori) (Europeo 2024, quarti di finale) | Portogallo | 4-4-2 | 4-3-3 | Diogo Costa GK, João Cancelo RB, Pepe CB, Rúben Dias CB, Nuno Mendes LB, João Palhinha CM, Vitinha CM, Bruno Fernandes CM, Bernardo Silva RF, Rafael Leão CF, Cristiano Ronaldo LF (1346493952) |
| `9cc827265e62` | Portogallo-Francia 0-0 (Francia ai rigori) (Europeo 2024, quarti di finale) | Francia | 4-3-3 | 4-4-2 | Mike Maignan GK, Jules Koundé RB, Dayot Upamecano CB, William Saliba CB, Théo Hernandez LB, N'Golo Kanté CM, Aurélien Tchouaméni CM, Eduardo Camavinga CM, Antoine Griezmann AM, Randal Kolo Muani CF, Kylian Mbappé CF (1377824680) |
| `a03d0eca5ca4` | Svizzera-Polonia 1-1 (Polonia ai rigori) (Europeo 2016, ottavi di finale) | Svizzera | 4-4-2 | 4-3-3 | Yann Sommer GK, Stephan Lichtsteiner RB, Fabian Schär CB, Johan Djourou CB, Ricardo Rodriguez LB, Valon Behrami CM, Granit Xhaka CM, Xherdan Shaqiri RW, Blerim Džemaili AM, Admir Mehmedi LW, Haris Seferovic CF (1368096367) |
| `a9c216277ae8` | Germania-Spagna 0-1 (Europeo 2008, finale) | Germania | 4-4-2 | 4-3-3 | Jens Lehmann GK, Arne Friedrich RB, Per Mertesacker CB, Christoph Metzelder CB, Philipp Lahm LB, Torsten Frings CM, Thomas Hitzlsperger CM, Bastian Schweinsteiger RW, Michael Ballack AM, Lukas Podolski LW, Miroslav Klose CF (1335641268) |
| `a9c216277ae8` | Germania-Spagna 0-1 (Europeo 2008, finale) | Spagna | 4-4-2 | 4-5-1 | Iker Casillas GK, Sergio Ramos RB, Carlos Marchena CB, Carles Puyol CB, Joan Capdevila LB, Marcos Senna DM, Andrés Iniesta RM, Xavi CM, Cesc Fàbregas CM, David Silva LM, Fernando Torres CF (1335641268) |
| `b1267e66b95b` | Portogallo-Germania 2-3 (Europeo 2008, quarti di finale) | Germania | 4-4-2 | 4-2-4 | Jens Lehmann GK, Arne Friedrich RB, Per Mertesacker CB, Christoph Metzelder CB, Philipp Lahm LB, Simon Rolfes CM, Michael Ballack CM, Bastian Schweinsteiger RW, Thomas Hitzlsperger LW, Miroslav Klose CF, Lukas Podolski CF (1383728908) |
| `b1267e66b95b` | Portogallo-Germania 2-3 (Europeo 2008, quarti di finale) | Portogallo | 4-4-2 | 4-3-3 | Ricardo GK, José Bosingwa RB, Pepe CB, Ricardo Carvalho CB, Paulo Ferreira LB, Petit CM, João Moutinho CM, Cristiano Ronaldo RW, Deco AM, Simão Sabrosa LW, Nuno Gomes CF (1346476569) |
| `b1f381e5b37e` | Francia-Svizzera 3-3 (Svizzera ai rigori) (Europeo 2020, ottavi di finale) | Francia | 4-3-3 | 5-3-2 | Hugo Lloris GK, Raphaël Varane CB, Clément Lenglet CB, Presnel Kimpembe CB, Benjamin Pavard RWB, Adrien Rabiot LWB, Paul Pogba CM, N'Golo Kanté CM, Antoine Griezmann AM, Karim Benzema CF, Kylian Mbappé CF (1377824622) |
| `b1f381e5b37e` | Francia-Svizzera 3-3 (Svizzera ai rigori) (Europeo 2020, ottavi di finale) | Svizzera | 4-4-2 | 5-3-2 | Yann Sommer GK, Nico Elvedi CB, Manuel Akanji CB, Ricardo Rodriguez CB, Silvan Widmer RM, Remo Freuler CM, Granit Xhaka CM, Steven Zuber LM, Xherdan Shaqiri AM, Haris Seferovic CF, Breel Embolo CF (1368092745) |
| `b4b9dcaf940a` | Paesi Bassi-Repubblica Ceca 0-2 (Europeo 2020, ottavi di finale) | Repubblica Ceca | 4-5-1 | 4-3-3 | Tomáš Vaclík GK, Vladimír Coufal RB, Ondřej Čelůstka CB, Tomáš Kalas CB, Pavel Kadeřábek LB, Tomáš Holeš CM, Tomáš Souček CM, Lukáš Masopust RW, Antonín Barák AM, Petr Ševčík LW, Patrik Schick CF (1377824622) |
| `bb0be2bd76db` | Francia-Belgio 1-0 (Europeo 2024, ottavi di finale) | Francia | 4-3-3 | 4-4-2 | Mike Maignan GK, Jules Koundé RB, Dayot Upamecano CB, William Saliba CB, Théo Hernandez LB, N'Golo Kanté CM, Aurélien Tchouaméni CM, Adrien Rabiot CM, Antoine Griezmann AM, Marcus Thuram CF, Kylian Mbappé CF (1377824680) |
| `bb0be2bd76db` | Francia-Belgio 1-0 (Europeo 2024, ottavi di finale) | Belgio | 4-2-4 | 4-3-3 | Koen Casteels GK, Timothy Castagne RB, Wout Faes CB, Jan Vertonghen CB, Arthur Theate LB, Kevin De Bruyne CM, Amadou Onana CM, Yannick Carrasco CM, Loïs Openda RF, Romelu Lukaku CF, Jérémy Doku LF (1377824680) |
| `bbfc0c9c7e74` | Croazia-Portogallo 0-1 (Europeo 2016, ottavi di finale) | Croazia | 4-5-1 | 4-3-3 | Danijel Subašić GK, Darijo Srna RB, Vedran Ćorluka CB, Domagoj Vida CB, Ivan Strinić LB, Luka Modrić CM, Milan Badelj CM, Marcelo Brozović RW, Ivan Rakitić AM, Ivan Perišić LW, Mario Mandžukić CF (1354052087) |
| `cc2272cf4156` | Spagna-Francia 2-1 (Europeo 2024, semifinale) | Spagna | 3-2-5 | 4-3-3 | Unai Simón GK, Jesús Navas RB, Nacho CB, Aymeric Laporte CB, Marc Cucurella LB, Rodri CM, Fabián Ruiz CM, Lamine Yamal RW, Dani Olmo AM, Nico Williams LW, Álvaro Morata CF (1377824680) |
| `cd83f5cc7d47` | Spagna-Italia 4-0 (Europeo 2012, finale) | Spagna | 4-5-1 | 4-6-0 | Iker Casillas GK, Álvaro Arbeloa RB, Gerard Piqué CB, Sergio Ramos CB, Jordi Alba LB, Xavi RM, Sergio Busquets CM, Xabi Alonso LM, David Silva RF, Cesc Fàbregas CF, Andrés Iniesta LF (1364235460) |
| `cd83f5cc7d47` | Spagna-Italia 4-0 (Europeo 2012, finale) | Italia | 4-4-2 | 4-2-4 | Gianluigi Buffon GK, Ignazio Abate RB, Andrea Barzagli CB, Leonardo Bonucci CB, Giorgio Chiellini LB, Andrea Pirlo DM, Claudio Marchisio RW, Riccardo Montolivo AM, Daniele De Rossi LW, Mario Balotelli CF, Antonio Cassano CF (1358889307) |
| `cfcd77e5197a` | Germania-Francia 0-2 (Europeo 2016, semifinale) | Germania | 5-3-2 | 4-3-3 | Manuel Neuer GK, Joshua Kimmich RB, Jérôme Boateng CB, Benedikt Höwedes CB, Jonas Hector LB, Emre Can CM, Bastian Schweinsteiger CM, Mesut Özil RW, Toni Kroos AM, Julian Draxler LW, Thomas Müller CF (1377824651) |
| `cfdaedc084fc` | Portogallo-Germania 2-3 (Europeo 2008, quarti di finale) | Germania | 4-4-2 | 4-2-4 | Jens Lehmann GK, Arne Friedrich RB, Per Mertesacker CB, Christoph Metzelder CB, Philipp Lahm LB, Simon Rolfes CM, Michael Ballack CM, Bastian Schweinsteiger RW, Thomas Hitzlsperger LW, Miroslav Klose CF, Lukas Podolski CF (1383728908) |
| `cfdaedc084fc` | Portogallo-Germania 2-3 (Europeo 2008, quarti di finale) | Portogallo | 4-4-2 | 4-3-3 | Ricardo GK, José Bosingwa RB, Pepe CB, Ricardo Carvalho CB, Paulo Ferreira LB, Petit CM, João Moutinho CM, Cristiano Ronaldo RW, Deco AM, Simão Sabrosa LW, Nuno Gomes CF (1346476569) |
| `d155be67e83a` | Paesi Bassi-Inghilterra 1-2 (Europeo 2024, semifinale) | Inghilterra | 4-4-2 | 3-6-1 | Jordan Pickford GK, Kyle Walker RB, John Stones CB, Marc Guéhi CB, Kieran Trippier LB, Kobbie Mainoo CM, Declan Rice CM, Bukayo Saka RW, Jude Bellingham AM, Phil Foden LW, Harry Kane CF (1377824680) |
| `d155be67e83a` | Paesi Bassi-Inghilterra 1-2 (Europeo 2024, semifinale) | Paesi Bassi | 4-2-4 | 4-3-3 | Bart Verbruggen GK, Denzel Dumfries RB, Stefan de Vrij CB, Virgil van Dijk CB, Nathan Aké LB, Jerdy Schouten CM, Xavi Simons CM, Tijjani Reijnders CM, Donyell Malen RF, Memphis Depay CF, Cody Gakpo LF (1377824680) |
| `de0e0076c4e3` | Germania-Italia 1-2 (Europeo 2012, semifinale) | Germania | 4-4-2 | 4-3-3 | Manuel Neuer GK, Jérôme Boateng RB, Mats Hummels CB, Holger Badstuber CB, Philipp Lahm LB, Bastian Schweinsteiger CM, Sami Khedira CM, Toni Kroos RW, Mesut Özil AM, Lukas Podolski LW, Mario Gómez CF (1346478946) |
| `de0e0076c4e3` | Germania-Italia 1-2 (Europeo 2012, semifinale) | Italia | 4-4-2 | 4-2-4 | Gianluigi Buffon GK, Federico Balzaretti RB, Andrea Barzagli CB, Leonardo Bonucci CB, Giorgio Chiellini LB, Andrea Pirlo DM, Claudio Marchisio RW, Riccardo Montolivo AM, Daniele De Rossi LW, Mario Balotelli CF, Antonio Cassano CF (1346478946) |
| `de717319886c` | Spagna-Italia 4-0 (Europeo 2012, finale) | Spagna | 4-5-1 | 4-6-0 | Iker Casillas GK, Álvaro Arbeloa RB, Gerard Piqué CB, Sergio Ramos CB, Jordi Alba LB, Xavi RM, Sergio Busquets CM, Xabi Alonso LM, David Silva RF, Cesc Fàbregas CF, Andrés Iniesta LF (1364235460) |
| `de717319886c` | Spagna-Italia 4-0 (Europeo 2012, finale) | Italia | 4-4-2 | 4-2-4 | Gianluigi Buffon GK, Ignazio Abate RB, Andrea Barzagli CB, Leonardo Bonucci CB, Giorgio Chiellini LB, Andrea Pirlo DM, Claudio Marchisio RW, Riccardo Montolivo AM, Daniele De Rossi LW, Mario Balotelli CF, Antonio Cassano CF (1358889307) |
| `e23f354b4aba` | Spagna-Germania 2-1 (Europeo 2024, quarti di finale) | Germania | 5-5-0 | 4-3-3 | Manuel Neuer GK, Joshua Kimmich RB, Antonio Rüdiger CB, Jonathan Tah CB, David Raum LB, Emre Can CM, Toni Kroos CM, Jamal Musiala RW, İlkay Gündoğan AM, Leroy Sané LW, Kai Havertz CF (1377824680) |
| `e4f8463878ce` | Svizzera-Spagna 1-1 (Spagna ai rigori) (Europeo 2020, quarti di finale) | Svizzera | 4-4-2 | 5-4-1 | Yann Sommer GK, Nico Elvedi CB, Manuel Akanji CB, Ricardo Rodriguez CB, Silvan Widmer RWB, Steven Zuber LWB, Denis Zakaria CM, Remo Freuler CM, Xherdan Shaqiri AM, Breel Embolo AM, Haris Seferovic CF (1377824622) |
| `eb9bd45aaad7` | Croazia-Portogallo 0-1 (Europeo 2016, ottavi di finale) | Croazia | 4-5-1 | 4-3-3 | Danijel Subašić GK, Darijo Srna RB, Vedran Ćorluka CB, Domagoj Vida CB, Ivan Strinić LB, Luka Modrić CM, Milan Badelj CM, Marcelo Brozović RW, Ivan Rakitić AM, Ivan Perišić LW, Mario Mandžukić CF (1354052087) |
| `ef8be2c224bc` | Germania-Danimarca 2-0 (Europeo 2024, ottavi di finale) | Germania | 4-6-0 | 4-3-3 | Manuel Neuer GK, Joshua Kimmich RB, Antonio Rüdiger CB, Nico Schlotterbeck CB, David Raum LB, Robert Andrich CM, Toni Kroos CM, Leroy Sané RW, İlkay Gündoğan AM, Jamal Musiala LW, Kai Havertz CF (1377824680) |
| `ef8be2c224bc` | Germania-Danimarca 2-0 (Europeo 2024, ottavi di finale) | Danimarca | 5-3-2 | 3-6-1 | Kasper Schmeichel GK, Joachim Andersen CB, Jannik Vestergaard CB, Andreas Christensen CB, Alexander Bah RM, Thomas Delaney CM, Pierre-Emile Højbjerg CM, Joakim Mæhle LM, Andreas Skov Olsen AM, Christian Eriksen AM, Rasmus Højlund CF (1377824680) |
| `f0451f6b6bcd` | Portogallo-Spagna 0-0 (Spagna ai rigori) (Europeo 2012, semifinale) | Spagna | 4-4-2 | 4-3-3 | Iker Casillas GK, Álvaro Arbeloa RB, Gerard Piqué CB, Sergio Ramos CB, Jordi Alba LB, Xavi CM, Sergio Busquets CM, Xabi Alonso CM, David Silva RF, Álvaro Negredo CF, Andrés Iniesta LF (1346478946) |
| `f4ed378cf88a` | Germania-Italia 1-2 (Europeo 2012, semifinale) | Germania | 4-4-2 | 4-3-3 | Manuel Neuer GK, Jérôme Boateng RB, Mats Hummels CB, Holger Badstuber CB, Philipp Lahm LB, Bastian Schweinsteiger CM, Sami Khedira CM, Toni Kroos RW, Mesut Özil AM, Lukas Podolski LW, Mario Gómez CF (1346478946) |
| `f4ed378cf88a` | Germania-Italia 1-2 (Europeo 2012, semifinale) | Italia | 4-4-2 | 4-2-4 | Gianluigi Buffon GK, Federico Balzaretti RB, Andrea Barzagli CB, Leonardo Bonucci CB, Giorgio Chiellini LB, Andrea Pirlo DM, Claudio Marchisio RW, Riccardo Montolivo AM, Daniele De Rossi LW, Mario Balotelli CF, Antonio Cassano CF (1346478946) |
| `f8ce49bf1689` | Spagna-Germania 2-1 (Europeo 2024, quarti di finale) | Germania | 5-5-0 | 4-3-3 | Manuel Neuer GK, Joshua Kimmich RB, Antonio Rüdiger CB, Jonathan Tah CB, David Raum LB, Emre Can CM, Toni Kroos CM, Jamal Musiala RW, İlkay Gündoğan AM, Leroy Sané LW, Kai Havertz CF (1377824680) |
| `f938b5ad44a6` | Svezia-Ucraina 1-2 (Europeo 2020, ottavi di finale) | Ucraina | 5-4-1 | 4-3-3 | Heorhiy Bushchan GK, Oleksandr Karavayev RB, Illya Zabarnyi CB, Serhiy Kryvtsov CB, Mykola Matviyenko LB, Serhiy Sydorchuk CM, Taras Stepanenko CM, Oleksandr Zinchenko CM, Andriy Yarmolenko RF, Roman Yaremchuk CF, Mykola Shaparenko LF (1377824622) |

## La Maglia: domande tolte (7)

Una domanda della Maglia chiede un numero portato in almeno due partite, escluso un numero classico per il ruolo (SPEC §4.8). Le prime cinque erano già nella PR con la tua accettazione; Forsberg ora è motivato dai ruoli per partita (prima dalla rosa); Kerkez e Alexander-Arnold sono nuove.

| domanda | numero | ruolo UEFA | Wikipedia | vecchia fonte |
|---|---|---|---|---|
| `05987a5c5080` Che numero di maglia aveva Leandro Trossard con il Belgio agli Europei 2020? | 24 | MID | 2021-06-21 titolare (Right Midfield) | 5 partite elencate |
| `0eb84a1b9606` Che numero di maglia aveva Milos Kerkez con l'Ungheria agli Europei 2024? | 11 | DEF | 2024-06-15 titolare (Left Midfield); 2024-06-19 titolare (Left Midfield); 2024-06-23 titolare (Left Midfield) | 3 partite elencate |
| `6b200cfba4f2` Che numero di maglia aveva Miguel Veloso con il Portogallo agli Europei 2008? | 18 | MID | 2008-06-15 titolare (Central Midfield) | 4 partite elencate |
| `8d1c6afe90b1` Che numero di maglia aveva Trent Alexander-Arnold con l'Inghilterra agli Europei 2024? | 8 | DEF | 2024-06-16 titolare (Central Midfield); 2024-06-20 titolare (Central Midfield); 2024-06-25 entrato (Defender); 2024-07-06 entrato (Defender) | 7 partite elencate |
| `a9742665728c` Che numero di maglia aveva Stephan El Shaarawy con l'Italia agli Europei 2024? | 22 | ATT | 2024-06-29 titolare (Left Winger) | 4 partite elencate |
| `c795b7c61836` Che numero di maglia aveva Krzysztof Piatek con la Polonia agli Europei 2024? | 23 | ATT | 2024-06-21 titolare (Centre-Forward) | 3 partite elencate |
| `f4466e14bf4d` Che numero di maglia aveva Emil Forsberg con la Svezia agli Europei 2016? | 6 | ATT | 2016-06-13 titolare (Left Midfield); 2016-06-17 titolare (Left Midfield); 2016-06-22 titolare (Left Midfield) | 3 partite elencate |

Entrano 7 domande nuove (5 degli Europei, 2 di club) nei posti liberi; nessun'altra domanda approvata esce.

## Cambiamenti che non sono perdite (riportati, non bloccanti)

- **Asta e Dischetto**: «Ivica Vastic» diventa «Ivica Vastić» (stesso id Transfermarkt; il correttore li legge uguali).
- **Tiro Secco** (6 domande «chi era titolare nella finale»): cambia un'opzione sbagliata, la risposta giusta no. Esempio: `1f2569771477` "Morgan Schneiderlin" → "Adil Rami"; `456d0f551643` "Lewis Dunk" → "Ivan Toney"; `5fe106cdf4a1` "Lewis Dunk" → "Ivan Toney".
- **Maglia** (12 domande): cambia il ruolo indicato (es. `1a98005741c1` "ATT" → "MID"; `68759f3a63e8` "MID" → "ATT"; `c87457e91e58` "MID" → "ATT"; `f2f7a570ae72` "MID" → "ATT"); numero e giocatore no.
- **Formazione** (5 domande dei Mondiali): cambia quali cinque giocatori sono da trovare (la scelta dipende dalla notorietà, che conta anche le presenze agli Europei).

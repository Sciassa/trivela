<!-- generato da `python -m trivela_data.global_history report`: non modificare a mano -->

# Copertura vista dai club

Le righe vengono dal censimento, non dalle partite: un club senza dati resta visibile con zero. Le percentuali sono calcolate sulle partite attese dal formato, quindi solo nei campionati a girone unico; dove il formato non dice quante partite toccavano a un club (gironi, fasi nazionali, coppe) il numero atteso è **ignoto**, non zero. `HISTORICAL_CLUB_EQUITY.csv` ha tutte le misure per competizione, Paese e decennio, sull'acquisito e sul pubblicabile.

## Quanto è uniforme

| Paese | Dato | Club | Media ponderata | Media fra i club | Mediana | 10° percentile | Minimo | A zero | Sotto il 50% | Completi |
|---|---|---|---|---|---|---|---|---|---|---|
| Inghilterra | risultato | 65 | 100,0% | 100,0% | 100,0% | 100,0% | 99,9% | 0 | 0 | 63 |
| Spagna | risultato | 63 | 99,7% | 99,8% | 100,0% | 99,3% | 97,7% | 0 | 0 | 43 |
| Francia | risultato | 78 | 100,0% | 100,0% | 100,0% | 100,0% | 99,8% | 0 | 0 | 70 |
| Germania | risultato | 58 | 100,0% | 100,0% | 100,0% | 100,0% | 100,0% | 0 | 0 | 58 |
| Italia | risultato | 68 | 100,0% | 99,9% | 100,0% | 99,9% | 99,1% | 0 | 0 | 53 |
| Inghilterra | marcatori delle due squadre | 65 | 43,9% | 46,9% | 43,4% | 18,2% | 7,1% | 0 | 42 | 4 |
| Spagna | marcatori delle due squadre | 63 | 48,7% | 41,9% | 36,2% | 16,2% | 6,7% | 0 | 46 | 4 |
| Francia | marcatori delle due squadre | 78 | 45,3% | 37,0% | 31,5% | 7,7% | 0,0% | 2 | 57 | 4 |
| Germania | marcatori delle due squadre | 58 | 99,8% | 98,6% | 100,0% | 99,8% | 26,5% | 0 | 1 | 39 |
| Italia | marcatori delle due squadre | 68 | 99,5% | 99,5% | 99,9% | 98,4% | 95,5% | 0 | 0 | 31 |
| Inghilterra | minuti dei gol | 65 | 38,0% | 39,7% | 36,4% | 14,1% | 3,3% | 0 | 49 | 2 |
| Spagna | minuti dei gol | 63 | 48,6% | 41,8% | 36,0% | 16,2% | 6,7% | 0 | 46 | 4 |
| Francia | minuti dei gol | 78 | 45,0% | 36,7% | 31,4% | 7,1% | 0,0% | 2 | 57 | 4 |
| Germania | minuti dei gol | 58 | 99,8% | 98,6% | 100,0% | 99,7% | 26,5% | 0 | 1 | 39 |
| Italia | minuti dei gol | 68 | 99,4% | 99,5% | 99,8% | 98,1% | 95,4% | 0 | 0 | 26 |
| Inghilterra | due undici | 65 | 9,6% | 10,9% | 4,1% | 0,0% | 0,0% | 30 | 61 | 1 |
| Spagna | due undici | 63 | 17,6% | 17,1% | 3,1% | 0,0% | 0,0% | 31 | 56 | 0 |
| Francia | due undici | 78 | 20,2% | 16,8% | 5,3% | 0,0% | 0,0% | 11 | 71 | 3 |
| Germania | due undici | 58 | 20,7% | 22,9% | 7,0% | 0,0% | 0,0% | 27 | 47 | 6 |
| Italia | due undici | 68 | 23,5% | 23,7% | 13,1% | 2,7% | 0,0% | 2 | 58 | 7 |
| Inghilterra | sostituzioni | 65 | 12,0% | 12,8% | 5,3% | 0,0% | 0,0% | 10 | 61 | 1 |
| Spagna | sostituzioni | 63 | 17,6% | 17,1% | 3,1% | 0,0% | 0,0% | 31 | 56 | 0 |
| Francia | sostituzioni | 78 | 18,1% | 15,3% | 5,3% | 0,0% | 0,0% | 24 | 72 | 3 |
| Germania | sostituzioni | 58 | 20,7% | 22,9% | 7,0% | 0,0% | 0,0% | 27 | 47 | 6 |
| Italia | sostituzioni | 68 | 20,1% | 21,6% | 12,2% | 0,0% | 0,0% | 12 | 59 | 7 |
| Inghilterra | arbitro | 65 | 22,9% | 25,4% | 17,6% | 0,6% | 0,0% | 6 | 54 | 2 |
| Spagna | arbitro | 63 | 43,9% | 38,3% | 28,8% | 12,7% | 4,9% | 0 | 47 | 6 |
| Francia | arbitro | 78 | 36,9% | 30,6% | 21,1% | 2,1% | 0,0% | 3 | 63 | 4 |
| Germania | arbitro | 58 | 99,8% | 98,6% | 100,0% | 99,8% | 23,5% | 0 | 1 | 42 |
| Italia | arbitro | 68 | 99,6% | 99,6% | 100,0% | 98,4% | 95,0% | 0 | 0 | 57 |
| Inghilterra | spettatori | 65 | 57,1% | 58,8% | 57,8% | 25,2% | 14,8% | 0 | 28 | 4 |
| Spagna | spettatori | 63 | 25,8% | 23,0% | 14,5% | 0,0% | 0,0% | 9 | 53 | 1 |
| Francia | spettatori | 78 | 39,5% | 31,7% | 24,2% | 1,9% | 0,0% | 6 | 61 | 2 |
| Germania | spettatori | 58 | 99,8% | 98,6% | 100,0% | 99,8% | 23,5% | 0 | 1 | 42 |
| Italia | spettatori | 68 | 49,7% | 46,0% | 44,6% | 12,8% | 0,0% | 2 | 40 | 3 |

## Germania prima della Bundesliga: i campionati regionali

Le percentuali della Germania qui sopra riguardano la Bundesliga e non dicono nulla di questo livello, il più alto che un club tedesco giocava ogni settimana fino al 1963. Le partite disputate sono la somma delle classifiche finali delle voci; quelle acquisite sono solo i risultati dei tabelloni che quelle classifiche confermano.

| Periodo | Partite disputate secondo le classifiche | Acquisite | Quota |
|---|---|---|---|
| Campionati delle federazioni, 1897–1933 | 74.015 | 897 | 1,2% |
| Gauligen, 1933–1945 | 19.556 | 4.523 | 23,1% |
| Oberligen, 1945–1963 | 19.243 | 1.380 | 7,2% |

## I venti club meno coperti di ogni Paese

Ordinati per media delle quote di risultati, marcatori e formazioni sulle partite attese (o acquisite, dove le attese non sono note).

### Italia

| Club | Stagioni | Partite attese | Acquisite | Con risultato | Con marcatori | Con i due undici | Perché |
|---|---|---|---|---|---|---|---|
| Messina FC (1922) | 2 (1922–1923) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| AC Ligure | 1 (1914–1914) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| Giovani Cappuccini | 1 (1921–1921) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| Messina SC | 1 (1921–1921) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| Nocerina | 1 (1921–1921) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| Tarantina | 1 (1924–1924) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| Tiberis | 1 (1921–1921) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| Umberto I Messina | 1 (1921–1921) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| Vigor Senigallia | 1 (1921–1921) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| Vigor Trapani | 1 (1921–1921) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| Firenze FBC | 3 (1912–1914) | ignote | 20 | 20 | 0 | 0 | stagioni prima delle fonti con i tabellini; 1 stagioni vuote |
| A.M.C. Milanese | 2 (1913–1914) | ignote | 28 | 28 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Audace | 2 (1901–1919) | ignote | 7 | 7 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Bentegodi | 2 (1920–1921) | ignote | 30 | 30 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Enotria Taranto | 2 (1921–1923) | ignote | 22 | 22 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Giovanni Gerbi Pisa | 2 (1919–1920) | ignote | 24 | 24 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Itala Firenze | 2 (1913–1914) | ignote | 14 | 14 | 0 | 0 | stagioni prima delle fonti con i tabellini; 1 stagioni vuote |
| Maceratese | 2 (1921–1925) | ignote | 17 | 17 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Stelvio Milano | 2 (1920–1921) | ignote | 12 | 12 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Audax Modena | 1 (1914–1914) | ignote | 10 | 10 | 0 | 0 | stagioni prima delle fonti con i tabellini |

### Inghilterra

| Club | Stagioni | Partite attese | Acquisite | Con risultato | Con marcatori | Con i due undici | Perché |
|---|---|---|---|---|---|---|---|
| Darwen | 2 (1891–1893) | 56 | 56 | 56 | 4 | 0 | stagioni prima delle fonti con i tabellini |
| Bradford Park Avenue | 3 (1914–1920) | 122 | 122 | 122 | 12 | 0 | stagioni prima delle fonti con i tabellini |
| Grimsby Town | 12 (1901–1947) | 488 | 488 | 488 | 54 | 0 | stagioni prima delle fonti con i tabellini |
| Bury | 22 (1895–1928) | 804 | 804 | 804 | 96 | 0 | stagioni prima delle fonti con i tabellini |
| Preston North End | 46 (1888–1960) | 1720 | 1720 | 1720 | 224 | 0 | stagioni prima delle fonti con i tabellini |
| Leyton Orient | 1 (1962–1962) | 42 | 42 | 42 | 7 | 0 | stagioni prima delle fonti con i tabellini |
| Bristol City | 9 (1906–1979) | 358 | 358 | 358 | 65 | 0 | stagioni prima delle fonti con i tabellini |
| Blackpool | 28 (1930–2010) | 1172 | 1172 | 1172 | 219 | 0 | stagioni prima delle fonti con i tabellini |
| Notts County | 30 (1888–1991) | 1068 | 1068 | 1068 | 223 | 0 | stagioni prima delle fonti con i tabellini |
| Accrington | 5 (1888–1892) | 122 | 122 | 122 | 26 | 0 | stagioni prima delle fonti con i tabellini |
| Carlisle United | 1 (1974–1974) | 42 | 42 | 42 | 9 | 0 | stagioni prima delle fonti con i tabellini |
| Huddersfield Town | 32 (1920–2018) | 1336 | 1336 | 1336 | 244 | 76 | tabellini solo per una parte delle stagioni |
| Sheffield Wednesday | 66 (1892–1999) | 2582 | 2582 | 2582 | 655 | 0 | stagioni prima delle fonti con i tabellini |
| Glossop | 1 (1899–1899) | 34 | 34 | 34 | 9 | 0 | stagioni prima delle fonti con i tabellini |
| Birmingham City | 57 (1894–2010) | 2306 | 2306 | 2306 | 615 | 0 | stagioni prima delle fonti con i tabellini |
| Sheffield United | 63 (1893–2023) | 2470 | 2470 | 2470 | 550 | 114 | tabellini solo per una parte delle stagioni |
| Bolton Wanderers | 73 (1888–2011) | 2802 | 2802 | 2802 | 787 | 0 | stagioni prima delle fonti con i tabellini |
| Bradford City | 12 (1908–2000) | 468 | 468 | 468 | 132 | 0 | stagioni prima delle fonti con i tabellini |
| Portsmouth | 33 (1927–2009) | 1356 | 1356 | 1356 | 387 | 0 | stagioni prima delle fonti con i tabellini |
| Oxford United | 3 (1985–1987) | 124 | 124 | 124 | 38 | 0 | stagioni prima delle fonti con i tabellini |

### Spagna

| Club | Stagioni | Partite attese | Acquisite | Con risultato | Con marcatori | Con i due undici | Perché |
|---|---|---|---|---|---|---|---|
| Atlético Tetuán | 1 (1951–1951) | 30 | 30 | 30 | 2 | 0 | stagioni prima delle fonti con i tabellini |
| Unión Club | 4 (1928–1931) | 72 | 72 | 72 | 8 | 0 | stagioni prima delle fonti con i tabellini |
| Burgos | 6 (1971–1979) | 204 | 204 | 204 | 23 | 0 | stagioni prima delle fonti con i tabellini |
| AD Almería | 2 (1979–1980) | 68 | 68 | 68 | 8 | 0 | stagioni prima delle fonti con i tabellini |
| Europa | 3 (1928–1930) | 54 | 54 | 54 | 7 | 0 | stagioni prima delle fonti con i tabellini |
| Alcoyano | 4 (1945–1950) | 108 | 108 | 108 | 16 | 0 | stagioni prima delle fonti con i tabellini |
| Sabadell | 14 (1943–1987) | 426 | 416 | 416 | 78 | 0 | stagioni prima delle fonti con i tabellini |
| Arenas | 7 (1928–1934) | 130 | 130 | 130 | 21 | 0 | stagioni prima delle fonti con i tabellini |
| Gimnàstic | 4 (1947–2006) | 116 | 116 | 116 | 19 | 0 | stagioni prima delle fonti con i tabellini |
| Málaga | 20 (1949–1989) | 648 | 647 | 647 | 110 | 0 | stagioni prima delle fonti con i tabellini |
| Condal | 1 (1956–1956) | 30 | 30 | 30 | 6 | 0 | stagioni prima delle fonti con i tabellini |
| Murcia | 18 (1940–2007) | 586 | 576 | 576 | 138 | 0 | stagioni prima delle fonti con i tabellini |
| Recreativo | 5 (1978–2008) | 186 | 186 | 186 | 41 | 0 | stagioni prima delle fonti con i tabellini |
| Jaén | 3 (1953–1957) | 90 | 90 | 90 | 20 | 0 | stagioni prima delle fonti con i tabellini |
| Castellón | 11 (1941–1990) | 334 | 334 | 334 | 75 | 0 | stagioni prima delle fonti con i tabellini |
| Pontevedra CF | 6 (1963–1969) | 180 | 180 | 180 | 41 | 0 | stagioni prima delle fonti con i tabellini |
| Salamanca | 12 (1974–1998) | 424 | 423 | 423 | 103 | 0 | stagioni prima delle fonti con i tabellini |
| Racing Santander | 45 (1928–2026) | 1426 | 1416 | 1416 | 370 | 0 | tabellini solo per una parte delle stagioni |
| Hércules | 20 (1935–2010) | 628 | 628 | 628 | 164 | 0 | stagioni prima delle fonti con i tabellini |
| Cultural Leonesa | 1 (1955–1955) | 30 | 30 | 30 | 8 | 0 | stagioni prima delle fonti con i tabellini |

### Germania

| Club | Stagioni | Partite attese | Acquisite | Con risultato | Con marcatori | Con i due undici | Perché |
|---|---|---|---|---|---|---|---|
| SC Lituania Tilsit | 1 (1910–1910) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| SG Planitz | 1 (1947–1947) | ignote | 0 | 0 | 0 | 0 | nessuna partita: la stagione non ha ancora una fonte letta |
| VfB Königsberg | 16 (1907–1943) | ignote | 27 | 27 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Vereinigte Breslauer Spfr. | 7 (1919–1929) | ignote | 9 | 9 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Beuthener SuSV 09 | 6 (1929–1936) | ignote | 17 | 17 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| 1. SV Jena | 5 (1924–1940) | ignote | 23 | 23 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Breslauer SC 08 | 5 (1924–1931) | ignote | 9 | 9 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| SV Prussia-Samland Königsberg | 5 (1909–1932) | ignote | 5 | 5 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Viktoria Stolp | 5 (1931–1938) | ignote | 23 | 23 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| PSV Chemnitz | 4 (1931–1935) | ignote | 16 | 16 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Stettiner SC | 4 (1920–1937) | ignote | 14 | 14 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| FC Askania Forst | 3 (1910–1913) | ignote | 3 | 3 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| FC Mülhausen 93 | 3 (1940–1943) | ignote | 10 | 10 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Germania Königshütte | 3 (1941–1943) | ignote | 3 | 3 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| SC Schlesien Breslau | 3 (1904–1906) | ignote | 3 | 3 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| SV Arminia Hannover | 3 (1919–1932) | ignote | 4 | 4 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| SpVgg Sülz 07 | 3 (1927–1938) | ignote | 9 | 9 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| VfL Köln | 3 (1940–1943) | ignote | 10 | 10 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| VfR Köln 04 rrh. | 3 (1925–1936) | ignote | 13 | 13 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| 1. FC Schweinfurt 05 | 2 (1938–1941) | ignote | 5 | 5 | 0 | 0 | stagioni prima delle fonti con i tabellini |

### Francia

| Club | Stagioni | Partite attese | Acquisite | Con risultato | Con marcatori | Con i due undici | Perché |
|---|---|---|---|---|---|---|---|
| SC Nîmes | 3 (1932–1934) | 74 | 74 | 74 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| CA Paris | 2 (1932–1933) | 44 | 44 | 44 | 0 | 0 | stagioni prima delle fonti con i tabellini |
| Excelsior Roubaix | 7 (1932–1938) | 194 | 194 | 194 | 6 | 1 | tabellini solo per una parte delle stagioni |
| Hyères | 1 (1932–1932) | 18 | 18 | 18 | 1 | 0 | stagioni prima delle fonti con i tabellini |
| Nancy | 15 (1946–1962) | 530 | 529 | 529 | 32 | 0 | stagioni prima delle fonti con i tabellini |
| Antibes | 7 (1932–1938) | 194 | 194 | 194 | 14 | 0 | stagioni prima delle fonti con i tabellini |
| Toulouse FC | 19 (1946–1966) | 678 | 678 | 678 | 47 | 6 | tabellini solo per una parte delle stagioni |
| Fives | 7 (1932–1938) | 194 | 194 | 194 | 16 | 1 | tabellini solo per una parte delle stagioni |
| Racing Roubaix | 3 (1936–1938) | 90 | 90 | 90 | 7 | 1 | tabellini solo per una parte delle stagioni |
| Olympique Lillois | 7 (1932–1938) | 194 | 194 | 194 | 17 | 1 | tabellini solo per una parte delle stagioni |
| Troyes | 3 (1954–1960) | 106 | 106 | 106 | 8 | 4 | tabellini solo per una parte delle stagioni |
| Alès | 6 (1932–1958) | 184 | 184 | 184 | 17 | 4 | tabellini solo per una parte delle stagioni |
| Lyon OU | 1 (1945–1945) | 34 | 34 | 34 | 4 | 0 | stagioni prima delle fonti con i tabellini |
| Sète | 16 (1932–1953) | 504 | 504 | 504 | 49 | 12 | tabellini solo per una parte delle stagioni |
| Béziers | 1 (1957–1957) | 34 | 34 | 34 | 3 | 2 | tabellini solo per una parte delle stagioni |
| Racing Paris | 30 (1932–1989) | 1020 | 1020 | 1020 | 122 | 35 | tabellini solo per una parte delle stagioni |
| Mulhouse | 6 (1932–1989) | 184 | 184 | 184 | 26 | 3 | tabellini solo per una parte delle stagioni |
| Troyes | 5 (1973–1977) | 190 | 190 | 190 | 30 | 0 | stagioni prima delle fonti con i tabellini |
| Roubaix-Tourcoing | 10 (1945–1954) | 344 | 344 | 344 | 41 | 14 | tabellini solo per una parte delle stagioni |
| Tours | 4 (1980–1984) | 152 | 152 | 152 | 20 | 6 | tabellini solo per una parte delle stagioni |

## Le coppe nazionali

Qui il regolamento non dice quante partite tocca giocare a un club, ma dice come finisce la sua corsa: con una sfida persa o con la coppa vinta. Ogni stagione di massima divisione è controllata così. **Chiuso**: si vede come il club è uscito. **Aperto**: ha vinto tutte le sfide che abbiamo e non la coppa, quindi manca almeno una partita. **Senza vincitore**: manca una ripetizione o decise una monetina. **Gironi**: il percorso non prova nulla. **Assente**: nessuna partita; può non essersi iscritto (Coppa di Lega inglese degli anni Sessanta) o può mancare a noi. L'elenco è in `HISTORICAL_CLUB_CUP_GAPS.csv`.

| Coppa | Stagioni dei club | Chiuso | Aperto | Senza vincitore | Gironi | Assente |
|---|---|---|---|---|---|---|
| FA Cup | 2.603 | 2.585 | 4 | 0 | 7 | 7 |
| League Cup | 1.383 | 1.314 | 7 | 0 | 0 | 62 |
| Copa del Rey | 1.642 | 1.519 | 14 | 16 | 8 | 85 |
| Coupe de France | 1.686 | 1.567 | 16 | 47 | 21 | 35 |
| Coupe de la Ligue | 530 | 435 | 13 | 1 | 2 | 79 |
| DFB-Pokal | 1.404 | 1.277 | 4 | 1 | 4 | 118 |
| Coppa Italia | 1.372 | 1.156 | 4 | 46 | 153 | 13 |

<!-- generato da `python -m trivela_data.global_history report`: non modificare a mano -->

# Catalogo delle fonti

Ogni riga è una fonte esaminata, anche se scartata. «Non verificata» vuol dire che non è stata letta (rete, tempo), non che non esista. Tutte le colonne (versione, origine, controlli incrociati, percentuali) sono in `data/history/source_catalog.csv`; le licenze sono discusse in `HISTORICAL_LICENSING.md`.

## Mondo e più Paesi

| Fonte | Licenza | Verdetto | Competizioni | Stagioni | Partite | Marcatori | Formazioni | Note |
|---|---|---|---|---|---|---|---|---|
| [Fjelstul World Cup Database](https://github.com/jfjelstul/worldcup) | CC BY-SA 4.0 | pubblicabile | Mondiali | 1930–2022 | 644 | 100% | titolari dal 1970 | Già in MANITA dal 2006 e (PR #43) dal 1930 |
| [International football results (martj42)](https://github.com/martj42/international_results) | CC0 1.0 | pubblicabile | nazionali: qualificazioni; Nations League; fasi finali | 1960–2026 | 12582 | parziale | 0% | Solo squadre maschili; niente formazioni |
| [openfootball](https://github.com/openfootball) | CC0 1.0 | pubblicabile | campionati; coppe nazionali; UEFA; Mondiali; Europei | 1992/93–2026/27 | 40269 | solo 2025/26 in alcuni file | solo 2025/26 in alcuni file | Risultati affidabili; marcatori solo nei file recenti «full» |
| [Transfermarkt datasets (dcaribou)](https://github.com/dcaribou/transfermarkt-datasets) | CC0 1.0 dichiarata dal dataset | pubblicabile | 14 campionati e coppe; UEFA; nazionali | 2012/13–2025/26 | 42344 | ~100 | ~100 | Aggiornamenti sospesi dall'autore: fermo al 6 luglio 2026 |

## Italia

| Fonte | Licenza | Verdetto | Competizioni | Stagioni | Partite | Marcatori | Formazioni | Note |
|---|---|---|---|---|---|---|---|---|
| [it.wikipedia: fields of {{Incontro di club}}](https://it.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | ITA1 ITA2 ITAC ITASC EC UEL CWC … | 1926/27–2026/27 | 48531 |  | 0% | no line-ups in any template; percentages over the distinct matches |
| [it.wikipedia: season tables of the player articles](https://it.wikipedia.org/wiki/Francesco_Totti) | CC BY-SA 4.0 | pubblicabile | clubs of the whole career |  |  |  |  | 159 of 400 sampled articles have a table my parser reads: could fill part of the 265 club seasons without a table |
| [it.wikipedia: championship and club season articles 1898-1929](https://it.wikipedia.org/wiki/Prima_Categoria_1912-1913) | CC BY-SA 4.0 | pubblicabile | Italian championship 1898-1929, all levels, cups, friendlies | 1898–1928/29 | 7142 | 85.3% | 0% | 1,019 pages: 100% read; scorers complete: 37% of championship matches 1898-1908, 81% 1908-1915, 89% 1919-1926, 92% 1926-1929 |
| [it.wikipedia: tables «Statistiche dei giocatori» of the club season articles](https://it.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | ITA1 ITA2 ITAC ITASC EC UEL CWC ICFC UECL MITROPA | 1926/27–2026/27 |  |  |  | 1,747 articles of 69 clubs; 44,409 player rows; 99,348 player-season-competition cells; season level only, no match appearances; yellow/red from the seventies on in a minority |
| [it.wikipedia: squads {{Calciatore in rosa}} and infobox](https://it.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | club seasons | 1926/27–2026/27 |  |  |  | 55,146 rows, 2,012 articles; numbers only from 1995 on (671 articles); captain marked in 5-13% of the articles |
| [Finals of Coppa Italia and Supercoppa italiana in it and en.wikipedia](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | ITAC ITASC | 1922–2026 | 114 |  | 100% | 75 cup finals (years) + 39 supercups with two elevens; benches and changes mostly from the seventies |
| [Almanacco Giallorosso](https://www.almanaccogiallorosso.it) | all rights reserved | solo verifica | AS Roma all competitions and friendlies | 1927/28–2026/27 |  |  |  | one page per match: both elevens, changes with minutes (seen from 1999), coaches, referee, attendance, scorers, clippings; about 55 pages read |
| [LazioWiki](https://www.laziowiki.org) | CC BY-NC-ND 2.5 IT | solo verifica | SS Lazio all competitions, friendlies, youth | 1908–2025/26 | 8363 |  |  | NC and ND: not usable for integration; 18 random match pages read: elevens and scorers already in 1912; bench, changes, cards from 1973/74 |
| [RSSSF Italy season pages (Maurizio Mariani and others)](https://www.rsssf.org/tablesi/italhist.html) | custom | solo verifica | ITA1 ITAC finals | 1898–2003/04 |  | 98.9% | 0% | round-by-round scorers with minutes measured in 1929/30 1930/31 1940/41 1945/46 1957/58 1974/75 1994/95; ital26 crosstable only; ital28/29 almost no scorers; ital04 results only; line-ups of the finals 1898-1925 |
| [Internet Archive, texts](https://archive.org) | per item | non verificata | Italian newspapers and almanacs |  |  |  |  | title searches: Il Littoriale 1 issue (25 July 1933, CC BY 4.0), Guerin Sportivo 9 items (none a run of the seasons), Panini almanac 1 (2009, no licence): no usable run |
| [calcio-seriea.net](http://calcio-seriea.net) | unverified | non verificata | ITA1 | 1929/30 |  |  |  | the TLS handshake is reset; the site probably answers only over plain http, which our proxy does not carry; cited by 11,711 match templates of it.wikipedia |

## Inghilterra

| Fonte | Licenza | Verdetto | Competizioni | Stagioni | Partite | Marcatori | Formazioni | Note |
|---|---|---|---|---|---|---|---|---|
| [English Football League Data (Sean Elvidge)](https://github.com/seanelvidge/England-football-results) | CC BY 4.0 per la raccolta; avvisi su fonti terze (ENFA e RSSSF tra le altre) in LICENCE.md | pubblicabile con riserva | Football League; FA Cup; League Cup; Charity Shield; coppe europee delle inglesi | 1888/89–2025/26 | 254816 | parziale (soprattutto prima divisione) | 0% | Da decidere con il proprietario prima di pubblicare: la licenza della raccolta non copre per forza le fonti terze |
| [Fjelstul English Football Database](https://github.com/jfjelstul/englishfootball) | CC BY-SA 4.0 | pubblicabile | Football League 1a-4a divisione | 1888/89–2023/24 | 208028 | 0% | 0% | Deriva dalle griglie di Wikipedia: non è una seconda conferma indipendente |
| [English National Football Archive](https://www.enfa.co.uk) | archivio ad abbonamento | non utilizzabile | calcio inglese | 1871 |  |  |  | A pagamento: solo come ultima alternativa commerciale per le formazioni inglesi |
| [football-data.co.uk](https://www.football-data.co.uk) | condizioni del sito | non utilizzabile | campionati europei dal 1993/94 | 1993/94 |  | 0% | 0% | Le condizioni non concedono il riuso: non scaricato in serie e non integrato |
| [11v11 (AFS)](https://www.11v11.com) | non letta | non verificata | Football League e nazionali | 1888 |  |  |  | Non consultato: non se ne può dire nulla |

## Spagna e Francia

| Fonte | Licenza | Verdetto | Competizioni | Stagioni | Partite | Marcatori | Formazioni | Note |
|---|---|---|---|---|---|---|---|---|
| [footballcsv/espana](https://github.com/footballcsv/espana) | CC0 1.0 | pubblicabile | ESP1 | 2012/13–2020/21 | 3420 | 0% | 0% | results only: adds nothing |
| [openfootball/espana](https://github.com/openfootball/espana) | CC0 1.0 | pubblicabile | ESP1;CDR | 2012/13–2026/27 | 14 complete Liga seasons + 5 cups |  |  | scorers, XIs, subs, cards, referee, attendance only in 2025-26/1-liga-full.txt (380 matches); cups 2020/21-2024/25 results only |
| [openfootball/europe, folder france (openfootball/france is the same repository)](https://github.com/openfootball/europe) | CC0 1.0 | pubblicabile | FRA1;CDF | 2014/15–2026/27 | 12 complete Ligue 1 seasons + 1 cup |  |  | full file only 2025-26_fr1-full.txt (306 matches); 2024-25_frcup.txt 200 results |
| [Club season articles, Spain, union of es/fr/en/it](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | ESP1 | 1928/29–2025/26 | 15328 | 48.1% | 0.0% | share of all 27716 league matches; scorers = both sides complete |
| [Club season articles, France, union of es/fr/en/it](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | FRA1 | 1933/34–2025/26 | 16761 | 46.1% | 6.3% | share of all 29905 league matches; scorers = both sides complete |
| [CDF editions, en.wikipedia (74 articles)](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | CDF | 1914–2026 | 5591 | 95.2% |  | 2654 match templates, 2526 with every scorer; line-ups in 0 of 74 articles; scorers_pct is on the templates only |
| [CDF finals, en.wikipedia (108 articles)](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | CDF | 1918–2026 | 112 | 100.0% | 99.1% | 112 match templates, 112 with every scorer; line-ups in 107 of 108 articles; scorers_pct is on the templates only |
| [CDLF finals, en.wikipedia (26 articles)](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | CDLF | 1995–2020 | 26 | 100.0% | 100.0% | 26 match templates, 26 with every scorer; line-ups in 26 of 26 articles; scorers_pct is on the templates only |
| [CDR editions, en.wikipedia (124 articles)](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | CDR | 1903–2026 | 9352 | 96.4% |  | 3020 match templates, 2912 with every scorer; line-ups in 1 of 124 articles; scorers_pct is on the templates only |
| [CDR finals, en.wikipedia (125 articles)](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | CDR | 1902–2026 | 130 | 100.0% | 98.4% | 130 match templates, 130 with every scorer; line-ups in 123 of 125 articles; scorers_pct is on the templates only |
| [Club season articles, Spain, en.wikipedia](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | ESP1 + cups + Europe |  | 21370 | 72.0% | 0.0% | share of the club-matches the articles of this language should hold (a match counts once per article) |
| [Club season articles, France, en.wikipedia](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | FRA1 + cups + Europe |  | 14589 | 77.3% | 0.0% | share of the club-matches the articles of this language should hold (a match counts once per article) |
| [SESP editions, en.wikipedia (48 articles)](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | SESP | 1982–2027 | 100 | 100.0% | 75.0% | 86 match templates, 86 with every scorer; line-ups in 36 of 48 articles; scorers_pct is on the templates only |
| [TDC editions, en.wikipedia (31 articles)](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | TDC | 1995–2026 | 31 | 100.0% | 100.0% | 31 match templates, 31 with every scorer; line-ups in 31 of 31 articles; scorers_pct is on the templates only |
| [CDR editions, es.wikipedia (123 articles)](https://es.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | CDR | 1903–2026 | 11325 | 18.4% |  | 7499 match templates, 1380 with every scorer; line-ups in 3 of 123 articles; scorers_pct is on the templates only |
| [CDR finals, es.wikipedia (23 articles)](https://es.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | CDR | 1976–2025 | 4 | 100.0% | 30.4% | 4 match templates, 4 with every scorer; line-ups in 7 of 23 articles; scorers_pct is on the templates only |
| [Club season articles, Spain, es.wikipedia](https://es.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | ESP1 + cups + Europe |  | 2466 | 66.1% | 0.0% | share of the club-matches the articles of this language should hold (a match counts once per article) |
| [SESP editions, es.wikipedia (43 articles)](https://es.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | SESP | 1982–2027 | 22 | 100.0% | 9.3% | 22 match templates, 22 with every scorer; line-ups in 4 of 43 articles; scorers_pct is on the templates only |
| [CDF editions, fr.wikipedia (111 articles)](https://fr.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | CDF | 1916–2026 | 10847 | 49.8% |  | 3907 match templates, 1947 with every scorer; line-ups in 61 of 111 articles; scorers_pct is on the templates only |
| [CDLF editions, fr.wikipedia (28 articles)](https://fr.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | CDLF | 1963–2019 | 576 | 96.5% | 50.0% | 514 match templates, 496 with every scorer; line-ups in 14 of 28 articles; scorers_pct is on the templates only |
| [Club season articles, Spain, fr.wikipedia](https://fr.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | ESP1 + cups + Europe |  | 1539 | 29.7% | 0.4% | share of the club-matches the articles of this language should hold (a match counts once per article) |
| [Club season articles, France, fr.wikipedia](https://fr.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | FRA1 + cups + Europe |  | 20773 | 63.0% | 7.8% | share of the club-matches the articles of this language should hold (a match counts once per article) |
| [TDC editions, fr.wikipedia (50 articles)](https://fr.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | TDC | 1955–2026 | 49 | 100.0% | 52.0% | 49 match templates, 49 with every scorer; line-ups in 26 of 50 articles; scorers_pct is on the templates only |
| [Club season articles, Spain, it.wikipedia](https://it.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | ESP1 + cups + Europe |  | 8194 | 37.8% | 0.0% | share of the club-matches the articles of this language should hold (a match counts once per article) |
| [Club season articles, France, it.wikipedia](https://it.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | FRA1 + cups + Europe |  | 7022 | 30.7% | 0.0% | share of the club-matches the articles of this language should hold (a match counts once per article) |
| [jalapic/engsoccerdata (spain, france)](https://github.com/jalapic/engsoccerdata) | GPL (>= 2) | solo verifica | ESP1;FRA1 | 1928/29–2024/25 |  | 0% | 0% | measured in full by another agent; FRANCE: seasons labelled 1932-1936 are really 1933/34-1937/38; 1932/33 and 1994/95 missing; 1946/47 340 of 380 |
| [rsssf/tables (text mirror)](https://github.com/rsssf/tables) | none found | solo verifica | ESP1;FRA1 | 2010/11–2025/26 |  |  |  | only span2011-2026, fran2025-2026: not historical |
| [RSSSF pages (Spain, France)](https://www.rsssf.org) | RSSSF notice | solo verifica | ESP1;CDR;CDF | 1917/18–1996/97 | 3823 |  | 0% | copying with credit is allowed but «all rights reserved»: publication needs a decision; francuphistfull = 80 seasons, mostly from 1/16 or 1/8 finals; span29.html all rounds with dates, no scorers; robots.txt is a 404 |
| [BDFutbol](https://www.bdfutbol.com) | terms in llms.txt | non utilizzabile | ESP1 |  |  |  |  | Cloudflare challenge; not opened |
| [datahub.io La Liga / Ligue 1](https://datahub.io/core/french-ligue-1) | PDDL (search excerpt) | non utilizzabile | ESP1;FRA1 | 1993/94 |  |  |  | the PDDL label does not lift the terms of football-data.co.uk |
| [football-data.co.uk](https://football-data.co.uk/data.php) | site terms | non utilizzabile | ESP1;FRA1 |  |  | 0% | 0% | pages read, no data file downloaded |
| [21st Century Spanish Football League Dataset](https://zenodo.org/records/7341037) | CC BY-NC 4.0 | non utilizzabile | ESP1 |  |  |  |  | 22 JSON seasons; NC: not downloaded |
| [data.gouv.fr](https://www.data.gouv.fr) | non letta | non verificata |  |  |  |  |  | searches returned only the history of the French national team, no league or cup dataset; site not opened |
| [footballcsv/france = cache of Soccerverse](https://github.com/footballcsv/france) | CC0 1.0 declared | non verificata | ESP1;FRA1;others | 1928/29–2018/19 |  | 0% | 0% | results only |
| [Small Messi/Ronaldo goal lists (3 repositories)](https://github.com/raym26/messi-800-goals-dataset) | none seen | non verificata |  |  |  |  |  | GitHub access not enabled for this session; not opened, not needed: Wikipedia season articles give the same goals |
| [La Liga results 1929/30-2019/20 (Kaggle)](https://baselight.app/u/kaggle/dataset/dxtnikhil_la_liga_historical) | non letta | non verificata | ESP1 | 1929/30–2019/20 |  |  |  | seen only in a search excerpt; results and tables, no scorers mentioned |
| [Catalan Wikipedia, Barcelona seasons](https://ca.wikipedia.org) | CC BY-SA 4.0 | non verificata | ESP1;CDR | 1899 |  |  |  | could fill Barcelona and Espanyol holes; content not seen |
| [La Liga Stats 2021](https://zenodo.org/records/5636156) | CC BY 4.0 | non verificata | ESP1 |  |  |  |  | team averages: out of scope |
| [Clasificacion_por_Jornadas_LaLiga_21-22](https://zenodo.org/records/5652052) | CC BY 4.0 | non verificata | ESP1 |  |  |  |  | tables of one season: out of scope |
| [Laliga Players Stats (2023-04-03)](https://zenodo.org/records/7795945) | CC BY 4.0 | non verificata | ESP1 |  |  |  |  | one-day player table: out of scope |
| [Dataset with the results and matches of La Liga 2013/14-2022/23](https://zenodo.org/records/7831873) | CC BY-SA 4.0 | non verificata | ESP1 |  |  |  |  | 3,800 rows declared; results only by its description; origin not checked, not downloaded |

## Germania e coppe europee

| Fonte | Licenza | Verdetto | Competizioni | Stagioni | Partite | Marcatori | Formazioni | Note |
|---|---|---|---|---|---|---|---|---|
| [footballcsv/deutschland](https://github.com/footballcsv/deutschland) | CC0 1.0 | pubblicabile | GER1 | 1963/64–2020/21 | 17447 | 0% | 0% | 1991/92 has 380. Best independent calendar. |
| [openfootball/champions-league](https://github.com/openfootball/champions-league) | CC0 1.0 | pubblicabile | EC UEL UECL | 2011/12–2025/26 | 3388 | 0% | 0% | Git history: files 1955/56-1972/73 removed in e7bbf0a, only semi-finals and finals. |
| [openfootball/deutschland](https://github.com/openfootball/deutschland) | CC0 1.0 | pubblicabile | GER1 DFBP | 2010/11–2026/27 | 5238 | 2025/26 only | 2025/26 only | 306 matches 2025/26 with line-ups, subs, cards, referee, attendance: origin undeclared, ask before relying on it. |
| [de.wiki, competition articles](https://de.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | EC UEL UECL CWC ICFC ITC DFBP GER0 GER1 | 1902/03–2026/27 | EC 8979; UEL 14004; DFBP 5200; GER0 1144 | finals only | finals only (100%) | Best source of results of every round, with date, half time and stadium in GER0; the final in one box with both line-ups in every edition (73 EC, 81 UEL, 43 CWC, 24 ICFC, 88 DFBP, 56 GER0). |
| [en.wiki, competition articles](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | EC UEL UECL CWC ICFC USC IC CWCF ITC DFBP DFLSC GER0 | 1902/03–2026/27 | EC 8986; UEL 14004; UECL 2439; CWC 2515 | 99.8% | finals only | Percentages are for EC. CWC 91% scorers, ICFC 73% (753 of 1036), UEL 99%. Holes in report.md. |
| [en.wiki, season articles of German clubs](https://en.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | GER1 GER2 DFBP EC UEL CWC ICFC | 1920/21–2026/27 | 32226 | 93.1% |  | 1000 articles read (998), 792 with match boxes; 9756/18914 distinct GER1 matches. Use as second reading of it.wiki. |
| [es.wiki, competition articles](https://es.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | EC CWC ICFC DFBP ITC CWCF USC DFLSC | 1935–2026/27 | CWC 1374; DFBP 1834 | CWC 94, DFBP 78 |  | CWC 1981-1999 complete. Third reading, not needed as a first source. |
| [fr.wiki, competition articles](https://fr.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | EC UEL CWC ICFC USC IC CWCF DFLSC DFBP | 1935–2025/26 | EC 3249; UEL 4351 | EC 46, UEL 13 |  | Fills UEFA Cup 1971/72 (124 full boxes) and Fairs Cup 1955/58 (23/23). Referee and attendance in one box out of four. |
| [it.wiki, competition articles](https://it.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | EC UEL UECL CWC ICFC USC IC CWCF ITC DFBP GER0 DFLSC | 1935–2026/27 | EC 8302; UEL 13610; DFBP 4648; GER0 334 | EC 65, UEL 50, GER0 97, UECL 99.8 | finals only | Fills the German final rounds 1948-1963: 324 of 334 boxes with complete scorers. |
| [it.wiki, season articles of German clubs](https://it.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | GER1 GER2 GER0 DFBP DFLSC EC UEL CWC ICFC ITC | 1962/63–2026/27 | 115310 | 97.7% | 0% | 3037 articles; matches = article level, both sides. GER1: 19199/19220 distinct. 2922 articles have a per-player table (apps, goals, yellow, red per competition). No line-ups. |
| [pt.wiki, competition articles](https://pt.wikipedia.org) | CC BY-SA 4.0 | pubblicabile | EC UEL UECL USC CWCF DFBP | 1955/56–2026/27 | EC 7349 | EC 43 |  | Third reading only. |
| [engsoccerdata champs.csv](https://github.com/jalapic/engsoccerdata) | GPL (>= 2) for the package | solo verifica | EC | 1955/56–2015/16 | 6556 | 0% | 0% | 1-2 matches a season different from RSSSF in 11 seasons (walkovers, replays). |
| [engsoccerdata germany.csv](https://github.com/jalapic/engsoccerdata) | GPL (>= 2) for the package | solo verifica | GER1 GER2 | 1963/64–2024/25 | 38918 | 0% | 0% | 1991/92 has 340 of 380. dfbpokal.csv holds 4 rows. |
| [RSSSF European Cups details](https://www.rsssf.org/ec/) | RSSSF notice | solo verifica | EC ICFC UEL | 1955/56–2008/09 | EC 2147; ICFC 1030; 2002-09 about 3069 (EC+UEL) | 99.6% | 0 before 1992; about 100 in 2002-09 | Detail pages 1992/93-2001/02 and from 2009/10 return 404. 2002-09 is the only free set of European line-ups found; count from an approximate reader. Needs a written confirmation to publish. |
| [RSSSF Germany (championship 1903-1963, cup finals, Oberligen)](https://www.rsssf.org/tablesd/duitchamp.html) | RSSSF notice | solo verifica | GER0 | 1902/03–1962/63 |  | 0% | 0% | 5 pages opened: results only; Oberliga 1945-63 page has tables only. |
| [schochastics/football-data goals_time](https://github.com/schochastics/football-data) | ODC-By (claimed by the repository) | solo verifica | GER1 DFBP EC UEL | 1963/64–2024/25 | GER1 17488; DFBP 4204; EC 3461; UEL 2757 | 99-100 | 0% | Goalless matches are absent. EC 2010/11 missing, 2008/09 partial. |
| [football-data.co.uk](https://www.football-data.co.uk) | site terms | non utilizzabile | GER1 |  |  |  |  | No download made. |
| [GhntSergio/UEFA-Champions-League-Historical-Dataset](https://github.com/GhntSergio/UEFA-Champions-League-Historical-Dataset) | MIT | non utilizzabile |  |  | 0 |  |  | README only, no data. |
| [weltfussball.de / worldfootball.net](https://www.weltfussball.de) | non letta | non utilizzabile | GER1 DFBP |  |  |  |  | origin of the it.wiki links; not usable as a direct source |
| [Zenodo 55767](https://zenodo.org/records/55767) | MIT | non utilizzabile | GER1 |  |  | 0% |  | Copy of football.db results; archive deleted, nothing to add. |
| [DFB Datencenter](https://datencenter.dfb.de) | non letta | non verificata | GER1 DFBP |  |  |  |  | seen only as a search result |
| [fussballdaten.de](https://www.fussballdaten.de) | non letta | non verificata | GER1 DFBP |  |  |  |  | terms not read |
| [Kaggle: mexwell/allbundesligagamesever, joovasco/bundesliga-attendance](https://www.kaggle.com) | non letta | non verificata | GER1 |  |  |  |  | Seen only in search excerpts: results 1963-2019, no scorers or line-ups. |
| [OpenLigaDB](https://api.openligadb.de) | non letta | non verificata | GER1 DFBP |  |  |  |  | licence not read; host refused by our proxy |

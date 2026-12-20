# M00 — Baseline dei dati prima dell'espansione

Fotografia al 20 dicembre 2026, release approvata `data-20260706-9534094253`. Tutti i numeri sono contati sui dati, non stimati; dove una misura non è stata fatta è scritto.

Tre grandezze da non confondere:

- **record**: righe delle tabelle (bronze, silver);
- **domande**: istanze nei pacchetti dei giochi (20.895 in tutto, senza L'Incrocio);
- **griglie di L'Incrocio**: 167.742.163 combinazioni che il suo universo può dare. È una stima teorica, non un numero di domande scritte.

## 1. Fonti registrate

| Fonte | Licenza dichiarata | Ridistribuzione | Ruolo | Versione approvata | Dati al | Record |
|---|---|---|---|---|---|---|
| transfermarkt (`dcaribou/transfermarkt-datasets`) | CC0 dichiarata dall'autore del dataset | non verificata: mai nella release pubblica | produzione, **essenziale**, unica fonte del gold | `e44f186d6f06-ba1eff7337b8` | 2026-07-06 | 7.529.383 |
| reep (registro di identità) | CC0 | aperta | crosswalk, facoltativa | `2026-11-23.1` | 2026-11-23 | 3.055.835 |
| openfootball_world | CC0 | aperta | produzione, facoltativa (solo risultati) | `779121b5fadc` (online: `93418aaeb775`) | 2026-06-30 | 45.023 (56.003 nella nuova) |
| openfootball_leagues | CC0 | aperta | produzione, facoltativa (elenco competizioni) | `500b3eb4958e` | — | 403 |
| openfootball_worldcup | CC0 | aperta | file statico: fine del Mondiale 2026 | `84aeb2659c9fb865` | — | file |
| wikidata_static | CC0 | aperta | file statici: premi, allenatori, carriere | `bf5cbd6a36eb07ca` | 2026-12-03 | 101.477 |
| fjelstul_worldcup | CC BY-SA 4.0 | con attribuzione | file statico: formazioni dei Mondiali | `e43743b46452a111` | — | file |
| wikipedia_euro | CC BY-SA 4.0 | con attribuzione | file statico: formazioni degli Europei | `e43743b46452a111` | — | file |
| wikimedia_assets | per file (CC0, PD, CC BY, CC BY-SA) | con attribuzione | stemmi e foto | `3fdab1229a02238b` | — | file |
| football_logos | non dichiarata (decisione del proprietario) | non verificata | loghi per Indovina lo Stemma | `b819c493031411e6` | — | file |
| statsbomb_open, open_matchday | accordi restrittivi | ristretta | solo valutazione, mai nel silver | — | — | — |
| api_football, sportmonks | commerciali | ristretta | disattivate finché non c'è un accordo scritto | — | — | — |
| sofascore, flashscore, diretta, onefootball | proprietarie | vietata | registrate come vietate | — | — | — |

Condizioni d'uso e regole per fonte: `docs/data-sources/source-registry.md` e `licensing.md`.

## 2. Transfermarkt: record per tabella

| Tabella | Righe | Copertura |
|---|---|---|
| `games` | 88.958 | dal 9 giugno 2006 al 6 luglio 2026 |
| `club_games` | 177.916 | due righe per partita |
| `appearances` | 1.894.350 | 73.426 partite, dal luglio 2012 al 28 giugno 2026 |
| `game_lineups` | 3.179.016 | 81.197 partite |
| `game_events` | 1.274.469 | 631.339 sostituzioni, 381.753 cartellini, 247.803 gol, 13.574 rigori di serie |
| `players` | 50.149 | |
| `clubs` | 796 | |
| `competitions` | 65 | 70 codici compaiono nelle partite, 5 senza scheda |
| `national_teams` | 124 | |
| `countries` | 124 | |
| `player_valuations` | 656.301 | dal 2000 al 12 giugno 2026 |
| `transfers` | 175.165 | dal 1993 |

Partite per tipo di competizione: campionati 63.382 (31 competizioni), coppe nazionali 12.904 (10), altre 7.599 (16), coppe europee 3.117 (3), nazionali 742 (5), senza tipo 1.214 (5).

## 3. Copertura per stagione e competizione

| Stagione | Partite | Competizioni |
|---|---|---|
| 2012/13 – 2023/24 | tra 5.469 e 6.008 l'anno | 40–44 |
| 2024/25 | 10.036 | 59 |
| 2025/26 | 9.598 | 67 |

- **Storico completo dal 2012/13 al 2025/26** (14 stagioni): Serie A, Premier League e Liga (5.320 partite ciascuna), Ligue 1 (4.997), Süper Lig, Bundesliga (4.284), Eredivisie, Liga Portugal, Belgio, Russia, Grecia, Scozia, Ucraina, Danimarca; Champions League (1.871), Europa League (2.628) e loro qualificazioni; coppe e supercoppe nazionali dei paesi principali.
- **Solo dal 2024/25** (due stagioni): MLS, Arabia Saudita, Polonia, Brasile, Serbia, Cechia, Romania, Svizzera, Argentina, Austria, Croazia, Svezia, Norvegia, Australia, Giappone, Messico, Corea, Colombia.
- **Conference League**: dal 2021/22.
- **Nazionali**: Mondiali 2006–2026 (64 partite a edizione; 72 nel 2026, cioè la sola fase a gironi) ed Europei 2008–2024 (31, 31, 51, 51, 51). Coppa America, Coppa d'Africa e Coppa d'Asia hanno una sola edizione e non sono usate.

## 4. Silver canonico

| Tabella | Righe per fonte |
|---|---|
| `matches` | transfermarkt 88.958 · openfootball_world 45.023 |
| `match_teams` | transfermarkt 177.916 |
| `match_events` | transfermarkt 1.274.469 |
| `lineups` | transfermarkt 3.179.016 |
| `appearances` | transfermarkt 1.894.350 |
| `players` | transfermarkt 50.149 |
| `teams` | transfermarkt 18.760 · openfootball_world 990 |
| `competitions` | transfermarkt 65 · openfootball_world 31 · openfootball_leagues 403 |
| `competition_seasons` | transfermarkt 630 · openfootball_world 170 |
| `player_transfers` | transfermarkt 175.165 |
| `player_valuations` | transfermarkt 656.301 |
| `player_team_spells` | wikidata_static 97.542 |
| `coaches` | transfermarkt 7.050 · wikidata_static 3.841 |
| `referees` | transfermarkt 3.135 |
| `venues` | transfermarkt 2.987 |
| `entity_aliases` | reep 900.525 |
| `awards` | wikidata_static 94 |
| `club_profiles`, `national_team_profiles`, `countries` | 796 · 124 · 124 |
| `seasons` | transfermarkt 18 · openfootball_world 38 |
| **`trophies`** | **0 righe** (tabella modellata, mai popolata) |

Tabelle vuote o scarse: `trophies` (vuota), `awards` (94 righe: Pallone d'oro e Scarpa d'oro negli anni verificabili).

openfootball_world, in dettaglio: 31 competizioni, quasi tutte **fuori dall'Europa** (MLS dal 2005, Liga MX dal 2010, Nigeria dal 2009, Giappone, Cina, campionati africani, A-League). Solo risultati: nessun gol con marcatore, nessuna formazione. Stato dei record: 43.709 completi, 1.149 senza risultato, 159 non giocate, 6 incoerenti.

## 5. Quanto usano i generatori

| Misura | Usato | Disponibile | Quota |
|---|---|---|---|
| Tabelle Transfermarkt lette direttamente dai generatori | 9 | 12 | 75% |
| Competizioni che compaiono nelle domande | 31 | 70 | 44% |
| Riferimenti a competizioni concentrati in Serie A, Premier, Liga, Bundesliga, Ligue 1, Champions, Mondiali, Europei | 22.338 | 23.013 | 97% |
| Giocatori citati come entità | 6.865 | 50.149 | 13,7% |
| Club citati come entità | 594 | 796 | 74,6% |
| Partite con formazione usate dalla Formazione | 1.157 domande | 81.197 partite | 1,4% |

Non letti direttamente da nessun generatore: `club_games`, `competitions`, `countries` (arrivano attraverso `tm_core`). La quota per colonna e per riga non è stata misurata: i numeri sopra sono per tabella, competizione ed entità.

## 6. Domande per gioco

| Gioco | Domande |
|---|---|
| Tiro Secco | 6.552 |
| Il Mercato | 1.857 |
| Il Giramondo | 1.800 |
| Testa a Testa | 1.607 |
| L'Asta | 1.500 |
| La Maglia | 1.500 |
| Le Bandiere | 1.500 |
| Dal Dischetto | 1.350 |
| La Formazione | 1.157 |
| La Decina | 1.097 |
| Indovina lo Stemma | 539 |
| Indovina la Figurina | 435 |
| L'Incrocio | 11.669 giocatori nell'universo; 167.742.163 griglie teoriche |

## 7. Dati già presenti e non sfruttati

- **openfootball_world**: 45.023 risultati (56.003 nella versione nuova) di 31 competizioni. Oggi servono solo a controllare i risultati dei campionati. Nessuna domanda li usa.
- **Reep**: 900.525 alias e i collegamenti verso altri fornitori. Oggi servono solo al crosswalk.
- **Cartellini e sostituzioni**: 381.753 e 631.339 eventi. Non ho misurato quante domande li usino.
- **Arbitri, stadi, spettatori**: 3.135 arbitri, 2.987 stadi, la colonna degli spettatori. Nessun generatore li legge direttamente.
- **Campionati entrati nel 2024/25** (18 leghe): due stagioni di storico, quasi assenti dalle domande.
- **Coppe nazionali**: 12.904 partite, 83 riferimenti nelle domande (Coppa Italia e Supercoppa).

## 8. Lacune

- **Stagione 2026/27**: nessuna partita. L'ultima partita Transfermarkt è del 6 luglio 2026 e il dataset non si aggiorna da 167 giorni (il controllo di freschezza segnala oltre i 60). È il rischio principale per M01.
- **Club prima del 2012**: nessuna partita, presenza, formazione o evento. Ci sono solo i trasferimenti (dal 1993), i valori di mercato (dal 2000) e 4.287 risultati di openfootball (MLS, Nigeria, Liga MX).
- **Mondiali ed Europei**: risultati e marcatori dal 2006 (Mondiali) e dal 2008 (Europei); formazioni in `intl_lineups.json` per 535 partite (Mondiali 2006–2022: 320; Europei 2008–2024: 215). Prima del 2006 non c'è nulla. Mondiale 2026: gironi da Transfermarkt, eliminazione diretta da openfootball (solo risultati e marcatori).
- **Tipologia di informazione, in sintesi**:

| | Club 2012/13–2025/26 | Mondiali/Europei dal 2006 | Club prima del 2012 | Mondiali/Europei prima del 2006 |
|---|---|---|---|---|
| Risultati | sì | sì | no | no |
| Rose | derivate dalle presenze | dalle formazioni | no | no |
| Presenze e statistiche individuali | sì (dal 2012) | assist e gol di testa fino al 2022 | no | no |
| Formazioni | 81.197 partite | 535 partite | no | no |
| Eventi (gol, cartellini, cambi) | sì | sì | no | no |
| Trofei | no (tabella vuota) | derivabili dai risultati | no | no |

# M02 — Mondiali maschili 1930–2002

Stato al 20 dicembre 2026, branch `feat/m02-mondiali-storici`. Decisione in `SPEC.md` §0.16.

## Fonte e versione

- Fjelstul World Cup Database, `https://github.com/jfjelstul/worldcup`, commit `35a8667f518b07469182ae16d35574dd0e7a00fb`: lo stesso già fissato per le formazioni dal 2006.
- Licenza: CC BY-SA 4.0, dichiarata nel README di quel commit («The Fjelstul World Cup Database and the worldcup package are both published under a CC-BY-SA 4.0 license»). Il repository non ha un file `LICENSE` separato. Il sito WorldCups.ai dello stesso autore distribuisce una versione più recente con licenza CC BY-NC-SA: non è usato.
- File letti (sha256 in `about.files` di `data/static/wc_history.json`): `tournaments`, `matches`, `goals`, `penalty_kicks`, `squads`, `player_appearances`, `players`, `manager_appointments`, `award_winners`, `tournament_standings`.
- Disponibili nella fonte e non caricati: `bookings` (1.387 righe nel perimetro), `substitutions` (3.512), `managers`, `group_standings`, `team_appearances`, `qualified_teams`.

## Conteggi (riprodotti sui CSV originali con DuckDB)

| Misura | Verifica indipendente | Ricontata | Nel file |
|---|---|---|---|
| Tornei | 17 | 17 | 17 |
| Partite | 644 | 644 | 644 |
| Eventi gol | 1.916 | 1.916 (29 autogol, 141 rigori) | 1.916 |
| Convocazioni | 7.198 | 7.198 (5.790 persone) | 7.198 |
| Presenze | 11.515 | 11.515 (9.768 da titolare, 1.747 da subentrato) | 11.515 |
| Gruppi partita-squadra con 11 titolari | 888 | 888 su 888 | 888 |
| Rigori di serie | — | 153 (109 segnati) | 153 |

- Le presenze cominciano con il Mondiale 1970 (32 partite), come nella verifica indipendente.
- Numeri di maglia: assenti (0 nella fonte) per 1930, 1934, 1938 e 1950; presenti dal 1954.
- Nessuna differenza rispetto ai conteggi di riferimento: la versione fissata non è cambiata.
- Controllo interno: in ogni partita i gol dell'elenco coincidono con il punteggio (test).

## Perimetro

- Elenco esplicito di 17 ID (`WC-1930` … `WC-2002`). La fonte contiene anche `WC-1991`, `WC-1995`, `WC-1999`, `WC-2003` e seguenti, che sono Mondiali femminili con lo stesso schema: un filtro per anno li avrebbe presi.
- Le righe fuori elenco si scartano mentre si legge il CSV; il file statico, il silver, le release e i pacchetti non le vedono mai. La copia grezza dei CSV resta solo nella cache privata della run (`data/cache/intl`, mai versionata né pubblicata), come già per le formazioni dal 2006.
- Due controlli fermano la costruzione: un torneo dell'elenco che la fonte non chiama «Men's», o una persona con `female` diverso da 0. Nel perimetro: 0 giocatrici.

## Identità

| | Persone |
|---|---|
| Totale (una per `player_id` della fonte) | 5.790 |
| Riconciliate con un ID Transfermarkt | 118 |
| Nuove (`x:p:…`) | 5.672 |
| Ambigue, mai usate come risposta | 155 |
| Scartate | 0 |
| In attesa di revisione (collegamenti `candidate` nel crosswalk) | 118 |

- Riconciliazione: nome e data di nascita uguali a un solo giocatore Transfermarkt, oppure la stessa coppia già legata in `intl_lineups.json`. Nessun collegamento per somiglianza di nome. Non dipende da Reep.
- Sono poche (118) perché Transfermarkt nel dataset ha solo chi ha giocato dal 2012 in poi.
- Ambigue: 37 gruppi di omonimi dentro il file e 78 persone senza data di nascita. Restano nel file con il proprio ID, distinte.
- Nazionali scomparse o rinominate restano distinte, con il nome della fonte: Germania Ovest, Germania Est, Unione Sovietica, Jugoslavia, Cecoslovacchia, Zaire, Indie Orientali Olandesi.

## Domande

Totale delle domande statiche: 20.894 prima, **21.217** dopo (+323). L'Incrocio resta un universo di 167.742.163 griglie teoriche e non è contato.

La cifra «20.895» del report M00 era lo stesso insieme più l'unico oggetto del pacchetto dell'Incrocio (il suo universo), che il rapporto di parità conta come un elemento: 20.894 + 1.

Cifre definitive dopo la revisione finale (`m02-revisione.md`). La prima versione della PR ne contava 330: la revisione ha tolto i fatti ripetuti (15 domande sulla Scarpa d'oro uguali al capocannoniere, 5 liste dell'Asta e una classifica del Dischetto duplicate, una Maglia doppia) e ha aggiunto 13 formazioni.

| Gioco | Pubblicate prima | Nuove | Pacchetto (KB) |
|---|---|---|---|
| Tiro Secco | 6.552 | 150 | 5.031 → 5.120 |
| L'Asta | 1.500 | 76 | 2.374 → 2.500 |
| La Formazione | 1.157 | 38 | 3.381 → 3.493 |
| Testa a Testa | 1.607 | 31 | 2.583 → 2.628 |
| Dal Dischetto | 1.350 | 21 | 2.204 → 2.237 |
| La Maglia | 1.500 | 4 | 1.142 → 1.145 |
| La Decina | 1.097 | 3 | 1.712 → 1.717 |

- Domande approvate: 0 perse, 0 modificate, stesso ordine. Duplicati tra le nuove: 0.
- `entities.json`: 7.778 → 8.291 voci (780 → 833 KB). 148 persone usate solo dalle domande storiche non entrano nell'indice dei nomi perché il loro nome o cognome toglierebbe una risposta a un giocatore già presente (SPEC §0.16).
- **La Maglia è satura**: le nazionali sono già al 14,7% del pacchetto e il limite è il 15%, quindi entrano solo 4 numeri storici su 185 candidati. Per averne di più serve una decisione: alzare la quota delle nazionali nella Maglia o ridurre quelle dal 2006.
- Non coinvolti: Mercato, Giramondo, Bandiere, Stemma, Figurina (niente nazionali, per regola) e L'Incrocio (vedi SPEC §0.16).

### Esempi reali

- Tiro Secco: «Chi ha segnato nella finale dei Mondiali del 1990, Germania Ovest-Argentina?» → Andreas Brehme.
- Tiro Secco: «Chi è stato il miglior marcatore dei Mondiali del 1978?» → Mario Kempes (6 gol).
- Tiro Secco: «Quale di questi giocatori era titolare dell'Argentina nella finale dei Mondiali del 1978?» → Mario Kempes.
- L'Asta: «I titolari dell'Italia in semifinale dei Mondiali 1970» (11 risposte: Albertosi, Facchetti, Riva, De Sisti…).
- La Decina: «Marcatori dell'Inghilterra: Mondiali 1982–2002» (15 risposte: Lineker, Shearer, Beckham, Owen…).
- Dal Dischetto: «I 10 migliori marcatori: Mondiali 1930–2002» (Gerd Müller 14, Just Fontaine 13, Pelé 12).
- Testa a Testa: «Gol ai Mondiali (1930–2002)»: Kempes 6 · Lineker 10 · Rensenbrink 6 · Rummenigge 9…
- La Formazione: Argentina-Italia 1-1 (semifinale 1990), Italia-Francia 0-0 (quarti 1998), Argentina-Germania Ovest 3-2 (finale 1986).
- La Maglia: «Che numero di maglia aveva Lothar Matthäus con la Germania Ovest ai Mondiali 1990?» → 10.

### Formazioni

- Partite a eliminazione diretta dal 1970 al 2002 con le presenze: 96.
- **Usabili: 38** (elenco in `m02-revisione.md`): 29 a eliminazione diretta e 9 della seconda fase a gironi del 1974, 1978 e 1982 tra due grandi nazionali (`DECIDING_GROUPS`).
- Escluse: 56 perché non sono tra grandi nazionali né semifinali o finali (stessa regola dei Mondiali 2006–2012); 15 perché i due undici non sono bilanciati o hanno troppo pochi giocatori noti (regola di `lineup_item`). Un omonimo con ID e data di nascita propri non esclude più la partita (`sure_in_lineup`).
- Le posizioni sono per linea (portiere, difesa, centrocampo, attacco), come per i Mondiali dal 2006; il modulo non è dichiarato perché la fonte non lo dà.
- Prima del 1970 la fonte ha solo le rose: nessuna formazione viene costruita.

## Copertura prima e dopo

| | Prima | Dopo |
|---|---|---|
| Mondiali con partite e marcatori | 2006–2026 | 1930–2026 |
| Mondiali con formazioni | 2006–2022 | 1970–2022 |
| Mondiali con rose complete | nessuno | 1930–2002 |
| `silver.trophies` | 0 righe | 34 (vincitrice e finalista di 17 edizioni) |
| Partite nel silver | 144.961 | 145.605 |

Matrice completa fonte × competizione × stagione × dominio: `m02-copertura.md` (riassunto) e `m02-copertura.csv` (860 righe), rigenerabili con `python -m trivela_data.platform.coverage_matrix`.

## Verifiche

- Suite dati: 204 superati, 2 saltati (21 test nuovi in `test_wc_history.py`).
- Candidate da magazzino vuoto: parità `additive`, gold identico al bronze, nessuna eccezione richiesta.
- Due rigenerazioni dei pacchetti: file identici byte per byte.
- Test esistenti toccati, tutti per estensione e non per allentamento:
  - `test_formazione_only_iconic_matches`: ammette il generatore `wc_formazione` e ne verifica le regole;
  - `test_national_teams_are_a_small_share_of_every_game`: il limite del 15% resta com'era e vale anche con le domande storiche; il tetto della famiglia `nazionali` del Tiro Secco resta 600 e le domande storiche si contano a parte (al più 180);
  - `test_national_questions_only_on_finished_tournaments_and_known_players`: per i generatori `wc_…` gli anni ammessi sono 1954–2002 (maglie) e 1970–2002 (formazioni); per gli altri resta 2006–2026;
  - `test_no_question_lost_against_the_approved_baseline_of_the_default_branch`: ora legge il contenuto approvato allo stesso riferimento git della baseline. Senza questa correzione il test falliva su qualunque PR che aggiunge domande.

## Limiti e rischi

- La quota delle domande storiche nel Tiro Secco (180 oltre il tetto della famiglia) è una regola nuova: va confermata dal proprietario.
- CC BY-SA 4.0: le domande che usano questi dati e il file sono condivisi alla stessa licenza. Va tenuto presente per un futuro modello a pagamento.
- La fama dei giocatori storici è stimata da ciò che hanno fatto ai Mondiali (gol, presenze, finali, premi), non da un profilo: può sottostimare chi è famoso per la carriera di club.
- Le prove locali vanno sempre fatte da magazzino vuoto: su un magazzino già usato il ripristino dei metadati toglie i collegamenti privati di stadi e allenatori e il gold non coincide. Sui runner non succede.
- Reep è ancora irraggiungibile: resta alla versione approvata.

## Rollback

1. Dopo il merge: «Revert» della PR su GitHub e merge della PR di revert. Il job `approve` ricostruisce lo stato precedente e ripubblica i pacchetti di prima.
2. In alternativa, dalla release approvata precedente: `uv run python -m trivela_data.platform restore --tag <tag> --app-data` (`docs/data-pipeline/rollback.md`).
3. I dispositivi che hanno già visto domande storiche conservano solo i loro ID tra le «già viste»: nessun effetto.

## Punto di ripresa

Tutto il lavoro è nei commit del branch. Comandi per rifare le verifiche da zero:

```bash
cd data && rm -rf warehouse && git checkout origin/main -- ../apps/web/public/data baseline state
```

```bash
uv run python -m trivela_data.platform candidate
```

```bash
TRIVELA_TM_DB=$PWD/warehouse/gold/transfermarkt_compat.duckdb uv run pytest
```

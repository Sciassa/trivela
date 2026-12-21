# M02 — Revisione finale dei Mondiali storici 1930–2002 (PR #43)

Revisione chiesta dal proprietario sul commit `80a2ec0`, con le decisioni A, B e C già approvate (quota storica del Tiro Secco fino a 180 domande, estensioni dei tre test di `test_packs.py`, parità letta allo stesso riferimento della baseline approvata). Le domande della baseline approvata su `main` non sono state toccate: 0 perse, 0 cambiate, stesso ordine in tutti i 13 pacchetti.

## 1. Revisione qualitativa delle domande nuove

Sono state rilette tutte le domande storiche (330 nella versione `80a2ec0`) con script sui pacchetti e controlli puntuali sulla fonte.

| Controllo | Esito |
|---|---|
| Risposte, date, testo coerente con il fatto chiesto | corretti; il 1950 (girone finale, nessuna finale) non ha domande «di finale», solo vincitore, sede e marcatori |
| Ex aequo | capocannonieri a pari merito: la domanda accetta ciascuno; classifiche con rango condiviso al 10° posto (convenzione del progetto) |
| Autogol | mai un gol del giocatore (test esistente) |
| Rigori della serie finale | mai un gol, mai «chi ha segnato» (test esistente) |
| Nomi delle nazionali | tutti tradotti; Germania (1934, 1938, 1994–2002) e Germania Ovest restano distinte come nella fonte; Unione Sovietica, Jugoslavia (anche 1998), Cecoslovacchia, Indie Orientali Olandesi, Zaire con il nome dell'epoca |
| Più nazionali | Monti (Argentina 1930, Italia 1934) e Puskás (Ungheria 1954, Spagna 1962) sono la stessa persona con le due nazionali; Prosinečki somma i gol con Jugoslavia e Croazia in Testa a Testa (fatto vero e unico); nelle finali 1930 e 1934 Monti compare solo come distrattore, e non ha segnato |
| Convocato, sceso in campo, titolare | fatti diversi, mai confusi (rose dal 1930, presenze dal 1970, titolari dove la fonte li dà) |
| Numeri di maglia | 1930–1950 senza numero: nessuna domanda; `0` mai un numero |
| Omonimi di epoche diverse e soprannomi brasiliani | una persona `amb` non è mai una risposta; i soprannomi (Pelé, Zico, Garrincha, Didi…) sono il nome della fonte; un nome storico non toglie mai un nome a un giocatore già presente (sezione 2) |

## 2. Problemi reali trovati e corretti

| Problema | Correzione | Effetto |
|---|---|---|
| 15 domande sulla Scarpa d'oro identiche al capocannoniere (stesso fatto, due domande) | la Scarpa d'oro non ha più una domanda propria (`wc_premio` chiede solo il Pallone d'oro) | −15 Tiro Secco |
| Distrattori dei commissari tecnici sempre uguali (Pozzo, Suppici) | distrattori tra i ct delle altre campioni, ordinati per vicinanza d'anno | testi diversi, stessa risposta |
| 5 liste dell'Asta uguali sotto due titoli (titolari identici in semifinale e finale: Brasile 1970, Italia 1970, Argentina 1986, Brasile 1994; Germania 1994–2002 due volte) | `add_set` scarta un insieme già pubblicato; la finale tiene la sua lista | −5 Asta |
| 1 classifica del Dischetto uguale sotto due finestre (Paesi Bassi 1934–1998 e 1974–1998) | `add_rank` scarta una classifica già pubblicata | −1 Dischetto |
| La stessa persona con lo stesso numero sotto due nomi della nazionale nella Maglia | deduplica per (persona, numero) | Maglia sempre a 4 |
| **Regressione del giudice delle risposte**: 76 giocatori già presenti perdevano l'accettazione del solo cognome, perché un omonimo storico entrava nell'indice dei nomi (es. Maldini, Coutinho, Falcao, Pelé, Walker, Ancelotti) | `generate.build_entities`: una persona usata solo da domande storiche entra nell'indice solo se nessuna sua chiave (nome, alias, cognome normalizzati come `packages/matcher`) è già usata da un'altra voce; 148 persone restano fuori dall'indice (le loro domande sono a scelta multipla o accettano il nome intero dal `display`) | 0 cognomi persi su 13.651 controllati |
| Il rapporto di parità non bloccava la rinomina di un'entità approvata né il cambio di tipo | `entity_content`: nome approvato perso (a meno di accenti e maiuscole, e se non è tra gli alias) o tipo cambiato sono fatti persi | blocca, con test |
| Formazioni con un omonimo dichiarato (ID e data di nascita propri) escluse | `sure_in_lineup` ammette l'omonimo `homonym`, mai `unsure` | +4 partite |

Domande nuove dopo la revisione: **323** (Tiro Secco 150, Asta 76, Formazione 38, Testa a Testa 31, Dischetto 21, Maglia 4, Decina 3).

## 3. Formazioni storiche

Criterio editoriale (`gen_mondiali.formazione`, SPEC §0.16):
- partite a eliminazione diretta dal 1970 (prima la fonte non ha le presenze) tra due grandi nazionali, oppure semifinali e finali;
- dalla revisione anche la **seconda fase a gironi decisiva** del 1974, 1978 e 1982 (`DECIDING_GROUPS`: i gironi che davano la finale), solo tra due grandi nazionali. Mai i gironi iniziali.
- `lineup_item` bilancia i cinque da trovare; una persona `unsure` esclude la partita.

Le posizioni sono per linea (portiere, difesa, centrocampo, attacco) dai ruoli della fonte; il **modulo non c'è** perché la fonte non lo dà (vedi sezione 13).

| # | Anno | Turno | Partita | Criterio | Persone con ID Transfermarkt | |
|---|---|---|---|---|---|---|
| 1 | 1970 | quarti di finale | Germania Ovest-Inghilterra 3-2 dopo i supplementari | eliminazione diretta | 0/22 |  |
| 2 | 1970 | semifinale | Italia-Germania Ovest 4-3 dopo i supplementari | eliminazione diretta | 0/22 |  |
| 3 | 1970 | semifinale | Brasile-Uruguay 3-1 | eliminazione diretta | 0/22 |  |
| 4 | 1970 | finale | Brasile-Italia 4-1 | eliminazione diretta | 0/22 |  |
| 5 | 1974 | seconda fase a gironi | Paesi Bassi-Brasile 2-0 | gironi decisivi, due grandi nazionali | 0/22 | nuova |
| 6 | 1974 | finale | Paesi Bassi-Germania Ovest 1-2 | eliminazione diretta | 0/22 |  |
| 7 | 1978 | seconda fase a gironi | Italia-Germania Ovest 0-0 | gironi decisivi, due grandi nazionali | 0/22 | nuova |
| 8 | 1978 | seconda fase a gironi | Argentina-Brasile 0-0 | gironi decisivi, due grandi nazionali | 0/22 | nuova |
| 9 | 1978 | seconda fase a gironi | Paesi Bassi-Germania Ovest 2-2 | gironi decisivi, due grandi nazionali | 0/22 | nuova |
| 10 | 1978 | seconda fase a gironi | Italia-Paesi Bassi 1-2 | gironi decisivi, due grandi nazionali | 0/22 | nuova |
| 11 | 1978 | finale | Argentina-Paesi Bassi 3-1 dopo i supplementari | eliminazione diretta | 0/22 |  |
| 12 | 1982 | seconda fase a gironi | Italia-Argentina 2-1 | gironi decisivi, due grandi nazionali | 0/22 | nuova |
| 13 | 1982 | seconda fase a gironi | Germania Ovest-Inghilterra 0-0 | gironi decisivi, due grandi nazionali | 0/22 | nuova |
| 14 | 1982 | seconda fase a gironi | Argentina-Brasile 1-3 | gironi decisivi, due grandi nazionali | 0/22 | nuova |
| 15 | 1982 | seconda fase a gironi | Italia-Brasile 3-2 | gironi decisivi, due grandi nazionali | 0/22 | nuova |
| 16 | 1982 | semifinale | Polonia-Italia 0-2 | eliminazione diretta | 0/22 |  |
| 17 | 1982 | semifinale | Germania Ovest-Francia 3-3 (Germania Ovest ai rigori) | eliminazione diretta | 0/22 |  |
| 18 | 1982 | finale | Italia-Germania Ovest 3-1 | eliminazione diretta | 0/22 |  |
| 19 | 1986 | ottavi di finale | Italia-Francia 0-2 | eliminazione diretta | 0/22 |  |
| 20 | 1986 | quarti di finale | Brasile-Francia 1-1 (Francia ai rigori) | eliminazione diretta | 0/22 | nuova |
| 21 | 1986 | quarti di finale | Argentina-Inghilterra 2-1 | eliminazione diretta | 0/22 | nuova |
| 22 | 1986 | semifinale | Francia-Germania Ovest 0-2 | eliminazione diretta | 0/22 |  |
| 23 | 1986 | semifinale | Argentina-Belgio 2-0 | eliminazione diretta | 0/22 |  |
| 24 | 1986 | finale | Argentina-Germania Ovest 3-2 | eliminazione diretta | 0/22 |  |
| 25 | 1990 | ottavi di finale | Germania Ovest-Paesi Bassi 2-1 | eliminazione diretta | 0/22 |  |
| 26 | 1990 | ottavi di finale | Brasile-Argentina 0-1 | eliminazione diretta | 0/22 |  |
| 27 | 1990 | semifinale | Argentina-Italia 1-1 (Argentina ai rigori) | eliminazione diretta | 0/22 |  |
| 28 | 1990 | finale per il terzo posto | Italia-Inghilterra 2-1 | eliminazione diretta | 0/22 | nuova |
| 29 | 1990 | finale | Germania Ovest-Argentina 1-0 | eliminazione diretta | 0/22 |  |
| 30 | 1994 | quarti di finale | Italia-Spagna 2-1 | eliminazione diretta | 0/22 | nuova |
| 31 | 1994 | quarti di finale | Paesi Bassi-Brasile 2-3 | eliminazione diretta | 0/22 |  |
| 32 | 1994 | finale | Brasile-Italia 0-0 (Brasile ai rigori) | eliminazione diretta | 0/22 |  |
| 33 | 1998 | ottavi di finale | Argentina-Inghilterra 2-2 (Argentina ai rigori) | eliminazione diretta | 5/22 |  |
| 34 | 1998 | quarti di finale | Italia-Francia 0-0 (Francia ai rigori) | eliminazione diretta | 1/22 |  |
| 35 | 1998 | quarti di finale | Paesi Bassi-Argentina 2-1 | eliminazione diretta | 2/22 |  |
| 36 | 1998 | finale | Brasile-Francia 0-3 | eliminazione diretta | 2/22 |  |
| 37 | 2002 | quarti di finale | Inghilterra-Brasile 1-2 | eliminazione diretta | 7/22 |  |
| 38 | 2002 | finale | Germania-Brasile 0-2 | eliminazione diretta | 6/22 |  |

Le 10 partite iconiche richieste sono tutte presenti: Italia–Germania Ovest 1970 (n. 2), Brasile–Italia 1970 (4), Italia–Brasile 1982 (15), Italia–Germania Ovest 1982 (18), Argentina–Inghilterra 1986 (21), Argentina–Germania Ovest 1986 (24), Italia–Argentina 1990 (27), Brasile–Italia 1994 (32), Francia–Brasile 1998 (36), Brasile–Germania 2002 (38). Prima della revisione mancavano Italia–Brasile 1982 (girone) e Argentina–Inghilterra 1986 (omonimi Brown e Burruchaga).

Escluse: 56 partite non tra grandi nazionali né semifinali o finali, 15 non bilanciate da `lineup_item`.

Le identità Transfermarkt compaiono solo dal 1998 (il dataset copre chi ha giocato dal 2012). Il cognome scritto da solo non basta per chi ha un omonimo moderno nell'indice (Burruchaga, Gallego, Jansen, Silva, López, Ruggeri, Luque, Maldini, Brown): serve il nome intero, come per i cognomi ambigui moderni. Il nome intero, anche senza accenti, è sempre accettato (verificato con il motore vero su tutte le 38).

### Collaudo (emulato)

Playwright con Chromium, solo le domande `wc_formazione` (`ONLY_GEN=formazione:wc_formazione`): 360×640 e 390×844 in verticale con tastiera chiusa e aperta e rivelazione, telefono orizzontale, tablet, PC 1366×768. `audit.txt` vuoto (nessuna parola spezzata o etichetta su più righe), nessun `undefined`, `null` o segnaposto, nessuna sovrapposizione (distanza minima 0,12 tra i sei centrocampisti dei Paesi Bassi 1994). Le pulsantiere delle stanze (`tools/pads.mjs`) non sono state rilanciate: motore e frontend non sono cambiati e la stanza usa la stessa vista. Nessun dispositivo reale.

**Difetto trovato e corretto (con l'autorizzazione del proprietario)**: senza modulo l'intestazione mostrava «Italia ()» (`GameView.tsx`, intestazione della squadra) e il prompt della risposta «Italia () · trovati…». Su `main` tutte le formazioni hanno il modulo, quindi il difetto nasceva da questa PR. Ora le due posizioni usano la stessa funzione `teamLabel` (`apps/web/src/games/lineupLabel.ts`): «Italia (3-5-2)» con il modulo, «Italia» se il modulo è assente, vuoto, `null` o fatto di soli spazi. Dati, generatori, motore, stanze e disposizione in campo non sono cambiati.

Verifiche della correzione:
- `lineupLabel.test.ts`: con modulo, con spazi attorno, vuoto, solo spazi, `null`, `undefined`.
- `tools/shots.mjs` segnala nell'`audit.txt` ogni parentesi vuota nel testo della pagina, prompt nascosti compresi: sulla versione precedente trovava «Argentina ()» in tutti e 4 gli screenshot verticali; dopo la correzione l'audit è vuoto.
- DOM letto con il telefono in orizzontale e la tastiera aperta (unico caso in cui il prompt è a schermo): formazione storica «Brasile · trovati 0/5 · Brasile-Francia 0-3», intestazione «Brasile»; formazione con modulo «Spagna (4-4-2) · trovati 0/5 · Spagna-Portogallo 1-0», intestazione «Spagna (4-4-2)».
- Screenshot dopo la correzione: 360×640 e 390×844 in verticale con tastiera chiusa e aperta, telefono orizzontale, PC; formazioni con modulo (Mondiali dal 2006) su 390×844, telefono orizzontale e PC; pulsantiere di una stanza con due iPhone su una formazione storica (`ONLY_GEN` anche in `tools/pads.mjs`), con la tastiera del telefono e con quella 8-bit.

Osservazione, fuori dal perimetro della correzione: con la tastiera aperta in verticale il campo si accorcia, e quando una squadra ha un libero (ruolo della fonte, tra portiere e difesa) la sua etichetta «???» tocca la maglia del portiere (Italia–Inghilterra 1990). Si legge ancora; su PC e con la tastiera chiusa le distanze sono normali. È un possibile ritocco futuro della disposizione, che il brief di questa correzione esclude.

## 4. Quote

- La soglia `0.155` del test è su `main` dal commit `03e8639` (v17): il 15% (`NAT_SHARE`) più il mezzo punto di arrotondamento dei pacchetti piccoli. Non è stata cambiata.
- Quota delle nazionali per entità (`comp:FIWC`/`comp:EURO`) dopo la revisione: Tiro Secco 11,2%, Asta 13,9%, Formazione 15,0% (0,1498), Maglia 15,0% (0,1496), Testa a Testa 10,2%, Dischetto 5,0%, Decina 3,3%.
- Nei giochi diversi dal Tiro Secco il passaggio storico entra solo nello spazio libero, `min(HIST_CAPS, (15%·N − nazionali)/(1 − 15%))`: per costruzione non supera mai il 15%, anche con espansioni future.
- Tiro Secco: il tag `nazionali` (750 domande) e il conteggio per entità (748) differiscono di poco: 15 domande hanno l'entità senza il tag e 17 il tag senza entità (totali Transfermarkt). Con il tetto della famiglia (600) e la quota storica (180) il massimo teorico è circa 780 su 6.700, l'11,6%: una nuova espansione storica non può superare il 15% senza cambiare uno dei due tetti, cosa che il test vede.

## 5. Maglia e Decina

Imbuto della Maglia (7.198 convocazioni 1930–2002): 1.188 senza numero (1930–1950) → 5.565 sotto la notorietà richiesta → 1 identità ambigua → 187 con il numero classico del ruolo → **257 candidate**, 182 dopo la deduplica per persona e numero → 1 oltre il limite di due maglie per giocatore → **spazio nella quota: 4** (le nazionali sono già al 14,73% di 1.500) → pubblicate Bertoni 1978 (4), Matthäus 1990 (10), Paolo Rossi 1978 (21), Arie Haan 1978 (9).

La Decina chiede liste di 14–17 risposte: solo 3 delle 76 liste storiche hanno quella dimensione, e sono pubblicate tutte (spazio 154, tetto 20).

Fattibilità di separare la dimensione del catalogo dalla probabilità di estrazione (solo valutazione, nessuna modifica): il sorteggio (`sampleVaried`) pesca un generatore in proporzione alle domande che gli restano, e `GENERATOR_WEIGHTS` esiste già per il Mercato. Pubblicare più domande storiche con un peso ridotto si può fare senza toccare il motore solo aggiungendo pesi per generatore anche a Maglia e Decina; ma la quota del 15% è oggi definita sul catalogo, non sull'estrazione, e cambiarla è una decisione del proprietario (SPEC §4.17). Va trattata in un'attività separata.

## 6. Identità dei grandi giocatori

| Giocatore | Nome Fjelstul | ID Fjelstul | ID canonico | Transfermarkt | Wikidata | Stato | Mondiali (convocazioni) | Alias del gioco | Omonimi nel file |
|---|---|---|---|---|---|---|---|---|---|
| Pelé | Pelé | P-38906 | `x:p:ec65d805c1` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1958, 1962, 1966, 1970 | — | 0 |
| Diego Maradona | Diego Maradona | P-80404 | `x:p:aa8e29722e` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1982, 1986, 1990, 1994 | — | 0 |
| Johan Cruijff | Johan Cruyff | P-50564 | `x:p:470505677f` | — | Q17163 (solo albo premi) | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1974 | — | 0 |
| Franz Beckenbauer | Franz Beckenbauer | P-72864 | `x:p:159cc70b23` | — | Q4457 (solo albo premi) | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1966, 1970, 1974 | — | 0 |
| Gerd Müller | Gerd Müller | P-72441 | `x:p:40e7b7b3e6` | — | Q43744 (solo albo premi) | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1970, 1974 | — | 0 |
| Michel Platini | Michel Platini | P-08939 | `x:p:520ba542ee` | — | Q4261 (solo albo premi) | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1978, 1982, 1986 | — | 0 |
| Zico | Zico | P-37483 | `x:p:4e643e8961` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1978, 1982, 1986 | — | 0 |
| Paolo Rossi | Paolo Rossi | P-91717 | `x:p:1628efe319` | — | Q178628 (solo albo premi) | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1978, 1982, 1986 | — | 0 |
| Dino Zoff | Dino Zoff | P-48831 | `x:p:0bb4561c15` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1970, 1974, 1978, 1982 | — | 0 |
| Roberto Baggio | Roberto Baggio | P-78756 | `x:p:574f9f8cc0` | — | Q67964 (solo albo premi) | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1990, 1994, 1998 | — | 0 |
| Paolo Maldini | Paolo Maldini | P-43222 | `x:p:f7ea74ea01` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1990, 1994, 1998, 2002 | — | 0 |
| Franco Baresi | Franco Baresi | P-42920 | `x:p:f65992bd66` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1982, 1990, 1994 | — | 0 |
| Ronaldo Nazário | Ronaldo | P-62722 | `tm:p:3140` | 3140 | Q529207 | collegato a Transfermarkt (nome + data di nascita, candidato unico) | 1994, 1998, 2002 | — | 0 |
| Romário | Romário | P-61251 | `x:p:f46a3ab6de` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1990, 1994 | — | 0 |
| Ronaldinho | Ronaldinho | P-57361 | `x:p:43d4117c67` | — | Q39444 (solo albo premi) | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 2002 | — | 0 |
| Rivaldo | Rivaldo | P-74261 | `x:p:f60c93818e` | — | Q483577 (solo albo premi) | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1998, 2002 | — | 0 |
| Cafu | Cafu | P-91718 | `x:p:81b4342352` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1994, 1998, 2002 | — | 0 |
| Roberto Carlos | Roberto Carlos | P-85176 | `x:p:9a24324e70` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1998, 2002 | — | 0 |
| Zinédine Zidane | Zinedine Zidane | P-56430 | `tm:p:3111` | 3111 | Q1835 | collegato a Transfermarkt (nome + data di nascita, candidato unico) | 1998, 2002 | — | 0 |
| Zinédine Zidane | Djamel Zidane | P-42885 | `x:p:2f8d52d58e` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1982, 1986 | (non usato in domande) | 0 |
| Thierry Henry | Thierry Henry | P-51395 | `tm:p:3207` | 3207 | Q45901 | collegato a Transfermarkt (nome + data di nascita, candidato unico) | 1998, 2002 | — | 0 |
| Lothar Matthäus | Lothar Matthäus | P-49502 | `x:p:f591daa21b` | — | Q36386 (solo albo premi) | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1982, 1986, 1990, 1994, 1998 | — | 0 |
| Gabriel Batistuta | Gabriel Batistuta | P-84542 | `x:p:6f9c125b55` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1994, 1998, 2002 | — | 0 |
| Dennis Bergkamp | Dennis Bergkamp | P-22409 | `x:p:72d9165f67` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1994, 1998 | — | 0 |
| Alessandro Del Piero | Alessandro Del Piero | P-83836 | `x:p:2faf2c25c0` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1998, 2002 | — | 0 |
| Francesco Totti | Francesco Totti | P-42038 | `tm:p:5958` | 5958 | Q20110 | collegato a Transfermarkt (nome + data di nascita, candidato unico) | 2002 | — | 0 |
| Gianluigi Buffon | Gianluigi Buffon | P-11392 | `tm:p:5023` | 5023 | — | collegato a Transfermarkt (nome + data di nascita, candidato unico) | 1998, 2002 | — | 0 |
| Gianluigi Buffon | Lorenzo Buffon | P-95875 | `x:p:b832cc3fd7` | — | — | identità Fjelstul (nessun profilo Transfermarkt nel dataset) | 1962 | (non usato in domande) | 0 |

- 5 su 26 sono collegati a Transfermarkt (nome e data di nascita uguali a un solo giocatore, mai il solo nome): Ronaldo, Zidane, Henry, Totti, Buffon. Gli altri hanno un ID `x:p:` stabile derivato dall'ID Fjelstul, perché Transfermarkt nel dataset copre solo chi ha giocato dal 2012.
- Wikidata è noto solo dall'albo dei premi (Cruijff, Beckenbauer, Gerd Müller, Platini, Paolo Rossi, Roberto Baggio, Ronaldinho, Rivaldo, Matthäus): non è un collegamento verificato con l'identità Fjelstul e non entra nel crosswalk.
- Nessun duplicato: Djamel Zidane e Lorenzo Buffon sono persone diverse con ID propri. Nessuna entità del gioco ha alias.

## 7. Analisi preparatoria per L'Incrocio (nessuna modifica)

| Gruppo | Persone | Con ID Transfermarkt | Già nell'universo di L'Incrocio | Con carriera Wikidata |
|---|---|---|---|---|
| Convocati 1930–2002 | 5.790 (5.635 sicuri) | 118 | 58 | 79 |
| Scesi in campo dal 1970 | 2.904 | 100 | 50 | 62 |
| Marcatori | 962 | 37 | 13 | 17 |
| Rosa delle campioni | 353 | 6 | 2 | 2 |
| Capocannonieri | 23 | 1 | 0 | 0 |

ID Transfermarkt per edizione: 0 fino al 1990, 4 nel 1994, 24 nel 1998, 114 nel 2002.

- Un criterio «ha giocato il Mondiale X» incrociato con i club darebbe caselle risolvibili in pratica solo per 1998 e 2002: fino al 1994 quasi nessun convocato ha club noti, quindi le caselle resterebbero sotto le 3 risposte richieste.
- Servono prima le carriere dei giocatori storici da una fonte con licenza e collegamento per ID (Wikidata P2446 o simili), e un criterio nuovo in `gen_incrocio.py`; il motore (`makeGrid`) non richiede modifiche.
- Rischio: griglie irrisolvibili se i criteri storici entrano prima delle carriere. Dipendenza: l'attività sulle carriere storiche dei club (vedi `m02-audit-fonti.md`).

## 8. Controprove della parità (fixture temporanee)

`test_platform.py::test_the_ref_of_the_approved_baseline_still_blocks_every_loss` copia i pacchetti in una cartella temporanea, applica una modifica e la misura contro la baseline letta allo stesso riferimento Git (`TRIVELA_APPROVED_REF`, in locale `origin/main`). I dati di produzione non vengono toccati.

| Caso | Esito atteso | Esito |
|---|---|---|
| domanda nuova | passa | passa |
| domanda approvata rimossa | blocca | blocca |
| risposta cambiata | blocca | blocca |
| alias rimosso (alias fittizio aggiunto alla baseline letta, perché nessuna entità ne ha) | blocca | blocca |
| associazione di L'Incrocio rimossa | blocca | blocca |
| entità approvata rinominata | blocca | blocca (prima della revisione passava come «informazione nuova») |

## 9. Conteggio definitivo

| Gioco | `main` | PR #43 | Nuove |
|---|---|---|---|
| Tiro Secco | 6.552 | 6.702 | +150 |
| Mercato | 1.857 | 1.857 | 0 |
| La Decina | 1.097 | 1.100 | +3 |
| Dal Dischetto | 1.350 | 1.371 | +21 |
| La Formazione | 1.157 | 1.195 | +38 |
| Giramondo | 1.800 | 1.800 | 0 |
| L'Asta | 1.500 | 1.576 | +76 |
| La Maglia | 1.500 | 1.504 | +4 |
| Testa a Testa | 1.607 | 1.638 | +31 |
| Le Bandiere | 1.500 | 1.500 | 0 |
| Indovina lo Stemma | 539 | 539 | 0 |
| Indovina la Figurina | 435 | 435 | 0 |
| L'Incrocio | universo di 167.742.163 griglie | invariato | 0 |
| **Totale statico** | **20.894** | **21.217** | **+323** |

Tiro Secco per generatore: titolare in finale 36, marcatore in finale 28, vincitore 17, sede 17, finalista 16, capocannoniere 15, ct 14, Pallone d'oro 7. `entities.json`: 7.778 → 8.291 voci.

## 10. Prestazioni

| File | `main` | PR #43 | gzip `main` | gzip PR #43 |
|---|---|---|---|---|
| `games/tiro_secco.json` | 5.152 KB | 5.244 KB | 774 KB | 786 KB |
| `games/formazione.json` | 3.462 KB | 3.577 KB | 543 KB | 562 KB |
| `games/asta.json` | 2.431 KB | 2.561 KB | 559 KB | 584 KB |
| `games/testa_a_testa.json` | 2.646 KB | 2.692 KB | 413 KB | 418 KB |
| `games/dischetto.json` | 2.258 KB | 2.291 KB | 417 KB | 422 KB |
| `games/decina.json` | 1.754 KB | 1.759 KB | 383 KB | 385 KB |
| `games/maglia.json` | 1.170 KB | 1.173 KB | 124 KB | 125 KB |
| `entities.json` (indice dei nomi, anche sulle pulsantiere) | 800 KB | 854 KB | 143 KB | 153 KB |
| `manifest.json` | 22 KB | 23 KB | 4 KB | 5 KB |
| **Totale** | | **+477 KB** | | **+78 KB** |

- Precache dell'app invariata: 13 voci, 821,82 KiB (`pnpm build`); pacchetti e indice non sono nella precache, come prima.
- Lo Schermo scarica solo i giochi sorteggiati: il caso peggiore (Tiro Secco + Formazione + Asta) cresce di circa 56 KB compressi.
- ID: tutti quelli approvati sono invariati; i nuovi sono hash stabili del generatore e dei parametri, le persone storiche hanno ID `x:p:` stabili dall'ID Fjelstul.
- App installata e aggiornamento: meccanismo invariato (`version.json`, «AGGIORNA»); non provato su un'app installata reale.
- Altri giochi: pacchetti di Mercato, Giramondo, Bandiere, Stemma, Figurina e L'Incrocio identici byte per byte.

## 11. Rischi residui

- Risolto: «Italia ()» nelle 38 formazioni storiche (sezione 3), corretto con `teamLabel`.
- P2: con la tastiera aperta in verticale l'etichetta del libero può toccare la maglia del portiere (sezione 3); attività futura sulla disposizione.
- P2: cognomi storici con un omonimo moderno chiedono il nome intero (comportamento già previsto per i cognomi ambigui).
- P2: le parole con un errore di battitura vicine a un nome storico non sono state verificate una per una; il correttore resta una funzione pura dell'indice globale (invariante 4).
- P2: Maglia e Decina restano piccole per ragioni strutturali (quota e lunghezza delle liste), non per i dati.
- P2: Reep restituisce 404 e la candidate riusa la versione approvata (problema noto della fonte, `m00-diagnosi.md`).

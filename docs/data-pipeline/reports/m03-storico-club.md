# M03 — Storia dei club italiani, partita per partita

Stato al 23 dicembre 2026, branch `feat/m03-storico-partite`. Decisione in `SPEC.md` §0.17.

**In breve.** I gol di Totti con la Roma, contati partita per partita dal 1992/93, sono **307, come il dato ufficiale del club**. La Serie A a girone unico è completa come partite (28.896 su 28.896, 1929/30–2025/26). La classifica all-time della Roma in tutte le competizioni ha gli stessi undici nomi di quella ufficiale, otto con lo stesso numero di gol: gli altri tre differiscono di uno. Per questo **nessuna domanda usa «della storia»**: si pubblicano solo classifiche e liste della Serie A certe fino all'ultimo posto, con le stagioni scritte nel testo.

## A. Fonti

Inventario e verdetti in [m03-fonti.md](m03-fonti.md). In produzione entra una sola fonte nuova, `wikipedia_it_clubs`: 1.989 voci di stagione di 69 club della Wikipedia in italiano (CC BY-SA 4.0), a revisioni fissate, con identità da Wikidata (CC0). Nessun file è stato preso dai siti che lo vietano.

## B. schochastics/football-data

Analisi in [m03-fonti.md](m03-fonti.md), sezione 3. I risultati nazionali coprono 1.258.127 partite, ma per l'Italia solo la Serie A; i gol della Serie A partono dal 1990/91 e non distinguono gli autogol. La licenza dichiarata (ODC-BY) riguarda la banca dati, e l'origine dei gol porta quasi certamente a siti che ne vietano il riuso. **Usata solo come controllo, mai nei dati.**

Il controllo sulla Roma in Serie A dà gli stessi risultati salvo due partite: Torino–Roma 1933/34 (3-6 nelle voci, 3-1 in schochastics) e Alessandria–Roma 1934/35 (1-6 contro 1-1).

## C. La Roma partita per partita

| Competizione | Stagioni | Partite attese | Acquisite | Marcatori completi | A tavolino | In conflitto | Incomplete |
|---|---|---|---|---|---|---|---|
| Serie A | 93 | 3152 | 3152 | 3122 | 8 | 21 | 1 |
| Coppa Italia | 77 | 333 + 15 non verificabili | 355 | 348 | 4 | 1 | 2 |
| Coppa UEFA/Europa League | 22 | 187 + 8 non verificabili | 196 | 196 | 0 | 0 | 0 |
| Coppa dei Campioni/Champions League | 13 | 111 | 111 | 110 | 1 | 0 | 0 |
| coppe minori e tornei amichevoli | 13 | 55 + 12 non verificabili | 69 | 68 | 0 | 1 | 0 |
| Divisione Nazionale | 2 | 50 | 48 | 43 | 0 | 5 | 0 |
| Serie B | 1 | 38 | 38 | 38 | 0 | 0 | 0 |
| Coppa delle Fiere | 7 | 38 | 38 | 38 | 0 | 0 | 0 |
| Divisione Nazionale 1945-1946 | 1 | 34 | 34 | 34 | 0 | 0 | 0 |
| campionati di guerra | 2 | 32 | 32 | 32 | 0 | 0 | 0 |
| Coppa delle Coppe | 6 | 20 + 9 non verificabili | 29 | 29 | 0 | 0 | 0 |
| Coppa CONI | 1 | 14 | 16 | 14 | 0 | 2 | 0 |
| Conference League | 1 | 14 | 15 | 15 | 0 | 0 | 0 |
| Coppa dell'Europa Centrale | 3 | 10 | 10 | 10 | 0 | 0 | 0 |
| Supercoppa italiana | 6 | 4 + 2 non verificabili | 6 | 6 | 0 | 0 | 0 |
| Serie C | 1 | 0 + 2 non verificabili | 2 | 2 | 0 | 0 | 0 |
| spareggi di Serie A | 1 | 0 + 1 non verificabili | 1 | 1 | 0 | 0 | 0 |
| non classificata | 1 | 1 | 0 | 0 | 0 | 0 | 0 |

- «Attese»: in Serie A dalla formula del campionato, che non dipende dalla fonte; altrove dalla tabella riassuntiva della stessa voce, quindi un controllo **non indipendente**.
- Totali ufficiali: campionati nazionali (Divisione Nazionale e Serie B comprese), Coppa Italia, Supercoppa, Coppa CONI e coppe europee. Tornei di guerra, coppe minori e amichevoli si conservano a parte e non si sommano.

## D. Matrice di copertura

[m03-copertura.csv](m03-copertura.csv): 13 club, una riga per stagione e competizione, con partite attese, acquisite, marcatori completi, conflitti e stato. Formazioni, presenze, cambi, cartellini e assist sono **assenti** prima del 2012/13.

| Club | Stagioni di Serie A | Partite di Serie A | con marcatori completi | Partite ufficiali | con marcatori completi | Totali aperti in Serie A | Totali aperti in tutto |
|---|---|---|---|---|---|---|---|
| Roma | 93 | 3152 | 3122 | 4051 | 4006 | 16 | 44 |
| Lazio | 83 | 2852 | 2816 | 3960 | 3905 | 21 | 56 |
| Juventus | 93 | 3152 | 3103 | 4289 | 4230 | 40 | 90 |
| Inter | 94 | 3190 | 3172 | 4213 | 4187 | 14 | 42 |
| Milan | 92 | 3130 | 3097 | 4174 | 4134 | 15 | 38 |
| Napoli | 80 | 2698 | 2651 | 3946 | 3882 | 28 | 65 |
| Fiorentina | 88 | 2990 | 2962 | 3898 | 3855 | 35 | 79 |
| Torino | 82 | 2762 | 2737 | 3845 | 3810 | 18 | 68 |
| Atalanta | 65 | 2264 | 2249 | 3808 | 3778 | 13 | 55 |
| Bologna | 79 | 2688 | 2666 | 3771 | 3687 | 13 | 60 |
| Parma | 29 | 1046 | 1041 | 3786 | 3761 | 5 | 162 |
| Sampdoria | 66 | 2278 | 2231 | 3224 | 3164 | 40 | 70 |
| Genoa | 58 | 2010 | 1971 | 3719 | 3654 | 24 | 65 |

«Totale aperto» = i gol di un giocatore in una stagione e competizione che le partite e la tabella della voce raccontano in modo diverso. Per il Parma dipendono quasi tutti dalle serie minori.

## E–F. Francesco Totti

| Competizione | Contati | Ufficiali |
|---|---|---|
| Serie A | 250 | 250 |
| Coppa Italia | 18 | 18 |
| Coppe europee | 38 (Champions 17, UEFA/Europa League 21) | 38 |
| Supercoppa italiana | 1 | 1 |
| **Totale** | **307** | **307** |

- Il club pubblica Coppa Italia e Supercoppa solo come somma (19 gol); la divisione viene dalla voce del giocatore.
- **CFR Cluj–Roma 1-3, 26 novembre 2008**: nella voce della Roma Brighi 11' e 64', Totti 23', Koné 30'. Coincide con la UEFA.
- Le **786 presenze non si possono ricostruire**: nessuna fonte libera dà le formazioni di tutte le partite.

## G. I marcatori della Roma, tutte le competizioni ufficiali

| Giocatore | Contati | Ufficiali | Differenza | Che cosa lo spiega |
|---|---|---|---|---|
| Francesco Totti | 307 | 307 | 0 | |
| Roberto Pruzzo | 138 | 138 | 0 | |
| Edin Džeko | 119 | 119 | 0 | |
| Amedeo Amadei | 110 | 111 | −1 | un gol in Novara–Roma di Coppa Italia 1940/41, decisa a tavolino: per la nostra regola non conta. Ipotesi, non prova: il club non pubblica il dettaglio |
| Rodolfo Volk | 104 | 105 | −1 | le voci discordano su quattro partite (due del 1928/29, due del 1930/31). Il club stesso ha scritto 105 nel 2023 e 106 nel 2020 |
| Pedro Manfredini | 104 | 104 | 0 | |
| Vincenzo Montella | 101 | 102 | −1 | **non spiegata**. Nella Coppa Italia 2006/07 le partite danno 3 gol e la tabella della voce 2 |
| Abel Balbo | 87 | 87 | 0 | |
| Marco Delvecchio | 83 | 83 | 0 | in Coppa UEFA 2000/01 la tabella ne dà uno in più |
| Dino da Costa | 79 | 79 | 0 | un gol a tavolino (Roma–Alessandria 1958/59) non contato |
| Giuseppe Giannini | 75 | 75 | 0 | |

I valori ufficiali sono quelli del club al 21 aprile 2023, letti tramite estratti di ricerca. Nessun conteggio è stato corretto per farlo coincidere.

Altri riscontri:
- i **54 capocannonieri** della Serie A pubblicati (1946/47–2011/12, solo dove il primo posto è unico e certo): i nove nei test coincidono, gol compresi, con un elenco scritto a mano nel test. L'albo completo non è stato confrontato con una fonte esterna in questa attività;
- dal 2012/13, in una versione precedente del file, 3.844 righe giocatore-stagione su 3.908 (98,4%) uguali a Transfermarkt.

## H. Che cosa manca

- [m03-lacune-partite.csv](m03-lacune-partite.csv): 508 partite dei 13 club con risultato o marcatori in conflitto, incompleti o decise a tavolino.
- [m03-totali-aperti.csv](m03-totali-aperti.csv): 956 totali aperti.
- **Roma, partite**: 2 della Divisione Nazionale 1927/28 e una del 1988/89 che la tabella della voce dichiara senza competizione riconoscibile. In 9 stagioni di coppa le partite trovate sono più di quelle dichiarate dalla tabella: le cause non sono state esaminate una per una.
- **Serie A, marcatori**: 313 partite su 28.896 non sono certe (216 in conflitto, 97 incomplete), un terzo negli anni Cinquanta. Bastano a tenere aperti Nordahl (221–233), Altafini (216–226), Piola (272–274) e Amadei: finché restano così, niente classifica dal 1929/30.

## I. Riuso per altri club

Nessuna riga di codice nomina la Roma. Un club è una voce dell'elenco `history/clubs.py`; una partita fra due club si legge due volte e si scrive una. Lo stesso percorso ha prodotto i 13 club della matrice e altri 56.

```bash
cd data && uv run python -m trivela_data.history scorers --club lazio --comp IT1
```

```bash
cd data && uv run python -m trivela_data.history report --club inter
```

## J. Europei storici

Vedi [m04-europei-storici.md](m04-europei-storici.md): 173 partite, 426 gol, 179 domande.

## K. Stagione 2026/27

Studio in [m03-stagione-2627.md](m03-stagione-2627.md): risultati e marcatori si possono coprire gratis con le voci dei 20 club (160 partite su 160 con lo stesso risultato nelle due voci). Formazioni, presenze e valori no. Nessun dato della stagione in corso è nei pacchetti.

## L. Domande, test e riproducibilità

**484 domande nuove**, tutte sulla Serie A a girone unico; nessuna domanda esistente persa o cambiata.

| Gioco | Domande | Nuove | Generatori | Pacchetto |
|---|---|---|---|---|
| Tiro Secco | 6702 → 6962 | 260 | `st_bomber_club` 206, `st_capocannoniere` 54 | 5.24 → 5.41 MB |
| Dal Dischetto | 1371 → 1451 | 80 | `st_dis_club` 53, `st_dis_serie_a` 4, `st_dis_stagione` 23 | 2.29 → 2.42 MB |
| L'Asta | 1576 → 1666 | 90 | `st_set_doppi` 39, `st_set_gol_club` 39, `st_set_gol_serie_a` 12 | 2.56 → 2.70 MB |
| La Decina | 1100 → 1114 | 14 | `st_set_doppi` 8, `st_set_gol_club` 5, `st_set_gol_serie_a` 1 | 1.76 → 1.78 MB |
| Testa a Testa | 1638 → 1678 | 40 | `st_testa_gol` 40 | 2.69 → 2.75 MB |

`entities.json`, che le pulsantiere scaricano, passa da 8.291 a 8.608 voci (854 → 887 KB). Nessuna voce nuova usa un nome o un cognome già presente.

Esempi:
- **Tiro Secco**: «Chi fu il capocannoniere della Serie A 1958/59?» → Antonio Angelillo (33 gol).
- **Dal Dischetto**: «I 10 migliori marcatori della Roma in Serie A (dal 1990/91 al 1999/00)» → Balbo 78, Delvecchio 50, Totti 43…
- **L'Asta**: «Giocatori con almeno 5 gol in Serie A sia con il Milan sia con il Bologna (dal 1929/30 al 2025/26)».
- **La Decina**: «Giocatori con almeno 5 gol in Serie A sia con la Juventus sia con la Fiorentina (dal 1929/30 al 2025/26)».
- **Testa a Testa**: «Gol in Serie A (dal 1980/81 al 2025/26)».

Formazione, Maglia, Giramondo e L'Incrocio non sono toccati: servirebbero formazioni, numeri di maglia o carriere complete.

**Il giudice delle risposte**, provato con il correttore vero dell'app su tutte le risposte di Dischetto, Asta e Decina: ogni nome intero è riconosciuto per la persona giusta. Circa il 10% delle risposte richiede il nome intero, perché il cognome da solo indica già un giocatore di oggi (Enrico Chiesa, David Trezeguet). La prova ha scoperto due difetti, corretti: i giocatori poi diventati allenatori (Montella, Mancini, Inzaghi) erano chiesti con un ID che l'indice non conosceva, e «Federico Chiesa» poteva essere preso per il padre.

**Test** (`tests/test_club_history.py`): lettura dei tabellini, unione delle due voci, conflitti, gare a tavolino, identità, formula del campionato, Totti e i marcatori della Roma, certezza dei numeri pubblicati, quota, finestre dichiarate, perimetro maschile.

**Riproducibilità**: il file si ricostruisce identico, byte per byte, dalle sue revisioni fissate (test dedicato, dove la cache delle voci esiste; in CI è saltato). Le stagioni sono concluse: nulla da aggiornare a mano.

## M. Prossimi passi, in ordine di valore

1. **Chiudere i conflitti della Serie A** degli anni Cinquanta con una terza fonte libera: sblocca le classifiche dal 1929/30 e L'Incrocio storico.
2. **Stagione 2026/27**: adattatore incrementale sulle stesse voci, con ammissione dopo 72 ore, due voci concordi e PR quotidiana.
3. **Finali**: le voci delle finali di Coppa Italia, Supercoppa e coppe europee danno le formazioni; circa 28 riguardano la Roma.
4. **Grandi club europei**: stesso percorso, con le voci della Wikipedia in inglese.
5. **Formazioni prima del 2012**: servono permessi di `calcio-seriea.net`, `almanaccogiallorosso.it` o la verifica della licenza di LazioWiki. È una decisione del proprietario.

## Limiti

- **Due voci non sono sempre due testimoni**: spesso il tabellino è copiato dall'una all'altra. L'accordo scopre le modifiche fatte in una sola voce, non un errore copiato in entrambe. La tabella dei marcatori della stagione è un terzo controllo, ma della stessa fonte.
- Coppe europee e turni contro club non italiani stanno in **una sola voce**.
- Per 2.223 persone manca l'elemento Wikidata: i loro gol contano nelle somme, ma non sono mai una risposta.

# MANITA — Specifica di prodotto e architettura

> Dalla v30 il gioco si chiama **MANITA** (§0.15). Il repository, i pacchetti e gli identificatori tecnici restano `trivela`.

> Documento di riferimento del progetto. Ogni decisione di design o architettura che cambia va aggiornata qui **prima** di essere implementata.
> Stato: **v21 — account con username e password (online, §0.11), avatar in pixel art e 3D con sei trofei, nuova Home in stile gioco per telefono, squadre 1 contro 2 e 2 contro 2 anche con quattro telefoni in sala d'attesa, chiave separata per la Regia, animazioni più fluide (§14.4–14.6). Restano valide le decisioni della v20: 13 giochi, partite anche in verticale, Serie A al centro, nazionali e premi, domande che non si ripetono, stanze senza server, tastiera di gioco, timer a scelta (vedi §0.6, che prevale sulle sezioni precedenti). Vincolo: tutto gratuito.**

---

## 0. Visione e principi non negoziabili

**TRIVELA** (trivela + trivia) è un quiz calcistico arcade **1 contro 1** per veri maniaci del calcio, giocabile su qualsiasi combinazione di dispositivi (1, 2 o 3 schermi), con estetica pixel-art anni '80, colonna sonora chiptune ed effetti 8-bit. Le partite possono essere inserite in un **Torneo** con Classifica Generale.

Principi che nessuna feature può violare:

| # | Principio | Conseguenza pratica |
|---|---|---|
| P1 | **Zero fatti non verificati.** Nell'app entra solo ciò che è calcolato su dati affidabili e coerenti. | Una sola fonte uniforme con controlli di completezza (§0.5, §0.6). Nessun LLM, né in gioco né nella pipeline. |
| P2 | **Niente è contestabile.** | Nessun pulsante "contesta", "segnala errore" o override tra giocatori. Regole di accettazione fisse e pubblicate (§10). Statistiche sempre con definizione e data di aggiornamento. |
| P3 | **L'aiuto ortografico non dà alcuna informazione sulla risposta.** | È un correttore, non un completatore; è funzione pura del solo testo digitato (§10.3). Proprietà testata in CI. |
| P4 | *(rimosso con la v5: l'argomento a piacere non esiste più, §0.6)* | — |
| P5 | **Domande "da maniaco", mai da quiz generalista.** | Archetipi (§8.6), filtro di curiosità, distrattori verificati. |
| P6 | **Identità originale.** | Nessun nome, logo, persona reale o testata giornalistica reale usati come branding. Il conduttore è un ruolo generico; il giornale è di fantasia. |
| P7 | **Fonti usate nel rispetto dei loro termini.** | Nessuno scraping massivo di siti che lo vietano (§8.1). |

---

## 0.1 Decisioni della v1 (vincolo "tutto gratis")

Queste decisioni prevalgono sul resto del documento dove c'è contrasto.

| Tema | Decisione v1 |
|---|---|
| Fonti | Solo fonti gratuite e aperte: **openfootball** (pubblico dominio), **Wikipedia/Wikidata** (famiglia *wikimedia*), **StatsBomb Open Data**. Nessuna API a pagamento (livello B rimosso). I siti di livello C (Transfermarkt, Sky Sport, UEFA, FBref…) restano riferimenti per la verifica manuale, mai scaricati in massa. |
| Perimetro dati | **Fasi finali dei Mondiali FIFA 1930–2026**: è l'unico ambito in cui oggi esistono almeno due famiglie gratuite indipendenti con partite, marcatori al minuto, formazioni e rose. Serie A e club entreranno quando avranno una seconda fonte gratuita verificabile. |
| Verifica | Regola delle due famiglie invariata. In più vale l'**attestazione referenziata**: una dichiarazione Wikidata che cita esplicitamente una fonte esterna (es. data di nascita con riferimento a un database calcistico o a un'autorità bibliografica) conta come seconda famiglia; il riferimento viene mostrato tra le fonti. |
| Completezza | Elenchi, classifiche e insiemi (Decina, Dischetto, Asta, Intruso) si generano **solo dove i dati sono completi** (tutte le partite o tutte le rose dell'ambito verificate), così una risposta giusta non può mai essere rifiutata. |
| Il Mercato | Nessuna fonte gratuita fornisce cifre di trasferimento verificabili su due famiglie: **0 istanze**, il gioco è escluso dal sorteggio finché non esisterà una fonte idonea. |
| Il Giramondo | Diventa la **"carriera mondiale"**: club di appartenenza a ogni Mondiale disputato, ruolo, numeri di maglia, nazionale. |
| Il Filo Rosso | Compagni = stessa rosa nello stesso torneo (rose verificate). |
| La Formazione | Ruoli dalle rose ufficiali (concordanti), senza stringa del modulo tattico (non verificabile). |
| L'Intruso | Il legame si sceglie sempre fra 4 opzioni, in tutte le modalità. |
| Argomento libero | Interpretazione **deterministica nel browser** (n-grammi + indice entità + anni/stagioni/decenni); espansione sul grafo dei collegamenti; nessun LLM. Se i dati del perimetro non bastano, l'argomento viene allargato e la schermata lo dichiara. |
| LLM | Nessun LLM né in gioco né nella pipeline (costo). L'archivio redazionale YAML resta disponibile per aneddoti inseriti a mano, sempre con due famiglie. |
| Database | Niente Postgres: la pipeline produce `data/build/graph.json` e i pacchetti statici in `apps/web/public/packs/`. |
| Più dispositivi | **Server Node gratuito in rete locale** (`pnpm server`) che serve app e stanze WebSocket sulla stessa porta. L'adattatore Cloudflare Durable Objects è rimandato. |

## 0.2 Contenuti della v1 (snapshot 2026-11-11)

Verifica incrociata sulle fasi finali dei Mondiali 1930–2026: 1002 risultati concordanti, 906 partite con marcatori concordanti (723 anche nei minuti), 1185 formazioni titolari concordanti, 9606 voci di rosa verificate, 8410 giocatori arricchiti da Wikidata (6654 con data di nascita referenziata). I dati in disaccordo tra le fonti sono esclusi.

| Gioco | Istanze |
|---|---|
| Tiro Secco | 6397 |
| Prima Pagina | 550 |
| Il Mercato | 0 |
| La Decina | 22 |
| Dal Dischetto | 2 |
| La Formazione | 37 |
| La Cassaforte | 1929 |
| Il Giramondo | 98 |
| Il Frame | 279 |
| L'Intruso | 87 |
| L'Asta | 143 |
| Il Filo Rosso | 81 |
| Il Mappamondo | 421 |
| La Maglia | 2500 |
| **Totale** | **12546** |

Limiti noti: Il Mercato è vuoto (nessuna fonte gratuita verificabile per le cifre); Dal Dischetto e La Formazione hanno poche istanze perché richiedono dati completi su un intero perimetro; circa 940 titoli Wikipedia non sono stati risolti in Wikidata per i limiti di richieste (restano con un identificativo Wikipedia e senza etichetta italiana).

## 0.3 Decisione v2: una fonte autorevole per dominio (sostituisce la regola delle due famiglie)

Decisione del committente (novembre 2026): la doppia fonte concorde era troppo restrittiva. Da ora:

| Dominio | Fonte autorevole | Copertura reale |
|---|---|---|
| Trasferimenti e cifre, altezze, date di nascita, presenze, tabellini (formazioni, moduli, marcatori al minuto, arbitri, capitani, numeri) | **Transfermarkt** (dataset `dcaribou/transfermarkt-datasets`, file DuckDB su R2) | partite/eventi/presenze **2012/13 – 2025/26** (+ Mondiali); trasferimenti con cifra quasi tutti dal 2004 |
| Fasi finali dei Mondiali 1930–2026 | openfootball + Wikipedia (già verificati in v1) | completa |
| Nazionali: risultati 1872 – oggi | **martj42/international_results** (CC0) | completa per i risultati; i marcatori sono incompleti nei primi decenni e non si usano per classifiche "di sempre" |
| Stagione in corso 2026/27 | **open-matchday** (aggiornato ogni giorno; uso non commerciale) | risultati, primo tempo, calendario (i minuti dei gol non indicano il marcatore) |
| Etichette italiane, luogo di nascita e coordinate | **Wikidata** in blocco via SPARQL (proprietà P2446 = ID Transfermarkt) | giocatori con valore di mercato rilevante |
| Aneddoti (`content/`) | una fonte citata con frase testuale, **verificata automaticamente** (frase presente nella pagina, oppure query sui dati) | 10 pubblicate, 11 in bozza |

Regole che restano: si scartano i record con campi mancanti o incompleti (es. partite in cui gli eventi-gol non tornano con il risultato); classifiche e insiemi **dichiarano sempre il perimetro** (competizione e stagioni), così le risposte non sono contestabili; nessun dato inventato.

Il "1990" indicato come inizio per le statistiche granulari non è raggiungibile con le fonti gratuite disponibili: il dataset Transfermarkt parte dalla stagione 2012/13. Per il periodo precedente restano i Mondiali (verificati) e i risultati delle nazionali.

**Aggiornamento dei dati (v11.1):** solo a mano, con `pnpm data:sync` (riscarica il dataset se è cambiato e rigenera i pacchetti), in una sessione dedicata. La GitHub Action settimanale `sync-data.yml` è stata **tolta**: il dataset è fermo al **6 luglio 2026** e quella data è scritta nei testi («dati al 6 luglio 2026»), nei limiti dei generatori (trasferimenti fino al 2026-07-06) e in `SNAPSHOT`. Un aggiornamento automatico avrebbe prodotto domande con fatti più recenti della data dichiarata (un «non ha mai segnato» falso dopo un gol di settembre) e avrebbe rimescolato i pacchetti di Asta, Formazione e Giramondo, che la rigenerazione cambia senza motivo. Prima di aggiornare il dataset vanno spostate tutte queste date insieme e ricontrollati i pacchetti.

Contenuti dopo la v2:

| Gioco | Istanze |
|---|---|
| tiro_secco | 8389 |
| prima_pagina | 1681 |
| mercato | 1740 |
| decina | 40 |
| dischetto | 66 |
| formazione | 637 |
| cassaforte | 5520 |
| giramondo | 867 |
| frame | 1212 |
| intruso | 338 |
| asta | 245 |
| filo_rosso | 281 |
| mappamondo | 1221 |
| maglia | 5000 |
| **Totale** | **27237** |

## 0.4 Decisione v3: fonti storiche, domande inedite, notorietà, caricamento a richiesta

**Fonti aggiunte** (tutte gratuite, su GitHub):

| Fonte | Uso | Limiti verificati |
|---|---|---|
| `ewenme/transfers` (Transfermarkt, 1992–2022) | Il Mercato 1992–2011 | serve la nazionalità dai profili salimt: abbinamento nome + anno di nascita, scartati i casi ambigui |
| `salimt/football-datasets` (Transfermarkt) | Il Giramondo (carriere storiche), nazionalità, valore di mercato massimo | presenze stagionali, presenze in Nazionale e compagni di squadra **incompleti** (es. Serie A 1995/96 con 236 gol totali; Baggio, Riva, Meazza, Piola assenti dalle presenze azzurre; nessun dato compagni per Totti/Maldini/Zanetti): **non usati per classifiche** |
| StatsBomb Open Data | finali di Champions 1999–2019, Europei 2020/2024 (fase a eliminazione), Serie A 1986/87 e 2015/16 (big match) | solo le partite pubblicate da StatsBomb |
| `jalapic/engsoccerdata` | calendario Serie A 1929–2011: "unica partita giocata di …" | solo risultati e date |
| `jfjelstul/worldcup` | CT e premi individuali di ogni Mondiale | — |

**Domande inedite.** L'archivio `content/` è stato svuotato. Un filtro (`postprocess.SHOW_FINGERPRINTS`) scarta ogni domanda generata che riproduce i casi già visti negli episodi usati come ispirazione.

**Filtro notorietà.** Un giocatore può essere protagonista di una domanda solo se: valore di mercato massimo ≥ 10 milioni €, oppure ≥ 80 presenze o ≥ 20 gol tra Top 5 campionati e Champions League, oppure ≥ 15 sitelink su Wikidata. Per La Maglia servono anche ≥ 25 partite con quel numero (≥ 10 per i numeri iconici 7, 9, 10, 11, 45, 77, 80, 88, 99); si tengono le 1.200 domande sui giocatori più noti.

**Caricamento a richiesta.** I dati sono in `apps/web/public/data/`: `manifest.json`, `entities.json`, `topics.json`, `teammates.json` e `games/<id>.json`. Lo Schermo scarica all'avvio solo manifest, indice e argomenti; dopo il sorteggio scarica i 5 giochi estratti. Regia e pulsantiere non scaricano dati di gioco (le risposte le giudica il server).

**GitHub Pages.** `.github/workflows/pages.yml` pubblica `apps/web/dist` a ogni push su `main`. Su Pages è disponibile la modalità a schermo singolo; la modalità multi-dispositivo richiede il server locale (WebSocket).

| Gioco | Istanze |
|---|---|
| tiro_secco | 9174 |
| prima_pagina | 1625 |
| mercato | 1401 |
| decina | 39 |
| dischetto | 64 |
| formazione | 751 |
| cassaforte | 5761 |
| giramondo | 1542 |
| frame | 1325 |
| intruso | 316 |
| asta | 241 |
| filo_rosso | 280 |
| mappamondo | 1220 |
| maglia | 1200 |
| **Totale** | **24939** |

## 0.5 Decisione v4: una sola fonte (Transfermarkt)

Decisione del committente (novembre 2026): semplificazione radicale. **Tutti i giochi usano solo il dataset Transfermarkt** `dcaribou/transfermarkt-datasets`. Le fonti di §0.3–§0.4 (openfootball, Wikipedia/Wikidata, StatsBomb, martj42, open-matchday, engsoccerdata, Fjelstul, ewenme, salimt) e l'archivio redazionale `content/` sono stati rimossi. Questa sezione prevale su §0.1–§0.4.

- **Aggiornamento automatico**: dalla v18 il workflow `data-update.yml` riscaricava il dataset il 3 di ogni mese, rigenerava i pacchetti e apriva una pull request. Dalla v29 lo sostituisce l'aggiornamento **quotidiano** della piattaforma dati (§0.14): fonti versionate, controlli, release verificate, pull request `dati/aggiornamento` da rileggere e unire (mai un push diretto su `main`). Con la generazione riproducibile (§16) un giorno senza dati nuovi non propone nulla.
- **Copertura:** stagioni 2012/13–2025/26 di Serie A, Premier League, LaLiga, Bundesliga, Ligue 1, Champions, Europa e Conference League, Coppa Italia e Supercoppe; Mondiali 2006–2026 (gironi 2026); Europei 2008–2024; trasferimenti con cifra (quasi tutti dal 2004). Si perdono gli anni precedenti, la Serie B, le amichevoli e qualificazioni delle Nazionali e la stagione 2026/27 (il dataset si ferma al 6 luglio 2026).
- **Coerenza:** si scartano le partite in cui gli eventi-gol non tornano con il risultato (nel dataset i rigori delle serie finali sono sommati ai gol).
- **Il Mappamondo** è vuoto: Transfermarkt non fornisce coordinate. Il gioco è escluso dal sorteggio finché non si decide una fonte geografica.
- **Filtro notorietà:** valore di mercato massimo ≥ 10 mln € oppure ≥ 80 presenze o ≥ 20 gol tra Top 5 campionati e Champions League (il criterio sui sitelink Wikidata cade con Wikidata).
- **SofaScore:** valutato e scartato. L'API non è pubblica e scaricarla richiederebbe di aggirare la protezione anti-bot. Si potrà integrare solo con una licenza.

| Gioco | Istanze |
|---|---|
| tiro_secco | 1662 |
| prima_pagina | 1242 |
| mercato | 1306 |
| decina | 17 |
| dischetto | 62 |
| formazione | 553 |
| cassaforte | 3892 |
| giramondo | 763 |
| frame | 1064 |
| intruso | 231 |
| asta | 98 |
| filo_rosso | 196 |
| mappamondo | 0 |
| maglia | 1200 |
| **Totale** | **12286** |

---

## 0.6 Decisione v5/v6/v7: 8 giochi, niente argomento, round brevi, stanze senza server

> **v28** (dicembre 2026), dopo un'altra prova su iPhone:
> - **Tastiera del telefono** (§10.4, decisione dell'utente): sui touch le risposte si scrivono di nuovo con la tastiera del sistema, che **all'inizio di ogni gioco è chiusa** e si apre toccando il campo. Mentre si scrive il gioco si rimpicciolisce e resta intero sopra i tasti, senza le parti che non servono a scrivere. La tastiera 8-bit resta come opzione nelle Impostazioni.
> - **Nessun testo a capo** (§12.11, §14): etichette, intestazioni e pulsanti stanno su una riga (`FitLine`); `tools/shots.mjs` lo controlla su cinque formati di telefono.
> - **L'Incrocio** (§4.18): griglia 4×4 a caselle quadrate con intestazioni corte (icona, nome, didascalia) e cognomi nelle caselle.
> - **Schermata START e Home in verticale** (§2): logo che non esce mai dai bordi, pallone che rimbalza; Home senza spazi vuoti, con le modalità sempre in vista.
> - Il cambio di nome dell'app è rimandato: quando ci sarà, «trivela» sparirà dall'interfaccia (il logo `Logo`/`GAME_TITLE` è già pronto per un nome qualsiasi).
>
> **v27** (dicembre 2026), dopo una prova su iPhone 14 Pro in verticale:
> - **Correttore e cognomi con particella** (§10.3): «di francesco» propone Eusebio e Federico Di Francesco, «de zerbi» Roberto De Zerbi; «francesco» da solo non propone più Eusebio.
> - **Verticale più leggibile** (§12.11): tela delle partite larga 640 unità invece di 720; il tabellone non scende mai sotto il 90% e scorre invece di rimpicciolirsi (con la tastiera aperta il testo restava di pochi pixel); barra dei punteggi con i nomi interi; via lo «0» che compariva in alto a sinistra.
> - **Tastiera di gioco** (§10.4): l'esito «GIUSTO/SBAGLIATO» copre per un attimo la striscia dei suggerimenti invece del campo di risposta; il campo si porta da solo sopra i tasti anche nelle partite; i nomi in più nella striscia sfumano a destra.
> - **iPhone installato** (§12.6): palco misurato sull'altezza piena dello schermo, niente fascia scura vicino alla barra della Home; barre delle pagine opache.

> **v26** (dicembre 2026):
> - **Trasferimento vero o falso tolto** dal Tiro Secco (decisione dell'utente, §4.1): sei famiglie, sempre quattro opzioni.
> - **Mondiale 2026 completo** da openfootball, controllato su Transfermarkt (§0.12): campione, fase a eliminazione diretta, Top 10 e insiemi dei Mondiali 2006–2026. Assist e gol di testa restano al 2022; Formazione e Maglia del 2026 restano sui gironi.
> - **Carriere da Wikidata**, controllate su Transfermarkt (§0.13): L'Incrocio accetta i passaggi che il dataset non conosce (Luca Toni alla Juventus nel 2011), solo come risposte in più; Il Giramondo scarta le carriere con un buco che Wikidata dimostra.

> **v25** (dicembre 2026): **revisione delle domande** (rapporto completo pubblicato a parte; le scelte aperte sono in §19).
> - **Nazionalità**: Transfermarkt chiama la Turchia sia «Turkey» sia «Türkiye». Ne uscivano due liste con lo stesso titolo («turchi del Galatasaray») e risposte diverse, e due criteri «Turchia» nell'Incrocio. Ora un solo nome per Paese (`tm_core.NAT_ALIAS`), e un titolo ha sempre un solo insieme di risposte (test).
> - **Record del Tiro Secco** (§4.2): «quale di questi difensori…» vale solo se era difensore **in quella partita** (ruolo della formazione) e lo è ancora oggi. Prima contava solo il ruolo di oggi (Llorente, centrocampista nel 2020/21). «Tre espulsi»: le opzioni sbagliate vengono dalle stagioni più vicine a quella giusta, non dal 2012/13.
> - **Nazionali** (§4.17): chi ha tirato nella serie di rigori non è mai un'opzione sbagliata di «chi ha segnato» (Dybala nella finale del 2022).
> - **La Decina** (§4.4): nuove liste «almeno N gol» e «almeno N presenze» con una squadra, con N scelto perché i nomi siano 14–17. Nessun tipo di lista occupa più del 30% dello spazio del gioco (`GEN_SHARE`): prima «20 presenze in una stagione» e «tutti i marcatori» erano l'86%. Il gioco passa da 1400 a 1100 liste, di 19 tipi.
> - **La Formazione** (§4.6): anche gli **ottavi di Champions League** tra due grandi club, o con almeno 5 gol, o 3 di scarto: 1152 formazioni (erano 1032) e 813 partite diverse (erano 693).
> - **Il Giramondo**: tetto da 1400 a 1800 carriere.

> **v24** (dicembre 2026): **squadre e statistiche separate** (decisioni dell'utente).
> - **Colori e nomi** (§3.10): niente più «squadra ciano» e «squadra magenta»: ogni lato sceglie un colore e un secondo colore da una tavolozza; chi gioca in due sceglie anche il nome della squadra, chi gioca da solo usa il proprio nome. In tutte le modalità.
> - **Statistiche personali e di squadra** (§0.11): le partite da solo contano per la persona, quelle in due per la squadra (la coppia di account); in squadra con un ospite non contano. Storico delle ultime 10 partite, profilo diviso in PERSONALE e SQUADRE. Tutto si aggiorna da solo; le statistiche sono ripartite da zero.
> - **Trofei di squadra** in 3D, accanto ai sei personali, anche loro ora in 3D (§14.4).

> **v23** (dicembre 2026):
> - **Sfida a distanza** (§12.13): ognuno sul proprio dispositivo e con il proprio account, 1 contro 1, 1 contro 2 o 2 contro 2, senza Schermo.
> - Asta e Formazione: il tempo guadagnato non supera il tempo pieno, ogni errore toglie 5 s (§4.6, §4.7). L'Incrocio: tris +5, fine dopo 10 turni, nomi leggibili nelle caselle prese (§4.18).

> **v22** (novembre 2026): **il telefono in verticale, da solo o come pulsantiera**, dopo una partita 1 contro 2 provata dall'utente su iPhone.
> - La pagina non scivola più: il campo delle risposte sui touch non è un `<input>` (iPhone faceva scorrere la pagina fino a lui e la lasciava spostata in alto, con uno spazio vuoto in basso e i tocchi che prendevano il tasto sopra), e partite e pulsantiere bloccano lo scorrimento del documento (§10.4).
> - L'audio non si presenta più a iOS come un lettore musicale (l'indicatore nella Dynamic Island): sessione «ambient», audio sospeso quando tace, e mai audio su pulsantiere e Regia (§13).
> - Pulsantiera con l'impaginazione verticale delle partite (L'Incrocio non è più tagliato); in verticale le liste di Decina, Dal Dischetto e Asta diventano quadratini del colore di chi ha indovinato, con il nome tenendo premuto; barra dei punteggi a misura fissa; schermata finale con chi vince, il punteggio su una riga e i punti per gioco (§12.11, §3.7).
> - «HO FINITO» e «MI ARRENDO» chiedono conferma e stanno nella barra del turno, lontano dalla tastiera; i suggerimenti del correttore stanno sulla tastiera e un tocco scrive il nome senza inviarlo (§10.4).
> - L'Incrocio dichiara sotto la porta la finestra di squadre e allenatori (§4.18).

> **v20** (novembre 2026): **il telefono come un'app, in ogni verso** (§12.11). Le partite si giocano anche con il telefono in verticale (niente più avviso «ruota»), con un'impaginazione pensata per lui; in orizzontale testi e pulsanti un po' più grandi. L'Incrocio rifatto in rilievo: pali e traversa tridimensionali, rete arretrata, le caselle prese diventano tessere piene del colore del giocatore (§4.18).

> **v19** (novembre 2026):
> - **Formazioni di Mondiali ed Europei** dal 2006 (§0.10): Fjelstul World Cup Database per i Mondiali 2006–2022 (CC BY-SA 4.0) e `bokamosho98/EURO-1960-2024` per gli Europei 2008–2024 (decisione dell'utente; sostituito nella PR 38 dalle voci di Wikipedia, CC BY-SA 4.0, §0.10). La Formazione su **partite a eliminazione diretta** (fino al 2012 solo tra grandi nazionali), via i gironi del 2026; le stesse formazioni danno numeri di maglia, titolari delle finali e semifinali, e un nome a 104 marcatori di Transfermarkt rimasti anonimi (classifiche e insiemi del 2006–2010).
> - **Formazioni bilanciate** (§4.6): in ogni formazione, anche di club, i cinque da trovare delle due squadre sono noti più o meno uguale; le partite troppo squilibrate («Spagna–Burundi») non escono.
> - **Nuovo gioco: L'Incrocio** (§4.18), il tris del calcio su una porta 3×3: le griglie si generano al momento dal motore (circa 332 milioni di combinazioni con tutti i campionati) e seguono il filtro campionati.

> **v18** (novembre 2026): **ottimizzare quello che c'è**, senza giochi nuovi (richiesta dell'utente; restiamo in italiano).
> - **Serie A al centro** (§5.3): nel sorteggio una domanda di Serie A (o della nazionale italiana) pesa il doppio; più Serie A dove era poca: Le Bandiere fino a 3 formazioni per squadra e stagione (649 invece di 220), Testa a Testa 90 catene per statistica (510 invece di 240), La Formazione con un secondo gruppo di cinque da trovare nelle partite memorabili di Serie A (252 invece di 151).
> - **Più nazionali** (§4.17): l'Italia in tutte le sue partite, i gironi delle grandi, «fin dove è arrivata», «chi l'ha eliminata», «contro chi ha segnato»; La Formazione su tutto il Mondiale 2026 (43 invece di 10); più insiemi, classifiche e catene. Quota per gioco fino al 15%.
> - **Ripetizioni** (§5.3): le domande già viste tornano dalle più vecchie; un gioco quasi esaurito sul dispositivo esce meno; i protagonisti riposano 12 partite; la memoria passa da un dispositivo all'altro (stanze e account).
> - **Equità**: nei giochi a due domande a testa ognuno riceve una domanda più facile e una più difficile (§5.3).
> - **Qualità e manutenzione**: generazione riproducibile (§16), lista nera dell'autore e strumento di revisione (§16), avviso sui filtri (§3.4), aggiornamento automatico dei dati (§0.5; quotidiano con la piattaforma dati dalla v29, §0.14), pacchetti in cache per versione (§12.7).

> **v17** (novembre 2026): **nazionali e grandi premi** dentro i giochi.
> - Domande su **Mondiali ed Europei** (solo questi: niente Coppa America) in ogni gioco dove hanno senso (§4.17): famiglia «nazionali» del Tiro Secco, classifiche di Dal Dischetto, insiemi di La Decina e L'Asta, catene di Testa a Testa, numeri di maglia e formazioni del Mondiale 2026. Non in Mercato, Giramondo, Le Bandiere, Indovina lo Stemma e Indovina la Figurina. Sono una parte piccola di ogni gioco (al più il 12%), mai la maggioranza.
> - **Pallone d'oro e Scarpa d'oro** da Wikidata (§0.9, decisione dell'utente), solo per gli anni che si possono verificare.
> - **Più varietà nel sorteggio** (§5.3): i tipi di domanda delle ultime 3 partite sul dispositivo escono meno spesso; le domande già viste si lasciano fuori gioco per gioco, non tutte o nessuna.

> **v16** (novembre 2026), Fase 2: asset calcistici.
> - Nuova decisione sulle fonti (§0.8): **stemmi e foto** solo da Wikidata + Wikimedia Commons, con la licenza di ogni file verificata; API-Football e TheSportsDB valutate e scartate.
> - Nuovo gioco **Indovina lo Stemma** (§4.15), con una soglia di domande dedicata ai giochi visivi.
> - Nuovo gioco **Indovina la Figurina** (§4.16): la figurina di un calciatore (§14.3) coperta, con la foto a quadrettoni che si fa più nitida a ogni indizio. Le figurine **non compaiono più** nelle rivelazioni degli altri giochi né a fine partita: decisione dell'utente, le figurine sono un gioco e basta.
> - **Loghi di football-logos** (§0.8, decisione dell'utente): Indovina lo Stemma usa i loghi del repository GitHub `luukhopman/football-logos`, che non dichiara una licenza, abbinati a mano agli ID Transfermarkt. Il gioco passa da 108 a **504 stemmi** e da 163 a **991 domande**, con 23 campionati.
> - **Scelta dei giochi** nella Partita Classica (§5.4): casuali come prima, scelti insieme a mano, oppure **draft** (uno a testa a turno; chi sceglie per primo è sorteggiato, l'altro inizia la partita).
> - **Ritocchi dopo le prove dell'utente** (v16):
>   - **domande ripetute**: il sorteggio pescava un tipo di domanda e poi una domanda di quel tipo, così le 2 domande del tipo «difensore con una tripletta in Champions» (una su Kurzawa) uscivano quanto le 290 di un tipo grande. Ora **ogni domanda ha la stessa probabilità** (§5.3); le squadre di Formazione, Bandiere e Stemma riposano come i giocatori;
>   - **Asta e Formazione**: **+10 secondi** per ogni nome giusto (§4.6, §4.9);
>   - **La Formazione**: solo partite davvero memorabili, i cinque da trovare tra i titolari più noti (§4.6); **Le Bandiere**: 114 squadre invece di 54 (§4.14);
>   - **Tiro Secco**: via i **giochi di nomi** (troppo facili); nuova famiglia **«Valore della rosa»** sulle ultime tre stagioni (§4.1);
>   - **Indovina lo Stemma**: via la variante **solo i colori**; le squadre note escono più spesso di quelle che nessuno conosce (§4.15);
>   - **Indovina la Figurina**: 4 indizi invece di 5 (via la stagione con presenze, gol e assist) e foto meno quadrettata all'inizio (§4.16);
>   - **Il Giramondo**: con il filtro campionati escono solo carriere passate davvero da quei campionati; le squadre giovanili e le seconde squadre non contano (§4.7).
> - **Torneo rifatto e app da telefono** (v16): iscrizione a gettoni, centro del torneo con classifica HI-SCORE, calendario e tabellone, schermata «VS» prima di ogni sfida, risultato con i movimenti in classifica e premiazione con podio (§6); il tasto «indietro» del sistema, il menu in verticale, le barre fisse in alto e in basso, i fogli dal basso, la condivisione dei link e le transizioni tra schermate (§12.10).
> - Correzione (invariante 5): prima della rivelazione le domande arrivano a Schermo e pulsantiere **senza fonti né entità**. Le fonti nominavano la risposta («Transfermarkt: <giocatore>») nel Tiro Secco, nel Mercato e nel Giramondo, e gli ID delle entità si traducono in nomi con l'indice dei nomi.

> **v15** (novembre 2026):
> - **Le Statistiche** e **La Stagione dei Campioni** non sono più giochi: la prima era troppo difficile (un nome da scrivere partendo da tre numeri), la seconda aveva buone domande ma non bastava per un gioco intero. Le loro domande sono ora **tre famiglie del Tiro Secco** (§4.1): «Di chi è questa stagione?» (la scheda, ora a quattro risposte e solo con stagioni memorabili), «Stagione dei campioni» e la nuova «Chi ne ha fatti di più?» (gol, assist, gialli). I giochi tornano **10**; §4.12 e §4.13 restano vuoti;
> - il Tiro Secco si sorteggia **per famiglie**: le 4 domande di una partita sono di 4 famiglie diverse (§4.1), al posto del peso fisso del vero o falso;
> - **lancio della moneta animato** all'inizio della partita (§3.2) e **turno ben visibile** (§3.9);
> - Home: il filtro anno non invade più la colonna accanto sui telefoni; i conteggi («5 giochi sorteggiati su 10») si leggono dal catalogo.

> **v14** (novembre 2026), Fase 1 dell'espansione dei minigiochi, tutto sul dataset esistente:
> - tre giochi nuovi: **Le Statistiche** (indovina il calciatore dalla scheda di una sua stagione di campionato, §4.12), **La Stagione dei Campioni** (una competizione, una stagione: campioni, capocannonieri, assist, porte inviolate, club, §4.13) e **Le Bandiere** (la squadra dalle bandiere degli undici titolari, viste per 5 secondi, §4.14). I giochi sono **12**; la Partita Classica ne sorteggia sempre 5 (§5.2); Sfida Rapida e Allenamento li offrono tutti;
> - Tiro Secco: nuova categoria **Trasferimento vero o falso** (§4.1); *Il Mercato* non cambia;
> - **catalogo dei giochi estendibile** in `apps/web/src/rules.ts` (`GAME_CATALOG`: nome, nome breve, colore, regole): menu, selettori, schede di presentazione e barra dei punti leggono da lì; gli id restano quelli di `GAME_IDS` (`packages/protocol`). `tools/shots.mjs` legge gli id dal protocollo;
> - bandiere SVG dal pacchetto open source `flag-icons` (MIT): è un asset grafico, non una fonte di fatti; si copiano solo quelle usate (`tools/flags.mjs`) e non entrano nella precache (§12.7).

> **v13** (novembre 2026): nuovo gioco **Testa a Testa** (§4.11): un duello su una catena di giocatori e una statistica. A turno si dice se lo sfidante ne ha PIÙ o MENO, +1 per risposta giusta; chi sbaglia per primo regala +3 all'avversario. La catena diventa sempre più difficile. I giochi sono **9**; se ne sorteggiano sempre 5 (§5.2).

> **v11** (novembre 2026): *Il Mercato* pesca i trasferimenti di **tutti e cinque i campionati**, rispettando i campionati scelti (cedente o acquirente in quel campionato al momento del trasferimento), e circa **4 su 5 valgono almeno 20 milioni**; quelli più economici sono più rari e solo di giocatori noti (§4.3).

> **v10** (novembre 2026): il **Tiro Secco** cambia il modo di scegliere le opzioni sbagliate, che si scartavano a colpo d'occhio: ora sono **famose quanto la risposta**, sono **«quasi riusciti»** dove i dati lo permettono, e **ogni fatto raro diventa una sola domanda** (§4.1, §4.2). *La Maglia*: una domanda per maglia e al massimo due per giocatore; il motore non chiede due volte della stessa persona nella stessa partita e la fa riposare per 6 partite su quel dispositivo (§4.10, §5.3). La **tastiera di gioco** dice se il nome appena inviato è giusto o sbagliato (§10.4), con una vibrazione (§12.9). Valutata la fonte *GOAL API* (`goal-api.com`, alternativa con licenza a SofaScore): **non adottata per ora**, decisione rimandata. Non ha i voti dei giocatori e la Serie A è coperta molto meno che dal dataset.

> **v8.1** (novembre 2026): nel Tiro Secco le opzioni sbagliate dei giochi di nomi sono **cognomi veri di calciatori** della stessa famiglia (Gallo · Gatto · Cavallo · Leone), non più parole finte; i record usano distrattori **dello stesso ruolo**; nuovo record «subentrato in gol entro 2 minuti» (§4.1, §4.2). Richiesta di usare le API interne di SofaScore aggirando Cloudflare: **non accolta**, resta valida la decisione di §0.5 (servirebbe una licenza).
>
> **v8** (novembre 2026): TRIVELA si **installa come app** a tutto schermo (§12.7); con due telefoni senza Regia «Avanti» e «Prossimo indizio» si decidono **in due** (§12.8); vibrazioni e aree di tocco da 48 px (§12.9); tocchi **3D voxel**: il pulsantone dei telefoni, il pallone delle attese, la coppa del vincitore (§14.2).
>
> **v7** (novembre 2026), decisioni del committente:
> - *L'Anomalia Statistica* non è più un gioco: i suoi record rari sono una famiglia di domande del **Tiro Secco**, insieme ai nuovi **giochi di nomi** (§4.1). Restano **8 giochi**; il sorteggio cambia di conseguenza (§5.2).
> - **Lessico dei cognomi** (`data/trivela_data/lexicon.py`): elenco scritto a mano di parole e del loro significato (animali, personaggi storici, città, colori, mestieri…), più le parole usate come opzioni sbagliate. **Non è una fonte di fatti calcistici**: dice solo che cosa vuol dire una parola; presenze e gol restano calcolati sul dataset. **v7.1**: le opzioni sono cognomi (Gatti · Cani · Topi · Salmoni); quelli sbagliati sono parole che il dataset dimostra non essere il nome di nessun giocatore della competizione (§4.1).
> - *La Formazione* solo su **partite iconiche** (§4.6); nuove Top 10 per *Dal Dischetto* (§4.5).
> - **Timer a scelta** e **tempo extra di 10 secondi** per finire di scrivere (§3.8).
> - **Tastiera di gioco** sui dispositivi touch al posto di quella di sistema (§10.4): sostituisce la barra di scrittura in alto della v5.
> - Home con le impostazioni in vista (§0.7); telefono in orizzontale, aree sicure e rotazione (§12.6).
> - I punti qui sotto che parlano di 9 giochi o dell'Anomalia come gioco sono storici.
>
> **v6.1** (novembre 2026): *L'Anomalia Statistica* ricalibrata su record **davvero rari** (§4.2); corretto il bug della barra superiore con punteggi duplicati (§14.1); animazioni a 60 fps (§14.1).
>
> **v6** (novembre 2026): **Il Frame è stato rimosso del tutto** (dati, generatore, motore, interfaccia, test): restano **9 giochi** (§4). Nuova identità visiva «tramonto pixel» con menu principale rifatto (§0.7), uscite discrete con conferma (§3.7), effetti di «juiciness» (§14.1), telefoni verticali senza scorrimento per le azioni principali (§12.5). I punti che nominano *Il Frame* più sotto sono storici e non più in vigore.
>
> **v5.2** (novembre 2026): nuove modalità **Sfida Rapida** e **Allenamento** (§3.5); il correttore tollera refusi e suoni simili (§10.3); in tutti i giochi una risposta sbagliata compare **in rosso** sullo Schermo (§3.6); musica **ambient** morbida (§13).
>
> **v5.1** (novembre 2026): *Prima Pagina* sostituita da *L'Anomalia Statistica* (§4.2); *Il Frame* rifatto sulla cronologia di partite iconiche, 1 partita a testa (§4.8); *La Maglia* senza numeri banali e con priorità alle anomalie (§4.10); controlli del tempo per la Regia (§12.1); correttore che riconosce il nome di battesimo raro (§10.3).

Decisione del committente (novembre 2026). Questa sezione prevale su tutte le precedenti.

**Giochi e partita**

- **Rimossi**: l'argomento a piacere, *La Cassaforte*, *L'Intruso*, *Il Filo Rosso*, *Il Mappamondo*. *Il Frame* è stato rimosso in v6. Restano 9 giochi (§4); 8 dalla v7.
- Una partita è fatta di **5 giochi sorteggiati su 8** (su 9 fino alla v6); non c'è più un gioco finale fisso. Vince chi ha più punti.
- **Round brevi**: al massimo 2 domande a testa per gioco (Tiro Secco, Anomalia, Maglia); 2 profili per i giochi a prenotazione (Mercato, Giramondo); 2 categorie per l'Asta; **una sola** lista per Decina e Dischetto, una partita per la Formazione, una prima pagina a testa.
- **La Maglia** è capovolta: si mostrano giocatore, squadra e stagione e si risponde con il **numero** (tastierino numerico).
- **Il Giramondo** mostra la carriera in **ordine cronologico**, non più dal club meno noto al più noto. Ogni squadra compare **una volta sola, al primo arrivo**, con l'anno (es. «2019 Real Madrid», «2019 Maiorca», «2020 Villarreal»): i ritorni alla squadra già elencata (fine prestito, secondo periodo) sono omessi, perché nel dataset non c'è l'indicazione del prestito e la sequenza completa («Real Madrid → Maiorca → Real Madrid → Villarreal…») risultava illeggibile. Sullo schermo ogni passaggio è un riquadro con l'anno.
- **Campionati a scelta** (§3.4): all'inizio di sfida, sala d'attesa e torneo si scelgono i campionati da cui pescare le domande.
- **Dal Dischetto**: se più giocatori sono a pari merito all'ultimo posto utile, valgono finché restano posti nella Top 10 (es. 7 nomi a pari merito dal 6° posto: ne valgono 5).
- Nel sorteggio delle domande i **tipi di domanda si alternano** (campionamento uniforme per generatore), così una partita non è dominata dal tipo con più istanze. Eccezione (v11): i generatori del Mercato si pescano con un peso (§4.3).

**Dati**

- Almeno **1000 istanze per gioco** (verificato dai test: `data/tests/test_packs.py`). Stato v7: tiro_secco 3600, mercato 1300, decina 1400, dischetto 1336, formazione 1400, giramondo 1400, asta 1500, maglia 1500 (13.436 in tutto).
- Fonte unica Transfermarkt (§0.5) con uno **strato di fatti verificati**: una partita entra nelle statistiche solo se gli eventi-gol tornano con il risultato (rigori delle serie finali ricalcolati a parte) e, dove serve, se presenze e formazioni sono complete (11 + 11). Classifiche ed elenchi si calcolano solo su finestre (competizione, squadra, stagioni) interamente coperte, e le dichiarano nel titolo.
- **Unica eccezione alla fonte unica**: le **date di nascita degli allenatori**, che Transfermarkt non fornisce nel dataset, vengono da **Wikidata** (CC0; allenatori con identificativo Transfermarkt P2447, abbinati solo per nome esatto e univoco). File versionato: `data/static/managers.json`. Dalla chiusura della PR 38 il file contiene **solo dati Wikidata**: QID, data di nascita ed etichette inglesi e italiane normalizzate. L'abbinamento ai nomi dei referti Transfermarkt si fa alla lettura (`managers.load`), con la stessa regola: identico prima e dopo per 3.841 allenatori. Servono alle curiosità del tipo «quale allenatore ha vinto nel giorno del suo compleanno?» e «quali due allenatori nati lo stesso giorno si sono affrontati?».
- 18 tipi di curiosità per il Tiro Secco (compleanni, gemelli di data di nascita, gol e autogol nella stessa partita, rossi lampo, rimonte, gol dalla panchina, omonimi, doppie maglie…), ognuno con distrattori verificati come errati.
- **Un solo nome per persona**: l'indice dei nomi contiene solo persone (giocatori, allenatori, arbitri) con l'identificativo della fonte; i profili doppi (stesso nome e data di nascita) sono fusi. Due persone con nome identico restano distinte e la risposta è accettata se coincide con una qualsiasi di loro.

**Più dispositivi senza server** (sostituisce §12.1–§12.3)

- Basta aprire il sito pubblicato (GitHub Pages) su ogni dispositivo: non c'è alcun server nostro da avviare.
- Lo **Schermo ospita la stanza**: esegue il motore, è l'unico a scaricare domande e soluzioni e a giudicare le risposte. I telefoni mandano intenzioni e ricevono viste già filtrate.
- Due modalità: **senza conduttore** (Schermo + 2 telefoni-pulsantiera) e **con conduttore** (Schermo + 1 telefono-Regia che vede soluzioni e copione e convalida le risposte a voce). Lo Schermo può essere un PC, una TV, un tablet o un telefono in orizzontale.
- Trasporto: i messaggi passano da **relay MQTT pubblici e gratuiti** su WebSocket sicuro (quattro in parallelo, di cui uno sulla porta 443; ne basta uno raggiungibile e i doppioni vengono scartati). Non serve la stessa Wi-Fi. Il contenuto è **cifrato** (AES-GCM) con una chiave derivata dal codice stanza: il relay vede solo byte opachi. I relay sono servizi di terzi senza garanzie: se non sono raggiungibili resta sempre la modalità a schermo singolo. **Da verificare sul campo**: i test automatici usano un relay MQTT locale con lo stesso protocollo, perché l'ambiente di sviluppo non raggiunge quelli pubblici.
- Canali separati: le pulsantiere ricevono solo la vista pubblica (mai le soluzioni); la Regia riceve le soluzioni del solo gioco in corso.
- Codice stanza di **5 lettere** + QR per ruolo. Presenza con battiti periodici; arbitraggio del pulsante su tempi corretti con finestra di 250 ms.
- Il server Node per la rete locale (`apps/realtime`) è stato rimosso.
- **Controlli del tempo per la Regia**: sul telefono del conduttore, sopra la soluzione, ci sono **II PAUSA / PLAY ▶**, **+10 s** e **−10 s**. Solo la Regia può usarli; il comando passa dal relay allo Schermo, che ferma o sposta il conto alla rovescia e rimanda subito la vista (anche alle pulsantiere): il timer sullo Schermo mostra «PAUSA» e il tempo congelato. Meno 10 secondi oltre lo zero fa scadere il tempo. Una nuova domanda azzera sempre il tempo e la pausa. La Regia ha anche un **«Termina partita»** discreto con conferma (§3.7): il comando `end` arriva allo Schermo, che chiude la stanza e torna al menu.
- **Suggerimenti ortografici su tutti i dispositivi**: anche le pulsantiere mostrano il correttore. Per questo scaricano l'**indice dei soli nomi** (`entities.json`: persone, nessuna domanda né soluzione); i file dei giochi restano solo sullo Schermo. La Regia non scrive e non scarica nulla.

**Interfaccia**

- Il palco **riempie sempre lo schermo**: tela virtuale di almeno 1600×900 (più piccola sui telefoni, così testi e pulsanti restano grandi) che si allarga o si alza secondo il formato del dispositivo.
- **Adattamento automatico**: se il contenuto non entra nell'area, viene rimpicciolito quanto basta (e riceve più larghezza). Niente testi o riquadri tagliati.
- Sui dispositivi touch si scrive con la **tastiera del gioco** (§10.4); la barra fissata in alto con la tastiera di sistema, usata fino alla v6, è stata tolta.
- Grafica: stadio notturno animato (stelle, riflettori, pubblico, prato), sprite pixel-art per ogni gioco, tabellone a LED con punteggi animati, sorteggio a carte, coriandoli, lampi verde/rosso, transizioni a scatti. Sempre nel rispetto di `prefers-reduced-motion`.
- I moduli (nuova sfida, sala d'attesa, torneo) sono pagine a scorrimento normale, a due colonne sugli schermi larghi; le schermate dei telefoni seguono §12.5.
- Identità visiva «tramonto pixel» (§0.7) e menu principale rifatto.

## 0.19 Programma «storia mondiale del calcio» (dicembre 2026, sperimentale)

Decisione dell'utente: le release incrementali dello storico sono **sospese** finché non è consolidato un programma più ampio, che ricostruisce la storia del calcio maschile da partite, giocatori ed eventi. Il lavoro sta sul branch `integration/global-football-history`; le PR #44 e #45 restano aperte e intatte, `main` non cambia. Le quote `CLUB_HIST_CAPS` ed `EURO_CAPS` sono approvate come configurazione provvisoria di sviluppo.

- Il magazzino storico (`data/trivela_data/global_history/`, file `data/warehouse/history.duckdb`) è separato dalla piattaforma §0.14: la legge e non le scrive nulla. **Nessun gioco lo usa.**
- Ogni fatto conserva la dichiarazione di ogni fonte; la partita canonica dice da quale fonte viene ogni scelta e quali disaccordi restano aperti. Ignoto è `NULL`, mai zero.
- La completezza si misura per competizione, edizione e dominio (`docs/history/HISTORICAL_COVERAGE_MATRIX.csv`): avere tutte le partite non rende completa una competizione.
- I totali pubblicati altrove servono solo da confronto (`data/history/benchmarks.csv`): nessun gol si aggiunge per raggiungerli.
- Fonti, licenze, lacune e ordine del lavoro: `docs/history/`. Una fonte nuova nei giochi richiede sempre una decisione dell'utente registrata qui; una lacuna definitiva la accetta solo l'utente.

## 0.18 Decisione v33 (M04): gli Europei maschili 1960–2004

- **Fonte** (decisione dell'utente, 23 dicembre 2026): `martj42/international_results` (CC0 1.0) a un commit fissato, con turni, supplementari e serie di rigori da `openfootball/euro` (CC0 1.0), che fa anche da controllo. Tre voci della Wikipedia in inglese controllano i marcatori del 1984, 1992 e 1996: nessun contenuto copiato.
- **Perimetro**: un elenco esplicito delle 12 edizioni maschili (`euro_history.EDITIONS`), mai un filtro per anno.
- **File**: `data/static/euro_history.json` (pubblico, `euro_history.py`): 173 partite, 426 gol, 11 serie di rigori, 265 marcatori. Punteggi uguali a openfootball in 173 partite su 173.
- **Nomi**: ogni nazionale ha il nome di quel giorno. Unione Sovietica, CSI e Russia, Germania Ovest e Germania, Cecoslovacchia e Repubblica Ceca non si uniscono mai.
- **Identità**: la fonte dà solo nomi. Un marcatore prende un ID già in uso solo se lo stesso nome intero era, per la stessa nazionale, a un Mondiale o in una formazione nota, è l'unico e l'età torna (`link_basis`). Altrimenti ha un ID proprio; un ambiguo non è mai una risposta.
- **Domande** (`gen_europei.py`, generatori `eu_…`): Tiro Secco, L'Asta, La Decina, Dal Dischetto. Un autogol non è un gol del giocatore, i rigori della serie finale non sono gol. Niente formazioni, presenze o maglie: la fonte non le ha.
- **Quota propria** (`EURO_CAPS`), dopo Mondiali storici e storia dei club; le nazionali restano entro il 15% di ogni pacchetto. Nell'indice dei nomi ogni famiglia cede a quelle arrivate prima (`LATER` in `generate.py`).
- **Non fatto**: niente classifica dei marcatori azzurri di sempre. Le 899 partite dell'Italia ci sono tutte, ma solo il 45% dei gol ha un marcatore.

## 0.17 Decisione v32 (M03): la storia dei club italiani, partita per partita

- **Principio** (decisione dell'utente, 23 dicembre 2026): le classifiche storiche si **calcolano** dai gol delle singole partite. I totali pubblicati da altri (club, tabelle delle voci) servono solo a controllare: non entrano mai in una domanda e non correggono mai un conteggio.
- **Fonte**: le voci di stagione dei club della **Wikipedia in italiano** (CC BY-SA 4.0), lette a **revisioni fissate** (revid e sha256 di ognuna nel file), solo dalle API ufficiali. Identità dei giocatori da **Wikidata** (CC0). Fonte del registro: `wikipedia_it_clubs`. Le altre fonti valutate sono in `docs/data-pipeline/reports/m03-fonti.md`; `schochastics/football-data` è solo un controllo, perché l'origine dei suoi gol non è libera.
- **File**: `data/static/club_history.json` (pubblico, pacchetto `trivela_data/history`): 1.989 voci di 69 club, 46.277 partite dal 1927/28 al 2025/26, 117.200 gol, 12.339 persone. La **Serie A a girone unico è completa come partite: 28.896 su 28.896 attese** (dalla formula del campionato, n × (n − 1), non dalla fonte). Le partite tra due club dell'elenco si scrivono una volta sola e valgono per entrambi. Le stagioni sono concluse e fissate: nessun aggiornamento, nessuna operazione per l'utente.
- **Due voci, una partita**: ogni partita di Serie A sta nelle voci delle due squadre. Si unisce solo per stagione, competizione, turno, casa e trasferta. Le due versioni restano entrambe scritte: concordi (`2`), una sola (`1`), in conflitto (`x`), risolta (`t`), incompleta (`i`), a tavolino (`a`). Un conflitto si risolve solo se la tabella dei marcatori della stagione, nella stessa fonte, torna con una versione e non con l'altra; altrimenti resta aperto.
- **Che cosa è un gol**: gol di gioco e rigori in partita. Autogol, rigori della serie finale, spareggi (`IT1P`), gare a tavolino e gare rigiocate non si sommano. Tornei di guerra (`WAR`) e coppe minori o amichevoli (`MIN`) si conservano a parte, mai nei totali. Il campionato 1945/46 (Divisione Nazionale) non è Serie A.
- **Identità**: link → voce → elemento Wikidata → ID Transfermarkt (P2446). Mai per somiglianza di nome. Un cognome senza link vale solo se è identico a quello di un solo uomo della rosa di quel club e stagione; un link a chi quell'anno aveva meno di 14 o più di 45 anni è un link sbagliato.
- **Certezza di un totale** (`facts.Totals`): ogni totale è un intervallo, dai gol certi ai gol possibili. Una classifica esce solo se ogni posto fino al decimo è certo (pari merito compresi) e nessun intervallo aperto la tocca; una lista solo se nessuno potrebbe mancare. Per questo oggi **non** c'è la classifica dei marcatori della Serie A dal 1929/30.
- **Domande** (`gen_storia.py`, generatori `st_…`): solo Serie A, con le stagioni sempre scritte nel testo; mai «della storia», «di sempre» o «in tutte le competizioni». Dal Dischetto (marcatori della Serie A, di un club, di una stagione), L'Asta e La Decina (almeno N gol, marcatori con due club), Tiro Secco (capocannoniere 1946–2011, miglior marcatore di un club 1960–2011, tag `campioni`), Testa a Testa (gol). Almeno metà dei nomi ha segnato dal 1970 in poi, almeno metà è nota, e al più un quarto richiede il nome intero perché il cognome è già di un giocatore di oggi.
- **Quota propria** (`CLUB_HIST_CAPS`): si aggiungono dopo i tetti e dopo i Mondiali storici, senza togliere posto a una domanda approvata. Nell'indice dei nomi i nuovi arrivati cedono a chiunque ci sia già (come in §0.16).
- **Che cosa manca**: formazioni, presenze, sostituzioni, cartellini e assist prima del 2012/13 non esistono in nessuna fonte libera verificata. Non si deducono. Lacune puntuali: `m03-lacune-partite.csv` e `m03-totali-aperti.csv`; matrice: `m03-copertura.csv`.

## 0.16 Decisione v31 (M02): i Mondiali maschili 1930–2002

- **Fonte**: il Fjelstul World Cup Database, già fonte delle formazioni dal 2006 (§0.10), **alla stessa versione fissata** e nella stessa fonte del registro (`fjelstul_worldcup`): nessuna seconda pipeline. Licenza CC BY-SA 4.0 (README del commit fissato), con attribuzione nel file, nel manifest dei pacchetti e nelle release; le domande che usano questi dati sono CC BY-SA 4.0. Il sito WorldCups.ai dello stesso autore è CC BY-NC-SA e **non** è una fonte.
- **Perimetro**: un elenco esplicito dei 17 tornei maschili (`wc_history.TOURNAMENTS`), mai un filtro per anno: la fonte contiene anche i Mondiali femminili con lo stesso schema di ID. Le righe degli altri tornei si scartano in lettura; la costruzione si ferma se un torneo dell'elenco non è «Men's» o se compare una giocatrice.
- **File**: `data/static/wc_history.json` (pubblico, `wc_history.py`): 17 tornei, 644 partite, 1.916 gol, 153 rigori di serie, 7.198 convocazioni, 11.515 presenze, 888 undici titolari, 5.790 persone. Conteggi uguali a quelli dei CSV originali.
- **Cosa dà la fonte, e nient'altro**: rose per ogni edizione; numeri di maglia dal 1954 (prima la fonte scrive 0: è «nessun numero»); presenze, titolari e subentrati **dal 1970**; gol con autogol e rigori marcati; i rigori della serie finale in un elenco a parte, mai tra i gol. Nessun modulo tattico: `formation` resta vuoto (limite già scritto in `docs/data-pipeline/reports/formazione-moduli.md`). Senza modulo lo Schermo, le pulsantiere e il prompt della risposta scrivono solo il nome della squadra («Italia»), mai parentesi vuote, trattini o un modulo dedotto (`teamLabel` in `apps/web/src/games/lineupLabel.ts`); con il modulo restano «Italia (3-5-2)».
- **Identità**: una persona è l'ID della fonte. Diventa l'ID Transfermarkt solo se nome e data di nascita coincidono con un solo giocatore Transfermarkt, o se `intl_lineups.json` lega già lo stesso nome e la stessa data (118 persone); le altre 5.672 hanno un ID `x:p:` come in §0.10. Mai per somiglianza di nome. 155 persone sono ambigue (omonimi nel file, o senza data di nascita) e **non sono mai una risposta**: la lista o la classifica che le richiederebbe salta intera. Unica eccezione, nella Formazione (revisione M02): un omonimo con ID della fonte e data di nascita propri (`homonym` e nient'altro, es. i due Gary Stevens dell'Inghilterra 1986) è una risposta sicura, perché la casella del campo indica quel giocatore di quella partita; mai una persona senza data di nascita o con un ID condiviso. **Indice dei nomi** (revisione M02): il giudice legge un indice globale, quindi una persona che arriva solo dai Mondiali 1930–2002 entra in `entities.json` solo se nessuna delle sue chiavi (nome intero, cognome, alias, con la normalizzazione del correttore, `generate.index_norm` uguale a `normalize`) è già la chiave di un'altra entità: «Maldini», «Coutinho» o «Pelé» scritti da soli indicano la stessa persona di prima. Le 148 persone escluse restano risposte giuste, giudicate sul nome intero (come ogni risposta fuori dall'indice).
- **Modello canonico**: nel silver con `_source = fjelstul_worldcup` e la chiave del record originale: partite, eventi (gol e rigori di serie), formazioni, giocatori nuovi, squadre nazionali, stagioni, trofei (vincitrice e finalista: `silver.trophies` non è più vuota). La competizione è lo stesso Mondiale delle righe Transfermarkt. Il gold di compatibilità non cambia.
- **Domande** (`gen_mondiali.py`, generatori `wc_…`): Tiro Secco (vincitrice, finalista, sede, commissario tecnico, premi, capocannoniere, chi ha segnato in finale, chi era titolare in finale), L'Asta e La Decina (titolari di finali e semifinali, convocati delle campioni e delle finaliste, marcatori), Dal Dischetto (classifiche di gol e presenze), Testa a Testa (gol), La Formazione (eliminazione diretta dal 1970, più le partite tra due grandi nazionali dei gironi che decidevano semifinali e finale, 1974–1982, `DECIDING_GROUPS`: Italia-Brasile 1982; mai una partita del primo turno a gironi), La Maglia (numeri dal 1954). Convocato, sceso in campo, titolare e marcatore non si confondono mai. **Un fatto, una domanda** (revisione M02): la Scarpa d'oro del torneo è il capocannoniere e non ha una domanda propria; due titoli con le stesse risposte (titolari uguali in semifinale e in finale, due finestre di anni con le stesse edizioni) sono una lista sola, due finestre con la stessa classifica una classifica sola; una persona ha una sola domanda per ogni numero di maglia, anche se la nazionale ha cambiato nome (Matthäus, 10 con la Germania Ovest e con la Germania).
- **Quota propria** (`HIST_CAPS` in `generate.py`): le domande storiche si aggiungono dopo i tetti di ogni gioco e non competono con una domanda approvata. Restano domande di nazionali: con loro le nazionali non superano il 15% di nessun pacchetto (§4.17), e nella Maglia vale il limite di due domande per giocatore. Nel Tiro Secco hanno il tag `nazionali` e al più 180 domande oltre il tetto della famiglia.
- **Non fatto**: L'Incrocio non è esteso (solo 118 giocatori storici hanno un'identità nell'universo del gioco, e le finestre dei criteri attuali fanno parte delle domande approvate). Cartellini, sostituzioni e allenatori come entità non sono caricati.

## 0.15 Decisione v30: il nome MANITA, il logo ufficiale e la UX in verticale

- **Nome (decisione del proprietario)**: il gioco si chiama **MANITA**, motto invariato «Il quiz per maniaci del calcio». Il nome cambia in tutto ciò che si vede: schermata START, Home, novità, aggiornamento, installazione, link condivisi, titolo della pagina, descrizioni, manifest dell'app (`name`, `short_name`), icone.
- **Cosa non cambia**: tutto ciò che è un identificatore tecnico resta `trivela`, perché cambiarlo romperebbe account, stanze e app installate: il dominio delle email di login `trivela.invalid`, le chiavi `localStorage`/`sessionStorage` `trivela.*`, il canale `trivela-rooms`, i topic MQTT `trivela/v1` e `trivela/p` e le derivazioni `trivela-key:`/`trivela-topic:`, i pacchetti `@trivela/*`, `trivela_data`, gli ID `trv:`, il progetto Firebase, le release, il percorso di Pages `/trivela/`, la `base` di Vite e `id`, `start_url`, `scope` del manifest. Nessuna migrazione: stessi account, statistiche (`STATS_VERSION` invariato), trofei e avatar.
- **Logo ufficiale**: `apps/web/public/brand/MANITA_01_duello_quiz.png`, consegnato dal proprietario e conservato byte per byte. Non si ridisegna: `tools/icons.mjs` ne ricava **solo ritagli e ridimensionamenti**. Mai come sfondo ripetuto. È un asset del progetto, non un marchio di terzi (invariante 8 di CLAUDE.md).
  - **Icona dell'app**: il logo quadrato intero, ovunque. `icon-192`/`icon-512` sono il quadrato arrotondato; `maskable-512` (Android) lo mette intero dentro la zona sicura (74% su blu notte), così nessuna maschera taglia il «5» o il nome; `apple-touch-icon` (iOS) lo mette intero al 96%.
  - **Dentro il gioco** il logo non è mai una tessera quadrata appoggiata sulla schermata: la schermata START mostra l'interno del quadrato (senza cornice) con i bordi che sfumano nello stadio dello sfondo, che ha lo stesso cielo, le stesse tribune e lo stesso campo (`BrandLogo`, maschere statiche). Nelle testate c'è il simbolo del «5» con l'alloro sfumato allo stesso modo, accanto al nome in lettere pixel (`BrandMark`, `brand/manita-mark.png`).
- **Palette** dai colori del logo, come token di `:root` (`--brand-*`): fondo stadio `#010D25`, superfici `#01153E`, riflettori e interazioni `#24B2FD`, oro `#FDE23D` (azione principale, trofei; non per ogni elemento), avorio `#FCF2DD` (testo), rosso squadra `#C21814`, campo `#36AE4A`, segnali `#70FBBC`. I vecchi viola sono diventati blu notte. Testo 4,5:1, controlli e testo grande 3:1.
- **Colori dei lati**: i lati predefiniti sono blu e rosso, i due giocatori del logo. **Gli id della tavolozza (`components/kits.ts`) sono esattamente quelli della v23**, perché viaggiano nelle stanze (`RoomCore` controlla i messaggi `style` su quell'elenco e un dispositivo non aggiornato rifiuterebbe un id nuovo): il blu del logo è l'id `azzurro` con la nuova tinta `#24B2FD`, il rosso è `rosso`. Nessun id aggiunto o tolto (`kits.test.ts` lo blocca); le preferenze salvate restano valide.
- **Scenografia**: uno stadio di notte in tutte le schermate (§0.7 sostituito): cielo a fasce blu, due torri di riflettori con l'alone che respira, fasci che oscillano, foschia leggera, tribune e campo con la linea luminosa. Animazioni solo `transform`/`opacity`, ferme con «riduci movimento» e durante la partita.
- **Avatar**: stesso codice salvato, stesse parti, stesse animazioni; cambia solo il disegno, verso i due giocatori del logo. Occhi arcade con il bianco e la pupilla che guarda al centro (le cinque forme restano distinte), sopracciglia decise (alzate quando è contento, preoccupate quando sbaglia), capelli con ciuffi più marcati e la luce in alto a sinistra, guancia e fronte in ombra, maglia da calcio con giromanica, maniche bordate del secondo colore e ombra. Contorno pixel scuro nella figura piatta (`outline`) e nel busto 3D (`VoxelView outline`). Vale ovunque passino `Avatar`, `AvatarBust`, `TeamAvatars`: spogliatoio, profilo, VS, sale d'attesa, reazioni in partita.
- **Verticale (priorità)**: nei giochi a risposta scritta il campo sta in basso, vicino al pollice, con la tastiera chiusa (la tavola cresce fino allo spazio misurato da `Fit`, `--fit-h`, ora impostato prima della misura). **Con la tastiera aperta** non si rimpicciolisce più tutto e non si nasconde nulla che serva a rispondere: i quadratini delle liste di Decina, Dischetto e Asta diventano una riga sottile (resta chi ha trovato cosa), le seconde righe delle domande (pari merito, definizioni, criteri) restano in un corpo più stretto, escono solo gli indizi ancora coperti di Mercato, Giramondo e Figurina; nella Formazione si abbassa il campo, nell'Incrocio si stringe la griglia (86%, intestazioni leggibili), nella Figurina si riduce la foto. Le stesse regole valgono per le pulsantiere delle stanze (`.pad-canvas`). Il sorteggio in verticale ha carte più piccole, così moneta e «SI PARTE» restano a schermo.
- **Contrasto** misurato (WCAG): testo ≥ 4,5:1 su tutti i fondi. I pulsanti rossi usano il rosso del logo `#C21814` con testo avorio (5,4:1); il rosso degli errori `--ko` è `#FF6257`; i segnaposto vuoti usano `--hollow` al posto di `--line`, che resta per i bordi; il testo sopra un rosso chiaro è scuro.
- **Storico delle partite, una volta sola** (correzione v30, il difetto c'era dalla v21 anche su `main`):
  - *Causa.* Nelle stanze e nella sfida a distanza è il telefono di ogni giocatore a scrivere la partita nel proprio account (`useMatchRecord`). «Già registrata» era ricordato solo nella memoria del componente: ricaricando la pagina o rientrando nella stanza mentre lo Schermo mostrava ancora la partita finita (il telefono ritrova il suo posto grazie a `trivela.pid`), la partita veniva scritta di nuovo. Il doppione era **persistito**, non solo visivo: una seconda voce nello storico e un secondo conteggio in statistiche, rivalità e trofei.
  - *Correzione.* `applyMatch` è idempotente sull'identità della partita (`matchId`: il seme, sorteggiato una volta alla creazione e uguale su tutti i dispositivi, con il numero di giochi e il punteggio finale), salvata come campo facoltativo `id` della voce di storico. Una partita già presente nello storico a cui appartiene (personale o di squadra) aggiorna solo le domande viste. Mai deduplica per nome, punteggio o data: due partite diverse con lo stesso risultato restano entrambe.
  - *Compatibilità.* Nessuna migrazione, `STATS_VERSION` invariato, regole Firestore invariate (il campo è facoltativo). Le voci salvate prima non hanno `id` e non vengono mai unite né tolte. Un dispositivo non aggiornato che salva il profilo toglie gli `id` (li ignora): per quelle voci la protezione non vale.
  - *Doppioni già salvati.* Non si possono distinguere con certezza da due partite vere uguali, quindi **non si toccano**. Una bonifica è un'attività separata, da approvare: solo sul proprio account, con anteprima e conferma, mai in blocco su Firebase.
- **Tabellone compatto mentre si scrive** (verticale, tastiera aperta): una riga sottile con nome e punteggio dei due lati nei loro colori, il lato di turno acceso; senza avatar né etichette. Il tempo non si ripete lì: è la barra del gioco sopra il campo. Tabellone di PC, tablet e Schermo invariati.
- **START**: tutta la schermata è la scena del logo. Il cielo prende il blu del cielo dell'artwork, i bordi del logo sfumano a gradini (niente sfocatura sulla pixel art), le torri dello sfondo lasciano il posto ai riflettori del logo e i fasci sembrano partire da lì.
- **Novità**: un nuovo giro (`NEWS_ID` `v30`) presenta il nome nuovo e dice che account, statistiche e trofei restano.

## 0.14 Decisione v29: piattaforma dati (PR 38)

Richiesta dell'utente (dicembre 2026): una piattaforma dati gratuita, indipendente dai fornitori, con aggiornamento quotidiano, provenienza e controlli. **Non cambia nessuna domanda.** I documenti di riferimento sono in `docs/`:

- [architettura](docs/architecture/data-platform.md);
- [modello canonico](docs/architecture/canonical-data-model.md);
- [registro delle fonti](docs/data-sources/source-registry.md) e [licenze](docs/data-sources/licensing.md);
- [operazioni](docs/data-pipeline/operations.md), [rollback](docs/data-pipeline/rollback.md) e [baseline](docs/data-pipeline/baseline.md);
- [validazione](docs/data-quality/validation.md).

- **Strati**:
  - bronze: copie immutabili di ogni versione delle fonti, con checksum;
  - silver: modello canonico con ID `trv:<tipo>:<hash>` e provenienza per riga; gli ID dei fornitori stanno solo nel crosswalk `meta.entity_external_ids`;
  - gold: `gold/transfermarkt_compat.duckdb`, le 13 tabelle che i generatori leggono, ricostruite con nomi, tipi, valori e ordine originali.

  Il codice è in `data/trivela_data/platform/`; il magazzino in `data/warehouse/`, mai versionato.
- **Generatori invariati**: leggono il gold attraverso `TRIVELA_TM_DB` e scrivono in una copia di lavoro attraverso `TRIVELA_PACKS_OUT`. Senza le variabili tutto è come prima. Il gold è identico al file Transfermarkt (hash ordinato, tabella per tabella) e i pacchetti generati dal gold sono **identici byte per byte** a quelli di prima. I contratti JSON (manifest, `entities.json`, pacchetti) e gli ID pubblici (`tm:p:`, `x:p:`, `comp:`…) non cambiano.
- **Fonti** (registro in `platform/registry.py`, regole applicate dal codice):
  - **Transfermarkt** resta l'unica fonte del gold e delle domande (§0.5): i `gold_domains` sono una decisione di prodotto;
  - **Reep** (CC0) collega gli ID dei fornitori: 2,15 milioni di collegamenti `bridged`, 3 `ambiguous` registrati come conflitti e mai fusi;
  - **openfootball world/leagues** (CC0) entra solo nel silver e nella copertura (45.023 partite di 31 competizioni fuori dal dataset), senza toccare i filtri dei 5 campionati;
  - i **file statici** (Wikidata, formazioni internazionali, asset) sono registrati con checksum;
  - **StatsBomb** solo in valutazione (sandbox);
  - **Open-Matchday** (non commerciale) fuori dalla pipeline;
  - **API-Football e Sportmonks** pronti ma disattivati finché non c'è un accordo scritto (niente acquisti);
  - **Sofascore, Flashscore, Diretta e OneFootball** vietati.
- **Automazione completa** (hardening della PR 38, decisione dell'utente: l'unico compito ordinario è rivedere e unire le PR). `.github/workflows/data-platform.yml` sostituisce l'aggiornamento mensile e ha due job, più un workflow a parte per la verifica delle PR:
  - **candidate**, ogni giorno: versioni più recenti delle fonti (solo quelle cambiate; quelle aperte invariate si riprendono dall'ultima release approvata) e, il primo lunedì del mese, i file di `data/static` (premi, date degli allenatori e carriere da Wikidata, fase finale del Mondiale 2026, formazioni internazionali), che il file precedente sostituisce in caso di errore o risposta parziale. Poi controlli, una **prerelease** `candidate-…` e, solo se qualcosa cambia, la PR `dati/aggiornamento`;
  - **approve**, dopo ogni merge che tocca i dati (compresa questa PR): ricostruisce le versioni fissate in `data/state/approved.json` (commit, stamp, ETag con sha256), richiede i pacchetti committati byte per byte e pubblica la **release approvata** `data-…`, l'unica «latest», più il bronze delle fonti aperte;
  - **verify** (`data-verify.yml`), su ogni PR: se la PR tocca i dati, la stessa ricostruzione e la parità a perdita zero contro `main`, domanda per domanda e fatto per fatto; altrimenti risulta superato subito. Sta in un workflow suo perché è un controllo obbligatorio di `main`: un job saltato conta come superato, quindi nessun altro evento deve poterlo segnare (test `test_workflows.py`). Le PR del bot non avviano workflow da sole (limite del `GITHUB_TOKEN`): il job candidate fa partire `ci.yml` e `data-verify.yml` sul branch della PR e aspetta che i tre controlli finiscano (`prchecks.py`): conta solo un esito `success` di una run di GitHub Actions sul commit di testa della PR; un controllo saltato, neutro o annullato, una run di un altro commit o una PR che nel frattempo ha cambiato testa fanno fallire il job.
- **Stato approvato:** `data/state/approved.json` è l'unico watermark. Avanza solo con il merge: una PR chiusa non fa avanzare nulla e la novità viene riproposta. Una release approvata si pubblica solo per un commit già su `main` (job approve limitato a `main` e controllo `release.merged_into_default` prima di ogni pubblicazione).
- **Perdita zero:** nessuna domanda, entità, campo, famiglia di ID o conteggio di dominio della baseline approvata (su `main`) può sparire. Il confronto guarda anche dentro le domande (`parity.content_parity`): ogni domanda è scomposta in fatti (membri di una lista, risposta giusta, giocatori e associazioni giocatore-criterio dell'universo di L'Incrocio, nomi e alias delle entità); un fatto perso blocca come una domanda persa e richiede un'eccezione per fatto (`facts`). Ordine, accenti, opzioni sbagliate, giocatori da trovare, fonti e metadati tecnici non sono perdite: si riportano soltanto. Finché `main` non ha una baseline, il confronto usa i pacchetti committati su `main` e le eccezioni si legano al loro hash (`base_packs_sha256`); dopo, solo alla baseline. Una rimozione richiede un'eccezione esplicita in `data/baseline/exceptions.json`, legata alla baseline e approvata con il merge; la candidate la propone da sola e lo dichiara nel titolo della PR.
- **Prima le approvate:** quando i tetti di un pacchetto (`generate.cap`) o una deduplica (una domanda per giocatore, squadra e numero nella Maglia) devono scegliere, le domande della baseline approvata (`data/baseline/ids.json.gz`, `approved.py`) passano davanti alle nuove; le nuove riempiono lo spazio che resta. L'ordine del file non dipende da cosa è approvato, e dopo `baseline --accept` la rigenerazione dà file identici. Così un dato nuovo non fa uscire per caso una domanda già pubblicata.
- **Date dai dati:** la data che le domande dichiarano («dati al …»), la fine delle finestre delle stagioni, il limite dei trasferimenti e gli ultimi anni di premi e carriere si ricavano dall'ultima partita del dataset (`tm_core.data_dates`), mai dall'orologio. Una data dichiarata diversa da quella dei dati blocca la pubblicazione. Con il dataset attuale i testi sono identici a prima.
- **Fonti in errore:**
  - una fonte essenziale (Transfermarkt, i file statici) che non si ottiene blocca tutto;
  - una opzionale (Reep, openfootball) torna alla versione approvata;
  - un file vuoto, illeggibile o con meno record della versione approvata è un errore, mai «una fonte senza dati».
- **Record incompleti:** le partite senza risultato, non giocate o datate fuori dalla propria stagione sono marcate in `silver.matches.record_status`. Non si correggono e non alimentano domande.
- **Archiviazione gratuita:** GitHub Releases. Le approvate e i bronze delle fonti aperte si conservano sempre; le candidate per 30 giorni. `trivela-open.duckdb` e i Parquet si consultano senza ricostruire nulla. Transfermarkt e StatsBomb **non vengono ripubblicati** (solo versione e checksum; il file Transfermarkt resta nella cache di Actions, privata, come acceleratore). Niente Git LFS, niente database nella storia di git.
- **Accesso alle fonti:** nessuna fonte attiva richiede account o chiavi; l'unico segreto è il `GITHUB_TOKEN` creato da GitHub. Restano fuori dall'automazione:
  - gli asset grafici: la build richiede gli originali Commons in cache e i loghi senza licenza non si possono depositare in una release;
  - le API commerciali: serve un accordo scritto, non una chiave.
- **Baseline:** `data/baseline/` (fotografia del dataset e dei pacchetti, elenco degli ID). I pacchetti committati cambiano solo insieme alla baseline (`test_committed_app_data_matches_the_baseline`).
- **Solo calcio maschile** (requisito tassativo dell'utente, correzione B1 della revisione finale): una riga entra nel silver o in una release solo se un dato strutturato dice che è calcio maschile; la mancanza di informazione non basta mai ([perimetro](docs/data-sources/perimeter.md), `platform/perimeter.py`):
  - premi: il vincitore ha come unico P21 «maschio» su Wikidata e il premio non è classificato come calcio femminile. Mai l'ID Transfermarkt come prova. `data/static/awards.json` tiene solo gli uomini e il numero degli esclusi (2 nel dicembre 2026), mai chi sono;
  - openfootball: solo le competizioni dell'elenco rivisto `platform/openfootball_men.json`; una competizione nuova resta fuori (anche dal bronze) finché non viene rivista;
  - StatsBomb: solo `competition_gender == "male"`;
  - Reep: mai un'entità che Reep marca `women`; il registro grezzo non si ripubblica.

  Il controllo `perimeter.men_only` blocca la run se il silver contiene qualcosa fuori perimetro, e lo stesso controllo gira su ogni asset di una release prima del caricamento.
- **Licenze di ciò che si pubblica** (correzione B2): una release contiene solo ciò che `platform/licensing.py` dichiara, file per file e colonna per colonna, con licenza e provenienza nel manifest. Bronze pubblici solo per openfootball world e leagues; nessun bronze per i file di `data/static`, che sono versionati da git (`intl_lineups.json` è CC BY-SA 4.0, Fjelstul e Wikipedia, ma si distribuisce dal repository). Il nome Transfermarkt degli allenatori non esce mai dal magazzino ([licenze](docs/data-sources/licensing.md)).
- **Pubblicazione riprendibile** (correzione C1): bozza, caricamento, verifica di ogni asset riscaricato e solo dopo pubblicazione, sempre come ultimo passo del job, dopo i test. Un nuovo tentativo riprende senza duplicati; un contenuto diverso sotto lo stesso tag blocca tutto ([operazioni](docs/data-pipeline/operations.md)).
- **File del repository** (chiusura della PR 38): ogni file di `data/static` dichiara provenienza, licenza e base di pubblicazione in `licensing.REPO_STATIC` (test bloccante):
  - `intl_lineups.json` contiene i Mondiali di Fjelstul e gli Europei di Wikipedia, entrambi CC BY-SA 4.0; bokamosho98 non è più una fonte (§0.10);
  - `managers.json` contiene solo Wikidata;
  - i loghi di luukhopman restano un'eccezione decisa dall'utente (§0.8).
- **Motivi delle eccezioni** (C3): un'eccezione di parità vale solo con un motivo scritto a mano e specifico; il segnaposto proposto dalla candidate fa fallire la verifica.

## 0.13 Decisione v26: carriere dei giocatori da Wikidata

Stessa richiesta dell'utente di §0.12 («integriamo le nuove fonti»). La tabella dei trasferimenti di Transfermarkt ha dei buchi, soprattutto prima del 2012 (Luca Toni alla Juventus nel 2011, Gerrard ai LA Galaxy): Wikidata, già usata per date e premi, li colma in parte con «membro della squadra sportiva» (P54).

- **Fonte**: Wikidata (CC0), interrogata con SPARQL dal servizio pubblico, con le pause e i tentativi di `managers.sparql`. La copia usata è versionata in `data/static/wd_careers.json` (97.542 passaggi; `uv run python -m trivela_data.careers` la aggiorna), così la generazione resta offline e riproducibile. Modulo `data/trivela_data/careers.py`.
- **Un passaggio si tiene solo se**:
  - giocatore e squadra si abbinano per ID Transfermarkt (P2446, P7223), mai per nome;
  - Wikidata registra almeno una partita (P1350 ≥ 1) e l'anno d'inizio (P580): un tesseramento senza partite non conta, e così le seconde squadre senza presenze (Keirrison «al Barcellona»);
  - è una squadra di club che Transfermarkt conosce, non una nazionale, ed è iniziato entro il 2025 (Wikidata ha già i trasferimenti del 2026/27, il dataset no);
  - il giocatore è **noto** (`TM.notable`).
- **Controllo prima dell'uso** (`Careers.ok`): i passaggi dal 2013 nelle squadre del dataset devono essere confermati da Transfermarkt (partite o trasferimenti) almeno all'88% (`MIN_AGREE`). Sui giocatori noti: **7.708 su 8.307 (92,8%)**. Su tutti i giocatori solo il 77%: per questo valgono solo i noti (test). I non confermati sono stati controllati a mano a campione: 30 su 30 veri, e 92 su 95 prima del 2013; gli errori sono quasi sempre una seconda squadra registrata come prima squadra.
- **Transfermarkt smentisce, Wikidata cede** (regole che tolgono e non aggiungono mai):
  - R1: il dataset ha tutte le partite di campionato di quella squadra in quegli anni, e nessuna sua (145 passaggi tolti: Tapia «al Barcellona» 2022–2025);
  - R2: Transfermarkt lo porta in quegli anni in un'altra squadra del dataset che Wikidata non elenca (29 tolti: Vidal «all'Universidad de Chile» 2007–2011 al posto del Leverkusen).
- **Dove entra**:
  - **L'Incrocio** (§4.18): «ha giocato per» accetta anche i passaggi noti solo a Wikidata, ma come **risposte morbide**. Sono giuste se le scrivi, ma non rendono mai valida una griglia, non sono mai mostrate come soluzione e sono elencate per ultime. Riguardano 1.213 appartenenze di 717 giocatori; le griglie possibili restano le stesse. Così un errore di Wikidata, se sopravvive ai controlli, può solo far accettare una risposta, mai crearne una obbligatoria.
  - **Il Giramondo** (§4.7): una carriera si scarta se Wikidata ha una squadra, assente dai trasferimenti di Transfermarkt, iniziata **tra** il primo e l'ultimo anno mostrati: la carriera mostrata avrebbe un buco. 22 carriere su 1800 sostituite. Wikidata non aggiunge mai tappe alla carriera mostrata.
  - Nessun altro gioco: classifiche, insiemi e catene restano solo su Transfermarkt.
- Test: `data/tests/test_careers.py` (copia statica, controllo all'88% sui noti e non su tutti, casi Toni/Keirrison/Becão, risposte morbide di L'Incrocio) e un test del motore (una squadra nota solo da Wikidata non rende valida una griglia ed è elencata per ultima).

## 0.12 Decisione v26: openfootball per la fine del Mondiale 2026 e il controllo dei risultati

Richiesta dell'utente: integrare le nuove fonti consigliate dalla revisione v25 (§19), «senza intaccare la sanità dei giochi» e «facendo molta attenzione che non stiamo falsando nessun dato». Il dataset Transfermarkt si ferma al 6 luglio 2026: del Mondiale 2026 ha solo i gironi.

- **Fonte**: `openfootball/worldcup` e `openfootball/football.json`, **pubblico dominio (CC0)**, scaricati con `git clone` (mai dal sito di nessuno). La copia usata è versionata in `data/static/openfootball_wc2026.json` con il commit della fonte (`uv run python -m trivela_data.openfootball` la aggiorna). Modulo `data/trivela_data/openfootball.py`.
- **Prima si controlla, poi si usa.** La fase a gironi di openfootball si confronta con Transfermarkt partita per partita; se una sola cosa essenziale non torna, la fase a eliminazione diretta **non si usa** e i pacchetti restano come prima (`WC2026.ok`). Risultato del controllo (commit `25260b1`, 21 ottobre 2026): **72 risultati su 72, 215 marcatori su 215, 10 espulsi su 10, 178 ammoniti su 178, 1584 titolari su 1584**; minuti dei gol 213 su 215 (i recuperi), sostituzioni 681 su 687. Le nazionali si abbinano a Transfermarkt dalle partite dei gironi, i giocatori dalla rosa ufficiale (data di nascita e nome; un solo convocato senza abbinamento, che non ha giocato).
- **Fase a eliminazione diretta** (32 partite, numeri ufficiali 73–104): ogni partita deve coincidere con il secondo file della fonte (`cup_finals.txt`: data, risultato, rigori, marcatori), ogni giocatore deve essere abbinato, 11 titolari per squadra, la serie di rigori deve tornare con il risultato. Il campione (Spagna) è confermato anche da Wikidata. Una partita in cui i due file danno minuti diversi per gli stessi gol (Messico-Ecuador) resta, ma i suoi Copioni non dicono i minuti.
- **Cosa non dice openfootball, non lo inventiamo**: niente assist, niente gol di testa o di piede, niente numeri di maglia né ruoli. Quindi classifiche e insiemi di assist e di gol di testa si fermano alle finestre senza il 2026; La Formazione e La Maglia del 2026 restano sui gironi di Transfermarkt; i minuti giocati servono solo a contare le presenze.
- **Dove entra**: in tutti i giochi che usano i Mondiali (Tiro Secco «nazionali», Dal Dischetto, La Decina, L'Asta, Testa a Testa, L'Incrocio): campione, finale, terzo posto, percorsi, marcatori, Top 10 e insiemi 2006–2026 e 2014–2026. La notorietà dei giocatori non cambia (si calcola senza queste partite), così le altre domande restano identiche. Ogni domanda che usa questi dati cita openfootball; quelle su una sola partita citano il proprio tabellino, i totali dei profili Transfermarkt («presenze in nazionale») no.
- **Controllo dei risultati dei campionati**: tutte le partite di Serie A, Premier League, Liga, Bundesliga e Ligue 1 di `football.json` dal 2012/13 al 2025/26 confrontate con Transfermarkt: **24.014 su 24.014 uguali** (66 non trovate per nomi di squadra non abbinati). Non cambia nessuna domanda: conferma la fonte principale.
- Test: `data/tests/test_openfootball.py` (controllo, numeri, niente dettagli inventati, risultati dei campionati, niente assist e gol di testa del 2026, Formazione e Maglia senza openfootball) e `test_national_questions_only_on_finished_tournaments_and_known_players`.

## 0.11 Decisione v21: account online, avatar, trofei, squadre

> **v24, statistiche personali e di squadra** (decisioni dell'utente):
> - Una **squadra è la coppia di account** che gioca insieme; nome e colori sono quelli usati l'ultima volta che hanno giocato insieme. Ognuno ha tante squadre quanti compagni.
> - Le partite **da solo** (1 contro 1, da solo contro due, allenamento, torneo) contano nelle statistiche **personali**; quelle **in due con un altro account** contano **solo per la squadra**, mai per le persone. In due con un **ospite** la partita **non conta** da nessuna parte. La memoria delle domande viste resta personale in ogni caso.
> - Ogni membro tiene una **copia** della squadra nel **proprio** documento (`Profile.teams`, chiave: i due username ordinati): ognuno scrive solo il proprio, come prima, e la stessa partita aggiorna le due copie.
> - **Storico**: le ultime **10** partite personali e le ultime 10 di ogni squadra (avversario, punteggio, formato, giochi, data).
> - **Tutto automatico**: le statistiche si scrivono da sole a fine partita, nessuno salva niente a mano.
> - **Azzeramento**: un profilo salvato da una versione precedente (`Profile.v` < 23) riparte da zero alla prima lettura: statistiche, rivalità, trofei, storico e squadre; nome, avatar e domande viste restano. Si salva da solo alla partita successiva.
> - Le pulsantiere mandano l'username dell'account con il profilo (`hello.account`), così la squadra di due telefoni è riconosciuta.

Richiesta dell'utente: un accesso «anche banale» con username e password, perché ogni giocatore veda le sue statistiche e il suo avatar in Home; avatar da scegliere o creare; sfide 1 contro 2 e 2 contro 2 con chi entra in sala d'attesa.
- **Account online con Firebase** (decisione dell'utente, piano gratuito Spark): è l'**unica eccezione** a «nessun server nostro» e vale solo per gli account. Le stanze restano senza server (§12). Firebase Authentication con email e password, dove l'email è fatta dallo username (`<nome>@trivela.invalid`, dominio riservato: nessuna email viene mai inviata e a Firebase non arriva nessun dato personale). Un documento Firestore per giocatore, `users/{uid}`, leggibile e scrivibile **solo dal suo proprietario** (`firebase/firestore.rules`). Il progetto è dell'utente (`trivela-6c07b`, piano Spark gratuito): la configurazione pubblica sta in `apps/web/src/runtime/firebase-config.ts` (passi in `docs/firebase.md`). Provato dal vivo: registrazione con l'email fatta dallo username, salvataggio e lettura del profilo, regole che rifiutano i profili altrui, i documenti fuori da `users/` e i profili troppo grandi, username doppio e password sbagliata rifiutati.
- **Senza configurazione** (o con `?backend=local`, usato dai test) la stessa interfaccia (`AccountBackend`, `runtime/account.ts`) tiene **account locali** sul dispositivo, con la password cifrata (PBKDF2). Nessuno è obbligato ad accedere: gli ospiti giocano come prima.
- **Username** di 3–16 caratteri (lettere minuscole, numeri, trattino basso), unico; password di almeno 6 caratteri, gestita da Firebase (mai salvata da noi). Senza email una password dimenticata non si recupera da sé: lo dice la pagina di registrazione; si cambia da loggati.
- **Cosa tiene un profilo** (`runtime/stats.ts`): avatar; record (partite finite contro qualcuno, vinte, pari, perse, serie); per ogni gioco partite giocate, risposte giuste e sbagliate, punti; sei trofei; rivalità con ogni avversario; le **domande già viste** (al più 3000), così le domande non si ripetono per la persona su ogni dispositivo: una partita esclude l'unione di quelle viste dai giocatori e dal dispositivo. Il motore conta giuste, sbagliate e tris per lato e per gioco (`MatchState.tally`).
- **Più persone allo stesso Schermo**: ogni posto può accedere col proprio account solo per quella partita (sessione in memoria, lo Schermo non resta loggato con gli amici); a fine partita lo Schermo aggiorna il documento di ciascuno. Nelle stanze è il **telefono** a scrivere le proprie statistiche, dallo stato finale che riceve: ogni account tocca solo il proprio documento.
- **Avatar e trofei**: §14.4. **Squadre**: §3.10. **Home**: §14.5.
- L'SDK di Firebase si carica solo quando serve e non va nella precache (`vite.config.ts`).

## 0.10 Decisione v19: formazioni dei Mondiali e degli Europei

Il dataset Transfermarkt ha le formazioni titolari delle nazionali solo per i gironi del Mondiale 2026. Per le edizioni precedenti servono due fonti, entrambe **CC BY-SA 4.0** e **pubbliche nel repository**: `data/static/intl_lineups.json` (`uv run python -m trivela_data.intl`, `intl_store.py`), con licenza, attribuzione e versione esatta di ogni input nel file (`about`).

**PR 38, dicembre 2026 (decisione dell'utente: «individua una fonte alternativa compatibile, evitando perdite informative»).** `bokamosho98/EURO-1960-2024` non dichiara licenza né provenienza e copia i dati di UEFA.com: usarlo, anche in privato con un commit fissato, non dava il diritto di pubblicare ciò che se ne ricava. È stato tolto del tutto e sostituito dalle voci della **Wikipedia in inglese**.

Le due fonti:
- **Mondiali 2006–2022**: *Fjelstul World Cup Database* (`jfjelstul/worldcup`), **CC BY-SA 4.0**, © 2023 Joshua C. Fjelstul, Ph.D. Attribuzione nelle fonti dell'app; i dati sono modificati (abbinati a Transfermarkt) e le domande che li usano sono anch'esse CC BY-SA 4.0. Titolari completi in tutte le 320 partite. Commit e sha256 dei file in `about.wc`.
- **Europei 2008–2024**: voci della **Wikipedia in inglese** (*UEFA Euro AAAA Group X*, *knockout stage*, *final*, *squads*: 41 voci), **CC BY-SA 4.0**, contributori di en.wikipedia.org. Ogni voce è fissata a una revisione (`about.euro.pages`: revid e sha256 del testo). Si legge solo con `index.php?action=raw&oldid=…`, poche pagine al mese, con un User-Agent dichiarato e i limiti di `assets.polite_get` (nessuno scraping di pagine HTML). `wp_euro.py` legge le tabelle delle formazioni: titolari e **sostituti entrati** (`{{subon}}`), come Fjelstul. Le riserve non entrate restano fuori: la vecchia fonte le contava come presenze. Numero di maglia e data di nascita vengono dalla voce della rosa; il ruolo è quello della riga della partita (CB, LM, RW…, convertito come nei Mondiali), quello della rosa (GK/DF/MF/FW) solo se la riga non lo dice; i marcatori da `{{goal}}`; gli autogol restano fuori, il recupero si somma (45+2 → 47). Una voce incoerente ferma la ricostruzione (`SourceError`): un giocatore fuori rosa, una squadra senza undici titolari o un numero diverso dalla rosa. Tutte le 215 partite hanno le due formazioni (prima 185).
- Il rinnovo mensile (`platform/static_refresh.py`) riprende l'ultimo commit di Fjelstul e le revisioni correnti delle 41 voci e ricostruisce il file a freddo. Il livello Transfermarkt vede solo i Mondiali del file (`TRIVELA_INTL_SCOPE=wc`): gli stessi input danno lo stesso file su ogni runner. Il file cambia solo con una PR, che passa dalla parità.
- **Effetto sui pacchetti** (perdita zero, §0.14, confronto fatto per fatto; elenco completo con le prove in `docs/data-pipeline/reports/pr38-differenze.md`): nessuna entità persa. Le 169 domande che citavano bokamosho98 ora citano Wikipedia, e lo stesso fanno quelle nuove: 170 in tutto, in Maglia, Formazione, Asta, Tiro Secco e L'Incrocio. Arrivano 5 formazioni dell'Europeo 2020 e 7 domande della Maglia (3 degli Europei e 4 di club, nei posti lasciati liberi sotto i tetti del pacchetto); ne escono 7, ognuna con un'eccezione motivata (`data/baseline/exceptions.json`): quattro contavano come partite le panchine senza ingresso (Trossard 2020, Veloso 2008, El Shaarawy 2024, Piatek 2024), tre hanno un centrocampista con un numero classico secondo il ruolo della partita (Forsberg 2016, Kerkez 2024, Alexander-Arnold 2024). Dentro le domande rimaste: L'Incrocio perde 202 associazioni «ha giocato un Europeo» di giocatori che agli Europei non sono mai scesi in campo (10 escono dall'universo) e ne guadagna 52 (48 Europei e 4 Mondiali, giocatori prima non collegati); 81 moduli degli Europei nella Formazione sono ricontati sui ruoli della partita, con la regola dei Mondiali (il conteggio dalle sigle di Wikipedia dà anche moduli e posizioni sbagliati, come l'Italia in 3-3-4 contro la Germania nel 2016 e in 4-2-4 nella finale del 2012, come già nei Mondiali: limite noto, attività separata in `docs/data-pipeline/reports/formazione-moduli.md`). Quando i tetti dei pacchetti o la regola «una domanda per fatto» devono scegliere, le domande approvate vengono prima delle nuove (`approved.py`, §0.14).
- StatsBomb Open Data è stato scartato: i suoi termini vietano di ridistribuire i dati.
- **Abbinamento**: una partita va alla partita Transfermarkt dello stesso giorno (o del giorno accanto) tra le stesse squadre (535 su 535). Un giocatore va al suo ID Transfermarkt quando nome e data di nascita coincidono, o data di nascita, nazionale e cognome indicano un solo giocatore; altrimenti è **importato con il nome della fonte** e un ID suo (`x:p:…`), uguale nelle due fonti, e vale come ogni altro giocatore: può essere tra i cinque da trovare e il correttore lo riconosce (decisione dell'utente: niente oscuramenti né mezze misure). Quando le due fonti scrivono in modo diverso la data o il cognome valgono anche, sempre con un solo candidato della stessa nazionale, lo stesso cognome con la data di nascita entro un mese (Sommer: 7 o 17 dicembre 1988) e la stessa data con il cognome traslitterato in un altro modo (Husiev/Gusev). 707 persone senza Transfermarkt.
- **Marcatori senza nome**: chi ha smesso prima del 2012 è nel dataset senza nome; il gol della fonte allo stesso minuto, per la stessa squadra e nella stessa partita gli dà nome e data di nascita (104 giocatori). Un gol nel recupero che Transfermarkt segna al 45' o al 90' vale per il minuto della fonte, solo se nessun gol coincide già (Vastić, 90+3 di Austria-Polonia 2008).
- **Nazionalità mancanti (v28)**: per alcuni giocatori noti il dataset lascia vuoto `country_of_citizenship` (Quagliarella, Handanovic, Nainggolan, Seferovic…). In quel caso la nazionale per cui il giocatore è sceso in campo a un Mondiale o a un Europeo (formazioni di Transfermarkt e di queste fonti) è la sua nazionalità, **solo se è una sola**; una nazionalità data dal dataset non si cambia mai (`TM._nat_from_teams`, nomi dei Paesi allineati con `TEAM_NAT`). Oggi 114 giocatori. Effetti: «Italia × Sampdoria» accetta Quagliarella in L'Incrocio, Handanovic guida gli sloveni della Serie A, Seferovic entra tra gli svizzeri.

## 0.9 Decisione v17: albo d'oro di Pallone d'oro e Scarpa d'oro da Wikidata

Il dataset Transfermarkt non ha i premi individuali. L'utente ha scelto **Wikidata** (CC0, già usata per le date di nascita degli allenatori) per l'albo d'oro del **Pallone d'oro** (`Q166177`) e della **Scarpa d'oro europea** (`Q233454`): dichiarazioni `P166` con l'anno `P585`, vincitore abbinato **solo per ID Transfermarkt** (`P2446`), mai per nome. File versionato: `data/static/awards.json` (`uv run python -m trivela_data.awards` lo rinnova; `trusted()` applica i controlli).

Wikidata su questi premi è **incompleta e a volte sbagliata** (a novembre 2026 la Scarpa d'oro elenca i capocannonieri dei Mondiali Klose 2006 e Müller 2010, mancano diversi anni e i premi condivisi; il Pallone d'oro non ha gli anni 2010–2017, quelli del «FIFA Ballon d'Or»). Un anno si usa solo se è affidabile:
- **Pallone d'oro**: un solo vincitore con ID Transfermarkt, uomo, presente nel dataset, cerimonia prima della data dei dati (fino al 2025). Oggi 11 anni: 2001, 2007–2009, 2018, 2019, 2021–2025.
- **Scarpa d'oro**: il vincitore dev'essere, nella stagione che finisce in quell'anno, il **capocannoniere netto** dei cinque campionati nel dataset (gol tutti registrati, nessuno a pari gol): un premio condiviso o una voce sbagliata non passano. Oggi 3 anni: 2016, 2018, 2019.

Le domande portano la fonte Wikidata e il tag `comp:PREMI` (nessun campionato: escono con qualsiasi filtro campionati). Non aggiungere altri premi senza una decisione dell'utente.

## 0.8 Decisione v16: asset grafici da fonti libere (stemmi e foto)

L'utente ha autorizzato fonti esterne gratuite **solo per asset grafici** (stemmi e fotografie) necessari ai giochi visivi e alle figurine, con provenienza documentata e diritti rispettati. I fatti calcistici restano solo Transfermarkt (§0.5).

- **Fonti accettate**:
  - **Wikidata** (CC0) per l'identità: una squadra si abbina **solo** con il suo ID Transfermarkt (`P7223`), un giocatore solo con il suo (`P2446`), mai per nome; l'ID deve portare a un solo elemento e l'elemento a un solo ID. Lo stemma è la dichiarazione `P154` in uso (rango preferito, altrimenti l'unica senza data di fine); la foto è l'immagine `P18`, solo se è una.
  - **Wikimedia Commons** per file, licenza e autore (`imageinfo` + `extmetadata`).
- **Eccezione decisa dall'utente (v16): i loghi di `luukhopman/football-logos`**. Il repository GitHub raccoglie circa 400 loghi di squadre di 25 campionati europei (PNG 139×181) e **non dichiara una licenza** né la provenienza delle immagini. L'utente ha scelto di usarli lo stesso, **sotto la propria responsabilità**, sapendo che il sito è pubblico e che i titolari possono chiederne la rimozione. Regole:
  - solo **loghi di squadre**, solo per Indovina lo Stemma; sostituiscono lo stemma di Commons della stessa squadra (le altre squadre restano con quello di Commons);
  - ogni file è abbinato all'**ID Transfermarkt** della squadra in una tabella versionata, `data/static/logos_map.json`: proposta automatica sui nomi del dataset nello stesso campionato, poi controllo a occhio dell'intero insieme (logo e nome della squadra affiancati); i casi incerti corretti a mano o lasciati fuori. La build legge solo la tabella, mai i nomi. Restano fuori le squadre che non sono nel dataset (es. i campionati di Bulgaria, Israele, Ungheria);
  - nel manifest ogni logo ha fonte, pagina del file nel repository (al commit usato), licenza «non dichiarata», marchio sì e lo stato «decisione dell'utente»; l'attribuzione compare alla rivelazione e nella pagina «Fonti dei dati»;
  - il repository si scarica con `cd data && uv run python -m trivela_data.assets logos` (clone in `data/cache/assets/football-logos/`, non versionato), poi `assets build`.
- **Fonti scartate**: **API-Football** (`media.api-sports.io`), perché i loghi sono distribuiti con l'API, senza una licenza per file da poter verificare; **TheSportsDB**, perché le immagini sono caricate dagli utenti e i diritti restano dei titolari, senza una licenza per file. Senza una licenza verificabile non si pubblica (§17).
- **Licenze** (classificazione automatica da `extmetadata`, `data/trivela_data/assets.py`):

  | Classe | Pubblicato | Modificabile | Note |
  |---|---|---|---|
  | CC0, pubblico dominio (es. `PD-textlogo`) | ✅ | ✅ | molti stemmi sono pubblico dominio perché sotto la soglia di originalità, ma restano **marchi** registrati (segnalati nel manifest) |
  | CC BY, CC BY-SA | ✅ | ✅ | con attribuzione; una versione trasformata di un file CC BY-SA resta CC BY-SA |
  | CC BY-ND | ✅ (solo originale) | ❌ | mai trasformato, quindi mai in un gioco che trasforma; per le foto (mostrate solo come ritratto in pixel) escluso |
  | CC …-NC, GFDL senza altra licenza, non libero, sconosciuta | ❌ | ❌ | non scaricato né pubblicato |

  Per ogni file il manifest registra: soggetto (`tm:c:…`/`tm:p:…`), ID Wikidata, pagina e URL originale, fonte, licenza e suo URL, autore, attribuzione, marchio sì/no, `modifiable`, file locali, stato di verifica.
- **Uso dei marchi**: lo stemma serve solo a indicare la squadra in una domanda o in una rivelazione; nessun marchio è usato come branding di TRIVELA (invariante 8).
- **Pipeline** (manuale, mai dal browser, idempotente):
  - `cd data && uv run python -m trivela_data.assets fetch [--photos N] [--download M] [--refresh]`: identità e licenze (salvate in `data/static/assets_sources.json`), poi i file, in cache in `data/cache/assets/` (non versionata). Si scaricano solo i file pubblicabili: prima le miniature PNG da 250 px degli stemmi, poi gli SVG originali che servono alla variante senza scritte, infine le foto dei giocatori più noti (miniature da 330 px). Rilanciato, riprende da dove si era fermato; identità e licenze si rileggono solo con `--refresh`.
  - `cd data && uv run python -m trivela_data.assets build`: offline; scrive `apps/web/public/crests/`, `apps/web/public/photos/`, `apps/web/public/data/assets-manifest.json`, `data/static/crests.json` e `data/static/photos.json`. Poi `cd data && uv run python -m trivela_data.generate --only figurina,stemma` (rigenera solo i giochi che usano gli asset: gli altri pacchetti restano identici) e `node tools/flags.mjs`.
- **Rate limit**: un client Wikimedia senza contatto nell'User-Agent ha circa **600 kB al minuto**. La pipeline va più piano: dopo ogni file aspetta in proporzione al suo peso (circa 9 kB/s), almeno 12 secondi (circa 5 file al minuto, sotto il limite di raffica); rispetta `Retry-After`; raggruppa 50 file per chiamata API; usa solo larghezze standard delle miniature. I file passano da `curl` (HTTP/2) con l'User-Agent della pipeline, mai travestito da browser: il client HTTP/1.1 di Python riceveva 429 a qualunque ritmo. Chi vuole limiti più larghi può aggiungere a mano un contatto con `TRIVELA_UA_CONTACT`; la pipeline non lo compila mai da sola.
- **Peso e PWA**: stemmi in PNG da 128 px, foto ridotte a ritratti da 60×80 pixel a 32 colori (pochi kB l'uno). Per Indovina la Figurina, la stessa foto anche in cinque mosaici da 3×4 a 30×40 (§4.16). Le cartelle `crests/` e `photos/` e i dati `data/` (pacchetti, manifest) sono **fuori dalla precache**: si scaricano solo quando servono e restano in una cache a runtime (`trivela-assets`, 300 file al massimo).
- **Soglia dei giochi visivi**: le domande dipendono dagli asset con licenza. Un gioco visivo ha una soglia propria (Indovina lo Stemma: **150**; Indovina la Figurina: **300**) invece di 1000, e non si gonfia mai con copie: una domanda per stemma e per variante.

### 0.7 Identità visiva e menu principale (v6)

- **Stile «tramonto pixel»**: cielo a fasce viola → magenta → arancio → crema con retinatura (dithering), nuvole e luna in pixel, stelle scintillanti, logo TRIVELA a due strati (riempimento lavanda e ombra 3D). Nessun countdown. Le partite restano nello stadio notturno, con gli stessi colori di accento, così le schermate sembrano un'unica app.
- **Menu principale** da app seria: schermata d'avvio con logo e «PREMI START» (serve il gesto per l'audio); poi un menu a **carte** con icona, titolo e una riga di spiegazione per ogni modalità, in due gruppi: «GIOCA SU QUESTO SCHERMO» (Partita completa, consigliata; Sfida Rapida; Allenamento) e «CON GLI AMICI» (Schermo + telefoni; Torneo tra amici; Entra con codice). Bersagli touch ≥ 48 px, nessun testo tagliato su PC, tablet e telefono (verificato con `tools/shots.mjs`).
- **Home v7**: gerarchia più netta. A sinistra «GIOCA SU QUESTO SCHERMO»: *Partita Classica* in grande, sotto affiancate *Sfida Rapida* e *Allenamento*; a destra «CON GLI AMICI» con tre carte compatte. Sotto, una **barra delle impostazioni** sempre in vista: **TIMER ON/OFF**, **FILTRO ANNO** (tutte le stagioni, oppure dal 2014, 2016, 2018, 2020, 2022, 2024), **Impostazioni** (audio, correttore) e **Fonti dei dati**. Timer e anno sono ricordati sul dispositivo e valgono per ogni partita avviata da lì; le pagine di setup propongono lo stesso anno e lo lasciano cambiare per una sola partita.
- «PREMI START» reagisce al clic e non al primo contatto: sugli schermi touch lo stesso tocco premeva anche la carta del menu che compariva sotto il dito.
- **Schermata START in verticale (v28)**: in alto il logo, con il corpo calcolato sulla larghezza e sul numero di lettere (`Logo fit`: non esce mai dai bordi, ed è pronto per il nome futuro), le lettere che entrano una dopo l'altra, e il motto su una riga; al centro il pallone voxel che rimbalza con la sua ombra; in basso «PREMI START» grande su una targa scura e, in colonna, il numero di domande e la data dei dati. In orizzontale resta com'era. Tutto fermo con «riduci movimento».
- **Home in verticale (v28)**: l'arena prende lo spazio libero e l'avatar si misura su di essa (tra 150 e 400 px, in base ad altezza e larghezza disponibili), con il record (partite, vittorie, trofei) attaccato sotto la targhetta del nome. Le modalità sono un **carosello di carte** sempre in vista (icona, nome, una riga) sopra GIOCA, che porta il nome della modalità scelta; via il foglio delle modalità. Sui telefoni bassi (query sull'altezza) carte e pulsante si compattano.
- Nessun nome, logo o voce di terzi: tutto il pixel art è disegnato nel codice (invariante 8). Dalla v30 lo stile «tramonto pixel» è sostituito dallo stadio di notte e dal logo ufficiale MANITA (§0.15).

---

## 1. Glossario

- **Partita**: sfida 1v1 composta da 5 giochi sorteggiati tra gli 8 del catalogo.
- **Gioco / Prova**: uno degli 8 mini-giochi del catalogo (§4).
- **Schermo**: dispositivo orizzontale che mostra tabellone, grafiche, timer e punteggi.
- **Regia**: dispositivo verticale del conduttore (Modalità A).
- **Controller**: smartphone personale di uno sfidante (Modalità B a 3 schermi).
- **Grafo**: database canonico dei fatti calcistici verificati (§8.2).
- **Istanza di domanda**: domanda concreta prodotta da un generatore o dalla redazione, con risposta, fonti e metadati.
- **Famiglia di fonti**: gruppo di fonti non indipendenti tra loro (es. Wikipedia + Wikidata = famiglia *Wikimedia*).
- **ANNO**: valore del filtro "Domande sul calcio a partire dall'anno".
- **Copione**: testo narrativo (aneddoto/retroscena) associato alla risposta; letto dal conduttore in Modalità A, mostrato a schermo in Modalità B.

---

## 2. Modalità di gioco e dispositivi

### 2.1 Modalità A — Con Conduttore (Schermo + Regia)

- **Schermo** (PC/TV/monitor/tablet) — **solo orizzontale**. Mostra tabellone, prove, timer, indizi scoperti, punteggi. Unico dispositivo che riproduce audio.
- **Regia** (smartphone/tablet) — **solo verticale**. Telecomando del conduttore:
  - avvia/ferma timer, scopre indizi, avanza le fasi;
  - vede in anticipo soluzioni, varianti accettate e fonti;
  - valida le risposte date a voce (✓/✗) e assegna i punti previsti dalla prova;
  - legge il **Copione** di ogni risposta.
- Il conduttore è il giudice delle risposte a voce: è una regola del gioco, non una contestazione (P2).

### 2.2 Modalità B — Senza Conduttore

- **B1 · Schermo singolo**: un dispositivo (tablet/telefono/PC), orizzontale.
  - Giochi a turni: *pass-and-play* (ci si passa il dispositivo).
  - Giochi a prenotazione: dispositivo al centro, **doppio pulsante** ai bordi (§2.4).
  - Funziona offline una volta caricati i pacchetti dei giochi sorteggiati.
- **B3 · Tre schermi**: Schermo centrale orizzontale + 2 smartphone **verticali** come controller (pulsante, inserimento risposte).
- In Modalità B, dopo ogni risposta lo Schermo rivela esito e mostra automaticamente il **box Copione**.

### 2.3 Matrice dispositivi

| Configurazione | Ruoli | Orientamento |
|---|---|---|
| 1 dispositivo | Schermo (B1) | Orizzontale |
| 2 dispositivi | Schermo + Regia (A) | Orizz. + Vert. |
| 3 dispositivi | Schermo + 2 Controller (B3) | Orizz. + Vert. + Vert. |
| 4 dispositivi | Schermo + Regia + 2 Controller (A con pulsantiere) | Orizz. + Vert. ×3 |

### 2.4 Doppio pulsante su schermo singolo (B1)

- Due assetti selezionabili:
  - **Leggio** (default): dispositivo in piedi, giocatori affiancati. Pulsante P1 a sinistra, P2 a destra, tabellone al centro.
  - **Tavolo**: dispositivo piatto, giocatori uno di fronte all'altro. Pannelli laterali ruotati ±90°, contenuto centrale duplicato e specchiato.
- Pulsanti: fasce verticali a tutta altezza (~18–20% della larghezza ciascuna), colori neon dei giocatori.
- Input: `pointerdown`, `touch-action: none`, multitouch indipendente; tastiera fisica su PC (`A` = P1, `L` = P2).
- Arbitraggio: vince il `event.timeStamp` più basso; a parità esatta nello stesso frame decide il seme della partita (deterministico).
- **Falsa partenza**: pressione prima della comparsa dell'indizio ⇒ blocco di 1 s per quel giocatore.
- Dopo la prenotazione: indizi congelati, pulsante avversario spento/grigio, campo di risposta al centro (sui dispositivi touch la scrittura avviene nella barra in alto, §0.6).
- Feedback: flash laterale + `navigator.vibrate` dove disponibile.

---

## 3. Struttura della partita

### 3.1 Setup

1. Modalità e dispositivi (§2), con abbinamento via codice stanza/QR (§12).
2. Nomi dei due giocatori.
3. **Filtro anno**: "Domande sul calcio a partire dall'anno: [ANNO]" (default: nessun filtro). Si applica secondo la tabella §3.3.
4. Sorteggio dei 5 giochi (§5.2), mostrato con carte che si scoprono una alla volta.

### 3.2 Turni

- Gioco 1: inizia chi vince il sorteggio iniziale. Il motore lo sceglie con l'RNG con seme (`state.coin`); lo Schermo lo mostra (v15) con una **moneta in pixel** con una faccia per giocatore (l'iniziale nel suo colore) che sale, gira su se stessa e atterra sulla faccia di chi inizia; sotto compare «MONETA: INIZIA …» e poi «SI PARTE». Solo `transform` e `opacity`; con `prefers-reduced-motion` la moneta è già ferma sulla faccia giusta.
- Dal gioco 2 in poi: **inizia chi è in svantaggio** nel punteggio generale. A parità inizia chi **non** ha iniziato il gioco precedente.

### 3.3 Applicazione del filtro anno

Regola generale: **elenchi e classifiche usano tutte le stagioni e ignorano il filtro**; i giochi su singolo fatto o singola persona lo rispettano.

| Gioco | Filtro | Criterio di ammissibilità |
|---|---|---|
| Tiro Secco | ✅ | Tutti i fatti della domanda hanno data ≥ ANNO (`year_min ≥ ANNO`) |
| Il Mercato | ✅ | Data del trasferimento ≥ ANNO |
| La Formazione | ✅ | Data della partita ≥ ANNO |
| La Maglia | ✅ | Stagione ≥ ANNO |
| Il Giramondo | ✅ | Il giocatore ha almeno un trasferimento ≥ ANNO (la carriera precedente si mostra comunque) |
| La Decina | ❌ | Tutte le stagioni coperte |
| Dal Dischetto | ❌ | Tutte le stagioni coperte |
| L'Asta | ❌ | Tutte le stagioni coperte |
| Testa a Testa | ❌ | Statistiche su finestre complete o su dati anagrafici: come le classifiche |
| Le Bandiere | ✅ | Stagione della partita ≥ ANNO |
| Indovina lo Stemma | ❌ | Lo stemma è quello in uso oggi: non appartiene a una stagione |
| Indovina la Figurina | ✅ | L'ultima stagione del giocatore nel dataset è ≥ ANNO (come Il Giramondo: la figurina può mostrare una stagione precedente) |

"Stagione ≥ ANNO": la stagione 2015/16 vale come 2015. I dati partono dal 2012/13: se il filtro lascia troppe poche domande a un gioco, quel gioco esce dal sorteggio.

### 3.4 Campionati inclusi

- Il setup (schermo singolo, sala d'attesa, torneo) permette di scegliere da quali **campionati** pescare le domande: Serie A (con Coppa Italia e Supercoppa italiana), Premier League, LaLiga, Bundesliga, Ligue 1. Di default sono tutti attivi; ne resta sempre almeno uno. La scelta è ricordata sul dispositivo e, nel torneo, è fissata per tutte le sfide.
- **Sempre incluse**: nazionali, Mondiali, Europei, Champions League, Europa League, Conference League, Supercoppa europea.
- Regola: ogni istanza porta i campionati a cui appartiene (tag `comp:` in `entities`). Un'istanza senza campionato è sempre ammessa; altrimenti basta **uno** dei suoi campionati selezionato (un trasferimento Premier → Serie A esce se è attiva una delle due; una carriera esce se ha toccato un campionato attivo).
- Vale per tutti i giochi, **liste e classifiche comprese** (una Top 10 della Ligue 1 esce solo con la Ligue 1 attiva), a differenza del filtro anno.
- Se i giochi ancora ammissibili sono meno di 5, la partita non parte e lo dice. Con un solo campionato attivo tutti e 8 i giochi hanno abbastanza domande.
- **Avviso sui filtri** (v18, `FilterWarning`): mentre si scelgono campionati e anno (nuova sfida, sala d'attesa, torneo) un riquadro dice quali giochi **non escono** e quali hanno **poche domande** (meno di 60: si ripeteranno presto). Si conta sul manifest (`eligibility`: per gioco, domande per maschera di campionati e «dall'anno»), senza scaricare i pacchetti.
- **Serie B e altri campionati**: il dataset che usiamo non ha la Serie B. Gli altri campionati di prima fascia presenti (Eredivisie, Liga Portugal, Süper Lig…) non sono ancora generati: aggiungerli è una decisione futura.

### 3.5 Sfida Rapida e Allenamento

Due formati su **un solo gioco scelto** dall'elenco degli 8, accanto alla partita completa e al torneo.

- **Sfida Rapida (1 contro 1)**: stesse regole e stessi dispositivi della partita classica (schermo singolo, Schermo + pulsantiere, con Regia, filtri anno e campionati). Il gioco scelto si gioca per **3 round a testa**: 6 domande per Tiro Secco e Maglia (a turni alternati), 6 profili per Mercato, Giramondo e Figurina, 6 categorie per l'Asta; per **Decina, Dischetto, Formazione e Testa a Testa** (un solo elenco o una sola catena per volta) 3 giri consecutivi, ognuno con un elenco o una catena diversi. Chi è in svantaggio inizia ogni giro. Nella sala d'attesa si sceglie il formato e il gioco. Se i filtri lasciano troppe poche domande, la partita non parte e dice cosa allargare.
- **Allenamento (1 giocatore)**: un solo schermo, un solo giocatore, **nessun turno e nessun avversario**. 6 domande (4 profili per Mercato, Giramondo e Figurina, 3 categorie per l'Asta; un elenco per Decina, Dischetto e Formazione). Differenze: nel Mercato, nel Giramondo e nella Figurina non c'è nessuno da battere sul pulsante e un errore chiude il profilo; nella Decina si hanno 2 errori; nel Dischetto 5 tiri; nell'Asta si dichiara la puntata e basta (niente rilanci), un fallimento non regala punti a nessuno; la Formazione ha una sola squadra. Non c'è vincitore: a fine sessione compaiono i punti e «ANCORA».
- Nel motore: `MatchConfig.rounds` (Sfida Rapida) e `MatchConfig.solo` (Allenamento) con `forcedGames` di un solo gioco; `singleGamePlan` decide i giri e le istanze; il contenuto è per slot, non per gioco.

### 3.6 Risposta sbagliata in rosso

In **tutti i giochi**, quando si risponde in modo errato lo Schermo scrive in **rosso** cosa si è risposto («Anna ha risposto: Galatasaray»; in Allenamento «Hai risposto: …»), perché lo vedano tutti. Vale per le opzioni (Tiro Secco, Anomalia, Frame), i numeri della Maglia, i nomi di Mercato, Giramondo, Figurina, Decina, Dischetto, Formazione e Asta. Non c'è nulla da mostrare per un tempo scaduto o per un verdetto dato a voce dal conduttore. L'etichetta **ESATTO!** compare solo per una risposta del tutto giusta: la Formazione parziale mostra «3/5 TROVATI».

### 3.7 Uscite discrete (v6)

- **Termina Partita**: nella partita (schermo singolo, Schermo di una stanza, Sfida Rapida, torneo) c'è in un angolo del tabellone una piccola **X** semitrasparente (si accende al passaggio o al tocco). Apre una finestra 8-bit «Sei sicuro di voler terminare la sfida?» con **TERMINA** e **CONTINUA**; la finestra non ferma il gioco sottostante: l'orologio continua finché non si risponde. Confermando si torna al menu; in un torneo la sfida si annulla **senza registrare il risultato**. Nelle stanze, anche la Regia può terminare (§12.1).
- **Torna alla Home**: nella schermata dei risultati e nell'Allenamento compare una piccola icona «casa» in alto, discreta quanto la X, e un pulsante «TORNA ALLA HOME» sotto i risultati.
- Mai pulsanti vistosi che invitino a uscire per sbaglio: la conferma è obbligatoria e `Esc` equivale a CONTINUA.
- **Fine partita (v22)**: un solo blocco dice chi ha vinto («VINCE» e il nome, oppure «PAREGGIO!»), poi il punteggio **su una riga** con i due nomi ai lati (prima i nomi stavano sopra e sotto il punteggio e non si capiva chi avesse vinto), poi una tabella con le colonne dei due giocatori e i punti di ogni gioco (in evidenza quelli di chi ha vinto il gioco). I coriandoli cadono dietro le scritte.

### 3.8 Timer a scelta e tempo extra per scrivere (v7)

- **Timer ON** (predefinito): ogni risposta ha il suo tempo (§4). Quando il tempo di una risposta **da scrivere** arriva a zero, la manche **non si chiude**: parte un **tempo extra di 10 secondi**, rosso e lampeggiante («TEMPO SCADUTO · FINISCI DI SCRIVERE!»), che serve solo a finire di digitare. La risposta inviata in quei 10 secondi vale come le altre; allo scadere del tempo extra l'errore è definitivo.
  - Vale per: Decina, Dischetto, la risposta dopo la prenotazione in Mercato, Giramondo e Figurina, Formazione, la prova dell'Asta.
  - **Non** vale dove non c'è niente da scrivere: le quattro opzioni del Tiro Secco, il tastierino della Maglia, l'attesa della prenotazione, e quando un conduttore giudica le risposte a voce.
  - Nel motore: allo scadere di un timer di quei tipi nasce un nuovo timer `grace` (`Timer.grace`), con evento `grace`; il vecchio timer non può più scattare.
- **Timer OFF**: nessun conto alla rovescia. Restano solo le pause dello spettacolo («PRONTI…», l'esito dopo una risposta).
  - **Mercato, Giramondo e Figurina**: gli indizi non escono da soli; un pulsante **PROSSIMO INDIZIO ▶** li scopre a mano (e i punti scendono). Con tutti gli indizi scoperti diventa **NESSUNO LO SA ▶** e chiude il profilo. Sulle pulsantiere lo può premere chi è ancora in gioco.
  - Chi deve rispondere può rinunciare: **PASSO** (Decina), **NON TIRO** (Dischetto), **NON LO SO** (dopo la prenotazione). Conta come il tempo scaduto. Formazione e Asta hanno già «HO FINITO» e «MI ARRENDO», che dalla v22 **chiedono conferma** («HAI FINITO?», «TI ARRENDI?») e stanno nella barra del turno, in alto, lontano dalla tastiera e da INVIA.
  - Nel motore: `MatchConfig.timer === false`; intento `SKIP` (solo del giocatore di turno, solo senza timer).
- L'interruttore è nella Home (§0.7) e vale per schermo singolo, stanze e torneo. La pagina di setup ricorda com'è impostato.

---

### 3.9 Di chi è il turno (v15)

Nei giochi a turni (tutti tranne quelli a prenotazione, Il Mercato e Il Giramondo) lo Schermo dice in quattro modi chi deve rispondere:
- nella barra in alto il giocatore di turno è **acceso** (riquadro e bagliore nel suo colore, «★ TOCCA A TE»), l'altro è **spento** (opacità ridotta);
- il palco ha una **cornice nel colore** del giocatore di turno, più spessa dal suo lato (a sinistra il primo, a destra il secondo, come nella barra);
- il cartellino «◀ TOCCA A …» / «TOCCA A … ▶» è più grande e sta **dal lato** del giocatore;
- quando il turno passa all'altro, una **fascia** «TOCCA A …» attraversa il palco dal lato del nuovo giocatore (1,1 secondi, non blocca i tocchi; spenta con `prefers-reduced-motion`).

### 3.10 Squadre: 1 contro 2 e 2 contro 2 (v21)

- Ogni lato della partita è una **squadra** di una o due persone: 1 contro 1, 1 contro 2, 2 contro 1, 2 contro 2. Il motore non cambia: conta i lati (`PlayerIdx` 0 e 1); `MatchConfig.teams` porta le persone di ogni lato con il loro avatar, `players` resta l'etichetta del lato («ANNA + BRUNO» o un nome di squadra).
- Punti, turni, moneta, tempi e voti sono **del lato**. Nei giochi a turni **risponde chiunque della squadra** (vale la prima risposta che arriva). Nei giochi a prenotazione si prenota chiunque della squadra e **risponde solo chi ha prenotato** (lo Schermo ricorda quale telefono, `buzzedBy`). Decisione dell'utente.
- **1 contro 2 senza aiuti**: regole e tempi uguali per tutti (decisione dell'utente).
- **Schermo unico**: in Nuova Sfida ogni lato ha uno o due posti (+ AGGIUNGI UN COMPAGNO); il modo «Squadre» della Home parte da 2 contro 2. Il pulsantone di prenotazione è della squadra. Ogni posto è un ospite (nome e avatar, ricordato per nome sul dispositivo) o un account (ACCEDI).
- **Telefoni**: §12.2. Il torneo resta 1 contro 1.
- **Colori e nomi dei lati (v24)**: ogni lato sceglie un **colore** e un **secondo colore** da una tavolozza di dieci (`components/kits.ts`), tutti leggibili sullo sfondo del gioco; il colore principale dell'altro lato non si può prendere. Chi è **in due** sceglie anche il **nome della squadra** (senza nome: i due nomi uniti); chi è **da solo** usa il proprio nome (quello dell'account). Il colore principale prende il posto del ciano/magenta ovunque (`--p1`/`--p2`, `useSideColors`): barra dei punteggi, cornici, caselle dell'Incrocio, quadratini delle liste; il secondo fa da striscia e da bordo. Sullo schermo unico si sceglie in Nuova Sfida (e il dispositivo se lo ricorda); nelle stanze e nella sfida a distanza dai telefoni, nella sala d'attesa (messaggio `style`, solo prima della partita).

## 4. Catalogo dei giochi

I nomi dei giochi sono **provvisori** (§19) e stanno in un solo file (`apps/web/src/rules.ts`). Ogni gioco ha un `id` stabile usato nel codice. Tutte le istanze sono calcolate sul dataset (§0.5, §0.6).

### 4.1 `tiro_secco` — Tiro Secco
- **2 domande a testa** (4 totali), risposta multipla A/B/C/D, a turno alternato. Nessuna possibilità di rubare.
- Timer: **25 s** (20 fino alla v6: le domande sui record sono più lunghe). Punti: **+2** esatta, 0 errata.
- **Sette famiglie** di domande (v15; le nazionali nella v17; il vero o falso tolto nella v26), tutte con distrattori **verificati come errati**; un'etichetta sopra la domanda dice la famiglia (le curiosità non ne hanno):
  1. **Curiosità** "da maniaco" calcolate sui dati (compleanni, rimonte, omonimi, gol dalla panchina…).
  2. **Record rarissimi** (`tag: "record"`, generatori `an_*`): erano il gioco *L'Anomalia Statistica*, vedi §4.2.
  3. **Valore della rosa** (v16, `tag: "valore"`, generatore `ts_valore_rosa`, `data/trivela_data/gen_valore.py`): «Premier League 2023/24: quale di queste squadre aveva la rosa di maggior valore?». Solo le **ultime tre stagioni** del dataset (2023/24–2025/26). La definizione è scritta nella domanda: la rosa sono i giocatori scesi in campo in campionato con quella squadra in quella stagione; il valore è la somma delle loro **valutazioni Transfermarkt al 1° gennaio** della stagione (l'ultima valutazione di ognuno, se ha al più un anno; una squadra con più di un giocatore su dieci senza valutazione recente resta fuori). Le quattro squadre sono dello stesso campionato e della stessa stagione, vicine in classifica di valore (entro otto posti) e ognuna almeno l'**8% sotto** la precedente: mai la capolista contro tre neopromosse, mai due valori quasi uguali. Il Copione dice i quattro valori. Circa 170 domande. I **giochi di nomi** (cognomi che sono nomi di animali, città, mestieri in tedesco…) sono stati **tolti** nella v16: troppo facili.
  4. ~~**Trasferimento vero o falso**~~ (v14, `tag: "vf"`): **tolto nella v26** per decisione dell'utente («fanno schifo»). Niente più generatore `ts_vero_falso` né pulsanti VERO/FALSO: tutte le domande del Tiro Secco hanno quattro opzioni. Le altre famiglie mantengono numero e posizione.
  5. **Di chi è questa stagione?** (v15, `tag: "scheda"`, generatore `ts_scheda`, `gen_seasons.py`, `scheda()`): era il gioco *Le Statistiche*. La stagione di campionato di un calciatore come un tabellone arcade (STAGIONE · COMPETIZIONE · «SOLO SERIE A»; PARTITE · GOL · ASSIST; RUOLO, e la nazionalità solo se serve a distinguere), quattro nomi, **+2**.
     - **Solo stagioni memorabili**: almeno 20 presenze e almeno 15 gol, o 10 assist, o 20 tra gol e assist; per i difensori bastano 5 gol, per i centrocampisti 14 tra gol e assist. Una scheda tipo «20 presenze, 0 gol» non ricorda nessuno e non esce. Niente portieri.
     - **Opzioni sbagliate**: giocatori noti dello **stesso reparto** (stessa posizione prima) in quel campionato e in quella stagione, con i numeri **più vicini** (gol, poi assist, poi presenze), mai con gli stessi gol e assist; così non si va per esclusione. Il Copione dice i numeri di tutti e quattro.
     - Restano le regole della v14: stagioni con ogni partita e ogni riga di presenza, gol confermati dagli eventi, una sola squadra, fama ≥ 70, al massimo 2 schede per giocatore, **nessun altro giocatore** di quella stagione con la stessa scheda.
  6. **Stagione dei campioni** (v15, `tag: "campioni"`, generatori `stg_*`, `gen_seasons.py`, `stagione()`): era il gioco *La Stagione dei Campioni*, con le stesse regole (§4.13 della v14, riportate qui): campione (primo per punti calcolati **e** nella classifica registrata all'ultima giornata, altrimenti non esce), capocannoniere (gol verificati), assistman, portiere con più porte inviolate («partita giocata per intero da titolare senza subire gol»), miglior attacco e difesa, e per un club miglior marcatore, più presenze, più assist, posizione finale. Mai un pari merito al primo posto; la Ligue 1 2019/20, interrotta, non ha domande sul campione né sulle classifiche.
  7. **Chi ne ha fatti di più?** (v15, `tag: "confronto"`, generatori `ts_confronto_gol`, `ts_confronto_assist`, `ts_confronto_gialli`, `gen_seasons.py`, `confronto()`): «Premier League 2015/16: quale di questi giocatori ha segnato più gol in campionato?», e lo stesso per assist e **cartellini gialli**.
     - Un campionato e una stagione con le righe di presenza complete; giocatori noti (fama ≥ 70) con almeno 15 presenze, di reparti adatti (attaccanti e centrocampisti per gol e assist, difensori e centrocampisti per i gialli).
     - La risposta è tra i primi della stagione; le altre tre opzioni hanno **valori poco sotto** (entro 6 gol, 4 assist o 4 gialli) e **tutti diversi**: mai un pari merito, mai un distacco enorme.
     - Gialli: un giocatore entra solo se i gialli delle sue righe di presenza tornano, uno per uno, con i cartellini registrati negli eventi di quella stagione.
  8. **Nazionali e grandi premi** (v17, `tag: "nazionali"`, generatori `ts_naz_*`, `ts_pallone_oro`, `ts_scarpa_oro`, `gen_nazionali.py`), vedi §4.17. Tetto 450 domande: una famiglia come le altre, quindi circa una domanda su otto del Tiro Secco.
- **Sorteggio per famiglie (v15)**. Con sette famiglie e generatori molto diversi per numero (35 tipi di curiosità, 2 di schede) il sorteggio per generatore dava quasi sempre curiosità. Ora il motore (`FAMILY_OF`, `sampleVaried` in `match.ts`) pesca **una famiglia alla volta in ordine casuale**: le 4 domande di una partita sono di **4 famiglie diverse** e ogni famiglia esce con la stessa frequenza (circa una domanda su sette dalla v26), qualunque sia il numero delle sue domande; dentro la famiglia **ogni domanda ha la stessa probabilità** (v16, §5.3). Con i filtri attivi, se restano meno di 4 famiglie, una si ripete.
- **Opzioni sbagliate che non si scartano a colpo d'occhio (v10)**. Fino alla v8 le opzioni sbagliate erano le stelle del campionato: la risposta giusta era il nome meno noto (nel 52% dei record e nel 40% delle curiosità), e bastava scegliere «quello che non conosco». Regole valide per tutte le famiglie:
  - **stessa fama della risposta**: tra i candidati verificati come errati si prendono quelli con la fama più vicina a quella della risposta (`TM.near_in_fame`), tutti noti (filtro notorietà); la risposta risulta la più famosa delle quattro, la meno famosa o una di mezzo **con la stessa frequenza** (circa un quarto ciascuna);
  - **«quasi riusciti» per primi**, dove il dato c'è: per i record vedi §4.2; tra le curiosità, per «chi non ha mai segnato» giocatori dello **stesso ruolo** con 1–3 gol, per «chi ha segnato con due squadre» giocatori che **hanno cambiato squadra** quella stagione ma hanno segnato con una sola (solo se i gol di entrambe le squadre sono completi);
  - **nessun nome ripetuto tra le opzioni** («Gourvennec e X» in tre coppie su quattro indicava la risposta);
  - **omonimi**: le opzioni sbagliate sono i cognomi **più comuni** tra gli altri titolari, così «Silva» non è l'unico cognome diffuso;
  - **stadi**: mai lo stadio di una grande squadra tra le opzioni di una piccola; prima gli altri stadi usati da quella squadra, poi quelli dei club non grandi del campionato;
  - **una domanda per fatto e per cognome**: niente varianti dello stesso fatto con altre opzioni.
- Test: `test_wrong_options_are_not_spotted_by_fame` (ogni posizione della risposta per fama tra il 10% e il 40%), `test_one_question_per_rare_fact`.
- Stato (v26): 6552 domande, senza il vero o falso (tolto). Stato (v17): 8265 domande: 2534 curiosità, 1066 record, 1864 vero o falso (tolto nella v26), 542 schede, 1200 domande sui campioni, 436 confronti, 173 sul valore della rosa, 450 su nazionali e premi (tetti per famiglia in `generate.py`).

### 4.2 I record rarissimi del Tiro Secco (ex *L'Anomalia Statistica*)
- Fino alla v6 erano un gioco a sé (`anomalia`, +3 a domanda); dalla v7 sono domande del Tiro Secco (+2), generate da `data/trivela_data/gen_anomalie.py`.
- **Distrattori dello stesso ruolo** (v8.1): le tre opzioni sbagliate sono giocatori della stessa età circa e dello **stesso ruolo** della risposta (un attaccante non è mai nascosto tra tre portieri); solo se il ruolo ne ha meno di tre si allarga a tutti i ruoli. Dalla v10 sono **noti quanto la risposta**, non i più famosi (§4.1).
- **«Quasi riusciti» (v10)**: le opzioni sbagliate sono prima di tutto giocatori che **ci sono andati vicino** senza riuscirci, sempre verificati sugli stessi dati:
  - doppietta, tripletta, poker: chi nella sua partita migliore è arrivato a **un gol in meno** (un difensore con una doppietta, per la tripletta);
  - autogol e gol: chi ha segnato **un autogol** in quella competizione, ma mai insieme a un gol;
  - subentrato in gol entro 2 minuti: subentrati che hanno segnato **tra 3 e 15 minuti** dopo l'ingresso;
  - subentrato espulso: subentrati espulsi **più tardi** (fino a 40 minuti dopo l'ingresso); titolare espulso presto: titolari espulsi **entro la mezz'ora**;
  - andata e ritorno con due maglie: giocatori che hanno **cambiato squadra nella stessa stagione** senza incontrare la vecchia;
  - portiere con un assist: portieri con almeno 30 presenze e nessun assist (già dalla v6.1).
- **Nuovo record (v8.1)**: un **subentrato che segna entro 2 minuti dal suo ingresso** (`an_gol_lampo_2`, stesso minuto compreso), dai minuti di sostituzione e gol del dataset; lo script dice al minuto quando è entrato e quando ha segnato.
- **Non fattibili con la fonte attuale**: voti in pagella (SofaScore Rating) e rigori sbagliati in partita. Il dataset non li contiene e la fonte che li ha (SofaScore) non si può usare senza licenza (§0.5, invariante 9).
- **Regola di rarità (v6.1)**: entrano solo eventi che nelle prime cinque leghe europee e in Champions League succedono poche volte l'anno. Sono stati **tolti** i record comuni: un subentrato che segna (anche una doppietta), un difensore con almeno 6 gol in stagione, un attaccante a secco in 25 partite, 15 gol senza rigori, 100 presenze senza espulsioni, 30 partite senza ammonizioni, un gol con due squadre diverse nella stessa stagione, una tripletta di un centrocampista.
- Una sola opzione ha davvero fatto quella cosa; le altre tre sono **giocatori noti** (o partite) per cui il record è falso sugli stessi dati. Tutte e quattro passano il filtro notorietà.
- Tipi di record (13 generatori, `data/trivela_data/gen_anomalie.py`):
  - un **portiere che ha segnato** un gol; un portiere con almeno un **assist**;
  - un **difensore con una tripletta** (almeno tre gol in una partita) o con **una doppietta**;
  - un giocatore **entrato dalla panchina con almeno tre gol** nella stessa partita; un attaccante con **almeno quattro gol** in una partita;
  - un **autogol e un gol per la propria squadra nella stessa partita** (la domanda dice solo «autogol e gol»; lo script riporta i minuti);
  - un **subentrato espulso meno di 5 minuti** dopo l'ingresso (e, con una domanda separata, tra 5 e 9 minuti): lo script dice quanti minuti dopo;
  - un **titolare espulso nei primi 5 minuti** di una partita (e, separata, tra il 6° e il 10°);
  - una partita in cui **una stessa squadra ha chiuso con almeno tre espulsi** (le opzioni sono partite, con stagione; le false hanno al massimo due espulsi per squadra);
  - un giocatore che, **nella stessa stagione e competizione, ha giocato per una squadra all'andata e per l'avversaria al ritorno** (trasferimento tra le due partite).
- **Non fattibile con i dati**: i **rigori sbagliati in partita** non sono nel dataset (Transfermarkt registra solo i tiri delle serie finali), quindi «due rigori sbagliati nella stessa partita» non viene generata: servirebbe una fonte che al momento non è ammessa (SofaScore è scartata, SPEC §0.5).
- **Una domanda per evento (v10)**: fino alla v8 lo stesso evento compariva con terne di distrattori diverse (fino a 6 varianti). Era sempre la stessa domanda: vista una volta, la risposta si ricordava. Ora ogni fatto (giocatore + record + competizione) è **una sola domanda**; per «andata e ritorno» una sola per giocatore e competizione, anche se è successo in più stagioni. I record scendono da 1525 a circa 1060; il Tiro Secco resta a 3600 con più curiosità.
- **Affermazioni «mai» solo dove i dati lo permettono**: i distrattori sono giocatori senza quell'evento in stagioni con dati completi (gol, formazioni o cartellini concordanti tra eventi e righe di presenza) e la finestra «stagioni 2012/13–2025/26» è scritta nella domanda.
- Le istanze portano il campionato (`comp:`), quindi rispettano il filtro campionati (§3.4).
- Test: `test_rare_records_are_part_of_tiro_secco_and_only_genuinely_rare` (solo generatori ammessi, soglie verificate dagli script).

### 4.3 `mercato` — Il Mercato
- **2 trasferimenti**, da indovinare con 6 indizi progressivi: cifra (20), sessione e anno (15), ruolo (10), nazionalità (5), squadra cedente (3), squadra acquirente (2).
- **Quali trasferimenti (v11)**:
  - **campionati**: tutti e cinque, non più solo la Serie A. Un trasferimento entra se la squadra cedente o quella acquirente giocava in uno dei cinque campionati **in quel momento**: la cedente nella stagione che il giocatore lasciava (nella stessa stagione per il mercato di gennaio), l'acquirente in quella in cui arrivava. I tag `comp:` sono quei campionati. Con la sola Serie A selezionata (§3.4) escono solo giocatori ceduti da o a squadre di Serie A. Prima del 2012/13 le partite non sono nel dataset e vale il campionato attuale della squadra;
  - **quanto valgono**: circa **4 trasferimenti su 5 sono da 20 milioni in su** (generatore `mercato`). Quelli più economici (`mercato_minore`, da 1 a 20 milioni) sono più rari e solo di **giocatori noti** (fama almeno 80: Boateng, Thauvin, Muriel, Estupiñán…). La proporzione la tiene il motore, che pesca i due generatori con peso 0,78 e 0,22 (`GENERATOR_WEIGHTS`) qualunque siano i campionati scelti; il confine dei 20 milioni è la cifra mostrata nell'indizio;
  - pacchetto: 1857 trasferimenti (957 da almeno 20 milioni, 900 sotto). Per campionato, da almeno 20 milioni: Premier League 534, Serie A 220, Liga 211, Bundesliga 183, Ligue 1 177.
- Prenotazione col pulsante. **Un solo tentativo per giocatore per profilo.** Chi sbaglia è fuori per quel profilo (nessuna penalità); l'avversario può farsi scoprire gli altri indizi prima di rispondere, prendendo i punti dell'ultimo indizio scoperto.
- Con conduttore: gli indizi li scopre la Regia. Senza: un indizio ogni 8 s; dopo un errore l'avversario li scopre a comando. Tempo di risposta dopo la prenotazione: 10 s (più il tempo extra, §3.8). Con il timer spento gli indizi si scoprono con «PROSSIMO INDIZIO ▶».

### 4.4 `decina` — La Decina
- **Una** categoria con **14–17 risposte valide**. Si devono dire **10 risposte in totale**, una a testa a turno alternato. Timer: 30 s per turno. Punti: **+2** per risposta valida.
- **Varietà (v25)**: nessun tipo di lista supera il 30% dello spazio del gioco (`generate.GEN_SHARE`). Le liste a soglia («almeno N gol», «almeno N presenze» con una squadra) scelgono N tra valori tondi perché i nomi siano 14–17.
- Errore o tempo scaduto: la parola passa all'altro. Ogni giocatore ha **2 errori**: al secondo esce, e l'altro continua da solo. Il gioco termina alla 10ª risposta esatta o quando entrambi sono usciti. Ripetere un nome già detto è un errore.

### 4.5 `dischetto` — Dal Dischetto
- **Una** Top 10 statistica (competizione e stagioni dichiarate nel titolo). Il sistema dichiara il valore del 1° e del 10° posto.
- **5 tiri a testa**, a turno alternato. Timer 30 s a tiro. Punti: **+2** per ogni nome in classifica.
- Pari merito all'ultimo posto utile: i nomi a pari merito valgono finché restano posti nella Top 10.
- Nome fuori classifica, già detto o tempo scaduto = tiro sbagliato.
- **Classifiche aggiunte in v7** (1336 in tutto, 67 generatori):
  - **più espulsi** di un campionato (rossi diretti e doppie ammonizioni). Le espulsioni hanno due registrazioni, gli eventi di gara e le righe di presenza, e circa il 6% degli eventi non trova conferma nell'altra: la classifica esce **solo** dove le due coincidono per tutti i giocatori che possono entrare nei dieci. Oggi: Bundesliga e Champions League; Serie A, Premier, Liga e Ligue 1 no;
  - **più ingressi dalla panchina** di un campionato, in tutto e stagione per stagione (quelli per squadra c'erano già);
  - **più maglie diverse** in un campionato (squadre con almeno una presenza): esce dove i pari merito all'ultimo posto sono al massimo 20, cioè Serie A e Ligue 1; negli altri campionati diventa un insieme per Decina e Asta («almeno N maglie»);
  - **marcatori più anziani e più giovani** di ogni stagione (quelli di sempre c'erano già);
  - **Mondiali ed Europei** conclusi (2006–2026, 2008–2024; il 2026 dalla v26, §0.12): migliori marcatori di sempre e di ogni edizione.
- **Non fattibile: «i 10 portieri con più rigori parati»**. Il dataset non registra i rigori parati in partita; registra solo i tiri delle serie finali, senza dire chi era in porta. Ricostruendo il portiere dalle formazioni restano 29 serie tra Champions, Europa League e Supercoppa europea (Mondiali ed Europei non hanno le formazioni): due portieri a 4 parate, due a 3, più di dodici a 2. Non è una classifica giocabile né completa, quindi non viene generata. SofaScore resta esclusa (§0.5).
- Una classifica in cui compare un giocatore che il dataset non conosce per nome viene scartata.

### 4.6 `formazione` — La Formazione
- **Una** partita con i moduli di entrambe le squadre: **6 titolari visibili, 5 oscurati** per squadra (solo giocatori noti di movimento).
- Chi è in svantaggio **sceglie quale squadra completare**; l'avversario completa l'altra. **60 s** a testa, **+10 s per ogni nome giusto** (v16): con il conto alla rovescia acceso il motore manda l'evento `time_bonus` e lo Schermo allunga il timer in corso. Dalla v23 il tempo guadagnato **non supera mai il tempo pieno** del turno, e **ogni nome sbagliato toglie 5 s** (sempre con l'evento `time_bonus`, negativo; niente durante i 10 secondi di grazia).
- **I cinque da trovare** (v16) sono pescati tra i **sette titolari di movimento più noti** della squadra: un terzino sconosciuto rendeva la partita impossibile.
- **Squadre bilanciate** (v19, richiesta dell'utente, `lineup_item` in `gen_matches.py`): chi sceglie la squadra non deve trovare la strada spianata. Il bersaglio è la notorietà media dei cinque più noti della squadra meno nota; per ogni squadra i cinque da trovare sono scelti tra i titolari noti più vicini a quel bersaglio; se le due medie restano lontane più di 10 punti (`BALANCE`) o la squadra meno nota è troppo oscura (`MIN_FIVE`), la partita non esce. Vale per tutte le formazioni, di club e di nazionali: le partite di club passano da circa 1150 a 915.
- **Nazionali** (v19): le partite **a eliminazione diretta** dei Mondiali 2006–2022 e degli Europei 2008–2024 (formazioni da §0.10), generatori `formazione_mondiale` e `formazione_europeo`; fino al 2012 solo partite tra grandi nazionali, dal 2014 ogni partita a eliminazione diretta che supera il bilanciamento; le partite tra due grandi una seconda volta, con altri cinque. I gironi del Mondiale 2026 non ci sono più. Stato: 136 partite.
- Punti: 5/5 = **15**, 4/5 = **10**, 3/5 = **5**, 2/5 = **3**, 1/5 = **2**, 0/5 = **0**.
- **Solo partite memorabili (v7, ristrette nella v16)**, quattro generatori (`formazione_coppa`, `_derby`, `_vetta`, `_punteggio`); il sorteggio dà a ogni partita la stessa probabilità (§5.3) e fa riposare le squadre già uscite:
  - **coppe**: tutte le **finali** (Champions, Europa e Conference League, Coppa Italia, Supercoppe, Mondiali, Europei); le **semifinali** di Champions, Europa League, Mondiali ed Europei; i **quarti** di Champions, Mondiali ed Europei. Niente Coppa Italia e Conference League prima della finale, niente quarti di Europa League;
  - **derby e grandi classiche** dei cinque campionati, da un elenco scritto a mano (`gen_matches.DERBIES`: Inter-Milan, Roma-Lazio, Juventus-Torino, Juventus-Inter, Arsenal-Tottenham, Real Madrid-Barcellona, Bayern-Dortmund, PSG-Marsiglia…), **solo se finiti con almeno 5 gol o almeno 3 di scarto**: un derby qualunque non lo ricorda nessuno;
  - **scontri al vertice**: prima contro seconda in classifica, dalla 10ª giornata, con la classifica ricalcolata sui risultati prima del calcio d'inizio e nessuna terza a pari punti con la seconda;
  - **risultati fuori scala**: almeno 8 gol in tutto o almeno 6 di scarto.
- Il motivo compare accanto alla competizione («Scontro al vertice: prima contro seconda»). Le grandi notti di coppa (dai quarti in poi) possono tornare una seconda volta con cinque titolari diversi da trovare.
- **Filtro campionati**: come per ogni gioco (§3.4). Con la sola Serie A escono le coppe europee, la Coppa Italia e le partite iconiche di Serie A.
- **Mondiali ed Europei**: quasi sempre fuori, perché per le nazionali il dataset di rado ha le formazioni con i ruoli.
- Stato (v16): 1057 partite, 141 squadre diverse (prima 1400, con molti derby qualunque e quarti di coppa minori).

### 4.7 `giramondo` — Il Giramondo
- **2 carriere**, rivelate in **ordine cronologico** (anno del trasferimento → squadra), in 5 indizi.
- Prenotazione col pulsante, un tentativo per giocatore per profilo (stesse regole del Mercato).
- Punti per indizio: **12 / 9 / 6 / 3 / 1**.
- **Filtro campionati (v16)**: una carriera porta i tag `comp:` dei campionati in cui il giocatore **ha giocato davvero** (presenze in campionato nel dataset), non di quelli in cui stanno oggi le sue squadre; le carriere senza nessuno dei cinque campionati sono tolte. Con la sola Serie A escono solo carriere passate dalla Serie A. Le squadre giovanili e le seconde squadre (U19, Primavera, Next Gen, Jong, Castilla, B, II…) non sono tappe della carriera.
- **Niente buchi (v26)**: le tappe sono solo i trasferimenti di Transfermarkt, ma una carriera si scarta se la carriera Wikidata del giocatore (§0.13) ha una squadra, assente dai suoi trasferimenti, iniziata tra il primo e l'ultimo anno mostrati.

### 4.8 *(libero)*
*Il Frame* è stato rimosso in v6; la numerazione dei giochi successivi resta invariata per non rompere i riferimenti.

### 4.9 `asta` — L'Asta
- **2 categorie** (insiemi come La Decina). Per ognuna: asta a rilanci alternati, puntata da 1 a min(10, dimensione); "passo" assegna l'asta all'altro alla puntata corrente.
- Chi vince l'asta deve dire **tanti nomi validi quanto la puntata** in 60 s, **+10 s per ogni nome giusto** (v16): con una puntata alta non si finisce più fuori tempo. Dalla v23 il tempo guadagnato **non supera mai il tempo pieno** del turno, e **ogni nome sbagliato toglie 5 s** (sempre con l'evento `time_bonus`, negativo; niente durante i 10 secondi di grazia).
- Punti: successo **+puntata**; fallimento **+5 all'avversario**.

### 4.10 `maglia` — La Maglia
- **2 domande a testa**: giocatore + squadra + stagione ⇒ **che numero aveva?** Risposta con tastierino numerico. Timer 30 s. Punti: **+3**.
- Solo giocatori con un unico numero in quella stagione e almeno 25 presenze (10 per i numeri iconici, 12 per i numeri fuori ruolo).
- **Niente numeri banali**: mai l'1 di un portiere né il 9 di un attaccante.
- **Priorità alle anomalie**: tre generatori pescati in parti uguali: *fuori ruolo* (un difensore col 10, un portiere con l'8, un attaccante col 4…; ruolo dedotto dalle partite da titolare), *numeri pesanti* (20 e oltre: 21, 22, 45, 77, 99…) e *numeri di rosa* (12–19, con una piccola quota, circa il 2%, di numeri classici).
- **Niente giocatori che tornano sempre (v10)**. Viviano usciva 4 volte in una ventina di partite: aveva 5 domande quasi uguali (il 2 della Sampdoria in quattro stagioni, più la SPAL) tra le sole 45 anomalie di Serie A, che il sorteggio pesca a pari quota con gli altri tipi. Ora:
  - **una domanda per maglia**: stesso giocatore, stessa squadra, stesso numero in più stagioni ⇒ una sola, la stagione con più presenze;
  - **al massimo 2 domande per giocatore** nel pacchetto (prima le fuori ruolo); i giocatori diversi passano da 450 a circa 1070;
  - nel motore, mai due domande sulla **stessa persona** nella stessa partita e **riposo di 6 partite** per le persone già chieste su quel dispositivo (§5.3).

### 4.11 `testa_a_testa` — Testa a Testa (v13)
- **Un duello su una sola catena** per partita (come la lista di Decina e Dischetto). Una statistica, ad esempio «Presenze in Serie A (dal 2013/14 al 2025/26)», e **nove giocatori**: a sinistra quello **IN CAMPO**, con il suo valore; a destra lo **SFIDANTE**, con «???».
- **Come si gioca**:
  - chi è di turno dice se lo sfidante ne ha **PIÙ** o **MENO**;
  - se ha ragione prende **+1**, il valore si scopre, lo sfidante diventa il giocatore in campo e **la palla passa all'avversario**, un passo più difficile;
  - **chi sbaglia per primo** (o lascia scadere il tempo) chiude il duello: l'avversario **vince il duello, +3**;
  - se la catena arriva in fondo senza errori (otto confronti) nessuno vince il duello.
- **Punti**: al massimo 4 confronti giusti + 3 del duello, ma in pratica 3–6 per chi vince e 1–3 per chi perde, come gli altri giochi della sfida. Il piatto «incassa o rilancia» della prima versione è stato tolto: dava troppi punti e si giocava da soli.
- **Tempo**: 12 secondi per scelta. Dopo una risposta giusta, una pausa di 1,8 secondi mostra il valore (il numero sale come un contatore arcade), poi tocca all'altro. Con il timer spento (§3.8) resta solo la pausa.
- **Allenamento**: un punto per confronto giusto, fino al primo errore. **Sfida Rapida**: tre catene, una per round.
- **Grafica**: un'arena da picchiaduro in pixel art: un tabellone luminoso con la statistica, due carte con avatar (lo sfidante incorniciato del colore di chi è di turno), un «VS» con scintille, il timbro ✓/✗ sulla carta. Sotto, la **traccia degli otto passi**: ogni passo si colora di chi ha risposto (azzurro o fucsia) con la freccia giusta, e una striscia dal verde al rosso dice quanto si fa difficile. A fine duello compaiono la catena intera e il vincitore.
- **Telefoni**: PIÙ/MENO stanno sotto il pollice del giocatore di turno, che vede anche il valore in campo e il livello. La Regia ha gli stessi pulsanti e vede la catena intera.
- **Statistiche** (`data/trivela_data/gen_testa.py`), per ciascun campionato top, tra giocatori notevoli con fama ≥ 75 scesi in campo in quel campionato:
  - gol e presenze in campionato, sulla finestra di stagioni complete (dichiarata nel titolo);
  - altezza, valore di mercato più alto in carriera, trasferimento più caro, età al 6 luglio 2026 (PIÙ = più anziano).
- **Regole delle catene**:
  - **difficoltà crescente**: due vicini sono sempre più vicini lungo la catena. In percentuale sul valore più grande, il primo passo va dal 45% in su, l'ultimo tra il 10% e il 15%. Per l'altezza da almeno 10 cm a 2–3 cm, per l'età da almeno 8 anni a 2;
  - mai pareggi, mai tre passi nello stesso verso, mai tutta la catena nello stesso verso: «sempre PIÙ» non è una strategia;
  - giocatori di fama simile al primo (`near_in_fame`); un giocatore in al massimo 4 catene della stessa statistica.
  - Pacchetto: 1200 catene (40 per statistica e campionato).
- **Soluzioni**: Schermo e pulsantiere vedono i valori già confrontati e il nome dello sfidante, mai il suo valore né i giocatori successivi; alla fine si scopre la catena intera.

### 4.12 *(libero: era Le Statistiche, confluito nel Tiro Secco nella v15, §4.1)*

### 4.13 *(libero: era La Stagione dei Campioni, confluito nel Tiro Secco nella v15, §4.1)*

### 4.14 `bandiere` — Le Bandiere (v14)
- **2 formazioni a testa**, a turno. Sul campo in pixel art compaiono le **11 bandiere dei titolari** di una squadra in una partita vera, disposte come hanno giocato (la posizione registrata per ognuno; il modulo, quando è registrato, si vede alla fine). Mai nomi o stemmi in questa fase.
- Le bandiere restano **5 secondi esatti**, poi spariscono; il giocatore di turno sceglie la squadra tra quattro (20 secondi, +2). Alla rivelazione tornano bandiere e nomi, con partita, competizione e data.
- **Timer dei 5 secondi**: è un timer di pausa (`memo`) del motore, separato da quello della risposta. Gira anche con il **timer spento** (§3.8), come «PRONTI…». Il motore resta deterministico: lo Schermo che ospita la partita fa scattare la fine dei 5 secondi con il normale evento `TIMEOUT`, e Regia e pulsantiere seguono lo stato via relay. Durante i 5 secondi i telefoni dicono «GUARDA LO SCHERMO».
- **Dati** (`data/trivela_data/gen_bandiere.py`):
  - partite dei campionati top con le **formazioni complete** (11 + 11), un solo portiere, posizione registrata per tutti e 11, **nazionalità per tutti e 11** con la sua bandiera;
  - **tutte le squadre con almeno 5 stagioni** in quel campionato nel dataset (v16: 114 squadre, prima 54 grandi); **una formazione per squadra e stagione**;
  - le risposte sbagliate sono squadre dello stesso campionato e della stessa stagione con il **mix di nazionalità più simile**.
  - Pacchetto (v16): 1142 formazioni, al massimo 13 per squadra. Nel sorteggio la stessa squadra non esce due volte in una partita e riposa per le 6 partite successive (§5.3): prima uscivano sempre Napoli e Juventus.
- **Bandiere**: SVG del pacchetto `flag-icons` (MIT), 4:3, nitide su ogni schermo; `tools/flags.mjs` copia in `apps/web/public/flags/` solo le 106 usate (circa 1 MB in tutto). Si scaricano solo quando il gioco è sorteggiato.
- **Soluzioni**: Schermo e telefoni ricevono le bandiere solo durante i 5 secondi, le opzioni solo dopo, nomi e squadra solo alla rivelazione; la Regia vede tutto.

### 4.15 `stemma` — Indovina lo Stemma (v16)
- **2 stemmi a testa**, a turno: sul tabellone in pixel compare lo stemma di una squadra **trasformato offline** dalla pipeline (§0.8); il giocatore di turno sceglie la squadra tra **quattro** (20 secondi, **+2**). Le quattro risposte sono più comode sul telefono di un nome da scrivere, e sono le stesse sulle pulsantiere e per la Regia. Alla rivelazione compare lo **stemma vero**, con il nome della squadra e l'attribuzione del file.
- **Tre varianti**, applicate solo agli stemmi la cui licenza consente modifiche; nessun menu né livello. La stessa squadra non torna nella partita e riposa per 6 partite (§5.3):
  - **SENZA SCRITTE** (`notext`): l'SVG originale senza i suoi elementi di testo, disegnato con resvg. Solo se l'SVG ha testo vero da togliere e il risultato è pulito (cambia tra l'1% e il 30% dell'immagine e resta almeno il 60% della figura); mai rettangoli o cancellature. La maggior parte degli stemmi ha le lettere già trasformate in tracciati: per questi la variante non esiste;
  - **SFOCATO** (`blur`): sfocatura gaussiana (raggio 7 su 128 px) che lascia forme e colori;
  - **SILHOUETTE** (`silhouette`): la sagoma piena calcolata dal **canale alfa vero** (angoli trasparenti, sagoma tra il 20% e il 95% del quadrato), mai dal bordo del file; esclusi dischi e rettangoli semplici, che non dicono nulla;
  - *SOLO I COLORI* (`colors`, bande in pixel dei colori dello stemma) è stata **tolta** nella v16: si tirava a indovinare.
- **Squadre note più spesso (v16)**: la maggior parte dei loghi è di campionati esteri che quasi nessuno segue. Il sorteggio pesa ogni stemma con la notorietà della squadra (`ITEM_WEIGHT` in `match.ts`): peso 5 per le squadre note (fama ≥ 55: chi gioca da anni nei cinque campionati o in Champions), 3 per quelle di mezzo (≥ 45), 1 per le altre. Le sconosciute escono ancora, circa una volta su tre invece di due su tre.
- **Risposte sbagliate**: squadre dello stesso campionato (l'ultimo dei cinque in cui ha giocato, altrimenti il campionato nazionale per le squadre viste nelle coppe) con il peso più vicino. Per la silhouette, nessuna con una sagoma quasi uguale (sovrapposizione > 0,8), altrimenti la domanda avrebbe due risposte.
- **Filtri**: tag `comp:` del campionato della squadra (l'ultimo dei cinque in cui ha giocato, altrimenti il suo campionato nel dataset Transfermarkt, es. `comp:NL1`). Gli altri campionati non sono tra quelli che si accendono e spengono (§3.4), quindi le loro squadre sono sempre incluse. Il filtro anno non si applica.
- **Soluzioni**: fino alla rivelazione Schermo e pulsantiere ricevono solo l'immagine trasformata e le quattro squadre; stemma originale, squadra, attribuzione (che nomina il file) e risposta arrivano solo alla rivelazione. I nomi dei file sono hash e non nominano la squadra.
- **Quali file valgono come stemma**: solo disegni (SVG o PNG). I 5 JPEG sulla proprietà del logo sono foto (una partita, una strada, un emblema scolpito) e restano fuori; restano fuori anche 4 file che non sono uno stemma, controllati a occhio sull'intero insieme (`NOT_A_CREST` in `asset_build.py`): la sola scritta di Roma e Liverpool (la scritta direbbe la risposta) e le bandiere di Sampdoria e Braunschweig. La variante dei colori vale solo per gli stemmi con trasparenza vera: senza, lo sfondo bianco diventerebbe un «colore». Sul tabellone lo stemma sta su una scacchiera chiara, perché quelli blu notte o neri si vedano.
- **Perimetro reale** (2026-11-27): **504 stemmi** di **23 campionati**: 486 loghi di football-logos (§0.8) e 18 stemmi di Commons per le squadre che il repository non ha. Domande: **539** (493 sfocati, 46 silhouette, 0 senza scritte: i loghi del repository sono PNG, senza testo da togliere); erano 991 con i 452 «solo i colori». **Silhouette senza scritte**: molti loghi hanno il nome scritto intorno o sotto, e la silhouette lo lascerebbe leggere; restano solo le parti grandi della sagoma (almeno l'8% della figura), e se le scritte sono più del 15% o più di 6 pezzi la silhouette non si fa. Restano fuori anche 10 loghi che sono le iniziali della squadra o hanno la scritta attaccata alla sagoma (`MONOGRAM` in `asset_build.py`, controllati a occhio sull'intero insieme). La sfocatura invece rende illeggibili le scritte. Per campionato: Liga 62, Bundesliga 59, Süper Lig 59, Premier League 58, Premier League ucraina 55, Serie A 54, Primeira Liga 53, Ligue 1 50, Eredivisie 49 e via fino al campionato croato (21). Le risposte sbagliate restano squadre dello stesso campionato.
- **Prima dei loghi di football-logos** (2026-11-23): **108 stemmi** pubblicati su 347 squadre del dataset (i cinque campionati e le coppe europee): 93 pubblico dominio, 10 CC BY-SA, 4 CC0, 1 CC BY. Domande: **163** (90 sfocati, 50 colori, 23 silhouette, 0 senza scritte); le altre combinazioni non hanno tre squadre rivali valide. Senza scritte: 0, perché gli SVG originali scaricati finora hanno le lettere già convertite in tracciati e gli altri sono ancora da scaricare (limiti di Wikimedia); la pipeline li prende quando li trova.

### 4.16 `figurina` — Indovina la Figurina (v16)
- **2 figurine**, coperte. È la figurina del calciatore (§14.3) ma senza nome: a sinistra la **foto a quadrettoni**, a destra **quattro righe** ancora vuote. Ci si prenota col pulsante e si scrive il nome, con le stesse regole del Giramondo (un tentativo per giocatore per figurina, chi sbaglia è fuori; un indizio ogni 8 s, dopo un errore a comando; con il timer spento «PROSSIMO INDIZIO ▶»).
- **Indizi**, ognuno riempie una riga e rende la foto più nitida. La foto parte da **12×16** (si vede già la forma di un volto) e arriva a 30×40, mai al ritratto vero:

  | Passo | Riga della figurina | Foto | Punti |
  |---|---|---|---|
  | 1 | Ruolo | 12×16 | 12 |
  | 2 | Nazionalità, con la bandiera | 15×20 | 8 |
  | 3 | Anno di nascita | 21×28 | 4 |
  | 4 | Squadra (e stagione) della figurina | 30×40 | 2 |

  **v16**: prima erano 5 indizi e la foto partiva da 3×4 quadrettoni, solo colori. Con la riga «stagione: presenze, gol, assist» si indovinava senza guardare la foto: quei numeri ora compaiono solo sulla figurina della rivelazione.

  Anche i giocatori più famosi così non si riconoscono al primo colpo: chi li riconosce presto prende di più. Alla rivelazione compare la **figurina vera**, con nome, foto 60×80, stile (classica, speciale, leggendaria) e attribuzione della foto.
- **Quali giocatori**: solo quelli con una **foto con licenza** (§0.8, abbinata per ID Transfermarkt) e una figurina (§14.3), notevoli (§0.4), con tutti e quattro gli indizi. Uno per giocatore: mai la stessa foto due volte. Soglia propria dei giochi visivi: **300** (`MIN_ITEMS_VISUAL`).
- **Immagini**: i quattro mosaici li calcola `assets build` dalla stessa foto (media dei colori di ogni blocco, poi pochi colori) e sono file separati con nomi a hash (`photos/`), che non nominano il giocatore. L'app li ingrandisce `pixelated`.
- **Filtri**: tag `comp:` del campionato della stagione sulla figurina; filtro anno come Il Giramondo (§3.3).
- **Soluzioni**: fino alla rivelazione Schermo e pulsantiere ricevono solo i quadrettoni e le righe già scoperti (la bandiera dal secondo indizio); figurina, nome, ritratto 60×80 e attribuzione (che nomina il file) arrivano solo alla rivelazione. Lo Schermo scarica un quadrettone alla volta; i telefoni nessuna immagine.
- Sorteggio: è un gioco «chi è?» a indizi, come Mercato e Giramondo: al massimo uno dei tre per partita (§5.2).
- **Perimetro reale** (2026-11-26): **434 figurine** giocabili (Premier League 147, Serie A 83, Liga 76, Bundesliga 73, Ligue 1 55; 206 classiche, 112 speciali, 116 leggendarie). Crescono con le foto: 945 giocatori hanno una foto con licenza utilizzabile, 437 scaricate finora (limiti di Wikimedia).

---

### 4.17 Nazionali: Mondiali ed Europei (v17)

Richiesta dell'utente: domande sulle nazionali in tutti i giochi dove hanno senso, coerenti con le regole di ogni gioco, **solo Mondiali ed Europei** (niente Coppa America), più Pallone d'oro e Scarpa d'oro (§0.9). Non devono diventare la maggioranza: entrano nel totale.

- **Dati** (`data/trivela_data/gen_nazionali.py`): fasi finali **concluse** del dataset, Mondiali 2006–2026 (v26) ed Europei 2008–2024 (il nome dell'edizione è quello ufficiale: «Europei 2020», giocati nel 2021). Ogni edizione ha gol, cartellini e rigori che tornano con i risultati; un risultato ai rigori conta come pareggio nel punteggio e la serie decide chi passa. Il **Mondiale 2026** è nel dataset solo fino ai gironi (28 giugno 2026); dalla v26 la fase a eliminazione diretta viene da openfootball, controllata su Transfermarkt (§0.12): il Mondiale 2026 è un'edizione conclusa come le altre, ma senza assist né gol di testa (classifiche e insiemi di questi si fermano al 2022), e La Formazione e La Maglia del 2026 restano sui gironi. Il dataset non ha le formazioni delle edizioni precedenti.
- **Solo giocatori con un nome**: chi ha smesso prima del 2012 (Ronaldo il Fenomeno, Cannavaro, Henry…) non è nella tabella dei giocatori. Una domanda, una classifica o un insieme si fa solo se ogni giocatore che nomina è noto.
- **Quota per gioco**: `NAT_SHARE` in `generate.py`, al massimo il **12%** del tetto di ogni gioco (tag `comp:FIWC`/`comp:EURO`); nel Tiro Secco sono una famiglia con il suo tetto. Le nazionali non sono un campionato del filtro (§3.4): escono sempre.
- **Giochi**:
  - **Tiro Secco**, famiglia «nazionali» (§4.1): chi ha vinto, chi ha perso la finale, chi è arrivato terzo, lo stadio della finale, chi ha segnato in finale, il capocannoniere (solo se è uno solo), la nazionale con più gol, il marcatore più giovane, triplette, partite finite ai rigori, risultati (dai quarti, senza rigori: le opzioni li svelerebbero), un marcatore di una partita a eliminazione diretta, espulsi, commissari tecnici (solo delle grandi nazionali e di chi è arrivato almeno ai quarti; prima gli altri CT della stessa nazionale), chi ha più presenze o più gol in nazionale tra quattro giocatori dello stesso paese (Transfermarkt al 6 luglio 2026, ognuno almeno il 10% sotto il precedente), Pallone d'oro e Scarpa d'oro (§0.9). Le opzioni sbagliate seguono le regole di §4.1: stessa fama, quasi riusciti prima.
  - **Dal Dischetto**: migliori marcatori, assist, ammoniti di ogni competizione (tutte le edizioni o le più recenti) e dei due tornei insieme (2014–2024); migliori marcatori di una nazionale.
  - **La Decina** e **L'Asta**: i marcatori di una nazionale in una competizione e in una finestra di edizioni.
  - **Testa a Testa**: presenze e gol in nazionale (al 6 luglio 2026), gol ai Mondiali e agli Europei.
  - **La Maglia**: il numero di un giocatore noto al Mondiale 2026, lo stesso in tutte le partite; mai banale (§4.10) e mai il numero classico del suo ruolo, tranne il 7 e il 10. Al più due maglie per giocatore in tutto il gioco.
  - **La Formazione**: le partite del Mondiale 2026 da ricordare (due grandi nazionali, una grande fermata o battuta, una grande con cinque gol o più, sei gol o più), generatore `formazione_mondiale`.
- **Stato (v17)**: Tiro Secco 450 nella famiglia «nazionali» (di cui 14 sui premi), Dal Dischetto 23 (comprese le classifiche dei tornei di prima), La Decina 20, L'Asta 81, Testa a Testa 90, La Maglia 105, La Formazione 10.
- **v18, più nazionali**: l'**Italia** in tutte le sue partite (risultato e marcatore, generatori `_italia`), risultati e marcatori anche nei **gironi delle grandi**, «**fin dove è arrivata**» una grande nazionale, «**chi l'ha eliminata**» (non la finale persa, che ha la sua domanda), «**contro chi ha segnato**» un giocatore che ha segnato a una sola squadra (le altre affrontate sono i quasi riusciti); insiemi di marcatori su rigore, di testa, espulsi, marcatori della fase a eliminazione diretta e con almeno due gol per edizione, in gol in entrambi i tornei; classifiche di gol di testa, assist e ammoniti per edizione; La Formazione su **tutte** le partite del Mondiale 2026 con cinque titolari noti per squadra (e le partite delle grandi una seconda volta, con altri cinque); Testa a Testa 60 catene per presenze e gol in nazionale. Quota per gioco `NAT_SHARE` = **15%**, tetto della famiglia del Tiro Secco 600. Stato: Tiro Secco 600 nella famiglia, Dal Dischetto 26, La Decina 23, L'Asta 91, Testa a Testa 129, La Maglia 105, La Formazione 43. Dischetto e Decina restano piccoli per un limite dei dati: molti marcatori del 2006–2010 non hanno un nome nel dataset, e una classifica o un insieme con un nome mancante non si fa.
- Test: `test_national_teams_are_a_small_share_of_every_game`, `test_national_questions_only_on_finished_tournaments_and_known_players`, `test_awards_only_trusted_years`.

### 4.18 `incrocio` — L'Incrocio (v19)

Il tris del calcio, ispirato a giochi come Tiki-Taka-Toe ma con regole e grafica nostre: una **porta 3×3** in pixel art (traversa e pali bianchi, la rete disegnata), tre criteri sulla traversa e tre accanto al palo.

- **A turno, 25 s**: il giocatore tocca un angolo libero della porta e scrive un calciatore che soddisfa **la riga e la colonna**. Giusto: la casella è sua (un pallone del suo colore e il nome scritto), **+1**. Sbagliato o tempo scaduto: passa il turno. Un nome si usa una volta sola nella partita; una casella presa resta di chi l'ha presa.
- **Tris = gol**: tre caselle in fila (righe, colonne, diagonali) vincono il gioco, **+5** (v23, prima +3: il tris deve valere più delle caselle che lo formano). Il gioco finisce anche se la porta si riempie, se per quattro turni di fila nessuno prende una casella, o **dopo 10 turni in tutto** (5 a testa, v23: prima poteva andare avanti a lungo). La barra del turno dice a che turno si è.
- **Grafica (v23)**: una casella presa è una tessera piena del colore del giocatore con il nome scritto scuro sopra (prima riceveva la classe sbagliata e il nome restava scuro su fondo scuro).
- **Rivelazione**: a fine gioco, per ogni casella vuota, due risposte valide.
- **Criteri** (tutti dal dataset, con la finestra dichiarata): **squadre** dei cinque campionati (le righe sono sempre squadre), **nazionalità**, **«allenato da …»**, traguardi (**in gol ai Mondiali 2006–2026, agli Europei 2008–2024, in Champions dal 2012/13; ha giocato un Mondiale o un Europeo; valutato almeno 50 mln €**). «Ha giocato per una squadra» = almeno una partita con lei nel dataset (2012/13–2025/26) **o** un trasferimento da o verso di lei (la tabella dei trasferimenti risale agli anni '90). «Allenato da» = almeno una partita sotto quell'allenatore. **La finestra si vede sempre sotto la porta** (v22, v26): «allenatori: dal 2012/13 · squadre: anche prima, dai trasferimenti e dalle carriere note». Dalla v26 vale anche una partita per quella squadra nella carriera Wikidata dei giocatori noti (§0.13), ma solo come **risposta morbida** (`players[i][5]`, `soft: true` nelle soluzioni): Luca Toni alla Juventus (2011) è accettato, ma una casella non conta su queste risposte per essere valida e la rivelazione non le mostra.
- **Griglie infinite** (`makeGrid` in `packages/engine/src/incrocio.ts`): il pacchetto `incrocio.json` non contiene domande ma un **universo** (11.678 giocatori dei cinque campionati con i criteri che soddisfano, 296 criteri, `gen_incrocio.py`). All'inizio della partita il motore pesca con il seme tre squadre per le righe (quelle di Serie A pesano doppio) e tre criteri per le colonne (squadre circa metà delle volte, poi nazionalità, allenatori e traguardi) e tiene la griglia solo se **ogni casella ha almeno tre risposte tra i giocatori noti**. Stima: circa 332 milioni di griglie con tutti i campionati (`estimate_grids`, al posto della soglia delle 1000 domande). L'ID della griglia è l'impronta dei sei criteri: una griglia già vista sul dispositivo non torna.
- **Filtro campionati** (§3.4): le squadre che possono uscire sono solo quelle dei campionati scelti, e le **risposte valide** sono solo i giocatori **passati da quei campionati** (una partita in quel campionato, o una squadra di quel campionato nei trasferimenti). Con la sola Serie A, la porta è tutta di Serie A e ogni risposta è un giocatore che c'è passato.
- **Risposte**: tutte quelle vere sono accettate, anche di giocatori poco noti (il nome intero, se non sono nell'indice dei nomi); le risposte valide non arrivano mai a Schermo e pulsantiere prima della rivelazione (`redact`, invariante 5). Con la Regia, chi gioca risponde a voce e la Regia tocca l'angolo e poi il nome detto (o ✗).
- Sfida Rapida: una griglia per round; Allenamento: una griglia da solo. Timer spento: c'è PASSO.
- **Grafica (v20)**: targhe in rilievo per i criteri (sopra la traversa e accanto al palo); la porta con pali e traversa bianchi a sfumature (luce dall'alto a sinistra), una leggera prospettiva e la rete arretrata in ombra; l'erba sotto. Una casella presa diventa una **tessera rialzata piena del colore del giocatore** (azzurro o fucsia) con il pallone e il nome scritto, e compare con un piccolo rimbalzo; le tre del tris lampeggiano. Solo `transform` e `opacity` si muovono; tutto fermo con `prefers-reduced-motion`.
- **Griglia 4×4 (v28)**, ispirata ai giochi del genere ma in pixel art: la casella in alto a sinistra dice il turno, le caselle prese e il premio del tris; la riga in alto e la colonna a sinistra sono le intestazioni; le nove caselle stanno nella porta. In verticale e sulle pulsantiere le caselle sono **quadrate** e le intestazioni larghe come una casella. **Nessun testo va a capo**: ogni intestazione ha un'icona (maglia per le squadre, bandiera per le nazionalità, fischietto per gli allenatori, pallone, campo o moneta per i traguardi), un **nome corto** e una **didascalia** su una riga ciascuno (`short`/`cap` dei criteri, scritti da `gen_incrocio.py`: nomi corti dei club dalla tabella controllata `data/static/club_short.json` per ID Transfermarkt, cognomi degli allenatori con l'iniziale quando due coincidono, «IN GOL» + «MONDIALI 2006–26», con la finestra sempre scritta). Le caselle prese mostrano l'avatar e il **cognome**; il nome intero resta nell'etichetta per i lettori di schermo, nella domanda della risposta e alla rivelazione, che mostra un cognome per casella vuota. La nota delle finestre è una riga («ALLENATORI DAL 2012/13 · SQUADRE ANCHE PRIMA») con una ⓘ che apre la spiegazione intera. Il motore e il controllo delle risposte usano ancora `label`; gli ID delle griglie non cambiano.
- Test: motore (griglia valida, filtro campionati, tris e punti, risposte nascoste), e2e (porta 3×3, scelta dell'angolo, nome sbagliato e cambio di turno), dati (`short` di al massimo 14 caratteri, `cap` di al massimo 20, coppie uniche).

## 5. Bilanciamento e sorteggio

### 5.1 Budget punti (massimo teorico per giocatore)

| Gioco | Max a testa | Note |
|---|---|---|
| tiro_secco | 4 | |
| mercato | 40 | 2 profili × 20; tipicamente 5–20 |
| decina | 20 | se l'altro esce subito |
| dischetto | 10 | |
| formazione | 15 | |
| giramondo | 24 | 2 profili × 12 |
| asta | 20 | |
| maglia | 6 | |
| testa_a_testa | 7 | 4 confronti giusti + 3 del duello; in pratica 3–6 |
| bandiere | 4 | 2 formazioni × 2 |
| stemma | 4 | 2 stemmi × 2 |
| figurina | 24 | 2 figurine × 12 |

### 5.2 Regole di sorteggio (5 giochi)

- Pool: i 13 giochi, dal catalogo (`GAME_IDS`). Un gioco senza abbastanza domande per i filtri attivi esce dal sorteggio da solo.
- Vincoli:
  - al massimo 1 tra {`mercato`, `giramondo`, `figurina`} (pulsante a indizi progressivi);
  - al massimo **2** tra {`decina`, `dischetto`, `asta`} (elenchi), e **mai Decina e Asta insieme**, perché si giocano sullo stesso tipo di insieme. Con 8 giochi il vecchio limite di 1 avrebbe dato sempre gli stessi cinque;
  - il primo gioco è pescato tra i rapidi {`tiro_secco`, `maglia`};
  - un gioco è escluso se non ha abbastanza istanze ammissibili con il filtro corrente.
- Le domande di ogni gioco sono pescate **alternando i tipi di domanda** (un generatore alla volta).
- Sorteggio deterministico dal seme della partita (riproducibile nei test).

### 5.4 Giochi scelti dai giocatori: a scelta e draft (v16)

Nella preparazione della Partita Classica (schermo singolo e sala d'attesa delle stanze) si sceglie come arrivano i 5 giochi:
- **CASUALI** (predefinito): il sorteggio di §5.2, con i suoi vincoli.
- **A SCELTA**: i giocatori scelgono insieme 5 giochi tra i 12; si giocano **nell'ordine in cui sono stati toccati**. Nessun vincolo di §5.2 (anche Mercato, Giramondo e Figurina insieme); toccare di nuovo un gioco lo toglie. Chi inizia lo dice la moneta, come sempre.
- **DRAFT**: quando si sceglie il draft l'app **sorteggia chi sceglie per primo**; poi si sceglie **uno a testa, a turno** (primo, secondo, primo, secondo, primo). Un gioco preso non si riprende. La partita la **inizia l'altro giocatore**, quello che ha scelto per secondo: al posto della moneta il sorteggio mostra «PRIMA SCELTA: … · INIZIA …» e su ogni gioco chi l'ha scelto. «RIFAI IL DRAFT» ricomincia con un nuovo sorteggio.
- In entrambi i casi un gioco senza abbastanza domande per i filtri attivi fa fallire la partita con un messaggio che lo nomina; ogni gioco si sceglie una volta sola. Il motore riceve i giochi in `forcedGames`, con `pick` («manual» o «draft»), `pickedBy` e, nel draft, `starter`.

### 5.3 Scelta delle domande e persone già viste (v10)
- **Ogni domanda ha la stessa probabilità** (v16, `sampleVaried`): un generatore è pescato in proporzione alle domande che gli restano. Prima si pescava il generatore alla pari e poi una sua domanda: le poche domande dei generatori piccoli tornavano di continuo (le 2 del «difensore con una tripletta in Champions», una su Kurzawa, uscivano quanto le 290 dei «gol lampo»). Restano le famiglie del Tiro Secco (§4.1), i pesi del Mercato (`GENERATOR_WEIGHTS`) e quelli degli stemmi (`ITEM_WEIGHT`). Su 2000 partite simulate la domanda più frequente del Tiro Secco esce nello 0,8% delle partite.
- Poi:
  - **una persona per partita**: due domande sulla stessa persona (le entità `tm:p:` di una domanda che ne nomina al massimo due; le liste non contano) non escono mai nella stessa partita; lo stesso vale per le **squadre** di La Formazione, Le Bandiere e Indovina lo Stemma (le entità `tm:c:`);
  - **riposo sul dispositivo**: le persone (e quelle squadre) delle ultime **6 partite** (`trivela.people` in `localStorage`, comodità del singolo dispositivo) passano in fondo: escono solo se senza di loro le domande non bastano;
  - **domande già viste** su quel dispositivo (`trivela.seen`, le ultime 10.000): restano fuori **gioco per gioco** (v17, `MatchConfig.seenIds`). Se un gioco non ne ha abbastanza di nuove, riprende le sue già viste; gli altri giochi no. Fino alla v16 un solo gioco a corto faceva ignorare tutta la cronologia, e le domande tornavano per tutti. Ordine dei ripieghi: nuove e senza persone a riposo → nuove → senza persone a riposo → tutte;
  - **tipi di domanda a riposo** (v17, `MatchConfig.restGenerators`, `trivela.generators`): i generatori delle ultime **3 partite** sul dispositivo pesano un quarto (`REST_WEIGHT`) nel sorteggio. Escono ancora, ma la stessa formula («chi era il CT di…», «quale partita è finita ai rigori…») non torna partita dopo partita. Dentro un generatore ogni domanda resta alla pari.
  - Domande, persone e tipi si registrano **quando la partita viene creata**, quindi contano anche le partite interrotte.
- **v18, ripetizioni ancora più rare** (simulazione: 400 partite di fila sullo stesso dispositivo senza nessuna ripetizione, tranne Indovina lo Stemma dalla partita ~300):
  - **dalle più vecchie**: quando un gioco ha finito le domande nuove, tornano prima quelle viste più tempo fa (metà più vecchia della cronologia, poi l'80%, poi tutte), mai l'ultima partita;
  - **giochi quasi esauriti**: nel sorteggio dei 5 giochi ognuno pesa 0,15 + 0,85 × la quota di domande che il dispositivo non ha ancora visto (`MatchConfig.gameWeights`, conteggi `trivela.seenGames`): Stemma, Figurina e Bandiere escono meno quando li hai quasi finiti;
  - **protagonisti**: riposano **12 partite** (prima 6);
  - **memoria condivisa** senza server: nelle stanze ogni telefono, entrando, manda allo Schermo le ultime 1500 domande che il suo proprietario ha giocato (messaggio `seen`, solo ID) e riceve quelle della nuova partita (`used`): chi gioca su schermi diversi non ritrova le stesse domande. La memoria **lavora senza farsi vedere** (v21, decisione dell'utente): nessun pannello, file o numero nelle Impostazioni; chi ha un account la ritrova su ogni dispositivo (§0.11). Resta perché il sorteggio a caso, da solo, riproporrebbe presto domande già giocate (con alcune migliaia di domande per gioco una ripetizione arriva dopo poche partite).
- **Serie A al centro** (v18, `focusWeight`): una domanda di Serie A (con Coppa Italia e Supercoppa) o sulla nazionale italiana pesa **2** nel sorteggio, le altre 1. Con il filtro «solo Serie A» tutte tornano alla pari.
- **Equità tra i due giocatori** (v18, `balance`): nei giochi a turni con due domande a testa (Tiro Secco, La Maglia, Indovina lo Stemma, Le Bandiere) le quattro domande sono messe in ordine di notorietà così che ognuno ne riceva una più facile e una più difficile e le due coppie si equivalgano. I giochi a indizi si giocano sullo stesso profilo col pulsante, le liste e le catene sono comuni: già equi.
- Il motore resta deterministico: le persone e i tipi da far riposare, le domande già viste e i pesi dei giochi arrivano nella configurazione (`MatchConfig.avoidPeople`, `restGenerators`, `seenIds`, `gameWeights`).

---

## 6. Torneo

- Da **4 a 12** giocatori. Dispositivo "Direzione Torneo" (qualsiasi ruolo Schermo) gestisce calendario e classifica.
- **Fase 1 — Classifica Generale**
  - ≤ 6 giocatori: girone all'italiana. > 6: abbinamenti svizzeri, K turni (default 3, configurabile), evitando ripetizioni.
  - I **punti segnati in ogni sfida si sommano**. Se il numero di sfide disputate non è uguale per tutti, si ordina per **media punti per sfida**.
  - Spareggi: vittorie → scontro diretto → miglior punteggio in una singola sfida → ordine di iscrizione.
- **Fase 2 — Eliminazione diretta**: i **primi 4** vanno in semifinale (1ª–4ª, 2ª–3ª), poi **finale**. Ogni partita riparte da 0.
- Il filtro anno è fissato a livello di torneo.
- **Nessuna domanda si ripete** in tutto il torneo (insieme delle istanze usate a livello di torneo); inoltre storico per dispositivo delle istanze già viste.
- Persistenza sul dispositivo + esportazione/importazione JSON.
- UI: classifica stile "HI-SCORE" tra una sfida e l'altra.
- **Pareggio nella fase finale** (v16): una semifinale o la finale finita in parità va a chi era **meglio piazzato** nella Classifica Generale. Il terzo posto è condiviso dai due semifinalisti sconfitti (niente finalina).
- **Media per tutti** (v16): quando il numero di sfide giocate non è uguale per tutti (girone in corso, svizzero dispari), la colonna dei punti mostra la **media** di ognuno, mai totali e medie mescolati.

### 6.1 Interfaccia del torneo (v16)

Il torneo si gioca passando il telefono (o un solo schermo) da una sfida all'altra; tutto sta in verticale su telefono e si allarga su tablet e PC.

1. **Iscrizione**: i giocatori si aggiungono come **gettoni** (invio = «avanti» sulla tastiera del telefono), da 4 a 12, nomi di al massimo 14 caratteri, niente doppioni; «MESCOLA L'ORDINE» rimescola l'ordine di iscrizione (che conta negli spareggi). Un riquadro «COME SI GIOCA» descrive il formato scelto (girone o svizzero, quanti turni, semifinali e finale); sotto, turni dello svizzero, filtro anno, campionati e regole. Il pulsante «CREA IL TORNEO» sta nella barra in basso.
2. **Centro del torneo**: barra delle fasi (Classifica Generale → Semifinali → Finale) con avanzamento delle sfide; la carta della **prossima sfida** con i due avatar colorati; tre schede:
   - **CLASSIFICA** HI-SCORE: posizione, giocatore, sfide, vittorie, punti (o media); frecce verdi e rosse per chi è salito o sceso con l'ultima sfida; una linea segna la **zona semifinale** (primi 4);
   - **CALENDARIO** per turni: ogni sfida giocata si tocca per rivederne il risultato;
   - **TABELLONE**: semifinali (proiezione 1ª–4ª e 2ª–3ª durante il girone) e finale.
   Fogli dal basso per le **regole** e per «ALTRO» (salva su file, carica da file, cancella il torneo con conferma). Nel menu la carta del torneo dice «IN CORSO» con la fase e la prossima sfida.
3. **VS**: prima di ogni sfida, i due giocatori uno contro l'altro e la scelta del modo (schermo di fronte o telefono sul tavolo); poi parte una Partita Classica con giudizio automatico, il filtro del torneo e le domande non ancora usate.
4. **Risultato**: punteggio, vincitore, classifica aggiornata con i movimenti evidenziati e cosa succede ora (prossima sfida o premiazione).
5. **Premiazione**: trofeo voxel, coriandoli, il campione, il risultato della finale e il **podio** (1°, 2°, terzi a pari merito). «NUOVO TORNEO» chiede conferma.
Le animazioni (frecce, scorrimento delle righe, coriandoli, trofeo) si spengono con `prefers-reduced-motion`.

---

## 7. Argomento libero

**Rimosso con la v5 (§0.6).** Non esistono più l'argomento a piacere né i giochi che lo usavano.

---

## 8. Architettura dati

> **Nota storica.** Le sezioni §8 e §9 descrivono il progetto iniziale (grafo su Postgres, due famiglie di fonti, archivio redazionale) e non sono più in vigore: valgono §0.5 e §0.6. Restano come riferimento per §8.6 (archetipi delle domande "da maniaco") e per le regole sui generatori deterministici.

### 8.1 Fonti

| Livello | Fonti | Uso |
|---|---|---|
| **A — ingestione automatica** | Wikidata (CC0), Wikipedia it/en (dump/API, CC BY-SA), openfootball (pubblico dominio), StatsBomb Open Data (con attribuzione), dataset pubblici con licenza compatibile (es. derivati Transfermarkt pubblicati con licenza aperta: **verificare la licenza prima dell'uso**), RSSSF, Wikimedia Pageviews | Costruzione del grafo |
| **B — API con licenza** (budget approvato) | Provider commerciali di dati calcistici (es. API-Football, Sportmonks; scelta in M0) | Eventi al minuto, formazioni, trasferimenti; seconda famiglia automatica |
| **C — riferimento per verifica** | Transfermarkt, Sky Sport, UEFA.com, Lega Serie A, FIGC, FBref, worldfootball, archivi storici dei quotidiani | Consultate **pagina per pagina** nella coda di verifica (§9.3); URL salvato come fonte |

Vincolo: i siti di livello C che vietano l'accesso automatico **non vengono mai scaricati in massa** (termini d'uso + diritto *sui generis* sulle banche dati UE).

### 8.2 Grafo canonico (Postgres)

Entità principali (nomi indicativi):

- `person` — nome, cognome, nome d'arte, data e luogo di nascita, nazionalità, altezza, ruoli.
- `person_alias` — alias con fonte (etichette Wikidata multilingua, redirect Wikipedia, nomi riportati da fonti di livello B/C).
- `club`, `national_team`, `competition`, `season`, `stadium` (lat/lon, città).
- `match` — data, ora, giorno della settimana, competizione, fase, stadio, arbitro, risultato finale e parziale.
- `appearance` — persona, partita, squadra, titolare/subentrato, ruolo/slot del modulo, minuti, numero di maglia, capitano.
- `match_event` — gol, autogol, rigore, ammonizione, espulsione, sostituzione; minuto + recupero.
- `lineup_formation` — modulo per squadra e partita.
- `club_stint` / `national_stint` — persona, squadra, inizio, fine, prestito sì/no, presenze, gol.
- `coach_stint`.
- `squad_number` — persona, club, stagione, numero.
- `transfer` — persona, cedente, acquirente, data, sessione, formula, cifra, valuta.
- `fact_source` — per ogni campo usato nelle domande: fonte, famiglia, URL, data di consultazione, valore riportato.

Ogni riga/campo rilevante ha uno **stato di verifica**: `single_source` · `concordant` · `conflicting`.

### 8.3 Regola delle due famiglie (verifica)

- Un campo è **utilizzabile** in una domanda solo se è `concordant`: confermato da **almeno 2 famiglie di fonti indipendenti**.
- Famiglie: Wikimedia (Wikipedia + Wikidata), Transfermarkt (incl. dataset derivati), UEFA, Lega Serie A, FIGC, StatsBomb, openfootball, RSSSF, Sky Sport, FBref/Opta, worldfootball, ciascun provider di livello B.
- La seconda famiglia può arrivare:
  - automaticamente (livelli A/B);
  - dalla **coda di verifica** umana su una fonte di livello C (§9.3).
- Tolleranze ammesse (e dichiarate a schermo): cifre di trasferimento ±5% (mostrate arrotondate); nessuna tolleranza su date, minuti, risultati, nomi, numeri di maglia.
- Campo `conflicting` ⇒ escluso da tutte le domande che lo usano.
- Statistiche cumulative (presenze, gol): sempre con **definizione** (es. "Champions League, esclusi i turni preliminari") e **data di aggiornamento**.

### 8.4 Generatori deterministici

- Scritti in **Python** in `data/generators/`, usati sia offline (pacchetti) sia dal servizio `topic` (argomento libero).
- Ogni istanza contiene:
  - `id` = hash(`generator_id` + parametri), stabile tra rigenerazioni;
  - `generator_id`, `params`, `game_id`;
  - `prompt` (dati per la UI), `answer`, `accepted_answers` (alias da fonti);
  - `fact_ids[]` (righe del grafo usate) e relative fonti;
  - `year_min`, `year_max`, `difficulty`, `fame`, `snapshot_date`;
  - `script` (Copione), generato **solo da template** sui fatti dell'istanza.
- Generatori previsti per gioco:

  | Gioco | Generatore |
  |---|---|
  | mercato | trasferimenti con cifra concordante che toccano la Serie A |
  | decina, asta | intersezioni di insiemi (club×club, nazionalità×club, ruolo×club, competizione×nazionalità…) con 14–17 elementi (asta: 8–30) |
  | dischetto | classifiche statistiche × filtri; scarta pari merito caotici attorno al 10° posto |
  | formazione | partite con 22 titolari e moduli concordanti, ordinate per fama |
  | giramondo | carriere con ≥ 4 club concordanti |
  | intruso | terzetti con proprietà condivisa + intruso, con controllo di ambiguità |
  | filo_rosso | coppie di giocatori con percorso minimo 2–4 nel grafo dei compagni |
  | mappamondo | partite/eventi con stadio geolocalizzato e concordante |
  | maglia | `squad_number` concordante |
  | prima_pagina | partite con tabellino completo concordante |
  | tiro_secco, cassaforte | estrattori di aneddoti (§8.6) + archivio redazionale (§9) |

### 8.5 Fama e difficoltà

- `fame(entità)` = combinazione di visite Wikipedia (Wikimedia Pageviews), numero di lingue in cui esiste l'articolo, presenze/partite ufficiali.
- Usata per: difficoltà, ordinamento delle partite "famose", soglia di ambiguità dei cognomi (§10.2), filtro di curiosità.
- Calibrazione successiva (M4+): statistiche anonime di risposta per istanza, se attivate.

### 8.6 Archetipi "da maniaco" ed estrattori

| # | Archetipo | Estraibile dal grafo? |
|---|---|---|
| 1 | Incrocio statistico / anomalia di calendario o compleanno | Sì (gol nel giorno del compleanno, partite in giorni insoliti, allenatori nati lo stesso giorno che si affrontano) |
| 2 | Frame invisibile di partite famosissime | Sì (parziali al minuto, durata di un vantaggio, portiere improvvisato) |
| 3 | Esordio oscuro / canto del cigno | Sì (prima/ultima partita, primo gol, cartellini nell'ultima partita) |
| 4 | Aneddotica, citazioni, extra-campo | No → archivio redazionale |
| 5 | Insiemi trasversali, doppi ex, top asimmetriche | Sì |
| 6 | Trabocchetti geografici | Parziale (coordinate) + redazione |

- **Filtro di curiosità**: punteggio = rarità del fatto × fama dei protagonisti; sotto soglia l'istanza non entra nei pacchetti.
- **Distrattori** (risposta multipla, legami dell'Intruso): ognuno deve essere **verificato come errato** dal grafo con dati `concordant`.

### 8.7 Pacchetti e runtime

- **Pacchetti statici** (JSON compresso) per gioco, versionati, serviti da CDN e messi in cache dalla PWA: abilitano B1 offline.
- Indici per filtro anno precomputati (`year_min`, prima stagione utile) per selezionare in O(1).
- **Servizio `topic`** (Python, API HTTP) con accesso in lettura a Postgres per l'argomento libero.
- Rigenerazione pacchetti a ogni aggiornamento del grafo; gli ID stabili permettono di mantenere lo storico "già viste".

---

## 9. Archivio redazionale (aneddoti)

### 9.1 Formato

Una domanda = un file YAML in `content/questions/<archetipo>/<id>.yaml`. Schema (valori di esempio fittizi):

```yaml
id: q-000123
game: [tiro_secco, cassaforte]       # giochi in cui può comparire
archetype: 4
status: published                     # draft | verified | published | retired
difficulty: hard                      # easy | medium | hard
question: "<testo della domanda>"
options: ["<A>", "<B>", "<C>", "<D>"] # solo per risposta multipla
answer: "<risposta>"
answer_entities: [Q12345]             # ID del grafo
accepted_answers: ["<variante da fonte>"]
entities: [Q12345, Q67890]            # per argomento libero e torneo
year_min: 2012
year_max: 2012
script: "<Copione: ogni affermazione deve essere coperta dalle fonti>"
claims:
  - text: "<affermazione atomica>"
    sources:
      - family: wikimedia
        url: "<url>"
        quote: "<breve citazione testuale>"
        accessed: 2026-11-11
      - family: uefa
        url: "<url>"
        quote: "<breve citazione testuale>"
        accessed: 2026-11-11
distractor_checks:                    # per ogni distrattore, prova che è errato
  - option: "<B>"
    graph_query: "<riferimento al controllo sul grafo>"
author: "<nome>"
reviewer: "<nome diverso dall'autore>"
```

### 9.2 Pipeline di produzione

1. **Selezione fonti** (Wikipedia, archivi, pagine ufficiali) per un tema.
2. **Estrazione assistita offline** con la Claude API: documenti con **Citations** attive ⇒ candidate con citazione testuale per ogni affermazione; strutturazione in un secondo passaggio con output strutturato (citations e output strutturato non si combinano nella stessa richiesta); elaborazione in lotti con la Message Batches API. Il modello si configura nella pipeline, mai a runtime nell'app.
3. **Validatore automatico** (CI):
   - schema valido; entità risolte nel grafo;
   - ogni `quote` presente testualmente nella fonte salvata;
   - risposta contenuta nelle citazioni;
   - date/risultati coerenti con il grafo;
   - **ogni affermazione con ≥ 2 famiglie**;
   - distrattori verificati come errati;
   - nel Copione, ogni nome proprio, numero e data compare nelle `claims`.
4. **Revisione umana** via Pull Request (revisore ≠ autore) ⇒ `verified` ⇒ `published`.
5. Solo `published` entra nei pacchetti.

### 9.3 Coda di verifica (seconda famiglia su livello C)

- Strumento interno (`tools/review`) che elenca i fatti `single_source` richiesti dai generatori, ordinati per "domanda bloccata".
- Per ogni fatto mostra il valore, la prima fonte e un link alla pagina di riferimento di livello C; il revisore registra "confermato/non confermato" + URL + data.
- È lavoro editoriale manuale, non scraping.

---

## 10. Risposte: confronto e aiuto ortografico

### 10.1 Normalizzazione

NFKD + rimozione diacritici; mappe speciali (ø→o, ł→l, ß→ss, đ→d, æ→ae, ı→i, œ→oe…); minuscole; rimozione punteggiatura; compattazione spazi; varianti di traslitterazione da fonte.

### 10.2 Accettazione (regole pubblicate nel regolamento)

- Basta il **cognome** o il **nome d'arte** (Kaká, Pato, Sheva se attestato da fonte).
- **Cognomi ambigui** — condivisi da ≥ 2 persone con fama sopra soglia nell'indice globale (es. Inzaghi, Maldini) — richiedono **sempre** anche il nome, in qualsiasi domanda (regola indipendente dalla domanda).
- Tolleranza sugli errori di battitura (distanza Damerau-Levenshtein sul token normalizzato): ≤ 1 per lunghezza ≤ 5; ≤ 2 per 6–10; ≤ 3 per > 10. Più chiave fonetica adattata all'italiano. Soglie da calibrare in M1 e poi **congelate** e pubblicate.
- **Controllo del vicino più prossimo**: si accetta solo se il bersaglio è la miglior corrispondenza dell'intero indice globale entro soglia.
- Esiti: accettata / rifiutata. Nessun esito "ambiguo" dipendente dal contesto.
- Risposte non-persona: selettori numerici (risultati, minuti), alias di città e club da fonte (Torino/Turin, Inter/Internazionale).
- Elenchi (Decina, Dischetto, Asta): confronto con l'insieme + rilevamento "già detto".

### 10.3 Aiuto ortografico "a zero informazione"

- **Correttore, non completatore**: nessun suggerimento a partire dalle prime lettere (digitando «laut» non compare nulla). Servono almeno **4 lettere**.
- **Tollerante ai refusi e ai suoni**: un suggerimento compare se l'input è a distanza di **Damerau-Levenshtein** (scambi di lettere compresi) entro la tolleranza della lunghezza del nome (1 errore fino a 9 lettere, 2 fino a 13, 3 oltre) **oppure** ha la stessa chiave fonetica («sczesni», «sczesny» e «szczesni» propongono Wojciech Szczęsny; «kvaratskelia» propone Khvicha Kvaratskhelia; «chalanoglu» Hakan Çalhanoğlu). I nomi di 5 lettere o meno vanno scritti per intero («ross» non propone «Rossi»). Mai per fama.
- Si corregge una parola **intera** già digitata: cognome, nome completo o **nome di battesimo raro** (al massimo 8 persone con quel nome nell'indice, di almeno 5 lettere): «lautaro» propone Lautaro Giannetti, Lautaro Martínez e Lautaro Valenti. Un nome di battesimo da solo non è mai una risposta valida e nomi comuni come «marco» non producono suggerimenti.
- Un suggerimento compare solo se l'input è quasi completo: `len(input) ≥ 0.8 × len(candidato)` **e** vale una delle due condizioni di tolleranza qui sopra.
- **Cognomi con particella (v27)**: il cognome di una persona è quello del dataset; quando manca (allenatori, arbitri, giocatori importati dalle formazioni delle nazionali) si ricava dal nome partendo dalla particella che lo apre (`di`, `de`, `del`, `della`, `da`, `van`, `von`, `ten`, `dos`, `el`, …: «Eusebio Di Francesco» → «Di Francesco», «Erik ten Hag» → «ten Hag»), altrimenti è l'ultima parola. Stessa regola in Python (`tm_core.surname_of`) e nel correttore (`surnameOf`). «difrancesco» senza spazio vale come «di francesco»; la parola dopo la particella da sola («francesco», «zerbi») non è il cognome.
- **Funzione pura** di (testo digitato, indice globale): non riceve la domanda, il contesto, il gioco né il filtro anno.
- Indice globale: tutte le persone, club, città del grafo, di tutte le epoche; scaricato interamente sul client (nessuna query al server).
- Massimo 8 suggerimenti, ordinati per somiglianza e poi alfabeticamente (mai per fama); stile identico per tutti.
- Disattivabile dalle impostazioni.
- **Test obbligatorio in CI**: per un campione di input e un campione di domande diverse, l'output deve essere identico ⇒ informazione reciproca nulla.

### 10.4 Tastiera di gioco (v7) e tastiera del telefono (v28)

**v28, decisione dell'utente**: sui dispositivi touch le risposte si scrivono con la **tastiera del telefono** (predefinita); la tastiera 8-bit descritta sotto resta come scelta nelle Impostazioni («TASTIERA SUL TELEFONO: DEL TELEFONO / DI GIOCO 8-BIT», `trivela.keyboard`).

- **Chiusa all'inizio**: in nessun gioco la tastiera si apre da sola sui touch (né quella del telefono né quella 8-bit); si apre **toccando il campo della risposta**. Sul computer il campo prende ancora il fuoco da solo per la tastiera fisica.
- **Il campo vero è fuori vista**: un `<input>` (`.native-in`) fermo in cima alla finestra, trasparente, a 16 px (iPhone non ingrandisce la pagina), con `enterkeyhint="send"`, correzione automatica, completamento e controllo ortografico **spenti** (`autocapitalize="words"`, `inputmode="numeric"` per i numeri). Prende il fuoco dentro il tocco sul campo del gioco, che ne mostra il testo con il cursore. Sta in cima perché iPhone non debba mai far scorrere la pagina fino a lui; `useLockedDocument` resta attivo. Il correttore è invariato (§10.3): stessa funzione pura del solo testo scritto, suggerimenti nella nostra striscia.
- **Spazio**: l'altezza della tastiera viene dal `visualViewport` (finestra meno area visibile) e accorcia il palco o la pagina della pulsantiera con la stessa variabile della tastiera 8-bit (`--vk-h`).
- **Mentre si scrive** (`html.kb-open`, anche con la tastiera 8-bit agganciata): in verticale `Fit` rimpicciolisce il gioco **senza la soglia del 90% e senza allargarlo**, così sta intero sopra i tasti, e ogni gioco nasconde ciò che non serve per scrivere: la riga del gioco nella barra dei punteggi, la scheda della partita di Formazione (resta tutto il campo, con i nomi trovati), la nota e l'invito dell'Incrocio, i pulsanti di prenotazione. Sulle pulsantiere la tela (`PadCanvas`) si rimpicciolisce anche in altezza, centrata, finché campo e INVIA stanno sopra la tastiera (la porta dell'Incrocio compresa). Sotto il campo c'è sempre la striscia dei suggerimenti (o l'esito ✓/✗, o vuota): il tabellone non salta quando compaiono.
- **Il tocco su un pulsante non chiude la tastiera** (suggerimenti, INVIA, HO FINITO, PASSO): il fuoco resta sul campo, così il tabellone non cambia misura sotto il dito a metà tocco. Un tocco altrove la chiude. INVIA sulla tastiera del telefono invia la risposta. Quando il campo sparisce (passa il turno, finisce il gioco) la tastiera si chiude.
- **Telefono in orizzontale**: non c'è spazio per il gioco sopra i tasti: resta la striscia con domanda, tempo, testo scritto, suggerimenti e «▲ TABELLONE», alta quanto l'area libera (`--vv-h`).
- Test: `pnpm e2e` simula la tastiera riducendo il `visualViewport` mentre il campo ha il fuoco (Playwright non la mostra); la prova finale è su un telefono vero. I test della tastiera 8-bit la scelgono dalle Impostazioni.

Tastiera di gioco 8-bit (opzione dalla v28):

- Sui dispositivi **touch** i campi delle risposte **non aprono mai la tastiera del sistema**: dalla v22 il campo **non è un `<input>`** ma una casella che la tastiera del gioco riempie (prima era un campo `readonly` con `inputmode="none"`, ma iPhone faceva scorrere la pagina fino al campo e la lasciava spostata: contenuto in alto, spazio vuoto in basso, tocchi sulla riga di tasti sopra). Partite e pulsantiere **bloccano lo scorrimento del documento** (`useLockedDocument`): qualunque scorrimento viene annullato subito. La tastiera del sistema copriva anche i suggerimenti del correttore. Si scrive con una **tastiera 8-bit del gioco** (`PixelKeyboard`): lettere, apostrofo, trattino, SPAZIO, CANC, INVIA. La prima lettera di ogni parola diventa maiuscola.
- **Agganciata in basso** dove c'è spazio (tablet, pulsantiere in verticale): il palco o la pagina si accorciano e finiscono dove comincia la tastiera, così tabellone, campo e suggerimenti restano tutti visibili sopra i tasti.
- **Telefono in orizzontale** (altezza sotto i 560 px): il tabellone non starebbe sopra i tasti, quindi la tastiera porta con sé una striscia con **la domanda, il conto alla rovescia, ciò che si sta scrivendo e i suggerimenti** in una riga scorrevole. «▲ TABELLONE» la chiude per guardare lo schermo; toccando il campo si riapre. I pulsanti per passare (§3.8) restano nella striscia.
- I **suggerimenti** stanno sempre sopra i tasti e si toccano senza conflitti. Dalla v22, con la tastiera agganciata, stanno in una **striscia fissa della tastiera** subito sopra i tasti (sempre presente, così il tabellone sopra non salta quando compaiono), grandi e scorrevoli. **Un tocco scrive il nome nel campo e lo segna ✓, senza inviarlo**: un pollice che scivola non deve costare una risposta. Sulle pulsantiere e nelle partite in verticale il campo si porta da solo appena sopra la tastiera (v27: il tabellone scorre, non si rimpicciolisce, §12.11). Quando i nomi non stanno nella striscia, l'ultimo sfuma a destra: la striscia scorre di lato. Il correttore non cambia: stessa funzione pura di §10.3.
- Si apre da sola quando tocca scrivere. Una tastiera fisica collegata continua a funzionare; su PC non cambia niente. Il tastierino dei numeri della Maglia era già del gioco.
- I moduli (nomi dei giocatori, anno, codice stanza) usano ancora la tastiera del sistema: lì non ci sono suggerimenti da coprire e servono tutti i caratteri.
- La tastiera sta dentro le aree sicure (§12.6).
- **Esito sulla tastiera (v10)**: sul telefono in orizzontale si vedono solo i tasti e la riga di scrittura, quindi la tastiera stessa dice com'è andato il nome appena inviato: una striscia **verde «✓ GIUSTO»** o **rossa «✗ SBAGLIATO»** con il testo inviato, per 1,6 secondi, in cima alla striscia (in orizzontale) o, agganciata, **sulla striscia dei suggerimenti**, che copre per un attimo (v27: prima copriva il fondo del tabellone, cioè proprio il campo di risposta). Il tasto ▼ nasconde la tastiera; toccando il campo si riapre. Vale per tutti i giochi a risposta scritta (Formazione, Decina, Dischetto, Asta, Mercato, Giramondo, Figurina), sullo schermo singolo e sulle pulsantiere, dove si vede solo l'esito delle proprie risposte. È la stessa informazione che lo Schermo mostra subito dopo (§3.6), quindi non anticipa nessuna soluzione.

### 10.5 Modalità A

La Regia mostra risposta ufficiale, varianti accettate e fonti; il conduttore valida a voce.

---

## 11. Prima Pagina

**Rimossa con la v5.1** (sostituita da L'Anomalia Statistica, §4.2): niente più testata di fantasia né pagine di quotidiano.

---

## 12. Più dispositivi, abbinamento, orientamento

### 12.1 Stanze senza server

- **Lo Schermo è l'autorità**: `apps/web/src/runtime/roomCore.ts` esegue il motore (`packages/engine`) nel browser dello Schermo, applica i permessi per ruolo, arma i timer e produce le viste. Nessun server nostro.
- I telefoni inviano **intenzioni** (`START`, `BEGIN_GAME`, `NEXT`, `BUZZ`, `REVEAL_CLUE`, `CHOOSE`, `ANSWER`, `VERDICT`, `BID`, `PASS`, `FINISH`) e ricevono **viste filtrate**:
  - canale `pub` (pulsantiere): la stessa vista dello Schermo, **mai le soluzioni prima della rivelazione**;
  - canale `host` (Regia): soluzioni e copione del solo gioco in corso. **Dalla v21 la Regia ha una chiave tutta sua**: i canali `host` e `up-h` sono cifrati con una chiave derivata dal codice e da una seconda chiave casuale che viaggia solo nel QR (o nel link) della Regia (`&k=…`). Un telefono che conosce solo il codice non legge le soluzioni e non può farsi passare per Regia: lo Schermo accetta il ruolo di Regia solo dai messaggi arrivati sul suo canale.
- Permessi: la Regia può tutto; le pulsantiere agiscono solo per il proprio giocatore; se c'è una Regia, solo lei fa avanzare il gioco; i `TIMEOUT` li genera solo lo Schermo.
- Trasporto (`transport.ts`, `mqtt.ts`): MQTT 3.1.1 su WebSocket sicuro verso **più relay pubblici gratuiti in parallelo** (deduplica per mittente+sequenza). Payload cifrato AES-GCM con chiave derivata dal codice stanza; il topic è un hash del codice. `?relay=ws://…` usa un relay proprio, `?relay=local` collega le schede dello stesso browser (demo e test).
- Schermo singolo: lo stesso motore gira in locale senza alcuna rete.

### 12.2 Abbinamento

- Lo Schermo crea la stanza: **codice di 5 lettere** (alfabeto senza caratteri ambigui) + **QR per squadra** (`#/join/ABCDE?r=p1|p2`) e, con conduttore, il QR della Regia con la sua chiave (`?r=host&k=…`). In alternativa: «ENTRA CON CODICE» sul telefono (squadra ciano, magenta o «scelgo dopo», `?r=pad`); la Regia entra solo dal suo QR.
- **Sala d'attesa a squadre (v21)**: senza conduttore entrano **da 2 a 4 telefoni**, al massimo due per squadra. Ogni telefono manda il suo profilo (nome e avatar: l'account, o un ospite che scrive il nome) e un identificativo che sopravvive al ricaricamento (`pid`); sceglie o cambia squadra finché la partita non parte (messaggio `seat`). Lo Schermo mostra le due colonne con i QR e i posti: gli avatar «entrano» quando un telefono si siede, i posti vuoti «respirano». Il formato si riconosce da solo (1 contro 1, 1 contro 2, 2 contro 2) e il pulsante lo dice. Con conduttore: la Regia, come prima.
- Presenza: ogni telefono manda un battito ogni 3 s; dopo 12 s di silenzio è considerato scollegato. Un telefono che si ricollega riceve subito la vista corrente.

### 12.3 Equità del pulsante tra dispositivi

- Sincronizzazione dell'orologio (ping ripetuti, mediana degli scarti) ⇒ ogni telefono conosce lo scarto rispetto allo Schermo.
- Il telefono invia l'istante della pressione già convertito nell'ora dello Schermo.
- Lo Schermo raccoglie le pressioni per **250 ms** dalla prima ricevuta e assegna al tempo più basso.

### 12.4 Orientamento e schermo

- Schermo: orizzontale; sui telefoni in verticale compare l'invito a ruotare. Regia e pulsantiere funzionano in entrambi gli orientamenti.
- Wake Lock API per evitare lo spegnimento.

### 12.5 Telefoni in verticale e schermo largo (v6)

- **Regia e pulsantiere** sono pensate per **telefono verticale**: la pagina (`.phone-shell`) ha un'intestazione compatta (stato, punti, controlli del tempo), un'area centrale e le **azioni principali fissate in basso**, nella zona del pollice. Le quattro opzioni del Tiro Secco e dell'Anomalia, il pulsante PRENOTA e il tastierino non richiedono scorrimento; i bersagli sono alti almeno 56–64 px.
- **Schermo** orizzontale largo: giocatore 1 a sinistra e giocatore 2 a destra con avatar e punteggio, tabellone e contenuto del gioco al centro.
- **Schermo singolo con pulsanti** (prenotazione): pulsanti grandi ai lati, ergonomici per le due mani, area centrale leggibile.
- Tecnica: dimensioni con `clamp()` e **Container Queries** (`container-type: inline-size`) per adattare i componenti al loro contenitore e non solo alla finestra.
- Verifica: `tools/shots.mjs` (PC, tablet, telefono orizzontale) e `tools/e2e.mjs` (opzioni dentro lo schermo senza scorrere, altezza minima dei pulsanti).

### 12.6 Telefono in orizzontale: aree sicure e rotazione (v7)

- L'app è pensata prima di tutto per lo **smartphone in orizzontale**.
- **Aree sicure**: gli inset del dispositivo (`env(safe-area-inset-*)`: notch, Dynamic Island, foro della fotocamera, barra della home) sono variabili CSS (`--sal`, `--sar`, `--sat`, `--sab`). Dentro il palco, che è una tela scalata, vengono moltiplicati per l'inverso della scala (`--inv`): prima valevano meno pixel reali del dovuto. Tabellone, X di uscita, contenuto del gioco, tastiera e pagine dei telefoni restano dentro.
- **Rotazione accidentale**: se durante una partita il telefono finisce in verticale, compare a tutto schermo «Per favore, ruota il dispositivo in orizzontale». Sotto non viene smontato né ridimensionato niente: **punteggi, conto alla rovescia e testo già scritto restano dove sono**, e rigirando il telefono si riprende dallo stesso punto. Il tempo continua a scorrere: la rotazione non è una pausa.
- Verifica in `tools/e2e.mjs` con un telefono touch 844×390 e inset simulati: posizione di tabellone, uscita e tasti; testo e timer dopo la rotazione; durata del tempo extra.

- **iPhone installato (v27)**: con l'app aggiunta alla schermata Home (`display-mode: standalone`/`fullscreen`) iOS può dare una finestra più bassa dello schermo dell'altezza della barra della Home (all'avvio, dopo la tastiera del sistema): restava una fascia scura in basso. Lì il palco è alto `100lvh` (meno la tastiera di gioco), così il fondo arriva fino al bordo. Le barre delle pagine (`.page-bar`, `.page-cta`) sono opache: il contenuto non traspare più sotto.

### 12.7 App installabile (v8)

- `vite-plugin-pwa` genera il manifest e il service worker. Aggiunta alla schermata Home, TRIVELA si apre **a tutto schermo** (`display: "fullscreen"`, con `standalone` come ripiego), senza barra degli indirizzi né gesti del browser. Orientamento libero: lo Schermo si usa in orizzontale, Regia e pulsantiere in verticale.
- Icone PNG 192/512, una «maskable» per Android e una per iOS (`tools/icons.mjs` le ricava, solo ritagliando e ridimensionando, dal logo ufficiale `brand/MANITA_01_duello_quiz.png`, §0.15; le icone da 512 non vanno nella precache); meta tag per iOS (`apple-mobile-web-app-capable`, barra di stato traslucida).
- **Aggiornamenti (v21)**: il service worker scarica da solo i file nuovi, ma una pagina già aperta (soprattutto l'app aggiunta alla Home su iPhone o installata da Chrome su Android, che restano aperte a lungo) continua a usare il codice vecchio. Ogni build ha un identificativo, scritto nell'app e in `version.json` (mai in cache); l'app lo confronta all'avvio, ogni 15 minuti e quando torna in primo piano (`runtime/update.ts`). Se online c'è una versione più nuova, o il service worker ne ha installata una, compare in alto la barra **«NUOVA VERSIONE · AGGIORNA ▶»**: il tocco attiva il nuovo service worker e ricarica. Niente si ricarica da solo; durante una partita (o sulla pulsantiera) chiede prima conferma. Si può chiudere («più tardi»).
- Il service worker mette in cache l'app; i pacchetti delle domande restano a richiesta (§0.4) e vengono conservati solo dopo essere stati usati (rete prima, cache senza rete). I telefoni continuano a non scaricarli.
- (v14) Le bandiere di *Le Bandiere* (`flags/`) non entrano nella precache: si scaricano quando il gioco è sorteggiato e restano in cache (`trivela-flags`, prima la cache).
- Niente pull-to-refresh, rimbalzo, zoom al doppio tocco né menu del tocco lungo (`overscroll-behavior: none`, `touch-action: manipulation`).
- Su Android il menu mostra «▼ INSTALLA L'APP» quando il browser lo permette; le Impostazioni spiegano come aggiungerla alla Home su iPhone (Condividi → Aggiungi alla schermata Home) e su Android.
- Dal browser di un telefono, senza installare, il primo tocco su «PREMI START» chiede lo schermo intero (non su iPhone, dove il browser non lo consente: lì serve l'installazione).

### 12.8 Consenso dei due telefoni (v8)

- Con **le pulsantiere di entrambe le squadre e nessuna Regia**, i pulsanti che fanno avanzare il gioco sono **voti** (v21: il voto è **della squadra**, basta il tocco di uno dei due compagni): SI PARTE, VIA, AVANTI e **PROSSIMO INDIZIO** (timer spento, o dopo l'errore dell'avversario). Il gioco avanza solo quando hanno premuto tutti i giocatori che hanno voce:
  - per AVANTI e simili, i due telefoni collegati;
  - per un indizio, solo chi è ancora in gioco su quel profilo (chi ha sbagliato è fuori e non blocca l'altro).
- Il telefono che ha premuto mostra **«1/2 · IN ATTESA DELL'AVVERSARIO…»** con il pulsante disattivato; l'altro vede «PROSSIMO INDIZIO ▶ · 1/2». Lo Schermo mostra **«AVANTI DAI TELEFONI»** (o «PROSSIMO INDIZIO DAI TELEFONI») con una **spunta verde** per chi ha premuto, e in questa modalità non ha un suo pulsante AVANTI.
- I voti valgono per un solo momento del gioco: se il gioco va avanti da solo (una prenotazione, una risposta, il tempo) quelli a metà vengono annullati. Se un telefono si scollega, il suo voto non serve più. Il comando parte dallo Schermo, che è l'autorità (§12.1): non c'è nessun server.
- Con la Regia decide il conduttore, come prima; sullo schermo singolo i giocatori sono davanti allo stesso dispositivo.
- Nel codice: `RoomCore.vote`, `Votes` nel messaggio `view`; test in `roomCore.test.ts` ed e2e.

### 12.9 Tocco, aree e vibrazioni sul telefono (v8)

- **Aree di tocco da almeno 48×48 pixel reali**. Dentro il palco, che sul telefono è rimpicciolito, le misure si moltiplicano per `--inv` (l'inverso della scala): la X di uscita, i pulsanti piccoli, i suggerimenti. Fuori: la X della Regia, «▲ TABELLONE», i selettori della Home. I tasti della tastiera di gioco hanno un'area invisibile che copre metà dello spazio tra un tasto e l'altro: nessuna zona morta.
- **Vibrazioni** (dove il browser le supporta: Android sì, iPhone no), disattivabili dalle Impostazioni:
  1. **mi prenoto**: un colpo da 50 ms;
  2. **l'avversario si prenota prima di me**: due colpi brevi (30, 50, 30);
  3. **scade il tempo e partono i 10 secondi extra** (§3.8), sul telefono di chi sta scrivendo o sul dispositivo dello schermo singolo: due colpi lunghi (120, 60, 120);
  4. **(v10) esito del nome scritto**, mentre la tastiera è aperta: giusto un colpo breve (25 ms), sbagliato tre colpi (70, 40, 70, 40, 70).

### 12.10 Il telefono come un'app (v16)

Il sito deve comportarsi come un'app di iOS e Android del 2026, non come una pagina web.

- **Tasto «indietro» del sistema** (tasto e gesto di Android, scorrimento dal bordo su iPhone nell'app installata, pulsante del browser): ogni schermata aperta aggiunge una voce alla cronologia del browser, così «indietro» torna alla schermata precedente invece di uscire dall'app (`runtime/nav.ts`). Sotto-schermate e fogli (VS, risultato e premiazione del torneo, fogli delle regole) si chiudono con «indietro». **In partita** «indietro» non esce mai: apre la conferma di uscita (§3.7) e si resta dove si è. Tornare al menu toglie tutte le voci in una volta.
- **Menu in verticale**: avvio e menu si usano anche con il telefono in verticale (palco di 560 di larghezza, niente avviso «ruota»); le partite restano in orizzontale (§12.4). In partita, dove il browser lo permette (Android, a schermo intero o installata) l'orientamento si **blocca in orizzontale**.
- **Barre fisse**: le pagine hanno una barra in alto con il titolo e il pulsante indietro, e l'**azione principale** (GIOCA, CREA IL TORNEO, INIZIA) in una barra in basso, nella zona del pollice, sopra l'area sicura.
- **Fogli dal basso**: su telefono le conferme e i menu secondari salgono dal basso come i fogli di sistema.
- **Condividi**: i link delle stanze si inviano con il foglio di condivisione del sistema (Web Share API); dove non c'è, si copiano negli appunti («LINK COPIATO»).
- **Campi**: tastiera adatta a ogni campo (codice stanza in maiuscolo, senza correzione automatica; invio = «vai» o «avanti»).
- **Transizioni**: il cambio di schermata usa le View Transitions del browser (dissolvenza breve), spente con `prefers-reduced-motion`.

### 12.11 Partite anche in verticale (v20)

Richiesta dell'utente: il gioco deve essere comodo sul telefono in ogni verso, come un'app di oggi, con lo stesso stile.
- **Verticale**: le partite non mostrano più l'avviso «ruota il dispositivo». Il palco diventa una tela larga 720 unità e alta quanto lo schermo (`Stage portrait="match"`, classe `.stage.portrait-match`); i menu restano a 560 (§12.10). Il blocco dell'orientamento in orizzontale durante la partita è tolto.
- **Impaginazione verticale** (solo CSS, stessi giochi e stesse regole): barra dei punteggi su due righe (i due giocatori sopra, il gioco e le tacche sotto); i due pulsantoni di prenotazione dei giochi a indizi affiancati in basso, sotto i pollici; Formazione, Maglia e Bandiere con il campo (o la maglia) sopra e le risposte sotto; Testa a Testa con le due carte una sopra l'altra; Indovina lo Stemma con lo stemma sopra e le quattro risposte sotto; le quattro risposte del Tiro Secco in colonna; L'Incrocio con caselle alte.
- **Tastiera di gioco**: in verticale c'è spazio, la tastiera si aggancia sotto il campo (in orizzontale lo copre, con la sua striscia). Girando il telefono a metà risposta non si perde niente: punteggi, tempo e testo scritto restano.
- **Orizzontale**: sul telefono la scala minima passa da 0,60 a 0,66 (tela di circa 1280×590 invece di 1400×650): testi e pulsanti più grandi, impaginazione compatta di `.stage.short`.
- Controlli: `tools/shots.mjs` ha il formato `portrait` (393×852) accanto a PC, tablet e telefono in orizzontale; l'e2e gira il telefono in verticale a metà risposta e verifica che la partita continui con tastiera e testo.
- **v22, dopo una prova su iPhone 14 Pro**:
  - **Pulsantiera** come una partita in verticale: il tabellone del telefono di turno è una tela larga 720 unità (prima 520, e L'Incrocio usciva tagliato) con le stesse regole di `.stage.portrait-match` (`:is(.stage.portrait-match, .pad-canvas)`); i caratteri e i pulsanti tornano alla misura del palco (le misure compatte delle pagine li rendevano minuscoli).
  - **Liste a quadratini** (`Dots`, `CompactCtx`): in verticale e sulle pulsantiere le dieci posizioni di La Decina, Dal Dischetto e L'Asta sono quadratini (5 per riga) con il numero, il valore dove è noto, e il **colore di chi ha indovinato**; **tenendo premuto** un quadratino il nome compare sotto. Alla rivelazione torna l'elenco completo, in una colonna di righe basse.
  - **Barra dei punteggi**: una riga per giocatore, riquadri del punteggio ad altezza fissa (su iPhone diventavano alti e vuoti), nome su una riga.
  - **Barra del turno** su due righe: chi gioca sopra, vite, tiri e contatori sotto (i tiri di Dal Dischetto uscivano dallo schermo).
  - Screenshot: `tools/shots.mjs` simula le aree sicure di un iPhone con Dynamic Island in `portrait`; `tools/pads.mjs` apre una stanza per gioco con due iPhone e fotografa la pulsantiera di turno, anche con la tastiera aperta.
- **v27, seconda prova su iPhone 14 Pro**:
  - **Testi più grandi**: la tela delle partite in verticale è larga **640 unità** (era 720): tutto è circa il 12% più grande. Su un telefono largo 393 px una domanda è sui 22–24 px reali.
  - **Mai sotto il 90%**: in verticale `Fit` non rimpicciolisce il tabellone sotto `PORTRAIT_MIN_FIT` (0,9). Se non sta, **scorre** in verticale (`.fit.scroll`): con la tastiera aperta Formazione, Mercato e Decina scendevano a 5–7 px reali. Il campo di risposta si porta da solo sopra i tasti.
  - **Barra dei punteggi**: le due carte si dividono la riga a metà e il pulsante di uscita scende nella seconda riga, così i nomi si leggono interi. L'etichetta è corta (`data-short`: «★ TOCCA», «SEI TU», niente per chi aspetta) e il lato che aspetta è meno spento (60%).
  - Testi secondari più grandi: barra del turno, tiri, nomi sul campo di Formazione, scheda della partita.
  - Controllo: `tools/shots.mjs` ha il formato `iphone` (393×852 a densità 2, touch): scrive le risposte con la tastiera di gioco e fotografa ogni gioco anche con la tastiera aperta (`iphone-<gioco>-kb.png`). Non è nel giro predefinito: `VP=iphone node tools/shots.mjs`.
- **v28, nessun testo a capo e spazio usato su ogni telefono**:
  - **`FitLine`** (`components/ui.tsx`): un testo su una riga che si rimpicciolisce fino al 60% (o al minimo dato), poi passa al testo corto (`short`), e solo per ultimo finisce con i puntini (`data-fit` = ok, scaled, short, cut). Etichette, intestazioni, didascalie e pulsanti lunghi lo usano invece di andare a capo: titoli dei giochi nella scheda introduttiva, nome della figurina, valori della Figurina, sottotitoli del Profilo. Domande e note possono andare a capo solo tra una parola e l'altra: la sillabazione automatica è spenta (`hyphens: manual`) e l'anno del Giramondo non si spezza mai.
  - `Fit` scrive l'altezza disponibile (`--fit-h`) per i giochi che vogliono allungare l'elemento principale.
  - **Controllo automatico**: `tools/shots.mjs` scrive `audit.txt` con i `FitLine` tagliati, le parole spezzate su due righe e le etichette, i titoli e i pulsanti su più righe. Formati di telefono in verticale (`VP=phones`): iPhone SE 375×667, iPhone 14 Pro 393×852, Pro Max 430×932 (con aree sicure), Android 360×740 e 412×915. Con la tastiera del telefono ogni gioco a risposta scritta è fotografato chiuso (`-closed`) e mentre si scrive (`-kb`).
  - Schermata finale in verticale: i due pulsanti uno sopra l'altro, su una riga ciascuno.
- **v27, rifinitura prima del rilascio**:
  - **Punti volanti una volta sola**: il «+3» verde compariva qualche secondo dopo la fine di un gioco, sopra la schermata del risultato che mostra già i punti, e sembrava che li desse due volte. Ora i punti volanti (e scosse, esito sulla tastiera) partono una sola volta per gruppo di eventi (`useEventBatch` in `LocalMatch.tsx`: una vista ripetuta dal relay o dalla stanza non li fa ripartire) e solo mentre il gioco è in corso: quando il gioco finisce spariscono subito. Alla schermata finale i punti «atterrano» con un'animazione breve (`score-land`, spenta con «riduci movimento»).
  - **Modelli voxel più solidi** (§14.2): occlusione ambientale per faccia (gli angoli interni sono più scuri), luce dal cielo, un contorno scuro sottile intorno alla sagoma e un leggero galleggiamento con l'ombra che si stringe quando il modello sale (coppe e trofei; fermo con «riduci movimento»). Restano canvas piccolo `pixelated` a 30 fps al massimo.
  - In verticale i pulsanti affiancati vanno a capo tra le parole, mai dentro una parola («RIVIN-CITA»).

---

### 12.12 Telefoni a squadre (v21)

- La pulsantiera mostra la squadra in cui il telefono è seduto (dalla vista dello Schermo, non dal link). Un telefono che non ha scelto la squadra, a partita iniziata, guarda lo Schermo.
- Nei giochi a prenotazione la casella per rispondere compare solo sul telefono di chi ha prenotato; il compagno vede il pulsantone spento.
- A fine partita il telefono con un account aggiorna le proprie statistiche (§0.11) e mostra i trofei appena sbloccati.

### 12.13 Sfida a distanza (v23)

Richiesta dell'utente: ognuno sul proprio dispositivo (telefono, tablet o PC), ognuno con il proprio account, **1 contro 1, 1 contro 2 o 2 contro 2, senza uno Schermo in più**.
- **Chi crea la sfida** (Home, «SFIDA A DISTANZA», o STANZE): il suo dispositivo apre la stanza come uno Schermo che nessuno guarda (`useHostedRoom(…, { remote: true })`, `Roster.remote`) e **gioca anche lui**, attraverso il relay come tutti gli altri (`useRoom`): stessa vista, stesso orologio, stesso pulsante. Nella sala d'attesa: codice, QR e **INVITA · MANDA IL LINK**, la propria squadra, le due squadre (al massimo 2 per lato), formato, giochi, anno e campionati; INIZIA LA SFIDA quando c'è almeno uno per lato.
- **Chi entra**: dal link o da STANZE, «ENTRA CON IL CODICE»; sceglie la squadra come nella sala d'attesa dei telefoni (§12.12).
- **In partita** ogni dispositivo mostra **tutto il tabellone** come lo Schermo (`RemotePlayer`, `MatchShell`), con i comandi solo del proprio lato (`PlayMode.side`): nei giochi a turni si risponde quando tocca alla propria squadra; nei giochi a prenotazione il proprio pulsante (anche con la barra spaziatrice) e l'altro solo come stato, e risponde solo chi ha prenotato (`PlayMode.answerer`, §3.10). «TOCCA A TE» compare solo sui dispositivi del lato di turno, gli altri leggono «DI TURNO».
- SI PARTE, VIA e AVANTI si decidono **insieme** (consenso, §12.8): chi ha premuto vede «ASPETTO L'AVVERSARIO…». Ogni giocatore può terminare la sfida per tutti, dopo la conferma: si torna alla sala d'attesa.
- Ogni dispositivo fa i suoni della partita (si sblocca al primo tocco), vibra quando tocca a lui e scrive le statistiche del **proprio** account a fine partita (§0.11).
- **Soluzioni** (invariante 5): nessun dispositivo le vede prima della rivelazione, tutti ricevono la vista pubblica. I dispositivi che entrano non scaricano pacchetti (invariante 12). Il dispositivo che ha creato la sfida tiene in memoria i pacchetti come qualunque Schermo (fa da arbitro), ma la sua interfaccia mostra solo la vista pubblica.
- Serve internet su ogni dispositivo (relay pubblici, §12): nessun server nostro.
- Test: e2e con tre dispositivi (PC che crea la sfida, due telefoni sulla stessa squadra, 1 contro 2): tabellone ovunque, nessuna risposta giusta prima della rivelazione, nessun pacchetto sui telefoni, solo chi è di turno risponde, consenso per proseguire, fine partita da un dispositivo.

## 13. Audio

- **Sblocco**: la schermata "PREMI START" è il gesto che sblocca l'`AudioContext`. Su iOS l'Audio Session API è impostata su **«ambient»**, il tipo dei giochi (v22): con «playback» iPhone trattava TRIVELA come un lettore musicale e la Dynamic Island si allargava con l'indicatore di riproduzione. Con la musica spenta l'`AudioContext` si **sospende** un attimo dopo l'ultimo effetto e si riprende al successivo. L'interruttore silenzioso di iPhone ora zittisce il gioco, come ogni gioco.
- **Musica ambient**: un loop lento e morbido, sintetizzato con la Web Audio API, di otto battute (Am9 – Fmaj7 – Cmaj7 – G6, due battute ciascuno) a **66 BPM**. Solo onde **sine e triangle** (mai square o sawtooth), attacchi e rilasci lunghi, un filtro passa-basso a 1500 Hz sul canale musica, nessun rumore: un tappeto sonoro, non un motivetto. Tre livelli appena percettibili: timer attivo ⇒ 72 BPM e un battito lieve; ultimo gioco ⇒ 78 BPM e un'eco più acuta. Volume predefinito basso (0.3, mix massimo 0.24).
- **Effetti sintetizzati** (procedurali, stile sfxr): bip menu, comparsa indizio, pulsante, risposta esatta, risposta errata, tic del timer (accelera negli ultimi 5 s), sirena tempo scaduto, slot machine del sorteggio.
- **Tromba triste**: 4 note cromatiche discendenti sintetizzate (dente di sega + filtro "wah", vibrato sull'ultima).
- **Campioni** (registrati in proprio o CC0, passati in bitcrusher): "GOOOL!", rete che si gonfia, palo/traversa, fischi dello stadio.
- Mix: ducking della musica sugli effetti; volumi separati musica/effetti + muto, salvati in `localStorage`; pausa con scheda in background.
- In Modalità A e B3 suona **solo lo Schermo**; Regia e Controller usano solo la vibrazione: su di loro l'audio è **spento e sospeso** (`audio.silence`), anche se il telefono era passato da «PREMI START».

---

## 14. Estetica e UI

- Arcade anni '80: pixel art, colori neon su fondo scuro, scanline opzionali (disattivabili).
- Font pixel con licenza OFL (es. "Press Start 2P" per titoli/punteggi, "VT323" per testi lunghi).
- Token colore come variabili CSS: fondo, testo, neon P1, neon P2, accento, successo, errore, avviso. Dalla v30 derivano dalla palette del logo MANITA (`--brand-*`, §0.15).
- `image-rendering: pixelated` per gli sprite; animazioni a scatti (`steps()`).
- Accessibilità: contrasto AA sui testi, `prefers-reduced-motion` (niente flash e scanline), dimensioni minime dei target touch 48 px.
- Box **Copione**: riquadro "terminale" che scrive il testo carattere per carattere (salto immediato al tocco).

### 14.1 «Juiciness» e fluidità (v6, v6.1)

Effetti aggiunti senza toccare le animazioni esistenti; tutti spenti con `prefers-reduced-motion`:

- **Scossa dello schermo** a ogni risposta sbagliata (oltre al rosso di §3.6).
- **Punti volanti**: un «+2» / «+3» in pixel verde (con una scintilla a forma di moneta sul punteggio) sale dal giocatore che segna.
- **Wipe a scacchiera** a pixel tra un gioco e il successivo e verso i risultati.
- **Scanline CRT** leggere (statiche) e elementi di sfondo che scorrono piano (nuvole, stelle, un pallone).

**Fluidità a 60 fps (v6.1)**: le animazioni di movimento (comparsa, scossa, wipe, punti volanti, lucido dei pulsanti) usano solo `transform` e `opacity`, con curve morbide (`cubic-bezier`); lo stile a scatti (`steps()`) resta solo per il lampeggio, le stelle, il cursore e simili. Niente animazioni di `clip-path`, `left/top`, `box-shadow`, né `mix-blend-mode` a schermo intero: i fasci di luce dei riflettori sono immagini già disegnate ruotate con `transform`. Misura: con `requestAnimationFrame` in Chromium senza GPU la schermata di gioco passa da 30 a 60 fps (mediana 16,7 ms, nessun frame sopra i 20 ms).

**Barra superiore (v6.1)**: la barra del tabellone sta sopra il contenuto (`z-index`), ha sfondo pieno e `overflow: hidden`; i nomi lunghi vanno a capo su due righe; il «+N» che sale è disegnato solo dai punti volanti nell'arena. Corretto un bug per cui i riquadri del punteggio si duplicavano nella barra: due chiavi React uguali (due `Date.now()` nello stesso millisecondo) facevano restare vecchi riquadri. Ora le chiavi vengono da un contatore.

### 14.2 Tocchi 3D voxel (v8)

- Pochi elementi in **3D voxel** (cubi a vista, come la pixel art 3D) che non snaturano il 2D: nessuna libreria 3D (Three.js avrebbe pesato più dell'app intera).
  - **Pulsantone dei telefoni**: un blocco a gradini visto dall'alto in prospettiva (CSS 3D: sette strati sovrapposti con il bordo a pixel). Premendolo, la cima e gli strati **scendono lungo l'asse Z**; solo `transform`, 70 ms.
  - **Pallone delle attese** (caricamento, telefoni in attesa della partita o della stanza, Regia, sala d'attesa che si collega): sfera voxel bianca con le pezze nere, che ruota piano.
  - **Coppa del vincitore**: trofeo d'oro voxel con base di legno e due manici, che ruota sotto una **luce che gira** (riflessi che scorrono sull'oro) con un alone che pulsa. In caso di pareggio resta la coppa in pixel art.
- Pallone e coppa sono disegnati da un piccolo motore su canvas (`components/voxel.ts`): solo le facce che toccano il vuoto e girate verso chi guarda, colorate per faccia (luce diffusa più riflesso sull'oro), dalla più lontana alla più vicina. La tela è piccola (52 e 96 pixel) e la pagina la ingrandisce con `image-rendering: pixelated`: i pixel restano netti. Al massimo 30 fotogrammi al secondo; con «riduci animazioni» un solo fotogramma fermo.
- Anteprima: `?voxel` nell'indirizzo mostra coppa e pallone (serve ai controlli visivi).

### 14.3 Figurine dei giocatori (v16)

- Componente originale `PlayerCard` (`apps/web/src/components/PlayerCard.tsx`), ispirato alle figurine ma disegnato in pixel art: cornice spessa a pixel, angoli quadrati, foto ridotta a 60×80 pixel e mostrata `pixelated` su una scacchiera scura, nessuna scansione o grafica di terzi.
- **Campi**, tutti dai dati: foto con licenza (§0.8), nome, bandiera (SVG di `flag-icons`) e nazionalità, squadra, ruolo, competizione e stagione, **presenze, gol, assist** di quella stagione. La stagione è la **migliore stagione di campionato** del giocatore nel dataset (più gol + assist, almeno 10 presenze con una sola squadra, stagione con le righe di presenza complete). Nessun «overall» o voto inventato. Sotto, l'attribuzione della foto.
- **Tre stili**, solo estetici e da criteri oggettivi:
  - **Leggendaria**: almeno 100 gol o 400 presenze nelle competizioni principali del dataset (campionati top, Champions, Mondiali, Europei); cornice magenta con un riflesso che scorre (solo `transform`);
  - **Speciale**: la stagione della figurina è memorabile, con la stessa regola di «Di chi è questa stagione?» (§4.1); cornice oro;
  - **Classica**: tutte le altre; cornice argento.
- **Dove compare**: **solo in Indovina la Figurina** (§4.16), coperta durante il gioco e intera alla rivelazione. Non compare nelle rivelazioni degli altri giochi né a fine partita (decisione dell'utente, v16). Nessuna collezione, moneta, scambio o mercato.
- **Dati**: `data/trivela_data/gen_cards.py` calcola la figurina; `gen_figurina.py` la mette dentro le domande del gioco (`apps/web/public/data/games/figurina.json`), che si scaricano come ogni altro pacchetto: solo lo Schermo, solo se il gioco è sorteggiato.

---

### 14.4 Avatar e trofei (v21)

- **Avatar in pixel art 16×16 a strati** (`components/avatar.ts`, `Avatar.tsx`): pelle (6), forma del viso (3), occhi (5), capelli (12 tagli × 8 colori), barba (5), maglia (7 motivi × 2 colori su 10), numero, un accessorio per la **testa** (berretto, cuffia, fascia, occhiali, viso dipinto a tre bande) e uno per il **corpo** (fascia da capitano, guantoni, sciarpa, fischietto). Otto avatar **a tema**, figure generiche senza nessun calciatore vero (Il Bomber, Il Regista, Il Portiere, Il Mister, L'Ultrà, Il Veterano, Il Fantasista, Estate Mondiale) e un **dado**. Un avatar viaggia come codice corto (`encode`/`decode`, che corregge ogni valore); chi non sceglie ha l'avatar che gli dà il nome (`fromName`).
- **Busto voxel**: lo stesso disegno estruso in cubetti (il naso sporge, il mantello sta dietro), con il motore di §14.2; ondeggia invece di girare. Compare nell'editor, in Home, nel profilo e sul podio del vincitore accanto alla coppa. Il busto, a differenza di pallone e coppa, si disegna alla grandezza a cui compare (`res="auto"`: misura sullo schermo × pixel del dispositivo, al massimo 720): ingrandire una tela da 88 pixel lo rendeva sfocato su PC e tablet.
- **Dove compare**: barra dei punteggi (con le **espressioni** dagli eventi: sorriso a una risposta giusta, grinta a un gol o a un tris, smorfia a un errore, sudore al tempo scaduto), moneta del sorteggio, fine di ogni gioco, podio, tessere dell'Incrocio, sala d'attesa e pulsantiere. La **cornice è sempre nel colore del lato** (ciano o magenta): due avatar con la stessa maglia restano distinguibili.
- **Editor «Lo Spogliatoio»** (`screens/AvatarEditor.tsx`): un componente, quattro impaginazioni. Telefono in verticale: busto in alto, categorie a chip che scorrono, griglia di riquadri da 48 px, SALVA in basso; si scorre sul busto per cambiare avatar a tema. Telefono in orizzontale: busto a sinistra. Tablet e PC: busto, colonna delle categorie e griglia affiancati, con i tasti ←/→ (pezzo), ↑/↓ (categoria) e D (dado).
- **Sei trofei personali** da sbloccare giocando (decisione dell'utente), dalla v24 **solo con le partite da solo**: Corona (vinci un torneo: il campione è l'account del dispositivo del torneo, con lo stesso nome), Fascia d'oro (vinci 10 partite), Scarpa d'oro (50 risposte giuste), Guanti d'oro (un tris all'Incrocio), Aureola (gioca tutti e 13 i giochi), Mantello (vinci una Sfida Rapida senza errori). Ognuno sblocca un accessorio d'oro; quelli bloccati si vedono col lucchetto e il traguardo. Un avviso «TROFEO SBLOCCATO» sale dall'alto. **Nessuna moneta, livello, negozio o collezione.**
- **Trofei in 3D (v24)**: ogni trofeo ha un modello voxel tutto suo (`components/trophyModels.ts`), grande e ben visibile nel profilo e nell'avviso: quelli vinti girano sotto una luce che si muove, quelli da vincere sono sagome grigie con il traguardo.
- **Trofei di squadra (v24)**, decisione dell'utente: sei, di ogni coppia di account, solo giocando in due. Prima stella (la prima vittoria insieme), Tripletta (tre vittorie di fila), Cappotto (vinci ogni gioco di una partita), Rimonta (vinci una partita in cui eravate sotto alla fine di un gioco), Porta d'oro (un tris all'Incrocio), Veterani (dieci partite insieme). Avviso «TROFEO DI SQUADRA» con il nome della squadra.

### 14.5 La Home (v21)

- **Telefono in verticale**, impostazione da gioco mobile con lo stesso cielo pixel: in alto il chip dell'account (mini avatar, nome, trofei) e l'ingranaggio; il record; al centro il **busto su un cerchio di centrocampo**: **toccandolo fa un'animazione buffa** a caso (salto con giravolta, palleggi, capriola, inciampo, scossa, saluto) con un fumetto e una vibrazione leggera; sotto il chip della modalità (apre un foglio dal basso con le sei modalità, timer e filtro anno) e il pulsantone **GIOCA**; in basso cinque schede: PROFILO, SPOGLIATOIO, GIOCA, STANZE, ALTRO.
- **Telefono in orizzontale, tablet e PC**: a sinistra una barra con il marchio, il chip dell'account, le schede e (su tablet e PC) quante domande ci sono e la data dei dati; al centro il busto grande con le statistiche sotto, o per l'ospite «CREA IL TUO ACCOUNT»; a destra «MODALITÀ» con timer e filtro anno, le sei modalità in elenco con la loro descrizione e GIOCA. Il telefono in orizzontale (e una finestra bassa sul PC, `.stage.short`) ha lo stesso impianto un po' più piccolo. Niente scorrimento.
- **Novità (v21)**: la prima volta che si apre la nuova Home compare una scheda «TRIVELA SI RINNOVA» con quattro punti brevi (il tuo account, il tuo avatar, squadre, 6 trofei) e due pulsanti: CREA IL TUO ACCOUNT (o «CAPITO, SI GIOCA» per chi ha già fatto l'accesso) e «DOPO · GIOCA DA OSPITE». Una volta sola per dispositivo (`trivela.news`); «indietro» la chiude.
- Le modalità: Partita classica, Squadre, Sfida rapida, Schermo + telefoni, Allenamento, Torneo (con «IN CORSO» se ce n'è uno). Le pagine nuove: Accedi (tessera con nome e password, «gioca come ospite»), Il mio profilo (record, trofei, giochi con la percentuale di risposte giuste, rivalità, definizione di ogni numero e data di aggiornamento), Impostazioni (timer, filtro anno, audio).

### 14.6 Fluidità (v21)

- **«Riduci movimento»** si legge sempre (anche se cambia ad app aperta): niente sipario tra le schermate (prima restava sopra la partita), coriandoli, «+N» volanti né macchina da scrivere; scanline spente.
- Il sipario tra le schermate è di dodici colonne (prima 144 quadretti) e si toglie da solo a fine animazione.
- Niente filtri ricalcolati a ogni fotogramma: l'ombra dei modelli voxel è disegnata nel canvas, quella della porta dell'Incrocio è statica; i canvas voxel si fermano fuori dallo schermo. Bagliori e lampi sono strati che cambiano solo l'opacità; i pulsanti AVANTI brillano senza muoversi sotto il dito.
- Durante la partita il cielo sta fermo; la barra del tempo scorre continua (un'animazione CSS invece di dieci scatti al secondo); `Fit` misura al più una volta per fotogramma e cambia scala con una transizione.
- Token di design in `:root` (spaziature, tipografia, bordi, superfici, curve) usati dalle schermate nuove (`v21.css`).

## 15. Stack e struttura del repository

| Strato | Scelta |
|---|---|
| Linguaggi | TypeScript (app, motore, stanze); Python 3.12 (dati e generatori) |
| App | React + Vite, app installabile (`vite-plugin-pwa`, §12.7) pubblicata su GitHub Pages |
| Motore | `packages/engine`: TypeScript puro e deterministico (RNG con seme) |
| Più dispositivi | Nessun server nostro: lo Schermo ospita la stanza, messaggi cifrati via relay MQTT pubblici (§12) |
| Dati | DuckDB sul dataset Transfermarkt; pacchetti JSON statici, uno per gioco, scaricati a richiesta |
| Audio | Web Audio API, tutto sintetizzato |

```
trivela/
├─ apps/web/               # PWA: schermo singolo, Schermo/Regia/pulsantiere, torneo
│  ├─ src/components/      # palco adattivo, tabellone, sprite, campi di testo
│  ├─ src/games/           # viste dei 9 giochi
│  ├─ src/runtime/         # caricamento pacchetti, stanza (roomCore), trasporto MQTT
│  ├─ src/screens/         # nuova sfida, partita, sala d'attesa, telefoni, torneo
│  └─ public/data/         # manifest, indice dei nomi, un pacchetto per gioco (versionati)
├─ packages/
│  ├─ protocol/            # tipi condivisi
│  ├─ engine/              # 9 giochi, sorteggio, torneo
│  ├─ matcher/             # normalizzazione, accettazione, correttore a zero informazione
│  └─ audio/               # musica ed effetti sintetizzati
├─ data/
│  ├─ trivela_data/        # tm_core (strato dei fatti), gen_lists, gen_matches, gen_players, gen_quiz, managers, postprocess, generate, sync
│  │  └─ platform/         # piattaforma dati v29 (§0.14): registro, adattatori, bronze/silver/gold, qualità, parità, release
│  ├─ baseline/            # baseline di dati e pacchetti (v29)
│  ├─ static/managers.json # date di nascita degli allenatori (Wikidata)
│  └─ tests/               # invarianti dei pacchetti (≥ 1000 domande per gioco, ecc.)
└─ tools/                  # e2e.mjs (stanze con relay locale), shots.mjs (controllo visivo)
```

---

## 16. Qualità e test

- **Motore**: test unitari per ogni gioco (punteggi, chiusure, turni, casi limite), test del sorteggio con seme, test del torneo (classifica, spareggi, media).
- **Matcher**: suite di nomi difficili (Szczęsny, Çalhanoğlu, Kvaratskhelia, Bjelanović…), cognomi ambigui, **test di proprietà "zero informazione"** dell'aiuto ortografico.
- **Realtime**: test e2e Playwright con 3–4 contesti (Schermo, Regia, P1, P2): abbinamento, rientro, arbitraggio del pulsante, **nessuna soluzione nella vista Schermo prima della rivelazione** (ispezione dei messaggi).
- **Dati**: test sui generatori (ogni istanza usa solo campi `concordant`), report di copertura per anno e per competizione, validatore dell'archivio redazionale.
- **UI**: screenshot di riferimento per Prima Pagina e schermate principali; overlay di orientamento.
- **Generazione riproducibile** (v18): lo stesso dataset dà sempre gli stessi pacchetti, byte per byte (DuckDB a un thread, seme fisso per l'ordine degli insiemi in Python, ID delle catene di Testa a Testa legati ai giocatori della catena). Serve alla cronologia delle domande viste: un ID indica sempre la stessa domanda. Il passaggio alla v18 ha cambiato una volta sola il contenuto di 681 domande su 21.744 (quasi sempre le opzioni sbagliate della stessa domanda).
- **Piattaforma dati** (v29, §0.14): gold identico al bronze, pacchetti identici alla baseline o classificati (`identical`, `additive`, `new_information`, `suspect`, `regression`), controlli di qualità con soglie esplicite (`docs/data-quality/validation.md`), test in `data/tests/test_platform.py`.
- **Revisione dell'autore** (v18): `uv run python -m trivela_data.review --game <id>` scrive in `data/review/` un campione di ogni generatore; `--ban <id> --why "…"` mette la domanda nella lista nera `data/static/blacklist.json`, tolta alla generazione successiva (`test_editorial_blacklist_is_applied`). È uno strumento dell'autore: per i giocatori niente pulsanti «contesta» (invariante 3).

---

## 17. Licenze e attribuzioni

- openfootball (v26, §0.12): pubblico dominio (CC0); citato comunque nelle fonti delle domande che lo usano.
- Wikidata: CC0 (date degli allenatori, premi, carriere dei giocatori dalla v26, §0.13; citata nelle fonti di L'Incrocio). Wikipedia: CC BY-SA — salvare solo brevi citazioni + URL; pagina "Crediti" con attribuzioni.
- Stemmi e foto (v16, §0.8): solo file di Wikimedia Commons con licenza CC0, pubblico dominio, CC BY o CC BY-SA; ogni file è elencato con autore, licenza e pagina in `apps/web/public/data/assets-manifest.json` e nella pagina «Fonti dei dati» (sezione «Autori e licenze di stemmi e foto», caricata a richiesta). L'attribuzione compare anche alla rivelazione dello stemma e della figurina. Le versioni trasformate restano sotto la licenza dell'originale.
- StatsBomb Open Data: attribuzione secondo i loro termini; dalla v29 solo in valutazione e mai ripubblicato (§0.14).
- Piattaforma dati (v29): licenze, rischi e cosa si ripubblica nelle release sono in `docs/data-sources/licensing.md`. Transfermarkt non viene ripubblicato: la CC0 dichiarata dall'autore del dataset non è considerata sufficiente.
- Dataset di terzi e API di livello B: usare solo secondo licenza; documentare la licenza di ogni connettore in `data/ingest/<fonte>/LICENSE.md`.
- Font e campioni audio: solo licenze aperte (OFL, CC0) o produzione propria.
- I fatti calcistici non sono oggetto di diritto d'autore, ma le banche dati sì (diritto *sui generis* UE): niente estrazioni sostanziali da fonti che non lo consentono.

---

## 18. Roadmap

> **Nota storica.** La tabella che segue è la roadmap iniziale; lo stato attuale è descritto in §0.6.

| Milestone | Contenuto | Criteri di accettazione |
|---|---|---|
| **M0 — Fondamenta e dati** | Scaffolding monorepo + CI. Schema del grafo su Postgres. Ingestione livello A (Wikidata, Wikipedia, openfootball, StatsBomb) per la Serie A e le coppe europee. Scelta provider livello B. Regola delle due famiglie. Generatori: `mercato`, `dischetto`, `decina`, `giramondo`, `maglia`. | ≥ 1.000 istanze generate con soli campi `concordant`; report di copertura per anno; revisione a campione senza errori. |
| **M1 — Motore + B1** | `packages/engine` con sorteggio e turni; `tiro_secco` da un primo archivio di ~150 domande pubblicate; matcher + aiuto ortografico; doppio pulsante; UI arcade di base; audio di base; filtro anno. | Partita completa giocabile offline su tablet; test "zero informazione" verde. |
| **M2 — Multi-dispositivo + argomento libero** | Stanze su Durable Objects, QR, rientro, orientamento; Modalità A e B3; `formazione`, `prima_pagina`, `cassaforte`; servizio `topic` con espansione nel grafo. | Serata reale PC + Regia + 2 telefoni; argomenti di prova ("La Juve di Conte 2011/12", "Il Mondiale Under-20 del 2005", "L'Udinese degli anni 2000") generano Prima Pagina e Cassaforte. |
| **M3 — Contenuti su scala** | Pipeline redazionale (estrazione con citazioni, validatore, PR); coda di verifica livello C; estrattori archetipi 1/2/3/5; filtro di curiosità; `frame`, `intruso`, `mappamondo`. | ≥ 1.000 aneddoti pubblicati; ogni gioco del pool ha istanze per ANNO ∈ {1990, 2000, 2010}. |
| **M4 — Completamento** | `asta`, `filo_rosso`; Torneo completo; musica dinamica a livelli; rifinitura PWA; calibrazione difficoltà. | Torneo da 8 giocatori in una serata senza interventi tecnici. |

---

## 19. Questioni aperte

1. Nomi definitivi dei giochi (provvisori: Tiro Secco, L'Anomalia Statistica, Il Mercato, La Decina, Dal Dischetto, La Formazione, Il Giramondo, L'Asta, La Maglia) e della testata della Prima Pagina.
2. Provider Postgres e hosting del servizio `topic`.
3. Provider di livello B.
4. Chi compone la redazione/revisione (autore ≠ revisore).
5. Licenza del progetto (privato/proprietario o open source).
6. Telemetria anonima per la calibrazione della difficoltà: sì/no.
7. Eventuale verifica del marchio "TRIVELA" in caso di pubblicazione sugli store.
8. **v25, decisioni chieste all'utente dalla revisione delle domande**:
   - **Pari merito all'ultimo posto di Dal Dischetto**: 91 classifiche hanno più di 12 nomi, fino a 28 («più maglie diverse in Serie A»: 20 giocatori a pari merito per due posti). Proposta: al massimo 6 pari merito ovunque, perdendo però «più espulsi» e «più maglie» nei campionati dove i pari merito sono tanti.
   - **Dataset fermo**: il file Transfermarkt non cambia dal 5 settembre 2026 e arriva al 6 luglio 2026, quindi manca la stagione 2026/27 (la fine del Mondiale 2026 arriva da openfootball dalla v26, §0.12).
   - **Nuove fonti** (v26: l'utente ha deciso di integrare quelle consigliate):
     - Wikidata P54 per le carriere prima del 2012 (CC0, già usata per date e premi): **integrato nella v26** (§0.13), per L'Incrocio (risposte morbide) e Il Giramondo;
     - openfootball (pubblico dominio): **integrato nella v26** (§0.12), per la fine del Mondiale 2026 e il controllo dei risultati;
     - StatsBomb open data (uso non commerciale, con attribuzione);
     - football-data.co.uk (licenza non dichiarata: da scartare).

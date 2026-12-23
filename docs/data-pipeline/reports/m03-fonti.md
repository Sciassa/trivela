# Fonti storiche a livello di partita — audit (23 dicembre 2026, sola lettura)

**Come leggere le prove**
- **[aperta]** = file o pagina letti direttamente (cloni git, Wikipedia).
- **[estratto]** = visto solo negli estratti di WebSearch. L'elenco host dell'ambiente ammette Wikipedia, Wikidata, Commons e pochi altri; `almanaccogiallorosso.it`, `storiadellaroma.it`, `asrtalenti.altervista.org`, `historical-lineups.com` e `rsssf.org` hanno risposto ENOTFOUND. Gli altri siti non sono stati provati. Le citazioni marcate [estratto] vanno riaperte prima di citarle in SPEC.
- **robots.txt: non verificato per nessun sito.** Issue e PR di schochastics: non verificate (API GitHub 403).

## 1. Tabella dei verdetti

### A. Siti

| Fonte | Granularità | Prima stagione con formazioni viste | Termini | Verdetto |
|---|---|---|---|---|
| almanaccogiallorosso.it | Roma, una pagina per partita: XI, marcatori, minuti, arbitro; anche amichevoli e Coppa CONI | **1927/28**: `/1927-1928/Campionato/3Giornata/Roma-Verona.html` (XI con Ballanti…Chini, all. Garbutt) [estratto] | «L'elaborazione ipertestuale è protetta dal diritto d'autore; ad eccezione della condivisione sui Social Network o strumenti affini»; dichiara che parte dei testi viene da internet e invoca il «Fair Use» [estratto, `/spiega.html`] | **solo verifica** (a mano); chiedere permesso |
| calcio-seriea.net | Serie A e B dal 1929/30: dichiara «tabellini con le formazioni e i marcatori di tutte le partite»; alcune partite citano il giornale usato | 1929/30: `/tabellini/1929/30/` (vista la pagina, **non** un XI completo) [estratto] | nessun termine trovato | **solo verifica**; chiedere permesso (copre tutti i club) |
| laziowiki.org | Lazio, una pagina per partita con le formazioni delle **due** squadre | viste 1969/70 e 1970/71 (derby 1/3/1970) [estratto]; inizio reale non verificato | «Contenuti pubblicati su licenza Creative Commons», **variante non indicata**; pagine d'aiuto del 2008 dicono GFDL [estratto] | **non verificata**: l'unico sito di club con una licenza dichiarata. Con NC o ND è esclusa |
| asromaultras.org | Roma, tabellini di singole partite; è il «Referto» citato dalla voce Wikipedia 1982/83 | 1984/85 (Roma–Lazio) [estratto] | non trovati | solo verifica |
| asrtalenti.altervista.org | Roma: risultati, marcatori con minuti, presenze stagionali; XI solo per alcune partite | 1982/83, partita del titolo a Genova [estratto] | non trovati | solo verifica |
| storiadellaroma.it | articoli su singole partite, non un archivio | casi sparsi (1927, 2007/08, 2009/10) [estratto] | «© 2014-2026 Storia della Roma» [estratto] | non usabile come base dati |
| historical-lineups.com | PDF per giornata; Serie A dichiarata 1960/61–1998/99, da «Almanacco Illustrato del Calcio» | 1960/61 dichiarata; la stagione del PDF «Inter–Varese 5-2» non è verificata [estratto] | «© 2025 Historical Lineups»; nessuna licenza | **non usabile** (deriva da un almanacco protetto); solo verifica |
| rsssf.org | Serie A con marcatori nelle stagioni del §1.B; coppe europee dei club italiani con marcatori | nessuna formazione di Serie A trovata | «You are free to copy this document in whole or part provided that proper acknowledgement is given to the authors. All rights reserved.» [aperta, mirror git] | **solo verifica subito**; pubblicabile dopo conferma scritta (non parla di opere derivate né di uso commerciale) |
| worldfootball.net / weltfussball | Serie A e coppe: XI, cambi, marcatori | coppe 1960/61 (Union SG–Roma); Serie A 1975/76 (Napoli–Juventus) [estratto] | §6 delle condizioni, in sintesi: uso «personally and not commercially or for business purposes» [estratto, `/terms/content_terms/`] | **non usabile** |
| 11v11.com | gare e tabellini, soprattutto nazionali | Serie A non verificata | «no copying, redistribution, retransmission, publication or commercial exploitation of downloaded material will be permitted without our express permission»; rivendica il diritto sulla banca dati [estratto] | **non usabile** |
| eu-football.info | solo nazionali europee: XI e marcatori | 1926 (Ungheria–Polonia: scheda esistente) [estratto] | «Copyright © 2008-2025»; nessuna licenza | solo verifica (nazionale, Europei) |
| uefa.com | coppe europee; formazioni antiche non verificate | scheda 1984 citata da Wikipedia; Cluj–Roma 2008 | «You are not allowed to systematically collect, compile, or gather the Content…» in una banca dati; vietati bot e script [estratto] | **non usabile** in automatico; verifica a mano |
| legaseriea.it | scheda partita recente; storico non trovato | — | «It is prohibited to extract and/or use, in whole or in part, content… the use of data mining, robots or similar data-gathering or extraction tools is prohibited» (1/12/2025) [estratto] | **non usabile** |
| asroma.com | articoli e classifiche, non tabellini storici | — | riproduzione vietata senza autorizzazione scritta, salvo uso personale [estratto] | **solo verifica dei totali** |
| figc.it | «Nazionali in cifre»: gare, presenze, tabellini | nazionali; profondità non verificata | non trovati | solo verifica (nazionale) |
| datinumeridelcalcio.it | Serie A dal 1929 | formazioni non verificate | «© 1990-2026 Fabio Lo Cascio … Riproduzione vietata» [estratto] | **non usabile** |
| soccerdata.it | nessuna traccia nelle ricerche | — | — | **non verificata** |

### B. Dataset

| Fonte | Contenuto misurato | Licenza e origine | Verdetto |
|---|---|---|---|
| **Wikipedia in inglese, voci delle finali** [aperta] | 78 finali di Coppa Italia (1922–2026), circa 40 voci di Supercoppa, finali europee; 28 voci di partite ufficiali o quasi della Roma. XI trovati in **tutte le 8 voci aperte** (7 in inglese, 1 in italiano) | CC BY-SA 4.0, come gli Europei già integrati | **pubblicabile** |
| **Wikipedia in italiano, «Statistiche dei giocatori»** [aperta] | presenze e gol per giocatore × competizione × stagione, nelle stesse voci già usate | CC BY-SA 4.0 | **pubblicabile** (aggregati, non partite) |
| RSSSF, mirror `rsssf/tables` @74f5150 [aperta] | vedi sotto | testo RSSSF sopra; il mirror non ha licenza propria | seconda fonte, **solo verifica** |
| openfootball/italy @a2397b0 [aperta] | Serie A 2013/14–2025/26 completa (380 a stagione) + 50 gare del 2026/27. **Solo il 2025/26** ha marcatori e, in `1-seriea-full.txt`, **380 partite con formazioni, cambi e cartellini**. Coppa Italia 2020/21–2024/25, solo risultati | CC0; origine del file «full» non dichiarata | risultati: **pubblicabile**; 2025/26 «full»: ottimo controllo, chiarire l'origine |
| openfootball/champions-league @abfaedd [aperta] | CL 2011/12–2025/26, EL dal 2020/21: **solo risultati**, nessun marcatore nei file attuali. 1955–1973 solo nella cronologia git; i 2 file aperti hanno solo semifinali e finali. `europe-champions-league` è lo stesso repository | CC0 | **pubblicabile** come calendario |
| footballcsv/europe-champions-league [aperta] | Coppa Campioni/CL dal 1955/56 al 2015/16, solo risultati | CC0 dichiarata | utile come universo di partite (origine da chiarire) |
| hudl/open-data @4b73468 [aperta] | Serie A 2015/16 intera (380); 1986/87 **una sola partita**; prima del 2012, 9 gare europee di italiane, nessuna della Roma | accordo d'uso: vietato «edit, distort, distribute, reproduce, sell or in any way provide the data to any external or third party» (1.2.1) e «commercially exploit» (1.2.2) | **non usabile** |
| hugomathien/soccer | 2008–2016, XI ed eventi | crawler dell'autore: partite da `football-data.mx-api.enetscores.com`, attributi da `sofifa.com` [aperta]; ODbL riportata da un mirror [estratto] | **non usabile** (dati di terzi) |
| secareanualin/football-events | 9.074 partite, 2011/12–2016/17 [estratto]; repository GitHub inaccessibile | «webscraping», licenza non trovata | non usabile |
| ewenme/transfers [aperta] | solo trasferimenti | copia dichiarata di Transfermarkt | non usabile |
| 11footy-dataset [aperta] | top 5 e coppe con XI ed eventi; stagioni non verificate | **CC BY-NC 4.0** | non usabile |
| eatpizzanot/soccer-dataset [aperta] | dal 2008, con formazioni | CC BY dichiarata su dati API-Football e football-data.co.uk | non usabile |
| maxtoki2/R343 [aperta] | presenze stagionali Serie A 1929–2023 | copia di Transfermarkt, nessuna licenza | non usabile |
| civado89 (archivio Serie A) [aperta] | XI 1995/96–oggi | 1995–2001 Transfermarkt, poi API ESPN; nessuna licenza | non usabile |
| footballcsv/cache.wfb [aperta] | risultati, per l'Italia solo Serie B | copia di worldfootball | non usabile |
| Kaggle `luisdipotet` 2000–2003 [estratto] | marcatori, assist, cartellini | CC BY-NC-SA, origine ignota | non usabile |
| Zenodo, Figshare, Dataverse, Mendeley, Hugging Face [estratto] | nessun dataset con formazioni italiane prima del 2008 emerso dalle ricerche | — | niente di utile trovato; ricerca non esaustiva |

**RSSSF, marcatori di Serie A misurati nel mirror** (gol di Totti trovati / ufficiali). Conteggio con un lettore grezzo: le differenze possono essere del lettore o della fonte.

| 99/00 | 00/01 | 01/02 | 02/03 | 03/04 | 04/05 | 05/06 | 06/07 | 07/08 | 08/09 | 09/10 | 10/11 | dal 11/12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7/7 | 12/13 | quasi nessun marcatore | 16/14 | da rileggere | 15/12 | da rileggere | 25/26 | 14/14 | 13/13 | 14/14 | 14/15 | marcatori solo parziali |

## 2. Che cosa aiuta le formazioni prima del 2012

**Nessuna fonte aperta copre le formazioni di tutte le partite di un club italiano prima del 2012.** Le strade, in ordine:

1. **Finali su Wikipedia, integrabili subito.** Voci sulla Roma: 16 finali di Coppa Italia (1937–2013), 6 Supercoppe (1991, 2001, 2006, 2007, 2008, 2010), Coppa delle Fiere 1961, Coppa dei Campioni 1984, Coppa UEFA 1991, finali 2022 e 2023. XI verificati: Coppa Italia 1941, 1964, 1980, 1991; Fiere 1961; Coppa Campioni 1984; Supercoppa 2001; UEFA 1991 (it.wiki). Attenzione:
   - nel testo estratto le etichette delle squadre appaiono scambiate: abbinare per allenatore, mai per posizione;
   - le formazioni non hanno una nota propria; le voci citano RSSSF, calcio.com e worldfootball.
2. **Presenze stagionali su it.wiki, integrabili subito.** Danno le presenze totali senza formazioni e fanno da controllo dei marcatori ricostruiti. Esempio 1982/83, Serie A/Coppa/UEFA: Pruzzo 27/5/7 presenze e 12/7/3 gol; Falcão 27/4/8 e 7/1/2. Dichiararle come aggregati. La voce cita anche transfermarkt.it.
3. **LazioWiki**, se la licenza è BY o BY-SA: formazioni di entrambe le squadre in ogni partita della Lazio.
4. **Permessi**: calcio-seriea.net (tutta la Serie A) e almanaccogiallorosso.it (Roma).
5. schochastics **non** ha formazioni italiane: `data/formations` contiene solo la Premier League 2017/18 e 2019/20.

**Universo delle partite attese.** `results/games.parquet` di schochastics ha i conteggi attesi di Serie A dal 1929/30 (306, 240, 380…) e le coppe UEFA dal 1955; il 2019/20 e 2020/21 (370 e 390) dipendono dal mio taglio ad agosto. Per una base pubblicabile meglio Wikipedia, più openfootball dal 2013/14.

## 3. Provenienza di schochastics/football-data (@6ba5e7e)

**Licenza, testo esatto del README:** «This repository is made available under the Open Data Commons Attribution License» (link a ODC-BY 1.0). Non c'è un file LICENSE. ODC-BY 1.0, §2.4, regola la banca dati e **non** i diritti sui singoli contenuti: l'autore può cedere solo ciò che possiede.

| Dati | Prove | Forza |
|---|---|---|
| `goals_time` ← weltfussball.de | nomi dei file uguali agli identificativi del sito (`ita-serie-a` compare in `/schedule/ita-serie-a-1975-1976/`; anche `aut-bundesliga`, `tur-sueperlig`); testo HTML grezzo rimasto nelle celle, con tabulazioni e «(Hinspiel 0:0)»; sigle tedesche «n.V.», «i.E.», «Wert.», «annull.», «abgebr.»; nomi «Lazio Roma», «Parma AC»; punteggio 1:2 | **molto forte** (scraping certo, sito quasi certo) |
| `goals_time2` ← Flashscore, edizione tedesca | file `italien_serie-a-2000-2001`; squadre `ac-florenz`, `ssd-parma-calcio`; nomi «Totti F.»; eventi «Penalty Awarded», «Not on pitch», «Yellow Card / Roughing»; capienza «70 634» | **forte** (sito dedotto dalle impronte: nessuna pagina Flashscore aperta) |
| ammissione dell'autore | nessuna fonte nominata in 19 versioni del README; `.gitignore` nasconde `ingest.R` dal 10/11/2024; README: «I have gathered this dataset over the course of 10 years» | assente |

Flashscore vieta «embedding, aggregating, scraping, or re-creating» senza consenso [estratto]. **Verdetto: solo verifica interna, mai pubblicare.** La licenza dichiarata non sana l'origine.

**Qualità misurata, Serie A `goals_time`:**
- 1990/91–2023/24 completa e 2024/25 parziale: 31.754 gol. Il numero di gol coincide con il risultato in tutte le partite con gol tranne una (2002/03).
- **Totti = 250, identico al dato ufficiale**, e uguale a Wikipedia in tutte le 23 stagioni con gol.
- **Trappola:** gli autogol non sono segnalati e risultano come gol del giocatore per la squadra avversaria (Baresi «per il Pescara» 1992/93, Ferri «per la Juventus» 1993/94). Mancano anche i rigori.
- Champions: 2010/11 assente, 2008/09 parziale (95 gol). Europa League/UEFA: assenti 2007/08, 2008/09, 2010/11 e tutto prima del 2006/07.
- `goals_time2` Serie A: eventi quasi assenti fino al 2002/03, completi o quasi dal 2003/04.

## 4. Dati ufficiali della Roma

| Dato | Esito | Fonte |
|---|---|---|
| Totti 786 / 307 | **confermato** | asroma.com/en/club/history/hall-of-fame/15259/francesco-totti [estratto] |
| Serie A 619/250, Europa 103/38 | **confermato** | stessa tabella |
| Coppa Italia 59/18 + Supercoppa 5/1 | **confermata solo la somma** 64/19 («Domestic cups») dal club; la divisione viene da it.wikipedia [aperta] | asroma.com; it.wikipedia.org/wiki/Francesco_Totti |
| Classifica marcatori: Totti 307, Pruzzo 138, Dzeko 119, Amadei 111, Volk 105, Manfredini 104, Montella 102, Balbo 87, Delvecchio 83, Da Costa 79, Giannini 75 | **confermata**; articolo su El Shaarawy a 55 gol, data non leggibile ma coerente con aprile 2023 | asroma.com/it/notizie/67912/… [estratto] |
| Volk | **il club si contraddice**: 105 nel 2023, **106** in 161 presenze nel 2020 | asroma.com/it/notizie/2020/07/dzeko-con-volk… [estratto] |
| Cluj–Roma 1-3, 26/11/2008, gol di Totti | **confermato**: Brighi 11' e 64', Totti 23' su punizione, Koné 30' | uefa.com/uefachampionsleague/match/302754 e cronaca UEFA; minuti da worldfootball [estratto] |
| Elenco UEFA dei gol europei di Totti | **non trovato**. UEFA conferma solo la Champions: 57 presenze, 17 gol | uefa.com, premio del Presidente 2017 [estratto] |

**Quadratura dei 38 gol europei** (it.wikipedia, stagione per stagione):
- Champions 17: 01/02 3, 02/03 3, 06/07 4, 07/08 1, 08/09 2, 10/11 2, 14/15 2.
- UEFA/Europa League 21: 95/96 2, 98/99 3, 99/00 1, 00/01 2, 05/06 2, 09/10 11.
- RSSSF dà 13 + 21 = 34 fino al 2009/10; più 2 (10/11) e 2 (14/15) = **38**.
- I 4 gol Champions che mancano in schochastics: Cluj (26/11/2008), Bordeaux (9/12/2008), Basilea (3/11/2010, rig.), Bayern (23/11/2010, rig.) [estratto].

## 5. A chi chiedere un permesso, in ordine di valore

1. **calcio-seriea.net**: tutta la Serie A dal 1929/30, formazioni e marcatori; vale per ogni club.
2. **RSSSF**: conferma su opere derivate, uso commerciale e forma dell'attribuzione (gli autori sono indicati in ogni pagina).
3. **LazioWiki**: quale variante Creative Commons; forse basta aprire la pagina.
4. **almanaccogiallorosso.it**: Roma, dal 1927/28. Parte del materiale è di terzi: chiedere solo i fatti (XI, minuti).
5. **openfootball**: origine di `2025-26/1-seriea-full.txt`.

Per completare l'audit andrebbero ammessi nella rete della sessione: `laziowiki.org`, `calcio-seriea.net`, `www.almanaccogiallorosso.it`, `www.rsssf.org`. È una decisione del proprietario: non ho toccato l'ambiente.

## 6. Raccomandazione

- **Integrare**: finali e statistiche stagionali da Wikipedia (CC BY-SA 4.0).
- **Usare solo come controllo**: schochastics `goals_time` per la Serie A dal 1990/91, dopo aver isolato gli autogol; RSSSF per 1999/00–2010/11.
- **Non promettere** presenze partita per partita prima del 2012: oggi non sono ricostruibili da fonti libere, salvo le finali.

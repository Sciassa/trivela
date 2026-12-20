# M02 — Audit delle fonti per le fasi successive (sola lettura)

Stato al 20 dicembre 2026. Nessuna di queste fonti è integrata: questo documento serve a decidere. Metodo: `.claude/skills/manita-source-audit`.

**Cosa ho potuto consultare.** I repository pubblici su GitHub (file grezzi) e Wikidata. **Non consultati**, perché il proxy di questa sessione rifiuta gli host: `www.football-data.co.uk` e `www.football-data.org` (errore: «this session's network settings don't allow this host»). `www.api-football.com/pricing` ha risposto 403 dal sito stesso. Per queste tre fonti non c'è nessuna verifica: le righe sotto lo dicono.

## 1. Calcio storico per club

### EngSoccerData (`jalapic/engsoccerdata`, ramo `master` al 20 dicembre 2026)

| Campionato (primo livello) | Stagioni | Partite | Prima – ultima | Stagioni non a girone completo |
|---|---|---|---|---|
| Italia | 94 | 28.824 | 1929/30 – 2024/25 | 1945/46, 1946/47, 1947/48 (formule diverse) |
| Inghilterra | 125 | 50.570 | 1888/89 – 2024/25 | nessuna |
| Spagna | 94 | 27.335 | 1928/29 – 2024/25 | 1979/80 (305 su 306), 1986/87 (396: seconda fase) |
| Germania | 62 | 18.874 | 1963/64 – 2024/25 | 1991/92 (20 squadre, 340 partite nel file su 380) |
| Francia | 85 | 29.558 | 1932/33 – 2024/25 | 1945/46, 1946/47, 1981/82, 1986/87, 1988/89, 1990/91, 2006/07 (379), 2019/20 (interrotta) |

- **Italia 1990/91–2011/12**: 22 stagioni, 7.324 partite, tutte a girone completo (306 per stagione fino al 2003/04, 380 dal 2004/05). Coincide con la verifica preliminare. Nessuno spareggio nel file in quelle stagioni, nessun duplicato, nessuna data mancante, nessun risultato mancante.
- **Contenuto**: data, stagione, squadre, risultato finale (in Spagna anche il primo tempo). **Niente** marcatori, formazioni, presenze o cartellini.
- **Licenza**: il pacchetto dichiara `GPL (>= 2)` nel file `DESCRIPTION`; il README chiede di citare l'autore. I dati sono compilati da fonti terze elencate nel README, tra cui RSSSF, che è protetto. La licenza del pacchetto non chiarisce i diritti sui dati sottostanti.
- **Giudizio**: copertura eccellente per risultati, classifiche e campioni; **licenza non compatibile senza chiarimento** (GPL sul codice, origine dei dati non libera). Usabile al più come controllo incrociato interno, non come fonte da pubblicare. Per i risultati storici la via pulita resta openfootball (CC0), da auditare paese per paese.
- Non verificato: risultati discordanti con una seconda fonte (servirebbe la fonte di confronto).

### Football-Data.co.uk

**Non verificabile da questa sessione** (host bloccato). Nessuna affermazione su copertura, file correnti o termini. Da fare quando l'host sarà consentito; le quote scommesse vanno escluse in ogni caso.

## 2. Stagione 2026/27

### openfootball `football.json`, cartella `2026-27` (ramo `master` al 20 dicembre 2026)

| Campionato | In calendario | Con risultato | Ultima partita con risultato | Marcatori |
|---|---|---|---|---|
| Serie A | 380 | 50 | 20 settembre 2026 | no |
| Premier League | 380 | 50 | 20 settembre 2026 | no |
| Liga | 380 | 69 | 20 settembre 2026 | no |
| Bundesliga | 306 | 36 | 20 settembre 2026 | no |
| Ligue 1 | 306 | 45 | 20 settembre 2026 | no |

- Rispetto alla verifica precedente i risultati sono qualcuno in più (Premier 45 → 50, Liga 64 → 69, Bundesliga 33 → 36, Ligue 1 41 → 45), ma **l'ultima data è sempre il 20 settembre**: la fonte è ferma da tre mesi. A oggi coprirebbe circa un ottavo della stagione.
- Campi: data, giornata, squadre, risultato. Nessun marcatore, nessuna formazione.
- `openfootball/italy` `2026-27/1-seriea.txt`: stesse 50 partite con risultato.
- Champions League 2026/27: i percorsi provati in `football.json` e `champions-league` rispondono 404. Non trovata.
- Licenza: pubblico dominio (CC0), confermata nel README.
- **Giudizio**: licenza perfetta, dati insufficienti e non aggiornati. Non regge M01 da sola.

### football-data.org, API-Football

- football-data.org: **non verificabile** (host bloccato).
- API-Football: la pagina dei prezzi ha risposto 403. **Non verificata.**
- Entrambe sono API commerciali: nel registro restano disattivate finché non c'è un accordo scritto. Nessun account creato, nessuna chiave chiesta.

### Conseguenza per M01

Con Transfermarkt sospeso a tempo indeterminato e openfootball fermo a settembre, **oggi non esiste una fonte gratuita, libera e aggiornata per la stagione 2026/27** tra quelle verificate. Le strade sono tre, tutte decisioni del proprietario: aspettare una fonte aperta che riparta; valutare un'API con piano gratuito (dopo aver letto i termini su conservazione e redistribuzione); restare sullo storico fino al 2025/26 e investire su M02–M04.

## 3. Carriere e trasferimenti

### Wikidata (CC0)

Conteggi dal servizio pubblico di interrogazione, il 20 dicembre 2026, sulle persone con un ID Transfermarkt (P2446):

| Proprietà | Significato | Persone |
|---|---|---|
| P2446 | ID Transfermarkt | 221.681 |
| P27 | cittadinanza | 218.685 |
| P413 | ruolo | 173.053 |
| P166 | premi ricevuti | 4.777 |

Le interrogazioni su P54 e i suoi qualificatori (P580, P582, P1350, P1351, P1618) sono andate in timeout sul servizio pubblico. Dal file già nel repository (`wd_careers.json`, aggiornato il 3 dicembre 2026): 97.542 passaggi di carriera di 18.223 giocatori, tutti con anno d'inizio (P580) e partite (P1350), 91.888 con anno di fine (P582).

Significato delle dichiarazioni, da non confondere:

- **P54** (membro di una squadra): una dichiarazione per ogni periodo; vale anche per prestiti e nazionali. I qualificatori dicono quando e quanto.
- **P580 / P582**: inizio e fine del periodo, spesso solo l'anno.
- **P1350 / P1351**: partite e gol **in quel periodo con quella squadra**, di solito di solo campionato e non sempre aggiornati: non sono totali di carriera affidabili.
- **P1618**: numero di maglia, raro e senza stagione certa: non usabile per La Maglia.
- **P413**: ruolo generico. **P27**: cittadinanza, che non è la nazionale rappresentata.
- **P166**: premio ricevuto dalla persona (con P585 per l'anno). **P1346**: vincitore, proprietà dell'evento, non della persona: si legge dalla voce della competizione.

Giudizio: buona per carriere (club e periodi) dei giocatori noti, già usata così. Non adatta a statistiche per stagione.

### `ewenme/transfers`

- Il README dichiara che i dati sono «scraped from Transfermarkt». È quindi **la stessa origine** del dataset principale, non una conferma indipendente, e condivide lo stesso problema di licenza.
- Il file italiano non è stato riletto: i percorsi provati per le stagioni 2022–2025 rispondono 404. La copertura dichiarata nel README parte dal 1992/93.
- Giudizio: da non integrare.

## 4. Tabella riassuntiva

| Fonte | Gratis | Licenza | Risultati | Marcatori | Presenze, formazioni | Aggiornata | Redistribuibile | Freemium | Verificata |
|---|---|---|---|---|---|---|---|---|---|
| Fjelstul World Cup | sì | CC BY-SA 4.0 | Mondiali 1930–2022 | sì | dal 1970 | statica | sì, stessa licenza | sì, con obbligo di condivisione | sì (integrata) |
| openfootball 2026/27 | sì | CC0 | 5 campionati, fermi al 20/9/2026 | no | no | no | sì | sì | sì |
| EngSoccerData | sì | GPL sul pacchetto, dati di terzi | 5 campionati fino al 2024/25 | no | no | annuale | non chiaro | no senza chiarimento | sì |
| Wikidata | sì | CC0 | no | no (solo totali per periodo) | no | continua | sì | sì | in parte |
| ewenme/transfers | sì | deriva da Transfermarkt | no | no | no | non verificato | no | no | solo README |
| Football-Data.co.uk | — | — | — | — | — | — | — | — | **no** |
| football-data.org | — | commerciale | — | — | — | — | — | — | **no** |
| API-Football | — | commerciale | — | — | — | — | — | — | **no** |

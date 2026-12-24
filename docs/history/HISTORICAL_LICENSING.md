# Licenze della storia del calcio

Regola: una licenza sul repository non dice da sola che i dati si possano ripubblicare. Per ogni fonte contano la licenza dei **dati** e da dove vengono. Questo non è un parere legale.

## Usate nel magazzino

| Fonte | Licenza | Obblighi | Verdetto |
|---|---|---|---|
| Wikipedia (it, en, fr) | CC BY-SA 4.0 (letta dall'API di ciascun sito) | attribuzione con revisione, stessa licenza per le opere derivate | pubblicabile |
| Wikidata | CC0 | nessuno | pubblicabile |
| Fjelstul World Cup Database, English Football Database | CC BY-SA 4.0 | attribuzione, stessa licenza | pubblicabile |
| openfootball, international_results | CC0 | nessuno | pubblicabile |
| Transfermarkt datasets (dcaribou) | CC0 dichiarata dal dataset | attribuzione già presente | come oggi (SPEC §0.14): non si ripubblicano le tabelle grezze |
| MUFC Historical Dataset (Manchester United, dal 1886) | CC BY 4.0; i fatti vengono da MUFCInfo, e l'autore riporta un permesso scritto del sito («as much as you want», con credito) | citare dataset e MUFCInfo | **da decidere**: la lettera non è pubblicata; intanto nel magazzino vale «solo verifica» |
| openfootball, formazioni dei Mondiali 1930–1966 | CC0 dichiarata dal repository; origine delle formazioni non dichiarata | nessuno | pubblicabile, con riserva sull'origine |
| English Football League Data (Elvidge) | CC BY 4.0 per la raccolta, con avvisi su fonti terze (ENFA, RSSSF e altre) | attribuzione | **da decidere**: nel magazzino vale «solo verifica», quindi i fatti che vengono solo da qui risultano `LICENSE_RESTRICTED` nella matrice |

## Solo per verifica o scartate

| Fonte | Motivo |
|---|---|
| RSSSF | copia permessa con attribuzione, ma «All rights reserved»: non è una licenza aperta per opere derivate |
| engsoccerdata | licenza GPL del pacchetto, dati raccolti da siti con condizioni proprie |
| schochastics/football-data | ODC-By dichiarata dal repository, origine weltfussball: non è una licenza valida sui dati originali |
| LazioWiki | CC BY-NC-ND: vieta opere derivate e uso commerciale |
| Almanacco Giallorosso | diritto d'autore dichiarato: si consulta, non si copia |
| football-data.co.uk | robots.txt e condizioni del sito: non usato |
| BDFutbol | protezione contro i programmi automatici: non si aggira |
| ENFA | archivio a pagamento |
| DFB (dfb.de, datencenter.dfb.de) | l'impressum riserva i contenuti all'uso privato e chiede il consenso del DFB per ogni altro uso: letto il 23/12/2026, poi non aperto altro |
| OpenLigaDB | ODbL 1.0: attribuzione e stessa licenza per la banca dati derivata. Integrata in un archivio separato: vedi la questione 7 |
| asromaultras.org | la premessa libera le **immagini** per scopi non commerciali e non dice nulla di testi e tabellini. Letta tutta (24/12/2026). Solo verifica: vedi la questione 8 |

## Questioni aperte per il proprietario

1. **Elvidge**: usare i fatti che vengono solo da lui (soprattutto marcatori inglesi)? Finché non c'è una decisione restano nel magazzino e fuori dai giochi. In `match.goal_source` si vede quali sono.
2. **Voci italiane dei club tedeschi**: citano soprattutto weltfussball come riferimento. La licenza della voce è CC BY-SA e i singoli fatti non sono protetti; una serie completa che ricalchi una sola banca dati merita però una valutazione prima della pubblicazione.
3. **Stessa licenza**: una release pubblica che unisce fatti da Wikipedia va distribuita come CC BY-SA 4.0, con l'elenco delle voci e delle revisioni (`document`).
4. **MUFC Historical Dataset**: basta il permesso di MUFCInfo riportato dall'autore, o si chiede conferma al sito prima di pubblicare? È l'unica fonte aperta trovata con la formazione di un club in ogni partita prima del 2012.
5. **Partite di Wikidata (CC0)**: circa 4.200 partite di qualificazione, 2.145 mondiali e 2.061 europee, con giocatori, marcatori e arbitro. La licenza è libera, ma il 98% delle voci porta un numero di partita Transfermarkt, e le poche fonti citate sono Transfermarkt: l'origine reale è probabilmente quella. Non sono integrate finché non c'è una decisione. Inoltre dicono chi è sceso in campo, senza distinguere titolari e subentrati.
6. **Champions League 2003/04–2025/26** (Zenodo 20278613, CC BY 4.0 dichiarata): 2.998 partite, quasi tutte con le due formazioni, con identificativi Transfermarkt. Stessa domanda sull'origine: per ora solo verifica, non integrata.
7. **OpenLigaDB (ODbL 1.0)**: **decisa dal proprietario il 23/12/2026**, integrata in un archivio separato (`HISTORICAL_OPENLIGADB.md`). Regole: l'archivio resta ODbL e cita la fonte; nessun suo dato entra in `history.duckdb` (la costruzione si ferma se trova una fonte ODbL) né nei giochi; nel repository vanno solo data, impronta e conteggi della lettura. Portare questi dati nei giochi, o pubblicare l'archivio, è un'altra decisione.
8. **asromaultras.org**: ha una pagina per partita della Roma dal 1927, spesso con le due formazioni. **Il proprietario ha deciso il 23/12/2026 di leggerla senza chiedere un permesso.** Il sito non vieta la lettura automatica, ma nessuna licenza copre i tabellini: la fonte è quindi `verify_only`. I suoi dati restano nel magazzino locale, non entrano nei giochi e non si pubblicano; nel repository vanno solo i nomi delle pagine e le loro impronte. Portarli nei giochi richiede un permesso scritto del curatore o un'altra decisione.

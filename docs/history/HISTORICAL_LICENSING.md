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
| English Football League Data (Elvidge) | CC BY 4.0 per la raccolta, con avvisi su fonti terze (ENFA, RSSSF e altre) | attribuzione | **da decidere** prima di pubblicare fatti che vengono solo da qui |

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

## Questioni aperte per il proprietario

1. **Elvidge**: usare i fatti che vengono solo da lui (soprattutto marcatori inglesi)? Finché non c'è una decisione restano nel magazzino e fuori dai giochi. In `match.goal_source` si vede quali sono.
2. **Voci italiane dei club tedeschi**: citano soprattutto weltfussball come riferimento. La licenza della voce è CC BY-SA e i singoli fatti non sono protetti; una serie completa che ricalchi una sola banca dati merita però una valutazione prima della pubblicazione.
3. **Stessa licenza**: una release pubblica che unisce fatti da Wikipedia va distribuita come CC BY-SA 4.0, con l'elenco delle voci e delle revisioni (`document`).

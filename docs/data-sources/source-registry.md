# Registro delle fonti

Il registro sta nel codice, in `data/trivela_data/platform/registry.py`, e a ogni run viene copiato in `meta.source_registry`. La pipeline non si limita a documentare le regole: le applica.

- `registry.may_run` impedisce di partire agli adattatori delle fonti disattivate, vietate o che richiedono un accordo.
- I controlli `policy.*` (vedi [validation.md](../data-quality/validation.md)) bloccano la pubblicazione se una fonte riservata finisce nella release pubblica o se una fonte non in produzione alimenta il gold.

| Fonte | Tipo | Licenza dichiarata | Ridistribuzione | Copia pubblica | Stato | Domini | Gold |
|---|---|---|---|---|---|---|---|
| `transfermarkt`: dcaribou/transfermarkt-datasets (DuckDB pubblicato) | dataset | CC0 dichiarata dall'autore del dataset | **non verificata** | no | produzione | giocatori, squadre, competizioni, stagioni, partite, eventi, formazioni, presenze, valori, trasferimenti, nazionali, Paesi, allenatori, arbitri, stadi | **sì, tutti** |
| `reep`: Reep Register | dataset | CC0 1.0 | aperta | sì | crosswalk | identità | no |
| `openfootball_world`: openfootball/world | repository | CC0 1.0 | aperta | sì | produzione (solo silver) | competizioni, stagioni, partite, risultati | no |
| `openfootball_leagues`: openfootball/leagues | repository | CC0 1.0 | aperta | sì | produzione (solo silver) | competizioni (codici, alias) | no |
| `openfootball_worldcup`: Mondiale 2026, fase finale (`data/static`) | file versionato | CC0 1.0 | aperta | sì | produzione (uso esistente, SPEC §0.12) | partite, formazioni, eventi | tramite i generatori, come prima |
| `wikidata_static`: premi, date di nascita degli allenatori, carriere (`data/static`) | file versionato | CC0 1.0 | aperta | sì | produzione | premi, allenatori, carriere | tramite i generatori, come prima |
| `fjelstul_worldcup`: formazioni dei Mondiali (`data/static/intl_lineups.json`) | file versionato | CC BY-SA 4.0 | con attribuzione | sì | produzione | formazioni | tramite i generatori, come prima |
| `wikipedia_euro`: formazioni degli Europei 2008–2024 (`data/static/intl_lineups.json`, 41 voci della Wikipedia in inglese a revisioni fissate) | file versionato | CC BY-SA 4.0 | con attribuzione | sì (dal repository) | produzione, **essenziale** | formazioni, partite | tramite i generatori, come prima |
| `international_results`: martj42/international_results, fasi finali degli Europei maschili 1960–2004 (`data/static/euro_history.json`, commit fissato) | file versionato | CC0 1.0 | aperta | sì (dal repository) | produzione nel silver; **nessuna domanda pubblicata** finché l'utente non decide (M04) | partite, gol, trofei | no |
| `openfootball_euro`: openfootball/euro, turni, supplementari, serie di rigori e controllo degli stessi Europei (stesso file) | file versionato | CC0 1.0 | aperta | sì (dal repository) | produzione, solo provenienza | partite | no |
| `wikipedia_it_clubs`: partite e marcatori dei club italiani 1927–2026 (`data/static/club_history.json`, 1.989 voci della Wikipedia in italiano a revisioni fissate) | file versionato | CC BY-SA 4.0 | con attribuzione | sì (dal repository) | produzione | partite, risultati, eventi (gol), giocatori | tramite i generatori `st_…` |
| `wikimedia_assets`: stemmi e foto (`data/static`) | file versionato | per file (CC0, PD, CC BY, CC BY-SA) | con attribuzione | sì | produzione | asset | — |
| `football_logos`: luukhopman/football-logos (`data/static/logos_map.json`) | file versionato | non dichiarata (decisione dell'utente, SPEC §0.8) | non verificata | no | produzione | asset | — |
| `statsbomb_open`: StatsBomb Open Data | repository | StatsBomb Public Data User Agreement | riservata | no | **valutazione** (sandbox) | competizioni, stagioni (partite su richiesta) | no |
| `open_matchday`: Open-Matchday | repository | non commerciale | riservata | no | **valutazione**, fuori dalla pipeline | partite | no |
| `api_football`: API-Football | API | termini commerciali | riservata | no | **disattivata** (serve un accordo scritto) | — | no |
| `sportmonks`: Sportmonks | API | termini commerciali | riservata | no | **disattivata** (serve un accordo scritto) | — | no |
| `sofascore`, `flashscore`, `diretta`, `onefootball` | siti | proprietaria | vietata | no | **vietata**: nessun adattatore può esistere | — | no |

## Adattatori

Il contratto comune è in `adapters/base.py`: `discover`, poi `fetch` nel bronze con verifica del checksum, poi `load_silver`.

| Adattatore | Come scopre la versione | Come scarica | Note |
|---|---|---|---|
| `transfermarkt.py` | `HEAD` sul file pubblicato (ETag, Last-Modified) | download con 4 tentativi e attese crescenti; riusa `data/cache/tm` se l'ETag non è cambiato | versione = commit del dataset + checksum del file |
| `reep.py` | `latest.json` (stamp e sha256 di `release.json`) | i file Parquet elencati in `release.json`, ognuno con il suo sha256 | Reep fornisce prove d'identità, mai fatti |
| `openfootball.py` | `git ls-remote` | clone superficiale, si tengono solo i `.txt` e la licenza | parser senza congetture: le righe non riconosciute si contano e si saltano |
| `static.py` | checksum dei file in `data/static` | copia nel bronze | registra la provenienza dei file già usati dai generatori |
| `statsbomb.py` | `git ls-remote` | solo `competitions.json` (partite con `TRIVELA_STATSBOMB_MATCHES=1`) | solo con `--evaluation`, solo nella sandbox, mai nel crosswalk pubblico |
| `commercial.py` | — | — | API-Football, Sportmonks e Open-Matchday: non mandano mai una richiesta, non leggono chiavi |

## Accesso automatico, provider per provider

| Fonte | Controllo | Aggiornamento a monte | Acquisizione | Autenticazione e segreti | Licenza | Si conserva | Si pubblica |
|---|---|---|---|---|---|---|---|
| Transfermarkt | ogni giorno | irregolare (file fermo dal 5 settembre 2026, ultima partita del 6 luglio 2026) | HTTP dal bucket pubblico del dataset | nessuna | CC0 dichiarata dall'autore del dataset, diritti di Transfermarkt non chiariti | bronze nel runner; cache di Actions (privata del repository, al massimo 2 versioni) | **no**: solo versione e checksum |
| Reep | ogni giorno | circa settimanale | `latest.json` → `release.json` → Parquet con sha256 | nessuna | CC0 | sì | crosswalk e alias delle sole entità maschili; niente bronze pubblico |
| openfootball world e leagues | ogni giorno | settimane | `git ls-remote` e fetch del commit | nessuna | CC0 | sì | sì |
| Wikidata | primo lunedì del mese | continuo | SPARQL pubblico, con pause e `Retry-After` | nessuna | CC0 | sì (`data/static`) | sì |
| openfootball/worldcup | primo lunedì del mese | evento | git | nessuna | CC0 | sì | sì |
| Fjelstul (Mondiali) | primo lunedì del mese | raro | CSV a un commit fissato, aggiornato quando cambia | nessuna | CC BY-SA 4.0 | sì | sì, con attribuzione |
| Wikipedia (Europei) | primo lunedì del mese, con Fjelstul | raro | `index.php?action=info` per la revisione corrente, `action=raw&oldid=…` per il testo (41 voci, sha256 registrato); una voce incoerente ferma il rinnovo e resta il file approvato | nessuna | CC BY-SA 4.0 | sì (`data/static/intl_lineups.json`) | sì, con attribuzione |
| martj42/international_results e openfootball/euro (Europei 1960–2004) | mai da solo: `python -m trivela_data.euro_history` | i tornei sono conclusi | file grezzi da GitHub a due commit fissati, sha256 nel file | nessuna | CC0 1.0 | sì (`data/static/euro_history.json`) | sì |
| Wikipedia (club italiani, stagioni concluse) | mai: revisioni fissate | — | solo a mano per aggiungere una stagione: `python -m trivela_data.history pin`, API ufficiale, una richiesta alla volta, pausa su `Retry-After` | nessuna | CC BY-SA 4.0 | sì (`data/static/club_history.json`) | sì, con attribuzione |
| GitHub (release, PR, workflow) | — | — | `gh` con il `GITHUB_TOKEN` del workflow | automatica: **nessun segreto da creare o rinnovare** | — | — | — |
| API-Football, Sportmonks | mai | — | — | API key, più un accordo scritto | commerciale | — | — |

Le fonti di oggi non richiedono account, chiavi o rinnovi: la piattaforma non chiede alcun segreto oltre al token che GitHub crea da solo a ogni esecuzione.

## Limiti

**Stemmi e foto** (`crests.json`, `photos.json`, `assets_sources.json`, `logos_map.json`) non sono aggiornati automaticamente:

- la build delle varianti pixel ha bisogno degli originali in cache, che dovrebbero essere riscaricati da Wikimedia Commons a ogni scadenza della cache di Actions (7 giorni), entro il limite di circa 600 kB al minuto per i client senza contatto: ore di download ogni volta;
- i loghi di `luukhopman/football-logos` non hanno una licenza dichiarata e quindi non si possono depositare in una release pubblica come scorta.

Il gioco funziona con gli asset attuali; restano solo nuove squadre o foto non ancora coperte.

L'alternativa compatibile è depositare in una release gli originali con licenza Commons (CC0, PD, CC BY, CC BY-SA, ripubblicabili con attribuzione) e lasciare fuori i loghi senza licenza. Richiede una decisione sul perimetro della release.

**API-Football e Sportmonks:** l'automazione tecnica sarebbe banale (chiave in un segreto di GitHub). L'ostacolo è legale e non tecnico: i loro termini non concedono di pubblicare i dati in un'app, e serve un accordo scritto con il fornitore. Equivalenti senza questa limitazione, per i risultati, sono openfootball (CC0, già integrato) e Wikidata (CC0). Per le statistiche dettagliate non esiste oggi un equivalente aperto e completo.

## Aggiungere una fonte

1. Verifica la licenza e registrala in `registry.py`. Imposta `redistribution`, `mirror_public` e `status` in modo prudente: in caso di dubbio, `evaluation` e `mirror_public=False`.
2. Scrivi l'adattatore con il contratto di `base.py`. Scarica sempre in `_staging`, verifica il checksum, scrivi nel bronze con un rename.
3. Le identità passano dal crosswalk, con `ids.register` per le ancore e `bridged` solo con una prova esplicita. Mai per somiglianza di nome.
4. Le righe silver portano la provenienza.
5. Aggiungi i test in `data/tests/test_platform.py`.
6. Il gold e le domande cambiano solo con una **decisione dell'utente registrata nella SPEC**, perché i `gold_domains` sono una scelta di prodotto.

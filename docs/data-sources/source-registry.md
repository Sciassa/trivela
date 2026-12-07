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
| `uefa_euro_bokamosho98`: formazioni degli Europei (`data/static/intl_lineups.json`) | file versionato | non dichiarata (decisione dell'utente, SPEC §0.10) | non verificata | no | produzione | formazioni | tramite i generatori, come prima |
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

## Aggiungere una fonte

1. Verifica la licenza e registrala in `registry.py`. Imposta `redistribution`, `mirror_public` e `status` in modo prudente: in caso di dubbio, `evaluation` e `mirror_public=False`.
2. Scrivi l'adattatore con il contratto di `base.py`. Scarica sempre in `_staging`, verifica il checksum, scrivi nel bronze con un rename.
3. Le identità passano dal crosswalk, con `ids.register` per le ancore e `bridged` solo con una prova esplicita. Mai per somiglianza di nome.
4. Le righe silver portano la provenienza.
5. Aggiungi i test in `data/tests/test_platform.py`.
6. Il gold e le domande cambiano solo con una **decisione dell'utente registrata nella SPEC**, perché i `gold_domains` sono una scelta di prodotto.

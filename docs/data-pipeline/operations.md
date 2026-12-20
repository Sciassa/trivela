# Operazioni

Dopo il merge della PR 38 la piattaforma dati lavora da sola, attraverso GitHub Actions (`.github/workflows/data-platform.yml`). **L'unico compito ordinario dell'utente è rivedere e unire le pull request che la piattaforma apre.** Non servono download, upload, script sul PC, credenziali da rinnovare o date da spostare.

## Il ciclo di vita

```
ogni giorno (03:23 UTC)          merge della PR                     ogni PR che tocca i dati
        │                              │                                     │
   [candidate]                     [approve]                              [verify]
 versioni più recenti        versioni fissate nello            versioni fissate nello stato
 + file statici (1° lunedì)  stato approvato (main)            proposto dalla PR
 controlli e parità          pacchetti = quelli committati     pacchetti = quelli committati
 prerelease candidate-…      byte per byte, altrimenti stop    + parità a perdita zero contro main
 PR dati/aggiornamento       release approvata data-… (latest) + prerelease candidate (round trip)
 (solo se qualcosa cambia)   + bronze delle fonti aperte
```

### Stato approvato

`data/state/approved.json` è l'unico watermark che conta. Per ogni fonte registra la versione da cui sono stati costruiti i pacchetti di `main` e il modo di ottenerla di nuovo (`pin`):

| Fonte | Come si fissa una versione |
|---|---|
| Transfermarkt | ETag del file e suo sha256 |
| Reep | stamp della release e sha256 del suo `release.json` |
| openfootball | commit git |
| file statici | sha256, perché vivono nel repository |

Lo stato cambia **solo con il merge** della PR che lo propone:

- **PR chiusa senza merge:** non avanza nulla, e la corsa successiva ritrova le stesse novità;
- **candidate:** non pubblica mai una release «latest»;
- **release approvata:** nasce solo dalla corsa che segue il merge, e solo se le versioni approvate ridanno esattamente i dati committati.

### Prima esecuzione dopo il merge della PR 38

Il merge è un push su `main` che tocca `data/`, quindi avvia da solo il job **approve**:

1. scarica Transfermarkt, Reep e openfootball **alle versioni registrate in questa PR**;
2. verifica i checksum;
3. costruisce bronze, silver e gold;
4. esegue i controlli di qualità;
5. rigenera i pacchetti e richiede che siano identici a quelli committati;
6. prepara la release approvata `data-20260706-…` (e i bronze pubblici di openfootball), esegue i test e solo dopo la pubblica con `publish`.

Il rapporto è nel riepilogo del job e negli artifact. La mattina dopo parte la prima **candidate** programmata.

Se una fonte a monte fosse cambiata tra la PR e il merge, il job approve lo segnala e si ferma. Una sola eccezione: Transfermarkt, se la versione approvata è ancora nella cache di Actions, viene presa da lì. La candidate del giorno dopo propone la versione nuova in una PR.

### Verifica dopo il merge (una volta sola)

Le prove che si possono fare solo da `main`. Ogni punto si controlla dalla pagina Actions e dalla pagina Releases del repository:

1. **approve**: la run di `data-platform.yml` partita dal merge finisce verde. Nel riepilogo: «dati dell'app identici», nessuna violazione di licenza o di perimetro.
2. **Release approvata**: in Releases c'è `data-…` marcata «Latest», non prerelease, con il tag sul commit del merge. Gli asset sono `manifest.json`, `SHA256SUMS`, l'archivio dei pacchetti e i database aperti, e il riepilogo del job dice che ogni asset riscaricato ha il checksum del manifest.
3. **Bronze pubblici**: le release `bronze-openfootball-…` esistono e sono pubbliche.
4. **Cron**: il giorno dopo, alle 03:23 UTC, parte da solo `data-platform.yml` (evento `schedule`). Se nessuna fonte è cambiata, finisce verde senza aprire PR, con una prerelease `candidate-…` che si cancellerà dopo 30 giorni.
5. **Prima PR automatica verso `main`**: quando una fonte cambia, compare la PR `dati/aggiornamento` con base `main`. Nella PR `web`, `data` e `verify` risultano eseguiti e verdi, e il riepilogo del job candidate elenca i tre controlli con esito `success`. La PR si unisce con il solo merge, senza approvare run a mano.

Se uno di questi punti fallisce, il job lo segnala con un errore e i dati pubblicati restano quelli approvati prima: nessuna release viene sovrascritta.

### Dipendenze inevitabili dalle fonti esterne

- **Transfermarkt** non si può ripubblicare: di una versione si conservano solo l'ETag e lo sha256. Ricostruirla esattamente richiede che quella versione sia ancora online (il dataset pubblicato) o nella cache di Actions (ultime 2 versioni, `KEEP_CACHED`). La cache è solo un acceleratore. Quando la versione approvata non si trova più, i **dati dell'app restano ripristinabili** dalla release approvata (`restore --tag … --app-data`); la prossima candidate costruisce sulla versione corrente e la propone in una PR. Approve e verify si fermano con un errore chiaro invece di pubblicare dati ricostruiti da una versione diversa.
- **Fjelstul e Wikipedia** sono fissati a commit e revisioni che restano consultabili (`about` di `intl_lineups.json`); il file risultante è versionato in git, quindi non serve riscaricarli per ricostruire.
- **Reep e openfootball** sono opzionali: se non rispondono, si usa la versione approvata. Reep conserva ogni sua release sotto il suo stamp, verificata con lo sha256 registrato; openfootball si riprende dal commit fissato o dal bronze pubblico. Se la versione approvata non si ottiene più, la ricostruzione si ferma con un errore invece di usare un'altra versione.
- **Wikidata** (premi, allenatori, carriere): si aggiorna una volta al mese; un errore lascia il file precedente.

## Aggiornamenti ordinari

| Fonte | Controllo | Metodo di acquisizione | Autenticazione | Se non risponde |
|---|---|---|---|---|
| Transfermarkt (`dcaribou/transfermarkt-datasets`) | ogni giorno (HEAD, ETag) | download del file DuckDB pubblicato; cache di Actions per ETag | nessuna | **essenziale**: la candidate si ferma, nulla cambia |
| Reep | ogni giorno (`latest.json`) | Parquet con sha256 da `release.json` | nessuna | opzionale: versione approvata, oppure i suoi dati dall'ultima release approvata |
| openfootball world e leagues | ogni giorno (`git ls-remote`) | `git fetch` del commit esatto | nessuna | come Reep |
| Wikidata (premi, date di nascita degli allenatori, carriere) | il primo lunedì del mese | query SPARQL pubbliche (`static_refresh.py`) | nessuna | file precedente tenuto, errore nel rapporto |
| openfootball/worldcup (fase finale del Mondiale 2026) | il primo lunedì del mese | `git clone` | nessuna | file precedente tenuto |
| Fjelstul (Mondiali) e Wikipedia (Europei): `intl_lineups.json` | il primo lunedì del mese (nuovo commit di Fjelstul, revisioni correnti delle 45 voci Wikipedia) | CSV da raw.githubusercontent.com a un commit fissato; voci Wikipedia con `action=raw&oldid=…`, una richiesta alla volta; sha256 di ogni file e di ogni revisione nel file | nessuna | file precedente tenuto. Una voce che non torna (giocatore fuori rosa, undici incompleto, numero diverso dalla rosa) ferma l'aggiornamento e resta il file approvato |
| Stemmi e foto (Wikimedia Commons, football-logos) | **non automatizzati**: vedi [source-registry.md](../data-sources/source-registry.md#limiti) | — | — | — |
| StatsBomb, Open-Matchday | mai: solo valutazione | — | — | — |
| API-Football, Sportmonks | mai: disattivate | — | API key, più un accordo scritto che non esiste | — |

Regole comuni:

- **Idempotenza:**
  - una fonte invariata non si riscarica: le fonti aperte invariate si riprendono dall'ultima release approvata;
  - una versione già nel bronze non si riscrive;
  - la stessa versione dei dati dà gli stessi pacchetti, byte per byte;
  - se nulla è cambiato non si apre nessuna PR;
  - una release approvata già pubblicata non si ripubblica.
- **Dipendenze:** Reep collega gli ID di Transfermarkt, quindi se cambia Transfermarkt si riscarica anche Reep.
- **Errori:**
  - un download, un checksum o un parsing falliti, un file senza record o con meno record della versione approvata sono **un errore**, mai «una fonte senza dati»;
  - la transazione si annulla e il silver precedente resta;
  - il watermark non avanza;
  - una fonte essenziale che fallisce blocca tutto;
  - una opzionale ricade sulla versione approvata, e se nemmeno quella è disponibile la corsa si ferma, perché una release senza i suoi dati perderebbe informazioni.
- **Tempi:** il download ha un timeout; HTTP fa 4 tentativi con attese crescenti su 429, 5xx e rete; il job ha un tempo massimo.

## Le date dei dati

La data che le domande dichiarano («dati al 6 luglio 2026») è **la data dell'ultima partita del dataset**, ricavata dai dati a ogni generazione (`tm_core.data_dates()`), mai dall'orologio. Insieme a lei si aggiornano da sole:

- la fine delle finestre delle stagioni («2012/13–2025/26»);
- il limite dei trasferimenti;
- l'ultimo anno del Pallone d'oro;
- l'ultimo anno delle carriere Wikidata.

Il controllo `check_snapshot` blocca un pacchetto la cui data dichiarata non coincide con quella dei dati.

| Data | Dove |
|---|---|
| ultimo dato disponibile (`data_as_of`) | `approved.json`, `meta.source_watermarks`, manifest della release |
| data dichiarata dalle domande | `manifest.json` (`snapshot`), testi delle domande |
| acquisizione (`retrieved_at`) | `meta.source_ingestions` |
| generazione | `manifest.json` (`generatedAt`) |
| pubblicazione | data di pubblicazione della release su GitHub |

## Perdita zero

Nessuna domanda, entità, campo, famiglia di ID o conteggio di dominio dei dati approvati può sparire senza un'approvazione esplicita ([validation.md](../data-quality/validation.md)). Se la candidate ne trova:

- scrive l'elenco in `data/baseline/exceptions.json`, legato alla baseline approvata, con il segnaposto «DA COMPILARE» al posto del motivo;
- intitola la PR «[RICHIEDE MOTIVAZIONI]».

Finché ogni voce non ha un motivo scritto a mano, specifico (almeno cinque parole, non una frase generica come «fatto cambiato» o «approvato»), la verifica della PR fallisce (`parity.valid_reason`). Con i motivi scritti, unire la PR approva quelle rimozioni; chiuderla le rifiuta.

## Persistenza e consultazione

Tutto ciò che si può ripubblicare è nelle release del repository:

| Release | Contenuto | Conservazione |
|---|---|---|
| `data-<data>-<hash>` (approvata, latest) | `trivela-open.duckdb` (metadati, crosswalk, catalogo delle fonti, silver delle fonti aperte), gli stessi in Parquet, `coverage.csv`, `app-data.tar.gz`, `approved-state.json`, rapporti, `release-manifest.json` con gli sha256 | **sempre** |
| `bronze-<fonte>-<versione>` | file grezzi di openfootball world e leagues, solo competizioni maschili rivedute ([licensing.md](../data-sources/licensing.md)) | sempre |
| `candidate-<data>-<run>` (prerelease) | come la release approvata, per la revisione | 30 giorni |

Per consultare i dati senza ricostruire nulla basta un client DuckDB sul file `trivela-open.duckdb` della release più recente. In alternativa si possono leggere i Parquet direttamente dall'URL dell'asset con `httpfs`. Transfermarkt e StatsBomb non sono nelle release, per la licenza: le loro tabelle si ottengono solo rieseguendo la pipeline, che lo fa da sola.

## Comandi (uso locale, facoltativo)

Si lanciano da `data/`, con `uv run python -m trivela_data.platform <comando>`:

| Comando | Uso |
|---|---|
| `candidate [--dry-run] [--refresh-static[-now]] [--prepare-release]` | ciò che fa il job candidate (il pacchetto, non la pubblicazione) |
| `approve [--prepare-release]` | ciò che fa il job approve (il pacchetto, non la pubblicazione) |
| `verify [--prepare-candidate]` | ciò che fa il job verify (il pacchetto, non la pubblicazione) |
| `publish [--plan …]` | pubblica i pacchetti preparati, **dopo i test**: riprendibile e verificato |
| `run` | `candidate --dry-run`: tutto in locale, senza scrivere nulla fuori dal magazzino |
| `discover --exit-code` | confronta le versioni a monte con lo stato approvato, senza scaricare |
| `ingest`, `build`, `quality`, `coverage`, `generate`, `parity --baseline-ref origin/main`, `baseline --accept`, `apply` | singoli passi |
| `release` | prepara un pacchetto e ne verifica checksum e round trip, senza pubblicare |
| `restore [--tag T] [--meta] [--app-data]` | ripristino ([rollback.md](rollback.md)) |

Opzioni per lavorare senza rete: `--tm-file`, `--reep-dir`, `--of-world-dir`, `--of-leagues-dir`, `--no-releases`.

`pnpm data:sync` e `pnpm data:generate` funzionano come prima, per chi lavora sui generatori. Se cambiano i pacchetti va riscritta anche la baseline (`baseline --accept`), e la PR lo mostra.

## Pubblicazione riprendibile (C1)

Ogni release passa per gli stessi passi (`trivela_data/platform/ghrelease.py`), e ognuno può interrompersi:

1. cerca le release con quel tag, bozze comprese; se ce ne sono due si ferma;
2. crea una **bozza** (invisibile al pubblico) se non c'è;
3. carica gli asset che mancano; uno lasciato a metà da un'interruzione si ricarica;
4. riscarica ogni asset e ne confronta lo sha256 con il pacchetto;
5. solo allora la rende pubblica: prerelease per una candidate, «latest» per una approvata. Il tag punta al commit costruito (`TRIVELA_RELEASE_SHA`).

Un nuovo tentativo riprende la bozza se i suoi asset di contenuto (`app-data.tar.gz`, `approved-state.json`) sono quelli del pacchetto. I rapporti e i metadati con le date della run precedente si sostituiscono. Si blocca invece se trova un asset di contenuto diverso, un asset sconosciuto, una release pubblica diversa dal pacchetto o un tag che punta a un altro commit: in quel caso non cambia nulla e serve una decisione umana. Una release pubblica non si sovrascrive mai; una approvata non diventa «latest» prima che ogni asset sia stato riscaricato e verificato.

In ogni job la pubblicazione è l'ultimo passo, dopo costruzione, controlli e test: se un passo fallisce non si pubblica nulla.

Una release **approvata** si pubblica solo per un commit che sta già su `main`. Il job approve gira solo su `main`, e `release.publish` controlla comunque con `git merge-base --is-ancestor` che il commit sia su `origin/main`. Un approve lanciato a mano su un altro branch si ferma prima di toccare GitHub, così una candidate non diventa mai approvata prima del merge (`test_an_approved_release_is_published_only_for_a_commit_of_the_default_branch`).

## Impostazioni di GitHub (configurate dall'utente il 9 dicembre 2026)

Verificate da qui con l'API (`rulesets`, controlli dei commit) e con prove reali:

- **Ruleset «Prottect main - Trivela»** su `refs/heads/main`, attiva, nessuno in bypass: niente cancellazione, niente force push, PR obbligatoria (0 approvazioni), controlli obbligatori `web`, `data` e `verify` dell'app GitHub Actions (id 15368), branch aggiornato rispetto a `main` prima del merge.
- **Actions:** permessi predefiniti dei workflow in sola lettura (ogni workflow dichiara i suoi: `ci.yml` solo lettura, `data-verify.yml` scrittura sui contenuti per la prerelease di prova, `data-platform.yml` scrittura su contenuti, PR e Actions); GitHub Actions può creare pull request; auto-merge spento.

**PR aperte dal bot.** Una PR aperta o aggiornata con il `GITHUB_TOKEN` non fa partire nessun workflow `pull_request` (regola di GitHub contro le esecuzioni a catena). Il job candidate quindi:
1. avvia `ci.yml` e `data-verify.yml` sul branch `dati/aggiornamento` con `workflow_dispatch`, l'unico evento che un `GITHUB_TOKEN` può far partire. I loro controlli si attaccano al commit della PR, ed è quello che la ruleset guarda;
2. aspetta che `web`, `data` e `verify` partano e finiscano su quel commit (`python -m trivela_data.platform pr-checks`, `prchecks.py`), legge le regole di `main` dall'API e scrive l'esito nel riepilogo del job. Se un controllo obbligatorio non parte, il job fallisce e GitHub te lo segnala: non resta una PR che non si può unire senza che nessuno lo sappia.

**Esiti contati da `prchecks.py`.** Conta solo un esito `success` di una run di GitHub Actions (app 15368) sul commit di testa della PR. La ruleset di GitHub tratta come superato anche un controllo `skipped` o `neutral`; `prchecks` no: un controllo saltato, neutro, annullato o scaduto non ha verificato nulla e fa fallire il job, anche quando la candidate chiede motivazioni (`--allow-failed`, che tollera solo un `failure` vero). Non contano nemmeno le run di un altro commit, e se la PR cambia testa mentre si aspetta, il job fallisce invece di riportare l'esito del commit vecchio.

**Run in attesa di approvazione** (`action_required`). Quando il bot apre o aggiorna la PR, GitHub può registrare run `pull_request` in attesa di approvazione. Non sono controlli obbligatori e non bloccano il merge: i controlli obbligatori vengono dalle run `workflow_dispatch` del passo 1. Non serve approvarle.

Se `main` va avanti mentre la PR del bot è aperta, la ruleset chiede di aggiornare il branch: il pulsante «Update branch» è un'azione tua, quindi fa partire i controlli normalmente. In alternativa basta aspettare la candidate del giorno dopo, che ricrea il branch da `main`.

**Perché `verify` ha un workflow suo.** Per GitHub un job saltato dalla sua condizione `if:` risulta «superato». Se `verify` stesse in `data-platform.yml`, ogni esecuzione di candidate o approve lascerebbe sul commit un `verify` saltato, cioè superato. `data-verify.yml` contiene solo `verify`, senza condizioni, e gira su ogni PR senza filtri di percorso. Lo stesso vale per `web` e `data` in `ci.yml`. `data/tests/test_workflows.py` impedisce di tornare indietro.

**Branch di prova.** La prova reale del job candidate (run 48427363973, PR #39 chiusa) ha lasciato il branch `dati/aggiornamento`, che questa sessione non può cancellare. È innocuo, perché la candidate lo ricrea da `main` a ogni esecuzione, ma si può cancellare dalla pagina Branches.

**Prima del merge della PR 38** `main` non ha ancora `data-verify.yml`: una PR diversa dalla 38 aperta adesso non riceverebbe il controllo `verify` e resterebbe bloccata. Dopo il merge ogni PR lo riceve, perché i workflow `pull_request` girano sul commit di unione con `main`.

## Diagnosi e baseline (M00, dicembre 2026)

- Perché le esecuzioni giornaliere erano bloccate e come è stato corretto: `reports/m00-diagnosi.md`.
- Fotografia dei dati prima dell'espansione: `reports/m00-baseline.md`.
- Proposta delle attività M01–M05: `reports/m00-roadmap.md`.
- Reep risponde 404 dal 18 dicembre 2026: la fonte è facoltativa e resta alla versione approvata (`fallback` nel riepilogo). Quando torna, va verificato il nuovo indirizzo degli scarichi.

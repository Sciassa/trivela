# Licenze e rischi

Questo documento non è un parere legale: riporta cosa dichiarano le fonti, cosa fa Trivela e le questioni aperte.

## Transfermarkt (dataset `dcaribou/transfermarkt-datasets`)

- **Cosa dichiara la fonte:** l'autore del dataset lo pubblica con licenza CC0. I dati però sono raccolti da transfermarkt.com, i cui termini riservano i diritti sui contenuti. In più, nell'Unione europea le banche dati godono di un diritto *sui generis*.
- **Rischio:** la CC0 dichiarata dall'autore del dataset potrebbe non coprire i diritti di Transfermarkt. La ridistribuzione dei dati grezzi non è chiarita.
- **Cosa fa Trivela (invariato rispetto a prima):** usa il dataset pubblicato (mai il sito, CLAUDE.md invariante 9) per generare pacchetti di domande derivati. La piattaforma **non estende la pubblicazione**:
  - il file grezzo e le sue tabelle silver e gold non vanno mai nella release pubblica (`mirror_public=False`, controllo `policy.no_public_mirror_of_restricted`);
  - della fonte si pubblicano solo versione e checksum;
  - le righe del crosswalk identificate da un *nome* Transfermarkt (allenatori, arbitri, stadi) restano fuori dalla release (`release.PRIVATE_CROSSWALK`), perché si ricostruiscono dal file;
  - restano nella release gli ID numerici dei giocatori, delle squadre e delle partite e i loro collegamenti, che Reep pubblica già in CC0.
- **Conseguenza per l'archiviazione:**
  - la copia primaria resta quella della fonte;
  - la cache di Actions, privata del repository e mai pubblica, tiene al massimo le ultime due versioni del file. Serve per accelerare e per ricostruire esattamente la versione approvata dopo un merge;
  - se la fonte sparisse resterebbero i pacchetti già generati (in git), le release approvate (metadati, crosswalk, copertura, dati dell'app) e la cache, fino a 7 giorni dall'ultimo uso.

  Un archivio permanente del file grezzo è possibile solo in un luogo privato, e **richiede una tua decisione**: anche una copia cifrata in una release pubblica è una pubblicazione del file.

## Fonti aperte

| Fonte | Licenza | Obblighi | Nella release pubblica |
|---|---|---|---|
| Reep Register | CC0 1.0 | nessuno (si cita per cortesia) | solo gli alias e i collegamenti delle entità maschili ancorate a Transfermarkt; **mai il registro grezzo** (elenca anche il calcio femminile) |
| openfootball (world, leagues) | CC0 1.0 / pubblico dominio | nessuno | silver e bronze, solo per le competizioni maschili dell'elenco rivisto |
| Wikidata | CC0 1.0 | nessuno | righe del silver: premi (solo uomini), date di nascita, carriere; **mai** il nome Transfermarkt degli allenatori, chiave di `managers.json` (colonna svuotata) |
| Fjelstul World Cup Database | CC BY-SA 4.0 | attribuzione, stessa licenza per i derivati | nessun bronze: vedi sotto |
| Wikimedia Commons | per file | attribuzione nel manifest degli asset (SPEC §0.8) | già nel repository |

## Cosa va in una release pubblica (B2, `trivela_data/platform/licensing.py`)

Una release del repository è pubblica: tutto ciò che contiene deve essere ridistribuibile con la licenza dichiarata. La regola è un **elenco esplicito**, controllato prima di ogni caricamento e di nuovo sulla copia riscaricata (`licensing.check_package`):

- **ogni file** ha un nome previsto (`allowed_asset`) e nel `release-manifest.json` una riga di licenza e provenienza;
- **tabelle silver**: solo le coppie (fonte, tabella) di `PUBLIC_SILVER`, da fonti con `mirror_public`. Le colonne che vengono da una fonte non ridistribuibile si svuotano (`coaches.name` di Wikidata, che è il nome Transfermarkt). Una coppia non dichiarata blocca il pacchetto: una tabella nuova si pubblica solo dopo averne scritto la licenza;
- **crosswalk**: mai le righe identificate da un nome Transfermarkt (`PRIVATE_CROSSWALK`);
- **bronze** (`bronze-<fonte>-<versione>`): solo openfootball world e leagues (`BRONZE_PUBLIC`), file per file: testo delle sole competizioni maschili rivedute e licenza. Le ragioni delle esclusioni sono in `BRONZE_EXCLUDED`:
  - **nessun bronze per i file di `data/static`**: sono già versionati da git (il commit li fissa) e alcuni mescolano fonti;
  - `intl_lineups.json` contiene i Mondiali di Fjelstul (CC BY-SA 4.0), gli Europei di bokamosho98 (licenza non dichiarata) e i nomi e le date di nascita di Transfermarkt (`tm_names`): nessuna licenza unica vale per tutto il file, quindi non si pubblica come bronze di nessuna fonte;
  - per lo stesso motivo restano fuori `managers.json` (chiavi = nomi Transfermarkt) e `openfootball_wc2026.json` (controllato su Transfermarkt);
- **perimetro maschile**: il pacchetto non passa se contiene dati femminili ([perimeter.md](perimeter.md)).

I test di `test_platform_perimeter.py` impediscono di pubblicare di nuovo un pacchetto con provenienza o licenza incoerenti: file condivisi, tabelle non dichiarate, colonne non svuotate, file senza licenza.

## Fonti riservate o non verificate

- **StatsBomb Open Data:** l'uso è libero, con attribuzione, sotto il loro accordo d'uso, che non è una licenza aperta. Per ora resta in valutazione: sandbox, mai gold, mai release pubblica. Prima di passare in produzione vanno riletti i termini di ridistribuzione.
- **Open-Matchday:** licenza non commerciale. Solo valutazione locale, mai nella pipeline programmata.
- **bokamosho98/EURO-1960-2024, luukhopman/football-logos:** licenza non dichiarata. Si usano per decisione dell'utente già registrata (SPEC §0.8, §0.10) e non vengono ripubblicati.

## API commerciali (API-Football, Sportmonks)

I termini vietano la rivendita e non concedono la licenza di pubblicare i dati in un'app o in un sito. Gli adattatori sono pronti ma **disattivati**, e partono solo se sono vere tutte e tre le condizioni:

1. un accordo scritto che copra l'uso di Trivela, registrato in `agreement_ref`;
2. una decisione dell'utente nella SPEC;
3. una chiave nei secret della CI.

Non si acquista nulla.

## Siti vietati

Sofascore, Flashscore, Diretta e OneFootball sono nel registro come `prohibited`: niente scraping, niente endpoint privati, niente aggiramento di protezioni. Nessun adattatore può esistere, e lo verifica un test.

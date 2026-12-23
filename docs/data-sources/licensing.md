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
| Wikidata | CC0 1.0 | nessuno | righe del silver: premi (solo uomini), date di nascita, carriere; **mai** il nome Transfermarkt degli allenatori, a cui la data è abbinata nel silver (colonna svuotata) |
| Fjelstul World Cup Database | CC BY-SA 4.0 | attribuzione, stessa licenza per i derivati | nessun bronze: vedi sotto |
| Wikipedia in inglese (voci degli Europei) | CC BY-SA 4.0 | attribuzione, stessa licenza per i derivati | nessun bronze: il file adattato è nel repository |
| martj42/international_results, openfootball/euro (Europei 1960–2004) | CC0 1.0 | nessuno (si citano) | righe del silver; nessun bronze: il file è nel repository |
| Wikimedia Commons | per file | attribuzione nel manifest degli asset (SPEC §0.8) | già nel repository |

## Cosa va in una release pubblica (B2, `trivela_data/platform/licensing.py`)

Una release del repository è pubblica: tutto ciò che contiene deve essere ridistribuibile con la licenza dichiarata. La regola è un **elenco esplicito**, controllato prima di ogni caricamento e di nuovo sulla copia riscaricata (`licensing.check_package`):

- **ogni file** ha un nome previsto (`allowed_asset`) e nel `release-manifest.json` una riga di licenza e provenienza;
- **tabelle silver**: solo le coppie (fonte, tabella) di `PUBLIC_SILVER`, da fonti con `mirror_public`. Le colonne che vengono da una fonte non ridistribuibile si svuotano (`coaches.name` di Wikidata, che è il nome Transfermarkt). Una coppia non dichiarata blocca il pacchetto: una tabella nuova si pubblica solo dopo averne scritto la licenza;
- **crosswalk**: mai le righe identificate da un nome Transfermarkt (`PRIVATE_CROSSWALK`);
- **bronze** (`bronze-<fonte>-<versione>`): solo openfootball world e leagues (`BRONZE_PUBLIC`), file per file: testo delle sole competizioni maschili rivedute e licenza. Le ragioni delle esclusioni sono in `BRONZE_EXCLUDED`:
  - **nessun bronze per i file di `data/static`**: sono già versionati da git, con la licenza dichiarata file per file (vedi sotto);
  - bokamosho98 non è più una fonte (PR 38): gli Europei vengono da Wikipedia, CC BY-SA 4.0, nel file versionato `intl_lineups.json`;
- **perimetro maschile**: il pacchetto non passa se contiene dati femminili ([perimeter.md](perimeter.md)).

I test di `test_platform_perimeter.py` impediscono di pubblicare di nuovo un pacchetto con provenienza o licenza incoerenti: file condivisi, tabelle non dichiarate, colonne non svuotate, file senza licenza.

## File del repository (`data/static`)

Anche il repository è pubblico. Ogni file di `data/static` dichiara provenienza, licenza e base di pubblicazione in `licensing.REPO_STATIC`. Un file nuovo senza dichiarazione fa fallire `test_every_static_file_has_a_declared_licence`.

| File | Provenienza | Licenza | Base |
|---|---|---|---|
| `intl_lineups.json` | Fjelstul World Cup Database (Mondiali 2006–2022) e Wikipedia in inglese (Europei 2008–2024, 41 voci a revisioni fissate), adattati: ID Transfermarkt, nomi dei ruoli | CC BY-SA 4.0 | attribuzione, licenza e versione esatta di ogni input nel file (`licence`, `about`) |
| `club_history.json` | Wikipedia in italiano (1.989 voci di stagione dei club a revisioni fissate) e Wikidata (identità), adattati: tabellini riconciliati fra le due voci | CC BY-SA 4.0 (Wikidata: CC0) | attribuzione, licenza, titolo, revid e sha256 di ogni voce nel file (`about`, `pages`) |
| `managers.json` | Wikidata: QID, data di nascita, etichette en/it normalizzate | CC0 1.0 | nessun nome Transfermarkt: l'abbinamento si fa alla lettura |
| `awards.json`, `wd_careers.json` | Wikidata | CC0 1.0 | premi solo per gli uomini; gli ID Transfermarkt sono identificativi di Wikidata |
| `openfootball_wc2026.json` | openfootball/worldcup, file analizzati | CC0 1.0 | licenza aperta |
| `euro_history.json` | martj42/international_results e openfootball/euro, a commit fissati, adattati | CC0 1.0 | licenza aperta; solo le 12 edizioni maschili elencate. Le date di nascita usate per collegare le persone vengono da file CC BY-SA e **non** sono copiate qui |
| `photos.json`, `assets_sources.json`, parte di `crests.json` | Wikimedia Commons e Wikidata (metadati) | per file | attribuzione per file |
| `logos_map.json`, loghi in `crests.json` | luukhopman/football-logos | non dichiarata | **decisione dell'utente** (SPEC §0.8, CLAUDE.md inv. 16), invariata |
| `club_short.json`, `blacklist.json` | Trivela | progetto | contenuto proprio |

**Analisi del dicembre 2026.**
- `intl_lineups.json` conteneva insieme i Mondiali di Fjelstul (CC BY-SA 4.0, ridistribuibili con attribuzione) e gli **Europei di bokamosho98** (215 partite, 134 persone e 14 nomi di marcatori). bokamosho98 non dichiara alcuna licenza, quindi tutti i diritti restano riservati: quei dati **non si ridistribuiscono**.
  - Una prima correzione li ricostruiva in privato dal commit fissato. Non bastava: usare una fonte senza licenza, anche in privato, non dà il diritto di pubblicare le domande che se ne ricavano.
  - **Soluzione definitiva (PR 38, decisione dell'utente):** bokamosho98 è tolto del tutto. Gli Europei vengono dalle voci della Wikipedia in inglese (CC BY-SA 4.0, come Fjelstul), lette a revisioni fissate (`wp_euro.py`). Il file torna unico e interamente pubblico, con le due attribuzioni.
  - I nomi e le date di nascita vengono dalle due fonti, non da Transfermarkt; di Transfermarkt ci sono solo gli ID (partite, club, giocatori), usati come riferimenti.
  - Dati: 215 partite degli Europei, tutte con le due formazioni (prima 185). Ogni differenza dei contenuti rispetto a `main` è elencata con le prove in [pr38-differenze.md](../data-pipeline/reports/pr38-differenze.md), e ogni perdita ha un'eccezione motivata (SPEC §0.10).

**Come si rispettano gli obblighi di CC BY-SA 4.0 (Fjelstul e Wikipedia)** nei dati che l'app e il repository distribuiscono:
- **attribuzione:** autore (Joshua C. Fjelstul; gli autori delle voci di Wikipedia), titolo e link della fonte, nome e URI della licenza (`https://creativecommons.org/licenses/by-sa/4.0/`), dichiarazione delle modifiche («dati modificati: abbinati a Transfermarkt»). Stanno nelle fonti del manifest dei pacchetti, mostrate nella pagina «Fonti e verifica» dell'app, e nelle fonti di ogni domanda che li usa;
- **versione esatta:** commit di Fjelstul, titolo, revid e sha256 di ognuna delle 41 voci di Wikipedia in `intl_lineups.json` (`about`), pubblico nel repository;
- **stessa licenza:** `intl_lineups.json`, `club_history.json` e le domande che ne derivano sono dichiarati CC BY-SA 4.0 (`licence` del file, manifest);
- **nessun vincolo aggiunto:** il file e i pacchetti sono pubblici, senza DRM e senza condizioni ulteriori.

Le altre fonti delle stesse domande (gli ID e i tabellini di Transfermarkt) non diventano CC BY-SA: restano citate come fonti separate, e nessun loro contenuto viene ripubblicato in `intl_lineups.json`.
- `managers.json` usava come chiave il nome dell'allenatore scritto come nel dataset Transfermarkt. Ora contiene solo dati Wikidata (QID, data, etichette). L'abbinamento ai nomi dei referti avviene alla lettura, con lo stesso risultato per tutti i 3.841 allenatori. Tutte le 3.813 etichette sono state verificate su Wikidata.
- Le versioni precedenti dei due file restano nella **storia git** del repository: non si riscrive la storia.

## Fonti riservate o non verificate

- **StatsBomb Open Data:** l'uso è libero, con attribuzione, sotto il loro accordo d'uso, che non è una licenza aperta. Per ora resta in valutazione: sandbox, mai gold, mai release pubblica. Prima di passare in produzione vanno riletti i termini di ridistribuzione.
- **Open-Matchday:** licenza non commerciale. Solo valutazione locale, mai nella pipeline programmata.
- **bokamosho98/EURO-1960-2024:** licenza non dichiarata e dati copiati da UEFA.com. **Non è più una fonte** (PR 38): sostituito da Wikipedia. Le sue versioni precedenti restano solo nella storia git e nelle cache private, mai in una release.
- **luukhopman/football-logos:** licenza non dichiarata. I loghi si usano in Indovina lo Stemma per decisione dell'utente (SPEC §0.8).
  - Le immagini sono servite dall'app e `logos_map.json` sta nel repository, come deciso: è l'unica eccezione di questo tipo.
  - Non vanno mai nelle release della piattaforma.

## API commerciali (API-Football, Sportmonks)

I termini vietano la rivendita e non concedono la licenza di pubblicare i dati in un'app o in un sito. Gli adattatori sono pronti ma **disattivati**, e partono solo se sono vere tutte e tre le condizioni:

1. un accordo scritto che copra l'uso di Trivela, registrato in `agreement_ref`;
2. una decisione dell'utente nella SPEC;
3. una chiave nei secret della CI.

Non si acquista nulla.

## Siti vietati

Sofascore, Flashscore, Diretta e OneFootball sono nel registro come `prohibited`: niente scraping, niente endpoint privati, niente aggiramento di protezioni. Nessun adattatore può esistere, e lo verifica un test.

# Modello dati della storia del calcio

Codice: `data/trivela_data/global_history/` · schema: `schema.sql` · file: `data/warehouse/history.duckdb` (mai versionato, si ricostruisce con un comando).

Il magazzino storico è **sperimentale**: legge ciò che la piattaforma ha già (SPEC §0.14–§0.18) e le fonti nuove, e non scrive nulla nei pacchetti dei giochi, nella baseline o nelle release.

## Due livelli

| Livello | Che cosa contiene | Regola |
|---|---|---|
| `claim.*` | ciò che **ogni fonte** dice: partite, gol, formazioni, cartellini, rigori, statistiche, tabelle stagionali | una riga per fonte e record; una fonte non modifica mai la riga di un'altra |
| `main.*` | **una riga per partita reale**, scelta tra le dichiarazioni con regole scritte (`reconcile.py`) | dichiara da quale fonte viene ogni scelta e quante origini indipendenti la confermano |

`conflict` conserva ogni disaccordo su data, punteggio, rigori e marcatori, con la decisione presa; `contested` dice quali gol e di chi. `coverage` è la matrice di completezza.

## Provenienza di un fatto

Dalla partita si risale alla fonte senza ambiguità: `match.score_source`, `goal_source`, `lineup_source`, `card_source` → `claim.match(source_id, key)` → `document(source_id, doc)` con titolo, revisione o commit e sha256 → `source` con versione, licenza, verdetto (`publishable` o `verify_only`), origine e attribuzione.

`source.origin` serve a non contare due volte lo stesso testimone: due archivi copiati dallo stesso sito hanno la stessa origine, e `n_origins` conta le origini, non i file. Quando le voci delle due squadre raccontano la stessa partita, la seconda versione sta in una fonte a parte (`wikipedia_it_clubs_2`), con la stessa origine: serve a trovare gli errori, non a confermare.

## Valori ignoti

Un valore ignoto è `NULL`, mai zero. In particolare:

- `claim.match.goals_told`: `complete` solo se i marcatori elencati danno esattamente il punteggio, altrimenti `incomplete` o `none`;
- `claim.goal.kind`: `''` gol su azione, `p` rigore, `o` autogol, `NULL` se la fonte **non dice** se era un rigore (Elvidge);
- `claim.match.lineup_told`: `complete` solo con undici titolari per parte;
- il punteggio comprende i supplementari ed esclude i rigori finali; `ft_*` (90 minuti) c'è solo se la fonte lo dice.

## Entità

**Competizioni** (`comps.py`): 37 codici. Le identità storiche restano distinte (Coppa dei Campioni ≠ Champions League, Division 1 ≠ Ligue 1, First Division ≠ Premier League); `family` permette di leggerle insieme quando serve. Ogni edizione ha il numero di partite attese ricavato dal **formato** (squadre e gironi, `SIZE`, `SPECIAL`), non da ciò che abbiamo acquisito.

**Squadre**: identità, in ordine, da ID Transfermarkt, elemento Wikidata, chiave propria della fonte. Un nome diventa una squadra conosciuta solo in tre modi (`clubs.py`): tabella controllata a mano, nome esatto di una sola squadra viva in quel Paese e in quell'anno, oppure **impronta dei risultati** (almeno 12 partite della stagione e il 90% con stessa data, lato e punteggio). Dopo la lettura due identità si uniscono anche quando hanno giocato contro lo stesso avversario, nello stesso giorno e con lo stesso risultato (`by_fixtures`, `by_opponent`). Mai per somiglianza.

**Persone**: ID Transfermarkt, elemento Wikidata (`P31` persona e `P21` maschio), oppure chiave della fonte. Il collegamento di un nome chiede nome **e** squadra **e** stagione (militanze di Wikidata). Un nome che può indicare due persone resta separato. Tre prove uniscono due identità dopo la lettura (`reconcile.py`):

- **lo stesso gol** (`by_goals`): due fonti, stessa partita, stesso lato. Con il nome intero basta un gol; con il solo cognome ne servono due allo stesso minuto, e almeno il 90% dei gol deve indicare la stessa persona;
- **la stessa nazionale** (`by_nation`): nome intero uguale, un solo omonimo in quella nazionale entro sei anni;
- **l'elemento Wikidata** a cui rimanda la voce, controllato: persona e uomo. Gli altri sono in `not_men.json` e non entrano.
- **il nome nella rosa del club** (Wikidata, `squad_names.csv`): un solo uomo con quel nome, in quel club, in quegli anni. Un gol fuori dall'età dell'uomo passa a un omonimo senza identità (`born.csv`).

## La stessa partita

Due dichiarazioni sono la stessa partita se coincidono competizione, stagione e le due squadre, e l'abbinamento è unico: unica gara di quella coppia su quel campo, oppure la data più vicina entro 40 giorni (rinvii). Ripetizioni, spareggi e ritorni sono partite diverse. In campo neutro la coppia può essere scritta al contrario, solo nello stesso giorno.

- **Girone all'italiana** (`comps.round_robin`): una partita sola per coppia e campo; una seconda data è una data sbagliata.
- **Data fuori stagione** (`comps.in_season`, dal 15 giugno al 31 agosto dell'anno dopo): vale «ignota».
- **Una partita, un'edizione** (`reconcile.one_day`): stesse squadre, stesso giorno e stesso risultato sotto due competizioni o due edizioni sono una partita. Decide la voce dell'edizione, poi il numero di origini, poi `PRIORITY`.
- **Partite di campionato lette nelle voci dei club**: entrano solo se la griglia dei risultati ha quella partita con quel punteggio; una voce con tre o più risultati sbagliati si scarta intera.

Stati (`status`): `played`, `awarded` (a tavolino), `abandoned`, `void`, `not_played`. Una partita a tavolino conta per la classifica, mai per i gol dei giocatori.

## Scelta tra fonti discordi

1. Più origini indipendenti contro una: vince la maggioranza, e il disaccordo resta scritto.
2. Una contro una sul **punteggio**: `score_state = 'conflict'`, la partita non entra in nessuna statistica che usa il punteggio.
3. Una contro una sulla data: vale l'ordine `PRIORITY`, il disaccordo resta scritto.

4. Due elenchi completi di marcatori che danno lo stesso gol a due persone: vale l'elenco della fonte scelta e quel gol, non tutta la partita, è «conteso». Una grafia diversa dello stesso nome non è un disaccordo.

Nessun valore si media e nessun gol si aggiunge per far tornare un totale.

## Quando due righe sono la stessa partita, lo stesso club o la stessa persona

- **Partita scritta al contrario**: in una coppa, lo stesso risultato rovesciato e senza giorno («Lille–Lorient 1-0» per «Lorient–Lille 0-1») è la stessa partita se nessuna fonte le ha tutte e due (`reconcile.turned`). Andata e ritorno stanno sempre insieme nella stessa fonte.
- **Mese o anno sbagliato**: due voci della stessa lingua con la stessa partita a un mese (o un anno) di distanza sono una partita (`club_articles.wrong_day`). Un pareggio può essere stato rigiocato sullo stesso campo, quindi lì vale solo lo stesso giorno di un altro mese.
- **Club diversi**: due club che una fonte fa giocare lo stesso giorno in due partite non si uniscono mai, anche se un'altra fonte li confonde.
- **Seconda squadra**: «St. Pauli II» collegato alla voce del St. Pauli è la seconda squadra. Le riserve note solo da un collegamento stanno in `data/history/clubs_linked.csv`: hanno un'identità, ma nessun nome porta a loro.
- **Una persona con due identificativi**: un elemento Wikidata senza Transfermarkt e un profilo Transfermarkt senza elemento sono la stessa persona se hanno lo stesso nome, almeno due gol uguali (partita, lato, minuto) e nessun altro candidato (`reconcile.by_bridge`).
- **Solo uomini**: la ricostruzione si ferma con un errore se una partita ha una squadra femminile (`clubs.WOMEN`); le persone collegate si controllano su Wikidata con il comando `men`.

Un club **senza nessun identificatore** prende quello del solo club dello stesso Paese che ha lo stesso nome intero (`by_name`), se non hanno mai due partite nello stesso giorno e non passano più di quindici anni fra le due storie. Non vale per il campionato italiano prima del 1929, dove un nome poteva essere di tre società.

## Stati della matrice

| Stato | Quando |
|---|---|
| `COMPLETE` | tutte le partite attese (numero noto dal formato) hanno il dato, da una fonte pubblicabile |
| `PARTIAL` | solo alcune |
| `MISSING` | nessuna, e non è noto un motivo per cui non esista: è lavoro da fare |
| `CONFLICTING` | tutte, ma su alcune le fonti si contraddicono senza maggioranza |
| `UNVERIFIED` | tutte quelle che abbiamo, ma non si sa ancora quante dovrebbero essere |
| `NOT_RECORDED` | non registrato all'epoca: solo con una prova scritta in `coverage.NOT_RECORDED` |
| `NOT_APPLICABLE` | non poteva esistere (cartellini prima del 1970, cambi prima del 1965) |
| `SOURCE_UNAVAILABLE` | una fonte nota lo ha e da qui non si raggiunge (`coverage.UNREACHABLE`) |
| `LICENSE_RESTRICTED` | lo abbiamo solo da fonti che servono per le verifiche e non si possono pubblicare |

Domini misurati: risultato, data, marcatori, minuti, assist, formazioni (delle due squadre, o di almeno una), cambi, cartellini, arbitro, stadio, spettatori, allenatori, statistiche avanzate.

Per le coppe UEFA con gironi o fase campionato le partite attese vengono dal **regolamento** (`cup_format.regulation`) e contano solo il torneo principale. Preliminare o torneo principale lo decide la **data** (`reconcile.phases`), non il titolo della tabella di una fonte. Se le partite trovate sono più di quelle del regolamento, il numero atteso resta ignoto e il motivo è scritto.

## Viste statistiche (`stats.py`)

| Vista | Definizione | Esclusioni |
|---|---|---|
| `v_goal` | ogni gol della dichiarazione scelta per la partita; `sure` se i marcatori danno il punteggio e nessun altro elenco completo dà quel gol a un altro | partite a tavolino, annullate o con punteggio conteso |
| `v_scored` | gol di un giocatore per squadra ed edizione | autogol e rigori finali |
| `v_gap` | partite di una squadra ed edizione con almeno un gol senza marcatore certo | |
| `v_app` | giocatore sceso in campo (titolare o subentrato) | le squadre senza i loro undici titolari |
| `v_control` | gol contati contro tabella stagionale della fonte | serve solo da controllo |

Un totale è un numero solo se la sua finestra non ha partite aperte; altrimenti è «almeno N, con M partite aperte» (`stats.total`). A pari merito la posizione è la stessa.

## Il punto di vista dei club

| Tabella | Contenuto | Modulo |
|---|---|---|
| `participation` | ogni stagione di massima divisione di ogni club, dagli elenchi delle partecipanti; `status` dice quante letture indipendenti la confermano | `census` |
| `cup_edition` | partite attese di ogni edizione di coppa e da dove viene il numero | `cup_format` |
| `fact` | una riga per partita, con ogni dominio e la sua pubblicabilità | `coverage` |
| `lineup_check` | perché una formazione non è valida (non undici, un nome ripetuto, lo stesso uomo da due parti) | `coverage` |
| `club_match`, `club_season`, `club_total` | la matrice vista da ogni club | `club_coverage` |
| `cup_run` | come ogni club di massima divisione è uscito dalle coppe del suo Paese: chiuso, aperto, senza vincitore, gironi, assente | `club_coverage` |

Regole:

- **La pubblicabilità è di un fatto, non di una partita**: il risultato può venire da una fonte libera e il numero degli spettatori da una solo per verifica.
- **Assist completi** solo se ogni gol che può averne uno lo dichiara; altrimenti «almeno uno». Un rigore, un autogol o un gol senza assist dichiarato non sono la stessa cosa di un dato mancante.
- **Formazioni complete** solo con undici titolari diversi per parte e nessuno da tutte e due. Due uomini con lo stesso cognome che la fonte scrive uguale restano due posti, uno dei quali senza identità (`reconcile.one_place`).
- **Marcatore noto e marcatore identificato** sono due domini: «Rossi» completa il tabellino, non la carriera di un Rossi.
- **Società**: `club_spells.csv` dice in quali stagioni un elemento delle fonti è in realtà un'altra società; `club_same.csv` unisce due elementi della stessa.
- **Partite attese di una coppa**: dal formato (supercoppa), dal numero dichiarato dalla voce o dal numero di iscritte con il tabellone chiuso. Un tabellone senza buchi, da solo, non basta.

`python -m trivela_data.global_history club "Casale"` risponde per qualunque club alle stesse domande (bilancio, marcatori, presenze, allenatori, avversari, vittorie più larghe) e dichiara per ognuna lo stato: `CLOSED`, `AT_LEAST` o `UNKNOWN`. `--family` aggiunge le società di prima e di dopo, e lo dice.

## Niente si perde

`python -m trivela_data.global_history parity` confronta la ricostruzione con l'ultima accettata (`data/history/warehouse_baseline.json.gz`), edizione per edizione e fonte per fonte, compresi i gol dei giocatori di controllo. Un calo è una perdita finché `data/history/parity_exceptions.csv` non lo spiega. `--accept` scrive la baseline nuova solo se non resta nessuna perdita senza motivo.

## Interrogare il magazzino

```bash
cd data && uv run python -m trivela_data.global_history build
```

```bash
cd data && uv run python -m trivela_data.global_history query "select season, state, complete, expected from coverage where comp='ITA.CUP' and domain='scorers' order by season"
```

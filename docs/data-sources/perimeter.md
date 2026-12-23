# Perimetro: solo calcio maschile

Requisito tassativo dell'utente: Trivela tratta **esclusivamente il calcio maschile**. La regola vale per ogni fonte e per ogni livello: bronze pubblico, silver, gold, pacchetti dei giochi e release.

Il criterio è prudente. Un record entra solo se un **dato strutturato** dice che è calcio maschile; la mancanza di informazione non basta mai. Le regole sono in `data/trivela_data/platform/perimeter.py`.

## Criteri per fonte

| Fonte | Prova del calcio maschile | Cosa resta fuori | Dove si applica |
|---|---|---|---|
| Transfermarkt (`dcaribou/transfermarkt-datasets`) | il dataset è quello del Transfermarkt maschile: 65 competizioni, nessuna con un nome femminile (controllo per parole sui nomi di competizioni e squadre) | — | silver, gold, controllo `perimeter.men_only` |
| Wikidata, premi (`awards.json`) | il vincitore ha **un solo** valore P21 (sesso o genere), «maschio» (Q6581097), e il premio non è classificato come calcio femminile (P2094 = Q606060) | donne, valore mancante, più valori, premi femminili | file statico (`awards.classify`), silver, giochi (`awards.trusted`, `men_rows`) |
| Wikidata, carriere e date degli allenatori | giocatori e allenatori abbinati per ID al dataset maschile di Transfermarkt | — | silver |
| openfootball world e leagues | la competizione è nell'elenco rivisto `platform/openfootball_men.json` (31 codici di `world`, 403 definizioni di `leagues`) e il suo nome non ha marcatori femminili | ogni altra competizione, **anche nuova**, finché non viene rivista e aggiunta all'elenco | download (bronze), silver, bronze pubblico |
| StatsBomb (solo valutazione) | `competition_gender == "male"` | `female` e genere mancante | sandbox, elenco delle partite |
| Reep | entità ancorata al dataset maschile di Transfermarkt e non marcata `women` da Reep | entità marcate `women`, anche se hanno un ID Transfermarkt; il registro grezzo non si ripubblica mai | crosswalk, alias |
| Formazioni internazionali (`intl_lineups.json`: Mondiali di Fjelstul, Europei di Wikipedia) | solo i tornei `WC-2006…2022` (anni dei Mondiali maschili; i femminili sono negli anni dispari) e le voci *UEFA Euro AAAA* degli Europei maschili (le femminili sono *UEFA Women's Euro*), con titoli fissati nell'elenco `wp_euro.titles` | — | generatori (invariati) |
| Europei 1960–2004 (`euro_history.json`: martj42/international_results) | il README della fonte dichiara «strictly men's full internationals» e la partita è in una delle 12 edizioni elencate in `euro_history.EDITIONS` (date, numero di partite, squadre e Paese ospitante) | ogni altra partita; un'edizione con partite o squadre diverse ferma la costruzione | costruzione del file, di nuovo nel caricamento del silver |
| Club italiani (`club_history.json`, Wikipedia in italiano) | solo le voci di stagione dei club dell'elenco rivisto `history/clubs.py`, tutti di calcio maschile; ogni persona collegata ha P21 «maschio» su Wikidata | sezioni e voci femminili o giovanili; un link a chi non è un uomo resta un nome senza identità | file statico (`history/store.py`), silver (`history.silver.check_men` ferma il caricamento) |

Un ID Transfermarkt **non è mai una prova**: anche le calciatrici hanno un ID Transfermarkt. Per i nomi di persona non si usa mai il controllo per parole, perché esistono calciatori di nome «Damen» o «Dames». Il controllo per parole (`WOMEN_MARKERS`) riguarda solo i nomi di competizioni e squadre, come seconda difesa.

## Record esclusi (dicembre 2026, versioni approvate)

| Fonte | Esclusi | Note |
|---|---|---|
| Wikidata, premi | **2**: 1 Pallone d'oro, 1 Scarpa d'oro | due calciatrici registrate su Wikidata con gli elementi dei premi maschili. Il file ne tiene solo il conteggio, mai il nome. Nessuna domanda cambia, perché non avevano un ID Transfermarkt |
| openfootball world | 0 file | tutti i 31 codici del commit approvato sono maschili e rivisti |
| openfootball leagues | 0 definizioni | le 403 definizioni del commit approvato sono maschili e rivedute |
| Reep | 0 collegamenti | nessuna entità `women` era ancorata a Transfermarkt. Il registro grezzo ha **76.818** entità `women` (e 1,4 milioni senza genere, quasi tutte partite): per questo non si ripubblica |
| StatsBomb | 13 competizioni su 80 `female` | escluse se la fonte viene attivata (oggi solo valutazione, mai pubblicata) |
| Transfermarkt | 0 | nessuna competizione o squadra con nome femminile |

Ogni run scrive `perimeter.md` nei rapporti (e nella PR della candidate) con gli esclusi di quella run.

## Controlli automatici

- `perimeter.men_only` (qualità, **bloccante**) cerca nel silver e nel sandbox:
  - nomi femminili di competizioni o squadre;
  - premi non classificati come maschili;
  - competizioni openfootball fuori elenco;
  - collegamenti a entità che Reep marca `women`.

  I premi senza il file classificato non si possono garantire, e anche questo è una violazione.
- `licensing.check_package` ripete gli stessi controlli su **ogni asset** di una release (Parquet e `trivela-open.duckdb`) prima del caricamento. Il bronze di openfootball si controlla file per file.
- Test in `data/tests/test_platform_perimeter.py`, con record maschili, femminili e di genere sconosciuto per ogni fonte.

## Aggiungere una competizione openfootball

Una competizione nuova a monte resta fuori e compare nel rapporto `perimeter.md`. Per accettarla, dopo averne verificato la natura:

1. aggiungila a `data/trivela_data/platform/openfootball_men.json`;
2. unisci la PR.

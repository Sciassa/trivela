# Modello dati canonico

Gli schemi completi sono in `data/trivela_data/platform/sql/silver_schema.sql` e `meta_schema.sql`.

## Identificatori

- **ID canonico:** `trv:<tipo>:<16 esadecimali>`, cioè i primi 64 bit di `sha256("<tipo>|<fornitore>|<id esterno>")` dell'identificatore che ha introdotto l'entità (la sua *ancora*). È deterministico, quindi ricostruendo il magazzino da zero gli ID non cambiano. Viene anche salvato in `meta.entity_external_ids`: un'entità tiene il suo ID anche quando arrivano altre prove, come un ponte di Reep o un secondo fornitore.
- **Tipi di entità:** `player`, `team` (club e nazionali), `competition`, `country`, `season`, `match`, `coach`, `referee`, `venue`.
- **Record** (eventi, righe di formazione, presenze, valutazioni, trasferimenti): hanno un ID canonico calcolato con la stessa formula, ma non entrano nel crosswalk. La chiave del fornitore resta nella provenienza della riga (`_src_key`, `_src_row`).
- **ID pubblici dell'app** (`tm:p:…`, `x:p:…`, `tm:c:…`, `comp:IT1`…): sono quelli che i generatori scrivono nei pacchetti e **non cambiano**. I generatori li ricavano dagli ID Transfermarkt del gold, che sono le righe `anchor` del fornitore `transfermarkt` nel crosswalk.

### Stati di un collegamento (`mapping_status`)

| Stato | Significato | Confidenza |
|---|---|---|
| `anchor` | l'ID che ha creato l'entità (Transfermarkt per tutto ciò che c'è nel suo dataset) | 1.0 |
| `bridged` | collegamento dichiarato da una fonte di identità (Reep), da una tabella controllata (`COMPETITION_MAP` di openfootball) o da una regola esplicita (stagione «2024/25» = stagione Transfermarkt «2024») | 0.9–1.0 |
| `corroborated` | collegamento confermato da una seconda fonte indipendente (QID Wikidata di Reep uguale a quello della query dei premi) | 0.95 |
| `candidate` | ipotesi, non usata | < 0.9 |
| `ambiguous` | la stessa entità esterna porta a due entità canoniche: niente fusione, va in `meta.data_conflicts` | 0.5 |
| `rejected` | escluso a mano | — |

Un collegamento non si inventa mai da un nome simile: niente fuzzy matching.

## Silver

| Tabella | Contenuto | Fonti oggi |
|---|---|---|
| `countries`, `competitions`, `seasons`, `competition_seasons` | contesto | Transfermarkt, openfootball (world, leagues) |
| `teams`, `club_profiles`, `national_team_profiles` | squadre (club, nazionali, «solo citate») e profili | Transfermarkt, openfootball |
| `players`, `coaches`, `referees`, `venues` | persone e luoghi | Transfermarkt, Wikidata (date di nascita degli allenatori) |
| `matches`, `match_teams` | partite, con il punto di vista di ogni squadra | Transfermarkt, openfootball world |
| `match_events`, `lineups`, `appearances` | eventi, formazioni, presenze | Transfermarkt |
| `player_valuations`, `player_transfers` | valori e trasferimenti | Transfermarkt |
| `player_team_spells` | carriere da Wikidata, cioè prove morbide (SPEC §0.13) | Wikidata (`data/static/wd_careers.json`) |
| `awards` | Pallone d'oro, Scarpa d'oro | Wikidata (`data/static/awards.json`) |
| `trophies` | modellata ma ancora vuota: nessuna fonte con licenza per gli albi d'oro | — |
| `entity_aliases` | alias dei fornitori e di Wikidata, solo come prova d'identità: il correttore non li usa (SPEC §10.3) | Reep |

Viste derivate, come gol, cartellini, statistiche per partita, storie squadra-giocatore e carriere: si ottengono in SQL da `match_events`, `appearances`, `lineups` e `player_transfers`. Il gold di compatibilità ne espone già le forme che i generatori usano.

Ogni riga porta:

- `_source`: l'ID della fonte nel registro;
- `_version`: la versione della fonte;
- `_src_row`: la riga nel file originale, che permette di ricostruire l'ordine;
- `_src_key`: la chiave del record nel fornitore, solo per i record.

## Meta

| Tabella | Contenuto |
|---|---|
| `schema_version` | versione dello schema |
| `source_registry`, `source_datasets` | il registro delle fonti ([source-registry.md](../data-sources/source-registry.md)) |
| `source_releases` | ogni versione mai vista di ogni fonte: riferimento della fonte (ETag, commit, stamp), commit, `data_as_of`, checksum, dimensione |
| `source_ingestions` | ogni tentativo (`ok`, `unchanged`, `failed`, `skipped`), con `retrieved_at`, errore, numero di record, licenza |
| `source_watermarks` | ultima versione caricata per fonte, per gli aggiornamenti incrementali |
| `entity_external_ids` | crosswalk tra ID canonico e ID dei fornitori, con stato, confidenza, fonte della prova e date |
| `data_conflicts` | disaccordi tra fonti, mai risolti in automatico |
| `data_quality_results` | esito di ogni controllo per run |
| `pipeline_runs` | storia delle run: passi, commit git, `retrieved_at`, `data_as_of`, `published_at`, tag della release |
| `coverage` | matrice di copertura per fonte, competizione e stagione |

## I tre tempi

| Campo | Significato | Esempio |
|---|---|---|
| `retrieved_at` | quando abbiamo scaricato | 2026-12-07T21:47:23Z |
| `data_as_of` | il fatto più recente contenuto nei dati (per Transfermarkt, l'ultima partita) | 2026-07-06 |
| `published_at` | quando una release li ha resi pubblici, dopo la verifica | data della release |

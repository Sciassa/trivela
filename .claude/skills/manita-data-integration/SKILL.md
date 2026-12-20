---
name: manita-data-integration
description: Integrare o aggiornare una fonte nella piattaforma dati di MANITA (bronze, silver canonico, ID e crosswalk, gold, controlli, pipeline automatica). Usare dopo un audit approvato, quando si scrive o si modifica un adattatore, un file di data/static o il caricamento nel silver.
---

# Integrare una fonte

Prima l'audit (`manita-source-audit`) e la decisione del proprietario in `SPEC.md`. Poi, nell'ordine:

## 1. Registro e licenze

- `platform/registry.py`: fonte con licenza, `redistribution`, `mirror_public`, `essential`, domini. Estendere una fonte esistente invece di crearne una seconda per gli stessi dati (i Mondiali storici stanno nella fonte `fjelstul_worldcup`, non in una nuova).
- `platform/licensing.py`: ogni file di `data/static` in `REPO_STATIC`; ogni coppia (fonte, tabella) pubblicabile in `PUBLIC_SILVER`. Ciò che non è dichiarato ferma il pacchetto.

## 2. Bronze

- Un adattatore (`platform/adapters/`) con `discover`, `fetch`, `pin`: versione immutabile per checksum, e capacità di riottenere la versione approvata.
- I file già nel repository passano da `StaticFiles` (`adapters/static.py`) e, se si rigenerano da soli, da `static_refresh.py`.
- **Perimetro all'ingresso**: le righe fuori perimetro si scartano mentre si legge la fonte, prima di scrivere qualsiasi file persistente (`wc_history.TOURNAMENTS` è un elenco esplicito di ID, non un filtro per anno).

## 3. Silver

- Tabelle canoniche di `platform/sql/silver_schema.sql`; non aggiungere tabelle se ne esiste una adatta.
- Ogni riga porta `_source`, `_version`, `_src_row` e, dove c'è, `_src_key` (la chiave del record originale).
- `delete_source_rows` prima di ricaricare; tutto dentro la transazione di `ingest_one`.
- I dati di una fonte sono le sue righe nel silver: `crosswalk_only = True` solo per chi scrive soltanto collegamenti (Reep).

## 4. ID canonici e crosswalk

- `ids.canonical_id(tipo, fornitore, id_esterno)`; gli ID pubblici dell'app (`tm:p:…`, `x:p:…`) non cambiano mai.
- Una persona già nota non si duplica: usa l'ID canonico esistente quando c'è un'evidenza deterministica (ID esterno verificato, oppure nome **e** data di nascita uguali con un solo candidato). Mai per somiglianza di nome.
- Stato del collegamento: `anchor` per l'ID proprio della fonte, `bridged` per una tabella controllata, `candidate` per un'evidenza da rivedere, `ambiguous` per ciò che non si scioglie. Le identità ambigue restano fuori dalle risposte.
- Non dipendere da Reep: è facoltativo e può mancare.

## 5. Gold

- Il gold di compatibilità ricostruisce le tabelle Transfermarkt identiche: `gold.equals_bronze` non si tocca. Un dominio nuovo è una vista o un file additivo, mai un'unione dentro quelle tabelle. Estendere `gold_domains` è una decisione del proprietario.

## 6. Controlli

- `platform/quality.py` (tutti gli errori devono passare), `perimeter.men_only`, `licensing.check_package`.
- Fonte indisponibile: facoltativa → versione approvata dall'ultima release, segnata `fallback`; essenziale → blocco. Mai dati vuoti al posto di dati validi.

## 7. Prova da runner pulito

```bash
cd data && rm -rf warehouse && uv run python -m trivela_data.platform candidate --dry-run
```

- Sempre da magazzino vuoto: un magazzino già usato non è equivalente a un runner (il ripristino dei metadati della release toglie i collegamenti privati di stadi e allenatori).
- Con i pacchetti approvati nella cartella di lavoro (`git checkout -- apps/web/public/data`), altrimenti la parità non trova il contenuto approvato.
- Leggere `warehouse/reports/<run>/quality.md` e `parity.md` prima di qualunque altra cosa.

## 8. Stato approvato

- `data/state/approved.json` e `data/baseline/` cambiano insieme ai pacchetti, con `candidate` (o `baseline --accept` dopo aver letto la parità), mai a mano e mai alla cieca.
- Dopo il merge il job `approve` ricostruisce le versioni fissate e pretende i pacchetti identici byte per byte.

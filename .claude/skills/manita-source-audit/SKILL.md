---
name: manita-source-audit
description: Valutare una fonte di dati calcistici per MANITA prima di integrarla (licenza, versione, copertura reale, granularità, compatibilità freemium). Usare quando si propone una fonte nuova, si aggiorna la versione fissata di una fonte esistente o si deve produrre un report di copertura.
---

# Audit di una fonte

Una fonte entra in MANITA solo dopo questo audit e dopo una decisione del proprietario registrata in `SPEC.md` (invariante 1 di `CLAUDE.md`). L'audit è in sola lettura: non scrive nel silver, nei pacchetti o nelle release.

## Regole fisse

- Solo calcio maschile: serve un campo strutturato che lo dica (`platform/perimeter.py`), mai «maschile perché non c'è scritto altro».
- Mai siti che vietano la raccolta automatica (registro: `prohibited`), mai aggirare protezioni.
- Mai creare account, chiedere chiavi o attivare servizi a pagamento: per le API commerciali vale solo la documentazione pubblica.
- Una fonte non consultata non è «verificata»: se il proxy la blocca, scrivere l'errore esatto e fermarsi lì.

## Procedura

1. **Provenienza e licenza.** Leggere il file di licenza *della versione che si fissa*, non quello del ramo principale né il README di un sito collegato (Fjelstul: il repository è CC BY-SA 4.0, il sito WorldCups.ai è CC BY-NC-SA). Annotare autore, URL, testo della licenza, obblighi (attribuzione, stessa licenza, non commerciale).
2. **Dati derivati da terzi.** Chiedersi da dove vengono i dati: un dataset «CC0» che copia Transfermarkt o un sito ufficiale non è una conferma indipendente né una licenza valida sui dati originali (`ewenme/transfers` deriva da Transfermarkt; bokamosho98 copiava la UEFA).
3. **Versione.** Fissare un commit, un tag o una release con checksum (`sha256` di ogni file letto). Annotare come si scopre una versione nuova.
4. **Copertura reale.** Contare con script (DuckDB o Python, mai a occhio): competizioni, stagioni, partite. Distinguere **calendario** e **risultati**: una partita senza punteggio non è giocata. Annotare l'ultima data con un risultato.
5. **Granularità.** Per ogni dominio dire cosa c'è davvero: risultati, marcatori, autogol, rigori, formazioni, titolari e subentrati, minuti, cartellini, numeri di maglia, rose, allenatori. Contare i valori nulli e i segnaposto (`0`, `not available`): un dato mancante non è zero.
6. **Identità.** Che chiave hanno giocatori e squadre? Ci sono date di nascita, ID esterni (Wikidata, Transfermarkt)? Quanti omonimi?
7. **Freemium.** CC0 e pubblico dominio: nessun vincolo. CC BY: attribuzione. CC BY-SA: uso commerciale permesso, ma le opere derivate si condividono alla stessa licenza. NC: escluso. Licenza assente o «termini del sito»: escluso finché non c'è un permesso scritto.
8. **Report.** Un file in `docs/data-pipeline/reports/` con: URL e versione, licenza citata alla lettera, comandi o script usati, tabella di copertura (fonte × competizione × stagione × dominio, con gli stati `disponibile`, `parziale`, `assente`, `non applicabile`, `non verificabile`), limiti, raccomandazione.

## Dove guardare nel codice

- Registro e regole: `data/trivela_data/platform/registry.py`, `docs/data-sources/source-registry.md`.
- Licenze dei file pubblici: `platform/licensing.py` (`REPO_STATIC`, `PUBLIC_SILVER`).
- Esempio di conteggio riproducibile: `data/trivela_data/wc_history.py` (`counts`) e `docs/data-pipeline/reports/m02-mondiali-storici.md`.
- Copertura del magazzino: `python -m trivela_data.platform coverage`, e `platform/coverage_matrix.py` per la matrice fonte × competizione × stagione × dominio.

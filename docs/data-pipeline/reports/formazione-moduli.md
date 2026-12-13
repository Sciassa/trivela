# Attività separata: moduli e posizioni della Formazione per Mondiali ed Europei

Stato: **aperta**, da fare dopo il merge della PR 38, come miglioramento del gioco. Non è un lavoro della piattaforma dati.

## Il problema

Negli Europei 2008–2024 la Formazione disegna i giocatori in campo e mostra il modulo («Italia (3-3-4)») a partire dalla sigla di ruolo di ogni riga nella tabella della partita su Wikipedia (`wp_euro.ROW_POS`). Il modulo è il conteggio delle linee (`gen_nazionali.intl_formazione`), e le coordinate vengono da `POS_XY`.

Wikipedia usa spesso RW/LW per gli esterni a tutta fascia e per i centrocampisti larghi. Quelle sigle diventano attaccanti, quindi il disegno sposta in avanti dei giocatori che in campo stavano più indietro. Due esempi segnalati dal proprietario:

- **Germania-Italia, Europeo 2016**: Florenzi è segnato RW e De Sciglio LW, quindi l'Italia risulta schierata 3-3-4. In realtà giocava 3-5-2.
- **Spagna-Italia, finale dell'Europeo 2012**: Marchisio è segnato RW e De Rossi LW, quindi l'Italia risulta 4-2-4. In realtà giocava con il rombo a centrocampo.

Su `main` i moduli degli Europei venivano dai ruoli UEFA di bokamosho98: una fonte senza licenza, che non si può ripristinare. Anche quei moduli avevano casi insoliti (3-2-5, 5-5-0, 4-2-4).

I Mondiali (Fjelstul, che legge le stesse tabelle di Wikipedia) seguono da sempre la stessa regola, già pubblicata su `main`.

Domande della Formazione, per modulo:

| | `main` | PR 38 |
|---|---|---|
| Europei | 4-4-2 47, 4-3-3 31, 5-3-2 11, 4-5-1 9, 4-2-4 5, 3-2-5 2, 5-5-0 2 | 4-3-3 66, 4-4-2 18, 4-2-4 8, 3-4-3 7, 3-6-1 7, 5-3-2 5, 3-3-4 3 |
| Mondiali | invariati | 4-3-3 93, 4-4-2 28, 3-5-2 11, 4-5-1 10, 5-3-2 8, 3-4-3 4, 4-2-4 2 |

## Perché non si corregge nella PR 38

- Nessuna fonte con licenza già registrata dichiara il modulo:
  - le voci di Wikipedia hanno solo le sigle delle righe;
  - Transfermarkt non ha formazioni per le partite degli Europei.
- Il ruolo della rosa del torneo (GK/DF/MF/FW) non è il ruolo della partita. Non dà il 3-5-2 del 2016 e cambierebbe la semantica del gioco.
- Correggere le sigle a mano o con regole («RW in una difesa a tre vale centrocampo») sarebbe un'euristica arbitraria.

## Strade possibili (decisione del proprietario)

1. **Disegni delle formazioni su Wikimedia Commons.** Quasi ogni partita ha un file SVG con le posizioni in campo (es. `File:GER-ITA 2016-07-02.svg`), con licenza dichiarata per file. Oggi Commons è registrato solo come fonte di asset, non di fatti (CLAUDE.md, invariante 16), quindi usarlo per le posizioni richiede una decisione registrata nella SPEC, una voce del registro e una regola di lettura verificabile: coordinate del disegno, mai nomi.
2. **Tabella controllata per partita** (come `club_short.json`), con il modulo e le linee di ogni lato. Ogni riga riporta la sua fonte con licenza. Il lavoro è manuale, una tantum, e passa da una PR.
3. **Regola del gioco.** Per Mondiali ed Europei la Formazione smette di mostrare il modulo e dispone i giocatori per linea solo dove la sigla è certa (portiere, difensori centrali, centravanti). È un cambio dell'interfaccia del gioco.

Qualunque strada passa dalla parità fatto per fatto: i moduli cambiati compaiono come differenze da approvare, come gli 81 lati della PR 38.

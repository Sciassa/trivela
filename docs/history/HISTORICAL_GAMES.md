# Che cosa la storia può dare ai 13 giochi

Prima valutazione. **Nessun pacchetto è cambiato** e nessuna regola di gioco va toccata.

| Gioco | Dati necessari | Oggi nel magazzino | Pronto? |
|---|---|---|---|
| Tiro Secco | marcatori, risultati, record di partita | Serie A, Bundesliga, coppe europee, Mondiali ed Europei quasi completi | sì, per finestre complete |
| Decina, Dischetto | classifiche e insiemi su finestre complete | Serie A e Bundesliga per stagione; Premier dal 1992/93 da controllare edizione per edizione | sì dove `total` non ha partite aperte |
| Asta | insiemi ampi e certi (marcatori di una squadra) | come sopra | sì, per squadra e periodo |
| Testa a Testa | due totali certi da confrontare | totali con intervallo di certezza | sì |
| L'Incrocio | giocatore × squadra × competizione | presenze e gol per stagione dei club italiani e tedeschi | sì, con criteri nuovi da decidere |
| Giramondo | carriere | Wikidata e tabelle stagionali | in parte: serve la verifica dei buchi |
| Mercato | trasferimenti con cifre | nessun dato storico libero | no |
| Formazione | undici titolari per parte | Mondiali, Europei dal 2008, club dal 2012 | no per la storia dei club; le finali (circa 900 partite con i due undici) sono la prossima integrazione |
| Maglia | numeri di maglia | solo con le formazioni | no |
| Le Bandiere | nazionalità della rosa | rose con nazione nelle voci italiane (55.146 righe lette) | da studiare |
| Stemma, Figurina | immagini con licenza | non dipende da questo programma | – |

## Catalogo e probabilità di estrazione (studio, non realizzato)

Oggi il numero di domande in un pacchetto decide anche quanto spesso esce un argomento. Con un catalogo storico molto più grande, il passato coprirebbe il presente. Proposta da valutare dopo il consolidamento:

1. il **catalogo** contiene tutte le domande verificate, senza tetti artificiali;
2. un **peso di estrazione** per epoca, competizione e notorietà decide la frequenza, separato dal numero di domande;
3. i pesi stanno in un solo file rivedibile, e un test controlla la distribuzione attesa su molte partite simulate.

Le quote attuali (`CLUB_HIST_CAPS`, `EURO_CAPS`) restano la configurazione provvisoria approvata. Il peso toccherebbe il sorteggio del motore: serve una decisione del proprietario.

# M00 — Roadmap dell'espansione (proposta, niente è implementato)

Ogni attività è una PR a sé, additiva: il gold di compatibilità Transfermarkt non cambia, le domande approvate restano identiche (parità fatto per fatto), una fonte nuova passa dal registro con licenza, perimetro maschile e versione fissata. Nessuna parte prima dell'autorizzazione del proprietario.

**Cosa ho verificato e cosa no.** Le fonti già registrate (openfootball, Fjelstul, Wikidata, Wikipedia, Reep) sono verificate nel repository. Per le fonti nuove indico ciò che so della loro esistenza e licenza; **copertura esatta e licenza vanno verificate sul file di licenza della fonte come primo passo di ogni attività**, prima di scrivere codice. Non ho potuto consultare repository esterni da questa sessione.

**Nota sul modello freemium.** CC0 e pubblico dominio non pongono vincoli. CC BY-SA 4.0 permette l'uso commerciale con attribuzione, ma le opere derivate vanno condivise alla stessa licenza: va deciso con cognizione prima di mettere dati CC BY-SA dentro contenuti a pagamento. Il punto più delicato è però la fonte principale: il dataset Transfermarkt è dichiarato CC0 dal suo autore, ma i dati vengono dal sito Transfermarkt; per un prodotto a pagamento serve una valutazione legale o un accordo. È una decisione del proprietario, da prendere prima di M05.

## M01 — Stagione 2026/27

- **Fonti candidate**: il dataset Transfermarkt quando riprenderà ad aggiornarsi (è fermo al 6 luglio 2026); in alternativa, per i soli risultati, i repository openfootball per paese (CC0), da registrare come fonti nuove con elenco rivisto delle competizioni maschili.
- **Copertura verificabile**: oggi zero partite 2026/27. openfootball dà risultati e, per alcune competizioni, i marcatori; non dà presenze né formazioni.
- **Frequenza**: giornaliera (la pipeline c'è già).
- **Domini**: partite, risultati, classifiche derivate. Presenze, formazioni ed eventi solo se torna Transfermarkt.
- **Giochi**: Tiro Secco (stagioni, campioni), Testa a Testa, Decina e Dischetto solo con statistiche individuali.
- **Rischi**: Transfermarkt può non ripartire; una stagione con soli risultati non regge le liste di marcatori e presenze. Non costruire statistiche individuali da risultati aggregati.
- **Integrazione**: additiva nel silver; estendere il gold a una seconda fonte è una decisione del proprietario (regola di precedenza per dominio).
- **Accettazione**: almeno 5 campionati principali con il 100% delle partite giocate alla data dello snapshot; risultati coincidenti con Transfermarkt nelle giornate in cui entrambe le fonti esistono; nessuna domanda approvata persa; finestra della stagione dichiarata nelle domande.

## M02 — Mondiali ed Europei storici

- **Fonti candidate**: Fjelstul World Cup Database (CC BY-SA 4.0, già registrata e usata dal 2006: partite, rose, presenze, gol, cartellini, sostituzioni, allenatori dal 1930); openfootball `worldcup` ed `euro` (CC0: risultati e marcatori); Wikipedia in inglese a revisioni fissate per le formazioni degli Europei prima del 2008 (CC BY-SA 4.0, metodo già in uso con `wp_euro.py`).
- **Copertura verificabile**: Mondiali 1930–2002 da Fjelstul; Europei 1960–2004 da openfootball più Wikipedia.
- **Frequenza**: statica; un'edizione nuova ogni due anni.
- **Domini**: partite, formazioni, eventi, rose, allenatori.
- **Giochi**: Formazione, Decina, Dischetto, Tiro Secco (famiglia nazionali), L'Incrocio (criteri «in campo» e «in gol» estesi).
- **Rischi**: Fjelstul contiene anche i Mondiali femminili, quindi serve una regola del perimetro su un campo strutturato del torneo; i giocatori storici non hanno ID Transfermarkt (si importano con il nome della fonte, come già previsto); i moduli tattici non sono dichiarati (limite già documentato in `formazione-moduli.md`); la quota nazionali del 15% per gioco.
- **Accettazione**: 100% delle partite delle fasi finali per ogni edizione importata; formazioni complete (11 titolari per squadra) per almeno il 95% delle partite, le altre marcate incomplete e non usate; zero record fuori perimetro; domande approvate identiche.

## M03 — Calcio per club prima del 2012

- **Fonti candidate**: openfootball per paese (CC0: risultati, in parte marcatori); Wikidata (CC0: carriere e squadre dei giocatori, già usata per i giocatori noti); `engsoccerdata` e football-data.co.uk esistono e coprono i risultati storici, ma **la licenza va verificata** prima di considerarle.
- **Copertura verificabile**: risultati dei campionati principali; **non** presenze, formazioni o eventi per partita. RSSSF è protetto e non è una fonte.
- **Frequenza**: statica.
- **Domini**: partite, risultati, classifiche e campioni derivati, carriere.
- **Giochi**: Tiro Secco (campioni, piazzamenti, record di squadra), Testa a Testa di squadre, L'Incrocio (carriere Wikidata oggi usate solo come risposte morbide).
- **Rischi**: è l'area con meno dati aperti di qualità. Le classifiche marcatori storiche non si ricavano dai risultati; i nomi dei club cambiano e vanno collegati per ID (Reep, Wikidata), mai per somiglianza di nome.
- **Accettazione**: per ogni campionato e stagione importati, classifica finale ricostruita uguale a una seconda fonte indipendente; 100% dei club collegati per ID; nessuna domanda su statistiche individuali da questi dati.

## M04 — Dati granulari, carriere, formazioni, trofei

- **Fonti candidate**: ciò che è già nel silver e non è usato (cartellini, sostituzioni, arbitri, stadi, spettatori, valori di mercato, 18 campionati dal 2024/25, coppe nazionali); Wikidata per trofei e premi (CC0).
- **Copertura verificabile**: vedi `m00-baseline.md` §7. `silver.trophies` è vuota: va popolata dai risultati (campioni derivati) e da Wikidata.
- **Frequenza**: quella delle fonti esistenti.
- **Domini**: eventi, trofei, carriere, stadi.
- **Giochi**: Tiro Secco (nuove famiglie), Decina e Dischetto (liste nuove), L'Incrocio (criteri «ha vinto…»), Testa a Testa.
- **Rischi**: nessuna fonte nuova, quindi il rischio è solo di qualità: ogni generatore nuovo va rivisto a campione e rispetta le quote per tipo.
- **Accettazione**: `trophies` popolata per le competizioni con storico completo e verificata su due fonti; ogni famiglia nuova con almeno 200 domande che superano i filtri di notorietà; domande approvate identiche.
- È l'attività con il miglior rapporto tra valore e rischio: consiglio di farla **prima** di M03.

## M05 — Espansione geografica e nuove competizioni

- **Fonti candidate**: i 18 campionati già in Transfermarkt dal 2024/25; openfootball_world (31 competizioni, soprattutto extraeuropee, solo risultati); eventuali fornitori commerciali già predisposti nel registro (API-Football, Sportmonks), disattivati finché non c'è un accordo.
- **Copertura verificabile**: due stagioni per i campionati nuovi di Transfermarkt; risultati pluriennali per openfootball.
- **Frequenza**: giornaliera.
- **Domini**: tutti per Transfermarkt, solo risultati per openfootball.
- **Giochi**: tutti, attraverso il filtro campionati già esistente.
- **Rischi**: notorietà (campionati poco seguiti danno domande poco giocabili); licenza per l'uso a pagamento; costo di un fornitore commerciale.
- **Accettazione**: un campionato entra nel filtro solo con almeno 3 stagioni complete e 1.000 domande proprie che superano la notorietà; nessun effetto sulle domande dei campionati esistenti.

## Ordine consigliato

M04 (dati già presenti) → M02 (fonti già registrate) → M01 (dipende dalla ripresa di Transfermarkt) → M03 → M05.

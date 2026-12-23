# MANITA

> Il quiz per maniaci del calcio. Fino alla v29 si chiamava TRIVELA: il repository e gli identificatori tecnici mantengono quel nome (SPEC §0.15).

Quiz calcistico arcade **1 contro 1** per veri maniaci del calcio: pixel art anni '80, musica chiptune generata in tempo reale, 13 mini-giochi (due visivi: Indovina lo Stemma e Indovina la Figurina, con le figurine pixel dei giocatori), tornei tra amici.

Si gioca aprendo il sito, senza installare né avviare nulla. Per giocare a tutto schermo sul telefono, aggiungilo alla schermata Home (iPhone: Condividi → «Aggiungi alla schermata Home»; Android: «Installa app»): si apre come un'app, senza barre del browser.

**https://sciassa.github.io/trivela/**

- **Un solo schermo**: tablet, PC o telefono in orizzontale; ci si passa il dispositivo.
- **Schermo + telefoni** (senza conduttore, da 2 a 4 telefoni): ogni giocatore usa il proprio telefono come pulsantiera e tastiera, da solo o in squadra. «Avanti» e «Prossimo indizio» si premono insieme (un tocco per squadra): nessuno salta un indizio da solo.
- **Squadre**: 1 contro 2 o 2 contro 2, anche sullo stesso schermo. Nei giochi a turni risponde chiunque della squadra; nei giochi a prenotazione risponde chi ha prenotato.
- **Schermo + 1 telefono** (con conduttore): il conduttore vede soluzioni e copione sul telefono e convalida le risposte date a voce.
- **Sfida Rapida**: due giocatori, un solo gioco a scelta, 3 round a testa (anche con i telefoni).
- **Allenamento**: da solo, un gioco a scelta, nessun avversario.
- **Torneo** da 4 a 12 giocatori con classifica, semifinali e finale.
- **Account e avatar**: si gioca anche da ospite; con un account (nome e password, nessuna email) avatar, statistiche, trofei e domande già viste ti seguono su ogni dispositivo. L'avatar si sceglie tra otto a tema o si crea pezzo per pezzo, e compare in partita con le sue espressioni. Configurazione degli account online: [`docs/firebase.md`](docs/firebase.md).

Per le modalità con i telefoni: sullo schermo principale scegli *Schermo + telefoni*, poi inquadra il QR con ogni telefono (oppure apri lo stesso sito sul telefono, tocca *Entra con codice* e scrivi il codice di 5 lettere). Non serve la stessa Wi-Fi: basta internet su ogni dispositivo. Lo schermo principale può essere anche un telefono in orizzontale.

Ogni partita ha 5 giochi su 13: sorteggiati, scelti insieme o con un draft a turno; ogni gioco dura al massimo 2 domande a testa. Dalla schermata iniziale (col tuo avatar al centro: toccalo) si scelgono la modalità, il **timer** (acceso, con 10 secondi extra per finire di scrivere, oppure spento) e il **filtro anno**. Sui telefoni e sui tablet si scrive con la tastiera del gioco. Tutte le domande (oltre 20.000, almeno 1000 per gioco; i due giochi visivi ne hanno quante ne permettono stemmi e foto con licenza) sono calcolate sul dataset pubblico di Transfermarkt (`dcaribou/transfermarkt-datasets`): stagioni 2012/13–2025/26 dei principali campionati e coppe, Mondiali dal 2006, Europei dal 2008 e trasferimenti. Fanno eccezione i Mondiali 1930–2002 (Fjelstul World Cup Database) e i marcatori storici della Serie A dal 1929/30, contati partita per partita sulle voci della Wikipedia in italiano (entrambi CC BY-SA 4.0), e gli Europei 1960–2004 (martj42/international_results e openfootball, CC0). Niente domande inventate né prese dalla TV, e solo su giocatori noti. Le foto e una parte degli stemmi vengono da Wikimedia Commons, con licenza libera verificata file per file (CC0, pubblico dominio, CC BY, CC BY-SA). La maggior parte dei loghi delle squadre viene dalla raccolta `luukhopman/football-logos` su GitHub, che non dichiara una licenza: è una scelta del proprietario del progetto. Fonti, autori e licenze sono nella pagina «Fonti dei dati».

- [`SPEC.md`](SPEC.md): specifica di prodotto e architettura (fonte di verità; §0.6 per le decisioni correnti)
- [`CLAUDE.md`](CLAUDE.md): istruzioni operative per lo sviluppo

## Come funziona il collegamento senza server

Lo schermo principale ospita la partita ed è l'unico a scaricare domande e soluzioni. I telefoni scambiano con lui piccoli messaggi cifrati attraverso relay MQTT pubblici e gratuiti (più di uno in parallelo). Sono servizi di terzi senza garanzie: se un giorno non fossero raggiungibili, la modalità a un solo schermo funziona comunque.

## Sviluppo

Requisiti: Node 22 e pnpm.

```bash
pnpm install
```

```bash
pnpm dev
```

## Dati

I dati delle domande sono già in `apps/web/public/data/` (un file per gioco, scaricato solo quando il gioco viene sorteggiato). Per aggiornarli (scarica il dataset da circa 210 MB solo se è cambiato, poi rigenera in meno di un minuto):

```bash
pnpm data:sync
```

La piattaforma dati (SPEC §0.14) fa lo stesso lavoro da sola, in GitHub Actions: ogni giorno controlla le fonti, apre una pull request solo se qualcosa cambia e, dopo il merge, pubblica la release approvata (`docs/data-pipeline/operations.md`). In locale, facoltativo:

```bash
cd data && uv run python -m trivela_data.platform run
```

Stemmi e foto (Indovina lo Stemma, Indovina la Figurina) arrivano da Wikidata e Wikimedia Commons con una pipeline a parte, da lanciare a mano; i loghi delle squadre dal repository `luukhopman/football-logos`. Il primo comando scarica a lotti, rispettando i limiti di Wikimedia, e riprende da dove si era fermato; il secondo clona il repository dei loghi; il terzo lavora offline.

```bash
cd data && uv run python -m trivela_data.assets fetch --download 300
```

```bash
cd data && uv run python -m trivela_data.assets logos
```

```bash
cd data && uv run python -m trivela_data.assets build
```

Poi si rigenerano solo i due giochi visivi (le domande degli altri restano come sono) e si copiano le bandiere:

```bash
cd data && uv run python -m trivela_data.generate --only figurina,stemma
```

```bash
node tools/flags.mjs
```

Poi `pnpm data:generate` e `node tools/flags.mjs`.

## Test

```bash
pnpm test
```

```bash
pnpm build && pnpm e2e
```

```bash
cd data && uv run pytest
```

# MANITA — scelte grafiche e confini del rebranding (v30)

Decisione registrata in `SPEC.md` §0.15. Questo file è la guida pratica e il punto di ripresa del lavoro.

## Marchio

- Nome visibile: **MANITA**, motto «Il quiz per maniaci del calcio».
- Logo ufficiale: `apps/web/public/brand/MANITA_01_duello_quiz.png`, copia identica byte per byte del file consegnato dal proprietario. Mai ridisegnato, mai usato come sfondo ripetuto.
- Derivati, solo ritagli e ridimensionamenti (`node tools/icons.mjs`, poi 256 colori con Pillow):

| File | Uso | Origine nel logo |
|---|---|---|
| `brand/manita-mark.png` | simbolo nelle testate (`BrandMark`), sfumato | il «5» con l'alloro |
| `icons/favicon-48.png` | favicon | come sopra |
| `icons/icon-192.png`, `icon-512.png` | icone «any» | il quadrato arrotondato, trasparente fuori |
| `icons/maskable-512.png` | Android | il logo intero al 74% su blu notte (zona sicura) |
| `icons/apple-touch-icon.png` | iOS | il logo intero al 96% su blu notte |

- L'icona dell'app è sempre il logo quadrato intero. Dentro il gioco il logo non è mai una tessera: la schermata START ne mostra l'interno con i bordi sfumati nello stadio (`BrandLogo`).

## Palette

Token in `:root` (`apps/web/src/styles.css`), da usare al posto dei valori scritti a mano.

| Token | Colore | Ruolo |
|---|---|---|
| `--brand-stadium` / `--bg` | `#010D25` | fondo stadio |
| `--brand-deep` / `--bg2` | `#01153E` | superfici e profondità |
| `--brand-light` | `#24B2FD` | riflettori, interazioni, lato blu |
| `--brand-gold` / `--accent` | `#FDE23D` | azione principale, trofei |
| `--brand-ivory` / `--ink` | `#FCF2DD` | testo e contorni chiari |
| `--brand-red` | `#C21814` | rosso squadra (riempimenti) |
| `--brand-pitch` | `#36AE4A` | campo, accenti positivi |
| `--brand-signal` | `#70FBBC` | segnali luminosi, linea del campo |

- Il rosso del lato (`--p2`, `#FF5A5A`) e il rosso degli errori (`--ko`, `#FF6257`) sono più chiari di `#C21814` perché devono leggersi come testo sul fondo scuro. I pulsanti rossi usano `#C21814` con testo avorio.
- Contrasti misurati con la formula WCAG, non dedotti dalla luminosità: testo ≥ 4,5:1 su tutti i fondi (SPEC §0.15).
- Gli id dei colori dei lati sono quelli della v23 (compatibilità delle stanze): il blu del logo è l'id `azzurro`.
- I colori di ogni gioco (`rules.ts`) e delle modalità restano: sono la loro identità.

## Tipografia

Invariata: «Press Start 2P» per marchio, titoli e pulsanti, «VT323» per domande e testi lunghi. I campi veri restano a 16 px (iOS non ingrandisce).

## Composizione

- **Verticale**: START con logo in alto, pallone al centro, «PREMI START» in basso; Home con il simbolo e il nome tra account e impostazioni; in partita il campo di risposta in basso vicino al pollice (tastiera chiusa), tutto sopra la tastiera quando è aperta.
- **Orizzontale, tablet, PC**: impianto invariato; il marchio compatto in cima alla barra laterale della Home.

## Animazioni conservate

Reazioni dell'avatar, VS, sorteggio e moneta, carte, giusto/sbagliato, punti volanti, sipario a colonne, scenografie (stelle, scintille, foschia, fasci dei riflettori, tribune, pallone alla deriva), vittoria e coriandoli. Nuove: entrata e galleggiamento del logo, alone dei riflettori. Tutte solo `transform`/`opacity`, ferme con «riduci movimento»; il cielo è fermo durante la partita.

## Confini funzionali (non toccati)

- Dati: `data/`, `apps/web/public/data`, bandiere, stemmi, foto, baseline, stato approvato: identici a `main`.
- Motore, protocollo, correttore, audio (`packages/*`): identici.
- Identificatori tecnici `trivela` (SPEC §0.15): login, chiavi locali, stanze, relay, pacchetti, Pages, manifest `id`/`start_url`/`scope`.
- Account: stesso formato dell'avatar, `STATS_VERSION` invariato, nessuna migrazione.

## Storico delle partite: doppioni già salvati (attività separata, non fatta)

Dalla v30 una partita si scrive una volta sola (SPEC §0.15); lo verifica `tools/e2e-history.mjs` in una stanza vera con un account di prova locale. **Non esiste uno strumento di bonifica** e questa PR non tocca i doppioni salvati prima.

Limiti attuali della deduplicazione:

- riconosce solo le voci che hanno l'identità della partita (`id`), cioè quelle scritte dalla v30 in poi;
- le voci precedenti non hanno `id`: un doppione vecchio non si distingue con certezza da due partite vere con lo stesso avversario e lo stesso punteggio, quindi resta, insieme al conteggio in più nelle statistiche;
- lo storico tiene le ultime 10 partite: una partita più vecchia di così non è più riconoscibile (in pratica non può ripresentarsi, la stanza non esiste più);
- un dispositivo con la versione precedente dell'app, salvando il profilo, toglie gli `id` che non conosce: per quelle voci la protezione non vale più.

Se servirà una bonifica, andrà proposta e approvata a parte: solo dal proprio profilo, con anteprima e conferma voce per voce, con una copia del profilo per tornare indietro, mai in blocco su Firebase.

## Provare il branch dal telefono prima del merge

Il sito pubblico si aggiorna solo da `main`, quindi il branch si prova da un computer sulla stessa rete Wi-Fi del telefono, senza servizi esterni:

```bash
git fetch origin && git checkout feat/manita-rebranding
```

```bash
pnpm install && pnpm build
```

```bash
pnpm --filter @trivela/web exec vite preview --host
```

Il comando stampa un indirizzo «Network» (per esempio `http://192.168.1.20:4173/`): si apre dal browser del telefono. Così si provano START, Home, avatar, tutte le partite e la tastiera; anche le stanze funzionano, ma su HTTP viaggiano in chiaro su un canale diverso da quello del sito (nessuna cifratura senza HTTPS). Non c'è un'anteprima HTTPS del branch: il sito pubblico si costruisce solo da `main` e un'altra pubblicazione sarebbe un servizio nuovo o una messa in produzione. **Non** si possono quindi provare da lì l'installazione come app (icona, schermo intero) e il service worker, che i browser concedono solo su HTTPS: si vedono dopo il merge, sul sito pubblicato.

## Collaudo su dispositivi reali (a cura del proprietario)

1. Safari su iPhone: START, Home, una partita in verticale con la tastiera aperta e chiusa (Decina, Formazione, Incrocio), cancellazione, INVIA dalla tastiera, rotazione a metà risposta.
2. Chrome su Android: le stesse schermate.
3. Dopo il merge: installazione dell'app (icona con il logo intero, nome MANITA), apertura a tutto schermo, «AGGIORNA».
4. Dopo il merge: una stanza Schermo + telefoni tra un dispositivo aggiornato e uno con la versione vecchia ancora in cache.

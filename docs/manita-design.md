# MANITA — scelte grafiche e confini del rebranding (v30)

Decisione registrata in `SPEC.md` §0.15. Questo file è la guida pratica e il punto di ripresa del lavoro.

## Marchio

- Nome visibile: **MANITA**, motto «Il quiz per maniaci del calcio».
- Logo ufficiale: `apps/web/public/brand/MANITA_01_duello_quiz.png`, copia identica byte per byte del file consegnato dal proprietario. Mai ridisegnato, mai usato come sfondo ripetuto.
- Derivati, solo ritagli e ridimensionamenti (`node tools/icons.mjs`, poi 256 colori con Pillow):

| File | Uso | Origine nel logo |
|---|---|---|
| `brand/manita-mark.png` | simbolo nelle testate (`BrandMark`) | il «5» con l'alloro, su blu notte |
| `icons/favicon-48.png` | favicon | come sopra |
| `icons/icon-192.png`, `icon-512.png` | icone «any» | il quadrato arrotondato, trasparente fuori |
| `icons/maskable-512.png` | Android | l'interno del quadrato, a tutto campo |
| `icons/apple-touch-icon.png` | iOS | come maskable (iOS arrotonda da sé) |

- La schermata START mostra il file originale dentro la sua cornice arrotondata (`BrandLogo`, raggio 290 su 1126 px): gli angoli neri del file restano fuori.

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

- Il rosso del lato (`--p2`, tavolozza ROSSO `#FF5A5A`) e il rosso degli errori (`--ko`, `#FF4B3E`) sono più chiari di `#C21814` perché devono leggersi come testo sul fondo scuro (contrasto ≥ 4,5:1).
- Tutti i vecchi viola e indaco sono stati portati a tonalità 220° (blu notte) conservando la luminosità, quindi i contrasti restano quelli verificati.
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

## Collaudo su dispositivi reali (a cura del proprietario)

1. Safari su iPhone: START, Home, una partita in verticale con la tastiera aperta e chiusa (Decina, Formazione, Incrocio), rotazione a metà risposta.
2. Chrome su Android: le stesse schermate; installazione dell'app (icona e nome MANITA).
3. App installata (iOS e Android): si apre a tutto schermo, nome «MANITA» sotto l'icona, l'aggiornamento mostra «AGGIORNA».
4. Una stanza Schermo + telefoni tra un dispositivo aggiornato e uno con la versione vecchia ancora in cache.

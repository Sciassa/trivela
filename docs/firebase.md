# Account online con Firebase (SPEC §0.11)

TRIVELA usa Firebase **solo per gli account**: username, password, avatar, statistiche, trofei e domande già viste. Le stanze, le domande e tutto il resto restano senza server. Finché la configurazione manca, l'app funziona con gli account **locali** (sul singolo dispositivo) e da ospite.

Il progetto Firebase è tuo: servono circa 5 minuti.

## 1. Crea il progetto
1. Vai su <https://console.firebase.google.com> e crea un progetto (Google Analytics non serve).
2. Piano: **Spark** (gratuito). Non serve la carta di credito.

## 2. Accesso con email e password
1. *Build → Authentication → Inizia*.
2. Scheda *Sign-in method*: attiva **Email/Password** (solo la prima opzione, non il «link via email»).
3. Scheda *Settings → Authorized domains*: aggiungi il dominio del sito pubblicato (es. `tuonome.github.io`). `localhost` c'è già.

L'app non usa vere email: ogni username diventa `username@trivela.invalid` (un dominio riservato, a cui non arriva niente). Una password dimenticata la puoi reimpostare tu dalla console (*Authentication → Users*).

## 3. Database
1. *Build → Firestore Database → Crea database*, in **modalità produzione**, nella località più vicina (es. `eur3`).
2. Scheda *Regole*: incolla il contenuto di `firebase/firestore.rules` di questo repository e pubblica. Ogni giocatore legge e scrive solo il proprio documento.

## 4. Configurazione dell'app
1. *Impostazioni progetto* (ingranaggio) → *Le tue app* → icona **Web** (`</>`) → registra l'app (nessun hosting).
2. Copia l'oggetto `firebaseConfig` e incollalo in `apps/web/src/runtime/firebase-config.ts` al posto di `null`:

```ts
export const FIREBASE_CONFIG: FirebaseOptions | null = {
  apiKey: "…",
  authDomain: "…",
  projectId: "…",
  appId: "…",
};
```

Non è un segreto: ogni app web che usa Firebase la pubblica. La protezione sta nelle regole del passo 3.

## 5. Prova
`pnpm build && pnpm preview`, poi crea un account dalla Home (ACCEDI → CREA ACCOUNT), gioca una partita e guarda il profilo. Su un altro dispositivo, accedendo con lo stesso nome, ritrovi avatar, statistiche e trofei.

Limiti del piano gratuito: decine di migliaia di letture e scritture al giorno, molto più di quanto serve a un gioco tra amici.

# CLAUDE.md — Istruzioni operative per TRIVELA

TRIVELA è un quiz calcistico arcade 1v1 multi-dispositivo. **`SPEC.md` è la fonte di verità**: leggila prima di lavorare su un'area e aggiornala nello stesso commit quando una decisione cambia. Se codice e SPEC divergono, vale la SPEC finché l'utente non decide diversamente.

## Lingue

- Codice, identificatori, nomi di file, commenti tecnici: **inglese**.
- Testi dell'interfaccia, contenuti, documentazione (`SPEC.md`, `README.md`, questo file): **italiano**.
- Gli `id` dei giochi sono quelli di SPEC §4 (`tiro_secco`, `mercato`, `decina`, `dischetto`, `formazione`, `giramondo`, `asta`, `maglia`, `testa_a_testa`, `bandiere`, `stemma`, `figurina`). Nomi, nome breve, colore e regole stanno in un unico catalogo (`GAME_CATALOG` in `apps/web/src/rules.ts`), perché alcuni sono ancora provvisori: un gioco nuovo è un id in `GAME_IDS`, un modulo del motore, una voce del catalogo e un'icona in `components/sprites`.

## Invarianti non negoziabili

Ogni modifica deve rispettarle. Se una richiesta le viola, fermati e chiedi.

1. **Nessun fatto non verificato, una sola fonte.** Nessun giocatore inventato. Nei giochi di nomi le opzioni sbagliate sono cognomi veri di calciatori del dataset (es. «Volpi») che il dataset dimostra non essere il nome di nessun giocatore della competizione (SPEC §4.1); mai parole inventate. (I giochi di nomi e il loro lessico dei cognomi sono stati tolti nella v16, SPEC §4.1: non reintrodurli senza una decisione dell'utente.) Tutti i dati vengono dal dataset Transfermarkt `dcaribou/transfermarkt-datasets` (SPEC §0.5): stagioni 2012/13–2025/26, Mondiali dal 2006, Europei dal 2008, trasferimenti. Eccezioni registrate: le date di nascita degli allenatori, da Wikidata (SPEC §0.6), l'albo d'oro di **Pallone d'oro e Scarpa d'oro**, da Wikidata solo per gli anni verificabili (SPEC §0.9, `awards.trusted`), e gli **asset grafici** (stemmi e foto) da Wikidata + Wikimedia Commons, solo con licenza verificata, più i loghi delle squadre di `luukhopman/football-logos` per decisione dell'utente (SPEC §0.8): gli asset non sono fonti di fatti calcistici. Non aggiungere altre fonti senza una decisione dell'utente registrata nella SPEC. Si scartano i record con campi mancanti o incoerenti (es. partite in cui gli eventi-gol non tornano con il risultato). Classifiche e insiemi si calcolano solo su finestre interamente coperte e dichiarano sempre competizione e stagioni.
2. **Nessun LLM** (vincolo "tutto gratis", SPEC §0.1): né in gioco né nella pipeline. Testi e Copioni nascono da template sui fatti dell'istanza.
3. **Niente contestazioni.** Non aggiungere pulsanti "contesta", "segnala errore", override tra giocatori o alias appresi dagli utenti. Gli alias arrivano solo da fonti.
4. **Aiuto ortografico a zero informazione** (SPEC §10.3): correttore e non completatore, funzione pura di (testo digitato, indice globale). Niente suggerimenti per prefisso («laut»), niente ordinamento per fama: se serve cambiare questa regola chiedi all'utente. Non passargli mai la domanda, il gioco, il contesto o il filtro anno. Il test di proprietà in CI non va mai indebolito né saltato.
5. **Le soluzioni non arrivano mai allo Schermo né alle pulsantiere prima della rivelazione.** Le viste sono filtrate per ruolo (`viewFor`, `RoomCore`): solo il canale della Regia porta le soluzioni, e solo del gioco in corso.
6. **Filtro anno** secondo la tabella SPEC §3.3: elenchi, classifiche e catene (`decina`, `dischetto`, `asta`, `testa_a_testa`) lo ignorano.
   **Filtro campionati** (SPEC §3.4): vale per tutti i giochi, liste comprese; nazionali e grandi tornei sono sempre inclusi. Ogni istanza deve portare il tag `comp:` del suo campionato (lo verifica `test_league_tags`).
7. **Niente argomento a piacere** (rimosso, SPEC §0.6): non reintrodurre menu o campi di argomento.
8. **Identità originale**: nessun nome, logo o voce di trasmissioni, conduttori o persone reali usati come branding; Nessun box "pagelle".
9. **Fonti nel rispetto dei termini**: mai scraper verso siti che lo vietano. I dati Transfermarkt arrivano solo dal dataset pubblicato, mai dal sito. Niente crawler che aggirano protezioni anti-bot (es. SofaScore): servirebbe una licenza.
10. **Motore deterministico**: `packages/engine` è TypeScript puro, senza accesso a orologio, rete, DOM o `Math.random` (usa l'RNG con seme). Lo stesso motore gira nello schermo singolo e nello Schermo che ospita una stanza.
11. **Domande inedite e su giocatori noti** (SPEC §0.4): mai riproporre i casi degli episodi usati come ispirazione (`postprocess.SHOW_FINGERPRINTS`); un giocatore è protagonista solo se supera il filtro notorietà. Non indebolire questi filtri.
12. **Caricamento a richiesta**: i telefoni (Regia, pulsantiere) non scaricano mai i pacchetti dei giochi (domande e soluzioni); lo Schermo scarica solo i giochi sorteggiati. Le pulsantiere scaricano solo l'indice dei nomi, perché il correttore ortografico deve funzionare su ogni dispositivo che scrive (SPEC §10.3); la Regia non scarica nulla.
13. **Almeno 1000 domande per gioco** (12 giochi; i giochi visivi, Indovina lo Stemma e Indovina la Figurina, hanno una soglia propria, `MIN_ITEMS_VISUAL`, e non si gonfiano mai con copie) e **round brevi** (SPEC §0.6): al massimo 2 domande a testa per gioco, una sola lista per Decina e Dischetto, una sola catena per Testa a Testa. Fanno eccezione i formati a gioco singolo (SPEC §3.5): Sfida Rapida (3 round a testa) e Allenamento (solo). `data/tests/test_packs.py` verifica i conteggi.
14. **Nessun server nostro per le stanze** (SPEC §12): lo Schermo è l'autorità, i messaggi passano cifrati da relay pubblici. Non reintrodurre un backend senza una decisione dell'utente.
15. **Niente tagliato a schermo**: il contenuto di gioco sta dentro il palco adattivo e il componente `Fit`; ogni nuova schermata va controllata con `tools/shots.mjs` su PC, tablet e telefono orizzontale.
16. **Asset solo con licenza verificata** (SPEC §0.8): uno stemma o una foto si pubblica solo se Wikimedia Commons ne dichiara la licenza (CC0, pubblico dominio, CC BY, CC BY-SA), l'identità è abbinata per ID Transfermarkt su Wikidata (mai per nome) ed è nel manifest `assets-manifest.json` con autore e attribuzione. **Unica eccezione**, decisa dall'utente: i loghi delle squadre di `luukhopman/football-logos` (nessuna licenza dichiarata), solo per Indovina lo Stemma, abbinati all'ID Transfermarkt nella tabella controllata `data/static/logos_map.json` (mai per nome nella build) e segnati nel manifest come «decisione dell'utente». Non aggiungere altre fonti senza licenza. Mai trasformare un file la cui licenza non permette derivati (ND); mai NC. API-Football e TheSportsDB sono state scartate: non reintrodurle senza una decisione dell'utente. La pipeline (`assets fetch`) rispetta i limiti di Wikimedia e non si traveste mai da browser; non metterci mai dati dell'utente (il contatto `TRIVELA_UA_CONTACT` lo imposta solo lui). Stemmi, foto e manifest non vanno mai nella precache.

## Struttura

- `apps/web`: PWA React. `src/components` (palco adattivo `Stage`, `Fit`, tabellone, sprite, scenografia `scenery`, campi di testo), `src/games/GameView.tsx` (i 12 giochi), `src/screens` (nuova sfida, partita, sala d'attesa e telefoni, torneo), `src/runtime` (`settings` timer e filtro anno della Home, `packs` caricamento a richiesta, `roomCore` autorità della stanza, `transport` + `mqtt` relay cifrato, `room` hook React).
- `packages/protocol` (tipi condivisi), `packages/engine` (12 giochi, sorteggio, torneo), `packages/matcher` (normalizzazione, accettazione, correttore), `packages/audio` (musica ed effetti sintetizzati).
- `data/trivela_data`: `tm_core` (strato dei fatti verificati e grammatica italiana), `gen_lists` (classifiche e insiemi), `gen_matches` (formazione: solo partite iconiche), `gen_anomalie` (record rarissimi del Tiro Secco), `gen_valore` (valore della rosa, Tiro Secco), `gen_players` (mercato, giramondo, maglia), `gen_testa` (catene del duello di Testa a Testa), `gen_seasons` (schede, campioni e confronti di una stagione, famiglie del Tiro Secco), `gen_bandiere` (Le Bandiere), `gen_vf` (Trasferimento vero o falso del Tiro Secco), `assets` + `asset_build` (stemmi e foto da Wikidata/Commons con licenze, varianti offline, manifest), `gen_stemma` (Indovina lo Stemma), `gen_cards` (figurine), `gen_figurina` (Indovina la Figurina), `gen_quiz` (curiosità del Tiro Secco), `gen_nazionali` (Mondiali ed Europei in tutti i giochi dove hanno senso, presenze in nazionale, premi), `awards` (Pallone d'oro e Scarpa d'oro da Wikidata), `managers` (date di nascita degli allenatori da Wikidata), `postprocess` (domande inedite, notorietà), `generate` (scrive `apps/web/public/data/`), `sync` (riscarica il dataset se è cambiato e rigenera).
- `tools/e2e.mjs` (test end-to-end, stanze comprese, con un relay MQTT locale), `tools/shots.mjs` (screenshot di tutti i giochi a più formati), `tools/icons.mjs` (icone PNG dell'app installabile), `tools/flags.mjs` (copia in `public/flags/` le bandiere `flag-icons` usate da Le Bandiere e Indovina la Figurina).

## Comandi

- JS (pnpm workspaces): `pnpm install` · `pnpm dev` (app su Vite) · `pnpm typecheck` · `pnpm test` · `pnpm build` · `pnpm e2e` (dopo `pnpm build`) · `node tools/shots.mjs` (dopo `pnpm build`)
- Pubblicazione: GitHub Pages da `main` (`.github/workflows/pages.yml`). Tutte le modalità funzionano dal sito pubblicato.
- Dati (Python 3.12+ con `uv`, dipendenza: `duckdb`): `pnpm data:sync` (scarica il dataset solo se è cambiato e rigenera) · `pnpm data:generate` (solo rigenerazione, circa 20 secondi), poi `node tools/flags.mjs`. I file in `apps/web/public/data/` e `apps/web/public/flags/` vanno committati.
- Asset (a mano, mai dal browser): `cd data && uv run python -m trivela_data.assets fetch [--photos N] [--download M] [--refresh]` (rete, idempotente, riprende da dove era) · `uv run python -m trivela_data.assets logos` (clona `luukhopman/football-logos` nella cache) · `uv run python -m trivela_data.assets build` (offline: varianti, manifest), poi `uv run python -m trivela_data.generate --only figurina,stemma` (rigenera solo quei pacchetti, gli altri restano identici) e `node tools/flags.mjs`.
- Test dati: `cd data && uv run pytest`
- Il dataset scaricato sta in `data/cache/tm/` (non versionato).

## Convenzioni di sviluppo

- TypeScript `strict`; niente `any` non motivato. Tipi condivisi tra client e server solo in `packages/protocol`.
- Ogni gioco nel motore espone: stato iniziale, reducer delle intenzioni, calcolo dei punti, condizione di chiusura, selettori di vista per ruolo. Ogni regola di SPEC §4 ha almeno un test.
- Generatori Python: ogni istanza porta `fact_ids`, fonti, `year_min`/`year_max`, `snapshot_date`; l'ID è l'hash di `generator_id` + parametri (stabile).
- Il Copione delle istanze generate nasce **solo da template** sui fatti dell'istanza.
- Statistiche cumulative: sempre con definizione e data di aggiornamento visibili.
- UI: palco che riempie sempre lo schermo (tela virtuale di almeno 1600×900, ridotta sui telefoni), contenuto di gioco dentro `Fit`; moduli e telefoni come pagine a scorrimento (`Page`); variabili CSS per i colori; rispettare `prefers-reduced-motion`; target touch ≥ 48 px.
- Uscite: ogni partita ha un `ExitButton` discreto e un `ConfirmModal` 8-bit prima di terminare (SPEC §3.7); l'abbandono di un torneo non registra il risultato.
- Effetti (SPEC §14.1): scossa, punti volanti, wipe a scacchiera e scanline vanno sempre disattivati con `prefers-reduced-motion`.
- Telefoni: pagina `phone-shell` con azioni principali in basso, senza scorrimento (SPEC §12.5); dimensioni con `clamp()` e container query.
- Animazioni: solo `transform` e `opacity` (niente `clip-path`, `left/top`, `box-shadow` o `mix-blend-mode` animati o a schermo intero); curve morbide per i movimenti, `steps()` solo per lampeggi e simili. Chiavi React mai da `Date.now()`: usa un contatore.
- Nazionali (SPEC §4.17): solo Mondiali ed Europei conclusi (niente Coppa America; il Mondiale 2026 solo per formazioni e maglie), giocatori con un nome nel dataset, tag `comp:FIWC`/`comp:EURO`, al più `NAT_SHARE` (12%) di ogni gioco; nel Tiro Secco la famiglia `nazionali`. Niente nazionali in Mercato, Giramondo, Bandiere, Stemma e Figurina.
- Record del Tiro Secco (SPEC §4.2): ogni nuovo generatore deve descrivere un evento che capita poche volte l'anno; si calcola solo sui dati Transfermarkt (mai su SofaScore) e il test `test_rare_records_are_part_of_tiro_secco_and_only_genuinely_rare` va aggiornato insieme.
- Sorteggio (SPEC §5.3, v16): ogni domanda ha la stessa probabilità (`sampleVaried` pesca un generatore in proporzione alle domande che gli restano); non tornare al sorteggio «un generatore alla volta», che faceva uscire di continuo le poche domande dei generatori piccoli. Pesi solo dove la SPEC li prevede (`GENERATOR_WEIGHTS` del Mercato, `ITEM_WEIGHT` degli stemmi). Le squadre di Formazione, Bandiere e Stemma contano come persone per il riposo (`subjectsOf`). Varietà (v17): le domande già viste sul dispositivo si escludono gioco per gioco (`seenIds`, mai tutto o niente) e i tipi di domanda delle ultime 3 partite pesano `REST_WEIGHT` (`restGenerators`).
- Opzioni sbagliate del Tiro Secco (SPEC §4.1, v10): mai «le stelle del campionato». Ordina i candidati con `TM.near_in_fame` (stessa fama della risposta, con `seed` per bilanciare la posizione), metti per primi i «quasi riusciti» e fai una sola domanda per fatto. Il test `test_wrong_options_are_not_spotted_by_fame` non va indebolito.
- Famiglie del Tiro Secco (SPEC §4.1, v15): ogni domanda porta il `tag` della sua famiglia (nessun tag = curiosità) e un generatore appartiene a una sola famiglia; il motore pesca una famiglia alla volta (`FAMILY_OF` in `match.ts`), così le 4 domande sono di 4 famiglie diverse. Una famiglia nuova è un `tag` nuovo in `TiroSeccoTag`, un'etichetta in `TAG_LABEL` (`GameView.tsx`) e un tetto in `CAPS` di `generate.py`; le domande già pubblicate restano identiche.
- Giochi della Partita Classica (SPEC §5.4): casuali, a scelta o draft (`GamesChoice`); i giochi scelti arrivano al motore come `forcedGames` con `pick`, e nel draft `starter` (chi ha scelto per secondo) prende il posto della moneta.
- Turno (SPEC §3.9): nei giochi a turni lo Schermo accende il giocatore di turno nella barra, spegne l'altro, colora la cornice del palco e fa passare la fascia «TOCCA A …»; un gioco nuovo a turni usa `TurnBar` e lo `turn` del motore, senza indicatori propri.
- Timer (SPEC §3.8): un gioco nuovo con risposta scritta va aggiunto a `GRACE_KINDS` in `match.ts`; il tempo in più durante una risposta (Asta e Formazione: +10 s per nome giusto) passa dall'evento `time_bonus`, che lo Schermo applica al timer in corso; le pause che devono girare anche a timer spento (es. i 5 secondi di Le Bandiere, `memo`) vanno in `PAUSE_KINDS`, mai con `setTimeout` nel motore; ogni attesa deve restare giocabile con `MatchConfig.timer === false` (un pulsante al posto del conto alla rovescia).
- Risposte scritte: usa sempre `AnswerBox`/`TextEntry` (tastiera di gioco sui touch, SPEC §10.4), passando `prompt` e `timer`; mai un `<input>` nudo dentro una partita. L'esito giusto/sbagliato sulla tastiera arriva da `VerdictCtx` (eventi `correct`/`goal`/`notice` e `wrong`/`miss`): un gioco nuovo deve emettere questi eventi.
- Aree sicure (SPEC §12.6): usa `var(--sal)`, `var(--sar)`, `var(--sat)`, `var(--sab)`, moltiplicate per `var(--inv)` dentro il palco; mai `env()` diretto.
- App installabile (SPEC §12.7): manifest e service worker li genera `vite-plugin-pwa` in `vite.config.ts`; i pacchetti delle domande (`data/`) e le bandiere (`flags/`) non vanno mai nella precache. Le icone si rigenerano con `node tools/icons.mjs`.
- Stanze con due telefoni (SPEC §12.8): ogni nuovo pulsante che fa avanzare il gioco dalle pulsantiere passa da `RoomCore.vote` (consenso), mai direttamente.
- App sul telefono (SPEC §12.10): ogni nuova schermata passa dallo stack di `App.tsx` (`push`/`back`), mai uno stato che il tasto «indietro» del sistema non chiude; sotto-schermate e fogli usano `useBackLayer`, le partite `useBackGuard` (`runtime/nav.ts`). L'azione principale di una pagina va nella prop `cta` di `Page` (barra in basso), i link da inviare con `shareLink`.
- Telefono (SPEC §12.9): aree di tocco ≥ 48 px reali (dentro il palco `calc(48px * var(--inv))`); vibrazioni solo tramite `runtime/haptics.ts` (`HAPTIC`), che rispetta l'interruttore delle Impostazioni.
- Voxel (SPEC §14.2): niente librerie 3D; modelli e rendering in `components/voxel.ts`, canvas piccolo ingrandito `pixelated`, 30 fps al massimo, fermo con `prefers-reduced-motion`.
- Audio: solo lo Schermo riproduce suoni; nessun autoplay prima del gesto "PREMI START". La musica resta ambient: solo onde sine/triangle, tempo lento, volume basso (SPEC §13).
- Figurine (SPEC §14.3, §4.16): `PlayerCard` mostra solo dati veri (migliore stagione di campionato, presenze/gol/assist), mai un voto; gli stili vengono da soglie oggettive in `gen_cards.py`. Le figurine sono **solo** il gioco Indovina la Figurina: per scelta dell'utente non vanno nelle rivelazioni degli altri giochi né a fine partita. Nessuna economia, collezione o mercato.
- Immagini di gioco (stemmi, foto): sempre `image-rendering: pixelated` su fondo a scacchiera scura, nomi dei file a hash che non nominano la squadra; le parti che rivelano la risposta (originale, squadra, attribuzione, figurina) restano nel `mask` del motore fino alla rivelazione. Fonti ed entità di un'istanza non arrivano mai a Schermo e pulsantiere prima della rivelazione (`hideRefs` in `games.ts`): le fonti nominano la risposta.
- Ogni risposta sbagliata va scritta in rosso sullo Schermo (`WrongSaid`, SPEC §3.6): un gioco nuovo deve registrare `said` in `last` (o `wrong` mentre la risposta è ancora in corso).

## Test e definizione di "fatto"

Una modifica è finita quando:
- lint, typecheck e test passano (`pnpm test`, `uv run pytest` dove pertinente);
- le regole di gioco toccate hanno test aggiornati;
- per le stanze, `pnpm e2e` copre Schermo + pulsantiere e Schermo + Regia e verifica che Schermo e pulsantiere non ricevano soluzioni; copre anche telefono touch in orizzontale (tastiera, tempo extra, rotazione, aree sicure, schermo intero), timer spento, consenso 1/2, vibrazioni, aree da 48 px e modelli voxel;
- per l'interfaccia, gli screenshot di `tools/shots.mjs` non mostrano testi o riquadri tagliati;
- per i dati, nessuna istanza usa campi mancanti o incoerenti e i filtri di `postprocess` restano attivi;
- `SPEC.md` è aggiornata se è cambiato un comportamento.

## Git

- Messaggi di commit in inglese, all'imperativo, con prefisso convenzionale (`feat:`, `fix:`, `data:`, `content:`, `docs:`, `test:`, `chore:`).
- Un branch per attività; niente push diretti su `main` dopo il commit iniziale.
- Non committare segreti: chiavi API e credenziali solo nei secret della piattaforma (CI).

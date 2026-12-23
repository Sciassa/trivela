# M04 — Europei maschili 1960–2004 e partite delle nazionali

Stato al 23 dicembre 2026, branch `feat/m04-europei-storici`. I dati sono nel repository e nel silver. Le domande sono generate e provate, ma **non pubblicate**: `generate.py`, i pacchetti dell'app e la baseline sono invariati.

**Serve una decisione dell'utente.** `CLAUDE.md` (invariante 1) vieta una fonte nuova senza una decisione registrata nella SPEC. `SPEC.md` e `CLAUDE.md` non sono stati toccati: il testo proposto è in fondo.

## Fonti e licenza

| Fonte | Versione | Licenza letta | Uso |
|---|---|---|---|
| martj42/international_results | commit `ca84241bb3eed854a1956a2fab442fe4daad40dd` | file `LICENSE`: testo integrale «CC0 1.0 Universal» | partite, punteggi, marcatori, minuti, rigori, autogol, vincitore della serie |
| openfootball/euro | commit `88d150a6c8db43925ea327b87e990f653c999b11` | file `LICENSE.md`: «CC0 1.0 Universal» | turni, gironi, supplementari, monetina, punteggio della serie; controllo di punteggi e marcatori |
| Wikipedia in inglese, 3 voci a revisione fissata (1984, 1992, 1996) | in `euro_history.WIKI`, con sha256 | CC BY-SA 4.0 | **solo controllo** dei totali dei marcatori: nessun contenuto copiato |

- Lo sha256 di ogni file letto è in `about` di `data/static/euro_history.json`.
- Il file resta CC0. Per collegare le persone si leggono le date di nascita dei file CC BY-SA già nel repository, ma non si copiano.
- Le fonti non sono indipendenti tra loro: il README di martj42 cita Wikipedia e RSSSF, le stesse basi di openfootball. L'accordo esclude gli errori di trascrizione, non un errore comune.

## Conteggi verificati

Ricontati sui CSV del commit fissato: coincidono tutti con quelli preliminari.

| Misura | Atteso | Ricontato |
|---|---|---|
| Partite | 50.093 | 50.093 |
| Eventi gol | 47.914 | 47.914 |
| Serie di rigori | 734 | 734 |
| Partite dell'Italia | 899 | 899 (15 maggio 1910 – 15 novembre 2026) |
| Partite delle fasi finali degli Europei 1960–2004 | 173 | 173 |
| Gol in quelle partite | 426 | 426 (36 su rigore) |
| Serie di rigori | 11 | 11 |
| Autogol | 5 | 5 (Ondruš 1976, Penev 1996, Govedarica 2000, Tudor e Jorge Andrade 2004) |

In tutte le 173 partite la somma dei gol è uguale al punteggio, supplementari compresi. La serie di rigori è separata.

## Copertura per edizione

Controllo dei marcatori: **uguale** a openfootball / differenza di **dettaglio** (un minuto o un rigore) / assente in openfootball ma confermato dai **totali** di Wikipedia. Gli 0-0 contano come uguali.

| Edizione | Sede | Squadre | Partite | Gol | Autogol | Rigori | Serie | Uguale / dettaglio / totali | Marcatori (collegati) | Vincitore |
|---|---|---|---|---|---|---|---|---|---|---|
| 1960 | Francia | 4 | 4 | 17 | 0 | 0 | 0 | 4 / 0 / 0 | 12 (6) | Unione Sovietica |
| 1964 | Spagna | 4 | 4 | 13 | 0 | 1 | 0 | 4 / 0 / 0 | 10 (5) | Spagna |
| 1968 | Italia | 4 | 5 | 7 | 0 | 0 | 0 | 5 / 0 / 0 | 6 (6) | Italia |
| 1972 | Belgio | 4 | 4 | 10 | 0 | 1 | 0 | 4 / 0 / 0 | 7 (5) | Germania Ovest |
| 1976 | Jugoslavia | 4 | 4 | 19 | 1 | 0 | 1 | 2 / 2 / 0 | 13 (11) | Cecoslovacchia |
| 1980 | Italia | 8 | 14 | 27 | 0 | 4 | 1 | 13 / 1 / 0 | 22 (18) | Germania Ovest |
| 1984 | Francia | 8 | 15 | 41 | 0 | 5 | 1 | 2 / 0 / 13 | 26 (18) | Francia |
| 1988 | Germania Ovest | 8 | 15 | 34 | 0 | 2 | 0 | 11 / 4 / 0 | 28 (24) | Paesi Bassi |
| 1992 | Svezia | 8 | 15 | 32 | 0 | 3 | 1 | 4 / 0 / 11 | 20 (15) | Danimarca |
| 1996 | Inghilterra | 16 | 31 | 64 | 1 | 6 | 4 | 6 / 0 / 25 | 48 (35) | Germania |
| 2000 | Belgio e Paesi Bassi | 16 | 31 | 85 | 1 | 7 | 1 | 30 / 1 / 0 | 53 (44) | Francia |
| 2004 | Portogallo | 16 | 31 | 77 | 2 | 7 | 2 | 31 / 0 / 0 | 48 (40) | Grecia |

- Il 1968 ha cinque partite perché la finale fu ripetuta. Dal 1984 non c'è la finale per il terzo posto; nel 1980 non ci sono semifinali.
- Totale: 116 uguali, 8 di dettaglio, 49 confermate dai totali, **0 in conflitto**. Punteggi e serie di rigori coincidono in 173 partite su 173.
- Non ci sono formazioni, rose, presenze, maglie, assist o allenatori: la fonte non li ha.

## Perimetro e nomi

- La fonte scrive «UEFA Euro» senza indicare il sesso. Il perimetro è un elenco esplicito di 12 edizioni (`euro_history.EDITIONS`: date, numero di partite, squadre, sede) più la frase del README «strictly men's full internationals». Se una di queste cose cambia, la costruzione si ferma.
- La fonte usa i nomi di oggi. `former_names.csv` dà Unione Sovietica, CSI (1992) e Repubblica Federale di Jugoslavia (2000). **Non dà la Germania Ovest**: la regola è la data (prima del 3 ottobre 1990), confermata da openfootball in tutte le partite.
- Germania Ovest e Germania, Unione Sovietica, CSI e Russia, le due Jugoslavie non si sommano mai.

## Differenze trovate

| Partita | martj42 | openfootball |
|---|---|---|
| 1976 Cecoslovacchia-Paesi Bassi, autogol di Ondruš | 73' | 77' |
| 1976 Jugoslavia-Germania Ovest, Džajić | 30' | 32' |
| 1980 finale, Vandereycken | 75' | 72' |
| 1988 Danimarca-Spagna: M. Laudrup, Povlsen, Gordillo | 24', 82', 66' | 26', 84', 68' |
| 1988, tre partite: Rats, Thon, Lytovchenko | 52', 85', 58' | 54', 87', 60' |
| 2000 Francia-Portogallo, Zidane al 117' | gol normale | rigore |

Il nome del marcatore è sempre lo stesso. In queste 8 partite il testo delle domande non mostra i minuti. Per il gol di Zidane non esistono domande sui rigoristi. Nell'intero dataset, fuori dal perimetro, ci sono anche una partita doppia (Tahiti–Nuova Caledonia, 17 febbraio 1974) e 45 righe-gol ripetute.

## Identità

La fonte ha solo il nome: **il nome da solo non è una prova**. Un marcatore si collega a una persona già nota soltanto se valgono tutte queste condizioni:

1. stesso nome completo;
2. stessa nazionale, in un Mondiale (rose 1930–2002) o in un torneo dal 2006;
3. una sola persona possibile;
4. data di nascita nota ed età tra 16 e 41 anni in ogni Europeo in cui ha segnato;
5. al massimo 10 anni tra le due partecipazioni;
6. se il nome è di una sola parola, un torneo prima **e** uno dopo.

| | Marcatori |
|---|---|
| Totale | 265 |
| Collegati (`link_basis` = `same_name_same_national_team:…`) | 203, di cui 31 con ID Transfermarkt |
| Nuovi, con ID `x:p:` stabile | 62 |
| Ambigui | 0 |

- È una prova forte, non una certezza: nel crosswalk il collegamento è `candidate`, mai `anchor`.
- Santillana, Maniche e Costinha non sono collegati per la regola 6. I possibili ID sono in `link_candidates`.
- I collegamenti a più di 4 anni di distanza (per esempio Džajić, Papin, Adams, Nedvěd) sono stati riletti a mano e sono plausibili.

## Domande possibili

Generatore `gen_europei.py`, 27 tipi di domanda con prefisso `eu_`. Numeri con il gold Transfermarkt; «posto» è lo spazio entro il 15% di nazionali nel pacchetto pubblicato oggi.

| Gioco | Candidate | Dopo `finalize` | Posto entro il 15% | Tetto proposto | **Guadagno** |
|---|---|---|---|---|---|
| Tiro Secco | 269 | 267 | 302 | 150 | **+150** (fino a 267 con un tetto più alto) |
| L'Asta | 41 | 41 | 20 | 20 | **+20** |
| La Decina | 5 | 5 | 151 | 5 | **+5** |
| Dal Dischetto | 4 | 4 | 161 | 5 | **+4** |
| Testa a Testa | 0 | — | — | — | 0 |
| Formazione, Maglia, altri | 0 | — | — | — | 0 |

- **Totale con i tetti proposti: 179.** Il tetto di 150 nel Tiro Secco evita che le domande storiche superino un terzo della famiglia «nazionali» (900 domande).
- **Prova completa:** il cablaggio qui sotto è stato applicato a una copia separata e rigenerato. 179 domande nuove, tutte `eu_`; **0 perse e 0 modificate** tra quelle pubblicate; 64 entità nuove, 0 perse o modificate; `test_packs`, `test_wc_history` e `test_euro_history` passano (106 test).
- Nessuna domanda pubblicata riguarda gli Europei prima del 2008: nessun doppione.
- **Testa a Testa:** l'ultimo passo di una catena chiede due valori vicini, e con 1–9 gol a testa esiste solo la coppia Shearer–Kluivert. Ogni catena finirebbe allo stesso modo.
- **Marcatori 1960–2004:** la classifica completa manca perché al decimo posto ci sono 7 giocatori a 5 gol, oltre il limite di 6 pari merito. Restano 1960–1988, 1988–2004, 1996–2004 e la Francia.
- **Capocannoniere:** solo nelle 8 edizioni con un primo posto non condiviso. Quella del 1984 cade in `finalize`, con la tripletta dello stesso anno, perché tra le opzioni c'è Elkjær (`SHOW_FINGERPRINTS`).
- **Liste escluse:** quelle con un giocatore noto con un nome diverso dal cognome della fonte (Amancio, Marcelino, Dani, Alfonso, Domingos, Brylle, João Pinto), perché una risposta giusta sarebbe giudicata sbagliata.

## Tutte le partite delle nazionali

La fonte ha 50.093 partite, ma i marcatori coprono solo una parte: 47.914 gol su 147.189 (32,6%). Dove ci sono, sono quasi sempre completi: 15.533 partite complete, 7 parziali, 4.009 finite 0-0, 30.544 senza alcun marcatore.

| Competizione | Partite | Marcatori completi o 0-0 | Senza marcatori |
|---|---|---|---|
| Mondiali | 1.068 | 1.068 | 0 |
| Europei | 388 | 388 | 0 |
| Coppa America | 869 | 869 | 0 |
| Coppa d'Africa | 845 | 844 | 1 |
| Qualificazioni mondiali | 8.771 | 8.730 | 34 (più 7 parziali) |
| Qualificazioni europee | 2.824 | 2.821 | 3 (vittorie 3-0 a tavolino) |
| Nations League UEFA | 814 | 672 | 142 |
| Amichevoli | 18.280 | 1.560 (solo 0-0) | 16.720 |

### Italia: 899 partite

480 vittorie, 244 pareggi, 175 sconfitte secondo i punteggi della fonte (le serie di rigori contano come pareggi); 1.577 gol fatti, 886 subiti.

| Decennio | Partite | Marcatori completi | 0-0 | Senza marcatori | Gol elencati / gol segnati (due squadre) |
|---|---|---|---|---|---|
| 1910 | 22 | 0 | 1 | 21 | 0 / 82 (0%) |
| 1920 | 62 | 8 | 3 | 51 | 42 / 253 (17%) |
| 1930 | 66 | 10 | 2 | 54 | 35 / 232 (15%) |
| 1940 | 19 | 0 | 0 | 19 | 0 / 80 (0%) |
| 1950 | 47 | 11 | 1 | 35 | 39 / 139 (28%) |
| 1960 | 62 | 30 | 6 | 26 | 96 / 184 (52%) |
| 1970 | 85 | 32 | 14 | 39 | 101 / 221 (46%) |
| 1980 | 97 | 38 | 12 | 47 | 94 / 203 (46%) |
| 1990 | 105 | 57 | 17 | 31 | 147 / 226 (65%) |
| 2000 | 127 | 68 | 11 | 48 | 178 / 290 (61%) |
| 2010 | 125 | 71 | 9 | 45 | 200 / 317 (63%) |
| 2020 | 82 | 58 | 6 | 18 | 174 / 236 (74%) |
| **Totale** | **899** | **383** | **82** | **434** | **1.106 / 2.463 (45%)** |

- **Completi per l'Italia:** Mondiali (83 partite), qualificazioni mondiali (128), Europei (49) e qualificazioni europee (126, tranne Italia-Serbia del 2010, 3-0 a tavolino).
- **Vuoti:** tutte le 360 amichevoli con gol, la Coppa Internazionale (46 partite) e parte della Nations League.
- **Non possibile:** una classifica dei marcatori azzurri di sempre. La fonte dà 27 gol a Gigi Riva, che ne ha 35 ufficiali.
- **Possibile, con la finestra dichiarata:** marcatori dell'Italia tra Mondiali, Europei e qualificazioni; risultati storici; bilancio contro una nazionale. Prima serve un controllo delle qualificazioni con una seconda fonte, che qui non è stato fatto.

## Limiti

- Per 49 partite (1984, 1992, 1996) il controllo è sul totale di ogni giocatore nell'edizione, non sulla singola partita.
- **Giudizio delle risposte:** tra tutte le candidate, 30 dei 116 nomi nuovi per l'indice hanno una chiave già usata nell'indice (Kluivert, Trezeguet, Chiesa, Inzaghi, Müller…). Come per i Mondiali storici, vanno scritti con nome e cognome: «Trezeguet» da solo è giudicato sbagliato.
- `euro_history.json` non si aggiorna da solo: i tornei sono conclusi e i commit fissati. Si rifà con `uv run python -m trivela_data.euro_history`; due costruzioni danno lo stesso sha256 (`15c1de7b60df…`).
- La pipeline completa della piattaforma non è stata eseguita: il caricamento nel silver è provato su un magazzino vuoto nei test.
- `assets.polite_get` accetta ora un User-Agent esplicito, perché quello predefinito nomina il progetto. Il comportamento predefinito è invariato.

## Cablaggio proposto (da applicare nella sessione principale)

1. Registrare la decisione nella SPEC e nell'invariante 1 di `CLAUDE.md`. Testo proposto: «**Europei maschili 1960–2004** da martj42/international_results (CC0), a un commit fissato, con turni e controllo da openfootball/euro (CC0): `euro_history.py`, elenco esplicito delle edizioni; niente formazioni; i collegamenti di identità solo con `link_basis`».
2. Applicare il diff (verificato con `git apply --check`).
3. `pnpm data:generate`, `node tools/flags.mjs`, lettura della parità, `uv run python -m trivela_data.platform baseline --accept`.

```diff
diff --git a/data/tests/test_packs.py b/data/tests/test_packs.py
index a897f8c..4225a30 100644
--- a/data/tests/test_packs.py
+++ b/data/tests/test_packs.py
@@ -436,7 +436,9 @@ def test_national_teams_are_a_small_share_of_every_game():
     ts = load("tiro_secco")
     history = sum(1 for it in ts if it["generator"].startswith("wc_"))
+    euros = sum(1 for it in ts if it["generator"].startswith("eu_"))        # M04: Euros 1960–2004, EURO_CAPS
     fam = Counter(it.get("tag") for it in ts)
-    assert 450 <= fam["nazionali"] - history <= 600, fam
+    assert 450 <= fam["nazionali"] - history - euros <= 600, fam
     assert 0 < history <= 180, history
+    assert 0 < euros <= 150, euros
 
 
diff --git a/data/tests/test_wc_history.py b/data/tests/test_wc_history.py
index 02c3a0c..9885e15 100644
--- a/data/tests/test_wc_history.py
+++ b/data/tests/test_wc_history.py
@@ -277,5 +277,6 @@ def test_the_history_has_its_own_allowance_and_takes_no_approved_place():
     for g, items in packs.items():
         hist = [it for it in items if generate.is_history(it)]
-        assert 0 < len(hist) <= generate.HIST_CAPS[g], g
+        old = Counter(it["generator"][:3] for it in hist)
+        assert 0 < old["wc_"] <= generate.HIST_CAPS[g] and old["eu_"] <= generate.EURO_CAPS.get(g, 0), g
         assert len(items) - len(hist) <= generate.CAPS[g] + sum(v for k, v in generate.CAPS.items() if k.startswith(f"{g}_")), g
 
diff --git a/data/trivela_data/generate.py b/data/trivela_data/generate.py
index a4bbe7a..7ec90de 100644
--- a/data/trivela_data/generate.py
+++ b/data/trivela_data/generate.py
@@ -17,4 +17,5 @@ from . import (
     gen_anomalie,
     gen_bandiere,
+    gen_europei,
     gen_figurina,
     gen_incrocio,
@@ -56,6 +57,10 @@ HIST_CAPS = {"tiro_secco": 180, "decina": 20, "asta": 80, "dischetto": 25, "form
 
 
+# M04: the men's Euros 1960–2004 (generators `eu_…`, gen_europei) come after them, with an allowance of their own
+EURO_CAPS = {"tiro_secco": 150, "decina": 5, "asta": 20, "dischetto": 5}
+
+
 def is_history(it: dict) -> bool:
-    return it["generator"].startswith("wc_")
+    return it["generator"].startswith(("wc_", "eu_"))
 
 
@@ -250,5 +255,5 @@ def main(only: list[str] | None = None) -> None:
     packs: dict[str, list[dict]] = {g: [] for g in GAMES}
     for mod in (gen_quiz, gen_anomalie, gen_valore, gen_matches, gen_lists, gen_players, gen_testa, gen_seasons, gen_bandiere, gen_stemma, gen_figurina,
-                gen_nazionali, gen_mondiali, gen_incrocio):
+                gen_nazionali, gen_mondiali, gen_europei, gen_incrocio):
         for game, items in mod.generate(t).items():
             packs[game] += items
@@ -307,9 +312,10 @@ def main(only: list[str] | None = None) -> None:
         # World Cups are national-team questions: with them the nationals stay within NAT_SHARE of the pack (the
         # Tiro Secco has its family caps instead)
-        room = HIST_CAPS.get(g, 0)
-        if g != "tiro_secco":
-            nat = sum(1 for it in packs[g] if is_national(it))
-            room = min(room, max(0, int((NAT_SHARE * len(packs[g]) - nat) / (1 - NAT_SHARE))))
-        packs[g] += cap(items, room)
+        for prefix, caps in (("wc_", HIST_CAPS), ("eu_", EURO_CAPS)):
+            room = caps.get(g, 0)
+            if g != "tiro_secco":
+                nat = sum(1 for it in packs[g] if is_national(it))
+                room = min(room, max(0, int((NAT_SHARE * len(packs[g]) - nat) / (1 - NAT_SHARE))))
+            packs[g] += cap([it for it in items if it["generator"].startswith(prefix)], room)
     # L'Incrocio counts the grids its universe can give, not the items of its pack (one universe)
     grids = gen_incrocio.estimate_grids(packs["incrocio"][0]) if packs["incrocio"] else 0
@@ -348,8 +354,10 @@ def main(only: list[str] | None = None) -> None:
             {"family": "wikimedia", "label": "Wikimedia Commons (stemmi e foto con licenza libera, vedi assets-manifest.json)", "url": "https://commons.wikimedia.org",
              "licence": "per file: CC0, pubblico dominio, CC BY, CC BY-SA"},
-            {"family": "openfootball", "label": "openfootball (fase a eliminazione diretta dei Mondiali 2026, verificata su Transfermarkt; controllo dei risultati dei campionati)",
+            {"family": "openfootball", "label": "openfootball (fase a eliminazione diretta dei Mondiali 2026, verificata su Transfermarkt; controllo dei risultati dei campionati; turni e serie di rigori degli Europei 1960–2004)",
              "url": "https://github.com/openfootball", "licence": "CC0 1.0 (pubblico dominio)"},
             {"family": "fjelstul", "label": "Fjelstul World Cup Database (formazioni dei Mondiali 2006–2022; Mondiali 1930–2002: partite, gol, rose, presenze)", "url": "https://github.com/jfjelstul/worldcup",
              "licence": f"CC BY-SA 4.0 ({CC_BY_SA}), © 2023 Joshua C. Fjelstul, Ph.D. (dati modificati: abbinati a Transfermarkt); le domande che li usano sono CC BY-SA 4.0"},
+            {"family": "international_results", "label": "International football results (martj42; Europei maschili 1960–2004: partite, gol, rigori)",
+             "url": "https://github.com/martj42/international_results", "licence": "CC0 1.0"},
             {"family": "wikipedia", "label": "Wikipedia in inglese (formazioni degli Europei 2008–2024, revisioni fissate)",
              "url": "https://en.wikipedia.org/wiki/UEFA_European_Championship",
```

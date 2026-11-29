import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import type { MatchState, EngineCtx } from "@trivela/engine";
import type { Packs } from "@trivela/protocol";
import { audio } from "@trivela/audio";
import { exportMemory, importMemory, loadCore, seenIds } from "./runtime/packs";
import { savedYear, saveYear, setTimerOn, timerOn, YEAR_CHOICES } from "./runtime/settings";
import { hapticsOn, setHaptics } from "./runtime/haptics";
import { canInstall, enterFullscreenOnPhone, install, isInstalled, isIOS, onInstallChange } from "./runtime/install";
import { isRoomCode } from "./runtime/roomCore";
import { initNav, popEntries, pushEntry, transition } from "./runtime/nav";
import { Fit, Page, setSpeller, spellerOn, Stage } from "./components/ui";
import { Sprite } from "./components/sprites";
import { Logo } from "./components/scenery";
import { VoxelBall, VoxelTrophy } from "./components/Voxel3D";
import { Setup } from "./screens/Setup";
import { LocalMatch } from "./screens/LocalMatch";
import { savedTournamentSummary, Tournament } from "./screens/Tournament";
import { GamePicker, type Format } from "./screens/GamePicker";
import { RoomScreen, RoomJoin, HostRoom, PadRoom } from "./screens/Rooms";
import { CATALOG_GAMES, DRAW_LINE, GAME_NAMES } from "./rules";

type Route =
  | { name: "start" }
  | { name: "menu" }
  | { name: "setup"; format?: Format }
  | { name: "pick"; purpose: Format["kind"] }
  | { name: "local"; state: MatchState; tableMode: boolean; ctx: EngineCtx; format?: Format }
  | { name: "tournament" }
  | { name: "room-screen" }
  | { name: "join" }
  | { name: "credits" }
  | { name: "audio" };

function hashRoute(): { role: "host" | "p1" | "p2"; code: string } | null {
  const m = location.hash.match(/^#\/join\/([A-Z]+)\?r=(host|p1|p2)/);
  return m && isRoomCode(m[1]!) ? { code: m[1]!, role: m[2] as "host" | "p1" | "p2" } : null;
}

function MenuCard({ icon, title, text, color, onClick, primary, compact, badge, i }: { icon: ReactNode; title: string; text: string; color: string; onClick: () => void; primary?: boolean; compact?: boolean; badge?: string; i: number }) {
  return (
    <button className={`menu-card ${primary ? "primary" : ""} ${compact ? "compact" : ""}`} style={{ "--c": color, "--i": i } as CSSProperties} onClick={onClick}>
      {badge && <span className="badge">{badge}</span>}
      <span className="ico">{icon}</span>
      <span>
        <b>{title}</b>
        <small>{text}</small>
      </span>
    </button>
  );
}

/**
 * The settings every match starts from, in sight on the home screen (SPEC §3.8): countdowns on or off and the
 * "from year" filter. They are remembered on the device; the set-up pages can still change the year for one match.
 */
function HomeSettings({ onOptions, onCredits, total }: { onOptions: () => void; onCredits: () => void; total: number }) {
  const [timer, setTimer] = useState(timerOn);
  const [installable, setInstallable] = useState(canInstall);
  useEffect(() => onInstallChange(() => setInstallable(canInstall())), []);
  const [year, setYear] = useState(savedYear);
  const idx = Math.max(0, YEAR_CHOICES.indexOf(year as (typeof YEAR_CHOICES)[number]));
  const step = (d: number) => {
    const next = YEAR_CHOICES[(idx + d + YEAR_CHOICES.length) % YEAR_CHOICES.length]!;
    audio.play("blip");
    saveYear(next);
    setYear(next);
  };
  const flip = (on: boolean) => {
    audio.play("blip");
    setTimerOn(on);
    setTimer(on);
  };
  return (
    <section className="menu-settings" aria-label="Impostazioni">
      <div className="set">
        <span className="set-label">TIMER</span>
        <div className="set-seg" role="group" aria-label="Timer">
          <button className={timer ? "on" : ""} aria-pressed={timer} onClick={() => flip(true)}>
            ON
          </button>
          <button className={timer ? "" : "on"} aria-pressed={!timer} onClick={() => flip(false)}>
            OFF
          </button>
        </div>
        <span className="set-note">{timer ? "Tempo per rispondere, più 10 secondi per finire di scrivere" : "Nessun conto alla rovescia: gli indizi si scoprono a mano"}</span>
      </div>
      <div className="set year">
        <span className="set-label">FILTRO ANNO</span>
        <div className="set-step" role="group" aria-label="Filtro anno">
          <button aria-label="Anno precedente" onClick={() => step(-1)}>
            ◂
          </button>
          <span className="set-value">{year === null ? "TUTTE LE STAGIONI" : `DAL ${year} IN POI`}</span>
          <button aria-label="Anno successivo" onClick={() => step(1)}>
            ▸
          </button>
        </div>
        <span className="set-note">{year === null ? "Domande dal 2012/13 a oggi" : "Elenchi e classifiche usano sempre tutte le stagioni"}</span>
      </div>
      <div className="set tools">
        <button className="btn ghost small" onClick={onOptions}>
          ♪ IMPOSTAZIONI
        </button>
        <button className="btn ghost small" onClick={onCredits}>
          FONTI DEI DATI
        </button>
        {installable && (
          <button className="btn small install-btn" onClick={() => void install()}>
            ▼ INSTALLA L'APP
          </button>
        )}
        <span className="set-note">{total.toLocaleString("it-IT")} domande · {CATALOG_GAMES.length} giochi</span>
      </div>
    </section>
  );
}

export function App() {
  const [data, setData] = useState<{ packs: Packs; ctx: EngineCtx } | null>(null);
  // the screens opened so far, the current one last: «back» (system gesture or button) goes to the previous one (SPEC §12.10)
  const [stack, setStack] = useState<Route[]>([{ name: "start" }]);
  const route = stack[stack.length - 1]!;
  const stackRef = useRef(stack);
  stackRef.current = stack;
  useEffect(() => {
    initNav(() => {
      if (stackRef.current.length > 1) transition(() => setStack((st) => st.slice(0, -1)));
    });
  }, []);
  const push = (r: Route) => {
    pushEntry();
    transition(() => setStack((st) => [...st, r]));
  };
  const replace = (r: Route) => transition(() => setStack((st) => [...st.slice(0, -1), r]));
  const back = () => history.back();
  const [remote, setRemote] = useState(hashRoute);
  useEffect(() => {
    const h = () => setRemote(hashRoute());
    window.addEventListener("hashchange", h);
    return () => window.removeEventListener("hashchange", h);
  }, []);
  // phones joining a room never download questions nor the people index
  useEffect(() => {
    if (!remote && !data) void loadCore().then(setData);
  }, [remote, data]);

  // visual check of the voxel models (tools/shots.mjs, tools/e2e.mjs): ?voxel
  if (new URLSearchParams(location.search).has("voxel")) {
    return (
      <Stage variant="dusk">
        <div className="home voxel-preview">
          <VoxelTrophy size={300} />
          <VoxelBall size={160} />
        </div>
      </Stage>
    );
  }
  if (remote) return remote.role === "host" ? <HostRoom key={remote.code} code={remote.code} /> : <PadRoom key={remote.code + remote.role} code={remote.code} role={remote.role} />;
  if (!data) {
    return (
      <Stage variant="sunset" portrait>
        <div className="home">
          <VoxelBall size={150} />
          <div className="px blink">CARICAMENTO…</div>
        </div>
      </Stage>
    );
  }
  const go = (r: Route) => {
    audio.play("select");
    push(r);
  };
  /** Back to the menu from any depth: the history entries of the screens in between go too. */
  const menu = () => {
    audio.play("select");
    popEntries(stackRef.current.length - 1);
    transition(() => setStack((st) => st.slice(0, 1)));
  };
  const { packs, ctx } = data;
  const tourney = route.name === "menu" ? savedTournamentSummary() : null;
  const total = Object.values(packs.manifest.counts).reduce((a, b) => a + (b ?? 0), 0);
  switch (route.name) {
    case "start":
      return (
        <Stage variant="sunset" portrait>
          <div
            className="home"
            // a click, not a pointerdown: on touch screens the same tap would also press the menu card that appears under the finger
            onClick={async () => {
              enterFullscreenOnPhone();
              await audio.unlock();
              audio.startMusic();
              audio.play("coin");
              replace({ name: "menu" });
            }}
          >
            <Logo size={150} />
            <div className="tagline">IL QUIZ PER MANIACI DEL CALCIO</div>
            <div className="start-cta blink">PREMI START</div>
            <div className="stat">
              {total.toLocaleString("it-IT")} domande verificate · dati aggiornati al {packs.manifest.snapshot || "—"}
            </div>
          </div>
        </Stage>
      );
    case "menu":
      return (
        <Stage variant="sunset" portrait>
          <div className="home">
            <Fit center>
              <div className="home-menu">
                <div className="menu-hero">
                  <Logo size={78} />
                  <div className="tagline">IL QUIZ PER MANIACI DEL CALCIO</div>
                </div>
                <div className="menu-cols">
                  <section className="menu-group">
                    <h2>GIOCA SU QUESTO SCHERMO</h2>
                    <MenuCard primary badge="CONSIGLIATO" color="#ffd23f" icon={<Sprite name="screen" size={72} />} title="PARTITA CLASSICA" text={`${DRAW_LINE}, due giocatori`} onClick={() => go({ name: "setup" })} i={0} />
                    <div className="menu-pair">
                      <MenuCard color="#5ee06a" icon={<Sprite name="clock" size={56} />} title="SFIDA RAPIDA" text="Un gioco a scelta, 3 round a testa" onClick={() => go({ name: "pick", purpose: "quick" })} i={1} />
                      <MenuCard color="#7fd8ff" icon={<Sprite name="face" size={56} />} title="ALLENAMENTO" text="Da solo, senza avversari" onClick={() => go({ name: "pick", purpose: "training" })} i={2} />
                    </div>
                  </section>
                  <section className="menu-group">
                    <h2>CON GLI AMICI</h2>
                    <MenuCard compact color="#4adfff" icon={<Sprite name="phone" size={48} />} title="SCHERMO + TELEFONI" text="Con conduttore o 2 pulsantiere" onClick={() => go({ name: "room-screen" })} i={3} />
                    <MenuCard compact color="#ff7ad9" icon={<Sprite name="trophy" size={48} />} title="TORNEO TRA AMICI" text={tourney ?? "Da 4 a 12 giocatori"} badge={tourney ? "IN CORSO" : undefined} onClick={() => go({ name: "tournament" })} i={4} />
                    <MenuCard compact color="#c9a8ff" icon={<Sprite name="maglia" size={48} />} title="ENTRA CON CODICE" text="Questo telefono è Regia o pulsantiera" onClick={() => go({ name: "join" })} i={5} />
                  </section>
                </div>
                <HomeSettings onOptions={() => go({ name: "audio" })} onCredits={() => go({ name: "credits" })} total={total} />
              </div>
            </Fit>
          </div>
        </Stage>
      );
    case "setup":
      return (
        <Setup
          key={route.format ? `${route.format.kind}-${route.format.game}` : "classic"}
          format={route.format}
          onBack={back}
          onStart={(r) => push({ name: "local", state: r.state, tableMode: r.tableMode, ctx: r.ctx, format: route.format })}
        />
      );
    case "pick":
      return <GamePicker purpose={route.purpose} onBack={back} onPick={(game) => go({ name: "setup", format: { kind: route.purpose, game } })} />;
    case "local":
      return <LocalMatch initial={route.state} ctx={route.ctx} tableMode={route.tableMode} onExit={menu} onAbort={menu} onAgain={() => replace({ name: "setup", format: route.format })} />;
    case "tournament":
      return <Tournament onBack={back} />;
    case "room-screen":
      return <RoomScreen ctx={ctx} onBack={back} />;
    case "join":
      return <RoomJoin onBack={back} />;
    case "audio":
      return <AudioSettings onBack={back} />;
    case "credits":
      return (
        <Page title="FONTI E VERIFICA" onBack={back} wide>
          <div className="panel">
            Ogni domanda è calcolata sui dati, non scritta a mano: partite, formazioni, marcatori, trasferimenti e numeri di maglia vengono da un'unica fonte pubblica. I record incompleti o incoerenti (per esempio partite in cui i gol registrati non tornano con il risultato) vengono scartati, e classifiche ed elenchi dichiarano sempre competizione e stagioni coperte.
          </div>
          {packs.manifest.sources.map((s) => (
            <div key={s.family} className="panel col" style={{ gap: 4 }}>
              <span className="label c-accent">{s.label}</span>
              <a href={s.url} target="_blank" rel="noreferrer">
                {s.url}
              </a>
              <span className="note">Licenza: {s.licence}</span>
            </div>
          ))}
          <div className="panel grid2">
            {Object.entries(packs.manifest.counts).map(([g, n]) => (
              <div key={g}>
                {GAME_NAMES[g as keyof typeof GAME_NAMES]}: <span className="c-accent">{n}</span>
              </div>
            ))}
          </div>
          <AssetCredits />
          <div className="note">Dati aggiornati al {packs.manifest.snapshot} · pacchetto {packs.manifest.version}</div>
        </Page>
      );
  }
}

interface AssetEntry {
  kind: string;
  subject: string;
  page: string;
  attribution: string;
  licence: string;
  trademark: boolean;
}

/**
 * Who made each crest and photo, and under which licence (SPEC §0.8): the assets manifest, fetched only when asked
 * for, since it lists every file.
 */
function AssetCredits() {
  const [m, setM] = useState<{ about: string; counts: Record<string, number>; assets: AssetEntry[] } | null>(null);
  const [busy, setBusy] = useState(false);
  if (!m)
    return (
      <button
        className="btn ghost"
        disabled={busy}
        onClick={() => {
          setBusy(true);
          void fetch("./data/assets-manifest.json")
            .then((r) => r.json())
            .then(setM)
            .catch(() => setBusy(false));
        }}
      >
        {busy ? "CARICO…" : "AUTORI E LICENZE DI STEMMI E FOTO ▶"}
      </button>
    );
  return (
    <div className="panel col asset-credits" style={{ gap: 8 }}>
      <span className="label c-accent">
        STEMMI E FOTO · {m.counts.stemmi ?? 0} stemmi, {m.counts.foto ?? 0} foto
      </span>
      <span className="note">{m.about}</span>
      {m.assets.map((a) => (
        <span key={`${a.kind}${a.subject}`} className="note">
          {a.kind === "stemma" ? "Stemma" : "Foto"}:{" "}
          <a href={a.page} target="_blank" rel="noreferrer">
            {a.attribution}
          </a>
          {a.trademark ? " · marchio registrato" : ""}
        </span>
      ))}
    </div>
  );
}

/**
 * The memory of the questions already played on this device (SPEC §5.3, v18): saved to a file and loaded on another
 * phone or browser, so that a new device does not ask again what was already asked. No server, no account.
 */
function MemoryField() {
  const [count, setCount] = useState(() => seenIds().length);
  const [note, setNote] = useState("");
  const file = useRef<HTMLInputElement>(null);
  const save = () => {
    const url = URL.createObjectURL(new Blob([exportMemory()], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "trivela-memoria.json";
    a.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 2000);
    setNote("Memoria salvata nel file trivela-memoria.json.");
  };
  const load = async (f: File | undefined) => {
    if (!f) return;
    try {
      const n = importMemory(await f.text());
      setCount(seenIds().length);
      setNote(n ? `Caricate ${n} domande già giocate: non usciranno di nuovo per prime.` : "Nessuna domanda nuova nel file: la memoria era già aggiornata.");
    } catch (e) {
      setNote(e instanceof Error ? e.message : "File non valido.");
    }
  };
  return (
    <div className="field">
      <label>MEMORIA DELLE DOMANDE</label>
      <span className="note">
        Questo dispositivo ricorda {count} domande già giocate e non le ripropone finché ce ne sono di nuove. Cambi telefono o browser? Salva la
        memoria e caricala sull'altro. Nelle stanze i telefoni dei giocatori la condividono da soli con lo Schermo.
      </span>
      <div className="grid2">
        <button className="btn ghost" onClick={save}>
          SALVA SU FILE
        </button>
        <button className="btn ghost" onClick={() => file.current?.click()}>
          CARICA DA FILE
        </button>
      </div>
      <input ref={file} type="file" accept="application/json,.json" hidden onChange={(e) => void load(e.target.files?.[0])} />
      {note && <span className="note">{note}</span>}
    </div>
  );
}

function AudioSettings({ onBack }: { onBack: () => void }) {
  const [p, setP] = useState(audio.prefs);
  const [speller, setSp] = useState(spellerOn);
  const [haptics, setHp] = useState(hapticsOn);
  const upd = (x: Partial<typeof p>) => {
    audio.setPrefs(x);
    setP({ ...audio.prefs });
    audio.play("blip");
  };
  return (
    <Page title="IMPOSTAZIONI" onBack={onBack}>
      <div className="field">
        <label>MUSICA</label>
        <input type="range" min={0} max={1} step={0.1} value={p.music} onChange={(e) => upd({ music: Number(e.target.value) })} />
      </div>
      <div className="field">
        <label>EFFETTI</label>
        <input type="range" min={0} max={1} step={0.1} value={p.sfx} onChange={(e) => upd({ sfx: Number(e.target.value) })} />
      </div>
      <button className="btn big" onClick={() => upd({ muted: !p.muted })}>
        {p.muted ? "AUDIO SPENTO" : "AUDIO ACCESO"}
      </button>
      <div className="field">
        <label>CORRETTORE ORTOGRAFICO DEI NOMI</label>
        <button
          className={`btn ${speller ? "" : "ghost"}`}
          onClick={() => {
            setSpeller(!speller);
            setSp(!speller);
          }}
        >
          {speller ? "ACCESO" : "SPENTO"}
        </button>
        <span className="note">Corregge solo l'ortografia di un nome già scritto quasi per intero: non completa e non suggerisce risposte.</span>
      </div>
      <div className="field">
        <label>VIBRAZIONE DEL TELEFONO</label>
        <button
          className={`btn ${haptics ? "" : "ghost"}`}
          onClick={() => {
            setHaptics(!haptics);
            setHp(!haptics);
            if (!haptics) navigator.vibrate?.(50);
          }}
        >
          {haptics ? "ACCESA" : "SPENTA"}
        </button>
        <span className="note">Quando ti prenoti, quando l'avversario si prenota prima di te, e quando scade il tempo e partono i 10 secondi per finire di scrivere. Su iPhone il browser non la supporta.</span>
      </div>
      <div className="field">
        <label>APP A TUTTO SCHERMO</label>
        {isInstalled() ? (
          <span className="note">TRIVELA è installata: si apre a tutto schermo, senza le barre del browser.</span>
        ) : (
          <span className="note">
            {isIOS()
              ? "Su iPhone e iPad: tocca Condividi (il quadrato con la freccia) in Safari, poi «Aggiungi alla schermata Home». Da lì TRIVELA si apre a tutto schermo, senza barre e senza gesti del browser."
              : "Su Android: menu del browser (⋮), poi «Installa app» o «Aggiungi a schermata Home». Da lì TRIVELA si apre a tutto schermo, senza barre e senza gesti del browser."}
          </span>
        )}
      </div>
      <MemoryField />
      <span className="label">PROVA GLI EFFETTI</span>
      <div className="grid3">
        {(["goal", "sad", "post", "boo", "buzz", "fanfare"] as const).map((s) => (
          <button key={s} className="btn ghost" onClick={() => audio.play(s)}>
            {s.toUpperCase()}
          </button>
        ))}
      </div>
    </Page>
  );
}

import { useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { audio } from "@trivela/audio";
import { Fit, FitLine } from "../components/ui";
import { Sprite, type SpriteName } from "../components/sprites";
import { Avatar, AvatarBust } from "../components/Avatar";
import { BrandMark } from "../components/scenery";
import { decode, DEFAULT_AVATAR, fromName, TROPHIES, type Mood } from "../components/avatar";
import { bestGame, accuracy } from "../runtime/stats";
import { useAccount } from "../runtime/account";
import { HAPTIC, vibrate } from "../runtime/haptics";
import { useBackLayer } from "../runtime/nav";
import { useReducedMotion } from "../runtime/motion";
import { guestAvatar, savedYear, saveYear, setTimerOn, timerOn, YEAR_CHOICES } from "../runtime/settings";
import { GAME_NAMES, DRAW_LINE } from "../rules";

export type HomeTarget = "classic" | "teams" | "quick" | "training" | "room" | "online" | "join" | "tournament" | "profile" | "avatar" | "login" | "settings" | "credits";

interface Mode {
  id: "classic" | "teams" | "quick" | "training" | "room" | "online" | "tournament";
  name: string;
  text: string;
  /** A shorter line for narrow cards (v28: never two lines). */
  short?: string;
  tag: string;
  color: string;
  icon: SpriteName;
}

const MODES: Mode[] = [
  { id: "classic", name: "PARTITA CLASSICA", text: `${DRAW_LINE}, 1 contro 1`, tag: "1V1 · 5 GIOCHI", color: "#ffd23f", icon: "screen" },
  { id: "teams", name: "SQUADRE", text: "1 contro 2 o 2 contro 2, anche su questo schermo", short: "1 contro 2 o 2 contro 2", tag: "1V2 · 2V2", color: "#ff8a3d", icon: "testa_a_testa" },
  { id: "quick", name: "SFIDA RAPIDA", text: "Un gioco a scelta, 3 round a testa", tag: "1V1 · 1 GIOCO", color: "#5ee06a", icon: "clock" },
  { id: "online", name: "SFIDA A DISTANZA", text: "Ognuno sul suo dispositivo, anche lontani: 1v1, 1v2, 2v2", short: "Ognuno sul suo dispositivo, anche lontani", tag: "2–4 DISPOSITIVI", color: "#7cf2a8", icon: "phone" },
  { id: "room", name: "SCHERMO + TELEFONI", text: "Lo schermo grande e i telefoni come pulsantiere", short: "I telefoni come pulsantiere", tag: "FINO A 4 + REGIA", color: "#4adfff", icon: "phone" },
  { id: "training", name: "ALLENAMENTO", text: "Da solo, senza avversari", tag: "SOLO", color: "#b58cff", icon: "face" },
  { id: "tournament", name: "TORNEO", text: "Da 4 a 12 amici, girone e finale", tag: "4–12", color: "#ff5a5a", icon: "trophy" },
];

const MODE_KEY = "trivela.homeMode";
function savedMode(): Mode["id"] {
  try {
    const m = localStorage.getItem(MODE_KEY);
    return MODES.some((x) => x.id === m) ? (m as Mode["id"]) : "classic";
  } catch {
    return "classic";
  }
}

/** Silly things the avatar does when touched (transform and opacity only; with reduced motion only the bubble). */
const ANIMS: { cls: string; mood: Mood; say: string }[] = [
  { cls: "a-jump", mood: "cheer", say: "GOL!" },
  { cls: "a-juggle", mood: "happy", say: "PALLEGGIO!" },
  { cls: "a-flip", mood: "cheer", say: "CAPRIOLA!" },
  { cls: "a-trip", mood: "sweat", say: "OPS…" },
  { cls: "a-shake", mood: "sad", say: "VAR?!" },
  { cls: "a-wave", mood: "happy", say: "CIAO!" },
];

function TabIcon({ name, size = 28 }: { name: SpriteName; size?: number }) {
  return <Sprite name={name} size={size} />;
}

/**
 * The start screen (SPEC §15, v21). Upright, like a mobile game: your avatar in the middle (touch it), the record
 * above, the mode and a big PLAY under the thumb, tabs at the bottom. Sideways and on computers the same pieces sit
 * side by side: tabs as a rail on the left, the avatar in the middle, the modes on the right. All inside the scaled
 * stage, so the pixels stay crisp.
 */
export function Home({ go, tourney, total, snapshot }: { go: (t: HomeTarget) => void; tourney: string | null; total: number; snapshot: string }) {
  const acc = useAccount();
  const reduced = useReducedMotion();
  const profile = acc.status === "in" ? acc.profile : null;
  const code = profile ? profile.avatar : guestAvatar("__me__");
  const avatar = useMemo(() => decode(code, profile ? fromName(profile.username) : DEFAULT_AVATAR), [code, profile]);
  const [mode, setMode] = useState<Mode["id"]>(savedMode);
  const [sheet, setSheet] = useState<"rooms" | null>(null);
  useBackLayer(sheet !== null, () => setSheet(null));
  // what's new (v21): once, at the first visit of the new start screen
  const [news, setNews] = useState(() => !newsSeen());
  const closeNews = () => {
    markNewsSeen();
    setNews(false);
  };
  useBackLayer(news, closeNews);
  const [anim, setAnim] = useState<{ k: number; i: number } | null>(null);
  const last = useRef(-1);
  const timer = useRef(0);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const poke = () => {
    let i = Math.floor(Math.random() * ANIMS.length);
    if (i === last.current) i = (i + 1) % ANIMS.length;
    last.current = i;
    setAnim((a) => ({ k: (a?.k ?? 0) + 1, i }));
    vibrate(HAPTIC.tap);
    audio.play(i === 3 ? "boo" : "blip");
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setAnim(null), 1500);
  };
  const current = MODES.find((m) => m.id === mode)!;
  const choose = (m: Mode["id"]) => {
    setMode(m);
    try {
      localStorage.setItem(MODE_KEY, m);
    } catch {
      /* ignore */
    }
    audio.play("blip");
  };
  const play = (m: Mode["id"] = mode) => {
    setSheet(null);
    go(m);
  };
  const st = profile?.stats;
  const best = st ? bestGame(st) : null;
  const a = anim ? ANIMS[anim.i]! : null;

  const accountChip = (
    <button className="h-me" onClick={() => go(profile ? "profile" : "login")} aria-label={profile ? "Il mio profilo" : "Accedi"}>
      <Avatar avatar={avatar} size={40} side={0} />
      <span className="h-me-id">
        <b>{profile ? profile.username.toUpperCase() : "OSPITE"}</b>
        <small>{profile ? `🏆 ${profile.trophies.length}/${TROPHIES.length}` : "ACCEDI ▸"}</small>
      </span>
    </button>
  );

  const record = st ? (
    <div className="h-record">
      <span>
        <b>{st.matches}</b> PARTITE
      </span>
      <span>
        <b>{st.wins}</b> V
      </span>
      <span>
        <b>{st.draws}</b> P
      </span>
      <span>
        <b>{st.losses}</b> S
      </span>
      {st.streak > 1 && (
        <span>
          SERIE <b>{st.streak}</b>
        </span>
      )}
      <span className="h-rec-trophies" aria-label={`Trofei: ${profile!.trophies.length} di ${TROPHIES.length}`}>
        🏆 <b>{profile!.trophies.length}</b>/{TROPHIES.length}
      </span>
    </div>
  ) : (
    <div className="h-record guest">
      <span>{total.toLocaleString("it-IT")} DOMANDE</span>
      <span>DATI AL {snapshot || "—"}</span>
    </div>
  );

  const stage = (
    <div className="h-arena">
      {a && (
        <div key={`b${anim!.k}`} className="h-bubble">
          {a.say}
        </div>
      )}
      <button className={`h-avatar ${a && !reduced ? a.cls : ""}`} key={anim ? `a${anim.k}` : "a0"} onClick={poke} aria-label="Tocca il tuo avatar">
        <AvatarBust avatar={avatar} size={260} mood={a?.mood ?? "neutral"} sway={0.42} label={profile ? `Avatar di ${profile.username}` : "Avatar"} />
        {a?.cls === "a-juggle" && !reduced && (
          <span className="h-ball" aria-hidden>
            <Sprite name="ball" size={34} />
          </span>
        )}
      </button>
      <div className="h-pitch" aria-hidden />
      <div className="h-plate">{profile ? profile.username.toUpperCase() : "OSPITE"}</div>
      {/* upright (v28) the record sits under the name, next to the avatar it belongs to */}
      <div className="h-arena-record">{record}</div>
      <div className="h-hint">{profile ? "toccami!" : "accedi per salvare avatar e statistiche"}</div>
    </div>
  );

  const tabs: { id: HomeTarget | "home"; label: string; icon: SpriteName; onClick: () => void }[] = [
    { id: "profile", label: "PROFILO", icon: "face", onClick: () => go(profile ? "profile" : "login") },
    { id: "avatar", label: "SPOGLIATOIO", icon: "maglia", onClick: () => go("avatar") },
    { id: "home", label: "GIOCA", icon: "ball", onClick: () => play() },
    { id: "room", label: "STANZE", icon: "phone", onClick: () => setSheet("rooms") },
    { id: "settings", label: "ALTRO", icon: "gear", onClick: () => go("settings") },
  ];

  return (
    <div className="h-root">
      {/* ---------------- upright phone */}
      <div className="h-portrait">
        <header className="h-top">
          {accountChip}
          <BrandMark className="h-top-brand" />
          <button className="h-gear" onClick={() => go("settings")} aria-label="Impostazioni">
            ⚙
          </button>
        </header>
        {stage}
        <div className="h-play">
          <QuickSettings />
          {/* v28: every mode in sight, in a strip that scrolls sideways (it was a chip opening a sheet) */}
          <ModeStrip mode={mode} tourney={tourney} onPick={choose} />
          <button className="h-bigplay" onClick={() => play()}>
            GIOCA ▶<small>{current.name} · {current.tag}</small>
          </button>
        </div>
        <nav className="h-tabs" aria-label="Sezioni">
          {tabs.map((t) => (
            <button key={t.id} className={`h-tab ${t.id === "home" ? "center" : ""}`} onClick={t.onClick}>
              <span className="h-tab-ic">
                <TabIcon name={t.icon} size={t.id === "home" ? 40 : 28} />
              </span>
              {t.label}
            </button>
          ))}
        </nav>
      </div>

      {/* ---------------- sideways phone, tablet, computer */}
      <div className="h-wide">
        <nav className="h-rail" aria-label="Sezioni">
          <BrandMark className="h-brand" />
          {accountChip}
          <div className="h-rail-nav">
            {tabs.map((t) => (
              <button key={t.id} className={`h-rail-btn ${t.id === "home" ? "on" : ""}`} onClick={t.onClick}>
                <TabIcon name={t.icon} size={28} />
                <span>{t.label}</span>
              </button>
            ))}
          </div>
          <div className="h-rail-foot">
            <span>{total.toLocaleString("it-IT")} DOMANDE</span>
            <span>DATI AL {snapshot || "—"}</span>
          </div>
        </nav>
        <div className="h-center">
          {stage}
          {st ? (
            <div className="h-stats">
              <div>
                <b>{st.matches}</b>
                <span>partite</span>
              </div>
              <div>
                <b>{st.matches ? `${Math.round((100 * st.wins) / st.matches)}%` : "—"}</b>
                <span>vittorie</span>
              </div>
              <div>
                <b>{accuracy(st.right, st.wrong) ?? "—"}{accuracy(st.right, st.wrong) === null ? "" : "%"}</b>
                <span>giuste</span>
              </div>
              <div>
                <b className="small">{best ? GAME_NAMES[best] : "—"}</b>
                <span>gioco forte</span>
              </div>
            </div>
          ) : (
            <button className="h-join" onClick={() => go("login")}>
              <b>CREA IL TUO ACCOUNT ▶</b>
              <small>salva avatar, statistiche e trofei</small>
            </button>
          )}
        </div>
        <div className="h-modes">
          <div className="h-modes-head">
            <h2>MODALITÀ</h2>
            <QuickSettings />
          </div>
          <Fit className="h-modes-fit">
            <div className="h-mode-list">
              {MODES.map((m, i) => (
                <button key={m.id} data-mode={m.id} className={`h-mode ${m.id === mode ? "on" : ""}`} style={{ "--c": m.color, "--i": i } as CSSProperties} onClick={() => (m.id === mode ? play(m.id) : choose(m.id))} onDoubleClick={() => play(m.id)}>
                  <span className="h-mode-ic">
                    <Sprite name={m.icon} size={40} />
                  </span>
                  <span className="h-mode-txt">
                    <b>{m.name}</b>
                    <FitLine className="h-mode-sub" text={m.id === "tournament" && tourney ? `IN CORSO · ${tourney}` : m.text} short={m.short} min={0.75} />
                  </span>
                  <span className="h-mode-go" aria-hidden>{m.id === mode ? "▶" : "›"}</span>
                </button>
              ))}
            </div>
          </Fit>
          <button className="h-bigplay" onClick={() => play()}>
            GIOCA ▶<small>{current.name}</small>
          </button>
        </div>
      </div>

      {news && (
        <News
          loggedIn={!!profile}
          onAccount={() => {
            closeNews();
            go("login");
          }}
          onClose={closeNews}
        />
      )}
      {sheet && (
        <Sheet onClose={() => setSheet(null)} title="STANZE">
            <div className="h-sheet-rooms">
              <button className="h-mcard" style={{ "--c": "#4adfff" } as CSSProperties} onClick={() => play("room")}>
                <span className="h-mode-ic">
                  <Sprite name="screen" size={36} />
                </span>
                <b>QUESTO È LO SCHERMO</b>
                <small>Crea la stanza: gli altri entrano col telefono inquadrando il QR</small>
              </button>
              <button className="h-mcard" style={{ "--c": "#7cf2a8" } as CSSProperties} onClick={() => play("online")}>
                <span className="h-mode-ic">
                  <Sprite name="phone" size={36} />
                </span>
                <b>SFIDA A DISTANZA</b>
                <small>Ognuno sul suo dispositivo, senza Schermo: crea la sfida e manda il link</small>
              </button>
              <button className="h-mcard" style={{ "--c": "#c9a8ff" } as CSSProperties} onClick={() => go("join")}>
                <span className="h-mode-ic">
                  <Sprite name="phone" size={36} />
                </span>
                <b>ENTRA CON IL CODICE</b>
                <small>Entra in una sfida a distanza, o fai da pulsantiera o da Regia</small>
              </button>
            </div>
        </Sheet>
      )}
    </div>
  );
}

/* ------------------------------------------------------------ what's new (v21) */

const NEWS_ID = "v30";
const NEWS_KEY = "trivela.news";
function newsSeen(): boolean {
  try {
    return localStorage.getItem(NEWS_KEY) === NEWS_ID;
  } catch {
    return true; // without storage it would come back at every visit: better never
  }
}
function markNewsSeen(): void {
  try {
    localStorage.setItem(NEWS_KEY, NEWS_ID);
  } catch {
    /* ignore */
  }
}

const NEWS: { icon: SpriteName; color: string; title: string; text: string }[] = [
  { icon: "trophy", color: "#fde23d", title: "ORA SI CHIAMA MANITA", text: "Stesso quiz, stesse domande verificate. Account, avatar, statistiche e trofei restano tutti dove li hai lasciati." },
  { icon: "screen", color: "#24b2fd", title: "STADIO DI NOTTE", text: "Riflettori, tribune e campo: un look nuovo su telefono, tablet e PC, con lo stesso spirito arcade." },
  { icon: "face", color: "#70fbbc", title: "IL TUO ACCOUNT", text: "Nome e password, niente email: avatar, statistiche, trofei e domande già viste ti seguono su ogni telefono e PC. Si può sempre giocare da ospite." },
  { icon: "testa_a_testa", color: "#ff5a5a", title: "SQUADRE E TROFEI", text: "1 contro 2 e 2 contro 2, anche su un solo schermo. I trofei si sbloccano giocando e danno accessori d'oro al tuo avatar." },
];

/** The what's-new card: four short items, one tap to the account or straight to play. */
function News({ loggedIn, onAccount, onClose }: { loggedIn: boolean; onAccount: () => void; onClose: () => void }) {
  return (
    <div className="h-sheet-back news-back" onPointerDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="news" role="dialog" aria-modal="true" aria-label="Novità">
        <div className="news-head">
          <span className="news-badge">NOVITÀ</span>
          <h3>BENVENUTI A MANITA</h3>
          <button className="h-close" onClick={onClose} aria-label="Chiudi">
            ✕
          </button>
        </div>
        <div className="news-list">
          {NEWS.map((n, i) => (
            <div key={n.title} className="news-item" style={{ "--c": n.color, "--i": i } as CSSProperties}>
              <span className="h-mode-ic">
                <Sprite name={n.icon} size={36} />
              </span>
              <span>
                <b>{n.title}</b>
                <small>{n.text}</small>
              </span>
            </div>
          ))}
        </div>
        <div className="news-cta">
          {loggedIn ? (
            <button className="h-bigplay" onClick={onClose}>
              <FitLine text="CAPITO, SI GIOCA ▶" />
            </button>
          ) : (
            <>
              <button className="h-bigplay" onClick={onAccount}>
                <FitLine text="CREA IL TUO ACCOUNT ▶" short="CREA L'ACCOUNT ▶" />
              </button>
              <button className="news-later" onClick={onClose}>
                DOPO · GIOCA DA OSPITE
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

/** A sheet from the bottom over the start screen (transform only; «back» closes it). */
function Sheet({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  return (
    <div className="h-sheet-back" onPointerDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="h-sheet" role="dialog" aria-modal="true" aria-label={title}>
        <div className="h-grab" aria-hidden />
        <div className="h-sheet-head">
          <h3>{title}</h3>
          <button className="h-close" onClick={onClose} aria-label="Chiudi">
            ✕
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

/** The modes upright (v28): cards side by side, the chosen one lit and brought into view. */
function ModeStrip({ mode, tourney, onPick }: { mode: Mode["id"]; tourney: string | null; onPick: (m: Mode["id"]) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current?.querySelector<HTMLElement>(".h-pcard.on");
    const box = ref.current;
    if (!el || !box) return;
    // centred in the strip, without moving the page (scrollIntoView would also scroll the locked document)
    const left = el.offsetLeft - (box.clientWidth - el.offsetWidth) / 2;
    box.scrollTo({ left: Math.max(0, left), behavior: "smooth" });
  }, [mode]);
  return (
    <div ref={ref} className="h-strip" role="listbox" aria-label="Modalità">
      {MODES.map((m) => (
        <button key={m.id} role="option" aria-selected={m.id === mode} data-mode={m.id} className={`h-pcard ${m.id === mode ? "on" : ""}`} style={{ "--c": m.color } as CSSProperties} onClick={() => onPick(m.id)}>
          <span className="h-pcard-ic">
            <Sprite name={m.icon} size={34} />
          </span>
          <FitLine className="h-pcard-name" text={m.name} />
          <FitLine className="h-pcard-tag" text={m.id === "tournament" && tourney ? `IN CORSO · ${tourney}` : m.tag} />
        </button>
      ))}
    </div>
  );
}

/** Timer and year filter, the two settings every match starts from (SPEC §3.8), as two compact controls. */
function QuickSettings() {
  const [timer, setTimer] = useState(timerOn);
  const [year, setYear] = useState(savedYear);
  const idx = Math.max(0, YEAR_CHOICES.indexOf(year as (typeof YEAR_CHOICES)[number]));
  const step = (d: number) => {
    const next = YEAR_CHOICES[(idx + d + YEAR_CHOICES.length) % YEAR_CHOICES.length]!;
    audio.play("blip");
    saveYear(next);
    setYear(next);
  };
  return (
    <div className="h-quick" aria-label="Impostazioni della partita">
      <button
        className={`h-q ${timer ? "on" : ""}`}
        aria-pressed={timer}
        onClick={() => {
          audio.play("blip");
          setTimerOn(!timer);
          setTimer(!timer);
        }}
      >
        TIMER <b>{timer ? "ON" : "OFF"}</b>
      </button>
      <div className="h-q year">
        <button aria-label="Anno precedente" onClick={() => step(-1)}>
          ◂
        </button>
        <span>{year === null ? "TUTTE LE STAGIONI" : `DAL ${year}`}</span>
        <button aria-label="Anno successivo" onClick={() => step(1)}>
          ▸
        </button>
      </div>
    </div>
  );
}

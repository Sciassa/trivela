import { useEffect, useRef, useState, type ReactNode } from "react";
import { audio } from "@trivela/audio";
import { FitLine, Page } from "../components/ui";
import { Avatar, AvatarBust } from "../components/Avatar";
import {
  BODY_NAMES,
  HAIR_COLORS,
  HEAD_NAMES,
  KIT_COLORS,
  KIT_NAMES,
  PARTS,
  randomAvatar,
  SKINS,
  THEMES,
  TROPHY_INFO,
  trophyFor,
  type Avatar as AvatarData,
  type Trophy,
} from "../components/avatar";
import { HAPTIC, vibrate } from "../runtime/haptics";

type Cat = "tema" | "pelle" | "viso" | "capelli" | "barba" | "maglia" | "testa" | "corpo";
const CATS: { id: Cat; label: string }[] = [
  { id: "tema", label: "A TEMA" },
  { id: "pelle", label: "PELLE" },
  { id: "viso", label: "VISO" },
  { id: "capelli", label: "CAPELLI" },
  { id: "barba", label: "BARBA" },
  { id: "maglia", label: "MAGLIA" },
  { id: "testa", label: "TESTA" },
  { id: "corpo", label: "CORPO" },
];

interface Option {
  key: string;
  avatar: AvatarData;
  label: string;
  selected: boolean;
  locked?: Trophy;
}

const range = (n: number) => Array.from({ length: n }, (_, i) => i);

/** The choices of a category, each drawn as the avatar wearing it (so you see what you pick). */
function optionsFor(cat: Cat, a: AvatarData, unlocked: readonly Trophy[]): Option[] {
  const opt = (key: string, avatar: AvatarData, label: string, selected: boolean, locked?: Trophy): Option => ({ key, avatar, label, selected, locked });
  switch (cat) {
    case "tema":
      return THEMES.map((t) => opt(t.name, t.avatar, t.name, JSON.stringify(t.avatar) === JSON.stringify(a)));
    case "pelle":
      return range(PARTS.skin).map((i) => opt(`s${i}`, { ...a, skin: i }, `TONO ${i + 1}`, a.skin === i));
    case "viso":
      return [
        ...range(PARTS.face).map((i) => opt(`f${i}`, { ...a, face: i }, ["TONDO", "SQUADRATO", "ALLUNGATO"][i]!, a.face === i)),
        ...range(PARTS.eyes).map((i) => opt(`e${i}`, { ...a, eyes: i }, ["OCCHI A PUNTO", "OCCHI GRANDI", "SGUARDO VIVO", "OCCHI SOTTILI", "SOPRACCIGLIA"][i]!, a.eyes === i)),
      ];
    case "capelli":
      return range(PARTS.hair).map((i) => opt(`h${i}`, { ...a, hair: i, head: a.head === 1 || a.head === 2 ? 0 : a.head }, ["RASATI", "CORTI", "CRESTA", "RICCI", "CODINO", "MULLET", "AFRO", "LUNGHI", "RIGA DI LATO", "CALVO", "PUNTE", "CIUFFO"][i]!, a.hair === i));
    case "barba":
      return range(PARTS.beard).map((i) => opt(`b${i}`, { ...a, beard: i }, ["NIENTE", "BAFFI", "PIZZETTO", "BARBA CORTA", "BARBA PIENA"][i]!, a.beard === i));
    case "maglia":
      return range(PARTS.kit).map((i) => opt(`k${i}`, { ...a, kit: i }, KIT_NAMES[i]!, a.kit === i));
    case "testa":
      return range(PARTS.head).map((i) => {
        const t = trophyFor("head", i);
        return opt(`hd${i}`, { ...a, head: i }, HEAD_NAMES[i]!, a.head === i, t && !unlocked.includes(t) ? t : undefined);
      });
    case "corpo":
      return range(PARTS.body).map((i) => {
        const t = trophyFor("body", i);
        return opt(`bd${i}`, { ...a, body: i }, BODY_NAMES[i]!, a.body === i, t && !unlocked.includes(t) ? t : undefined);
      });
  }
}

function Swatches({ colors, value, onPick, label }: { colors: string[]; value: number; onPick: (i: number) => void; label: string }) {
  return (
    <div className="ae-swatches" role="radiogroup" aria-label={label}>
      <span className="ae-sw-label">{label}</span>
      {colors.map((c, i) => (
        <button key={c + i} role="radio" aria-checked={value === i} aria-label={`${label} ${i + 1}`} className={`ae-sw ${value === i ? "on" : ""}`} style={{ background: c }} onClick={() => onPick(i)} />
      ))}
    </div>
  );
}

/**
 * «Lo Spogliatoio» (SPEC §14.4): choose a ready-made avatar or build one. One component, four layouts (styles in
 * v21.css): on a phone held upright the bust stays on top, the categories scroll as chips and the choices are a grid
 * of 48-pixel tiles; sideways the bust is on the left; on tablets and computers bust, categories and choices sit side
 * by side. Swipe the bust to go through the themes; ←/→ change the choice, ↑/↓ the category, D rolls the dice.
 */
export function AvatarEditor({
  title = "IL TUO AVATAR",
  initial,
  unlocked,
  side = 0,
  onSave,
  onBack,
  extra,
}: {
  title?: string;
  initial: AvatarData;
  unlocked: readonly Trophy[];
  side?: 0 | 1;
  onSave: (a: AvatarData) => void;
  onBack: () => void;
  /** Something to show under the categories (a name field for a guest). */
  extra?: ReactNode;
}) {
  const [a, setA] = useState(initial);
  const [cat, setCat] = useState<Cat>("tema");
  const [hint, setHint] = useState("");
  const [bump, setBump] = useState(0);
  const options = optionsFor(cat, a, unlocked);
  const pick = (o: Option) => {
    if (o.locked) {
      setHint(`${TROPHY_INFO[o.locked].name}: ${TROPHY_INFO[o.locked].how.toLowerCase()} per sbloccarla.`);
      audio.play("blip");
      return;
    }
    setHint("");
    setA(o.avatar);
    setBump((b) => b + 1);
    vibrate(HAPTIC.tap);
    audio.play("blip");
  };
  const dice = () => {
    setA(randomAvatar(unlocked));
    setBump((b) => b + 1);
    vibrate(HAPTIC.tap);
    audio.play("select");
  };
  const themeIdx = Math.max(0, THEMES.findIndex((t) => JSON.stringify(t.avatar) === JSON.stringify(a)));
  const swipeTheme = (d: number) => {
    const t = THEMES[(themeIdx + d + THEMES.length) % THEMES.length]!;
    setA(t.avatar);
    setBump((b) => b + 1);
    vibrate(HAPTIC.tap);
  };
  // keyboard (computers): ←/→ choice, ↑/↓ category, D dice
  const state = useRef({ options, cat, pick, dice });
  state.current = { options, cat, pick, dice };
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement) return;
      const { options: os, cat: c, pick: p, dice: d } = state.current;
      const cur = Math.max(0, os.findIndex((o) => o.selected));
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        const step = e.key === "ArrowRight" ? 1 : -1;
        for (let k = 1; k <= os.length; k++) {
          const o = os[(cur + step * k + os.length * 2) % os.length]!;
          if (!o.locked) return p(o);
        }
      } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        const i = CATS.findIndex((x) => x.id === c);
        setCat(CATS[(i + (e.key === "ArrowDown" ? 1 : -1) + CATS.length) % CATS.length]!.id);
      } else if (e.key.toLowerCase() === "d") d();
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);
  // swipe on the bust: the themes, one after the other
  const start = useRef<number | null>(null);
  return (
    <Page
      title={title}
      onBack={onBack}
      wide
      className="ae-page"
      cta={
        <div className="ae-cta">
          <button className="btn ghost sq" onClick={dice} aria-label="Avatar a caso">
            🎲
          </button>
          <button className="btn big" onClick={() => onSave(a)}>
            SALVA ✓
          </button>
        </div>
      }
    >
      <div className="ae">
        <div
          className={`ae-stage side-${side}`}
          onPointerDown={(e) => (start.current = e.clientX)}
          onPointerUp={(e) => {
            if (start.current === null) return;
            const dx = e.clientX - start.current;
            start.current = null;
            if (Math.abs(dx) > 40) swipeTheme(dx < 0 ? 1 : -1);
          }}
        >
          <button className="ae-arrow l" aria-label="Avatar a tema precedente" onClick={() => swipeTheme(-1)}>
            ◀
          </button>
          <div key={bump} className="ae-bust">
            <AvatarBust avatar={a} size={220} label="Anteprima dell'avatar" />
          </div>
          <div className="ae-pitch" aria-hidden />
          <button className="ae-arrow r" aria-label="Avatar a tema successivo" onClick={() => swipeTheme(1)}>
            ▶
          </button>
          <div className="ae-theme">{cat === "tema" ? THEMES[themeIdx]?.name ?? "" : `#${a.num}`}</div>
        </div>
        <div className="ae-cats" role="tablist" aria-label="Categorie">
          {CATS.map((c) => (
            <button key={c.id} role="tab" aria-selected={cat === c.id} className={`ae-cat ${cat === c.id ? "on" : ""}`} onClick={() => setCat(c.id)}>
              {c.label}
            </button>
          ))}
        </div>
        <div className="ae-panel">
          {extra}
          <div className="ae-grid" role="listbox" aria-label={CATS.find((c) => c.id === cat)?.label}>
            {options.map((o) => (
              <button key={o.key} role="option" aria-selected={o.selected} aria-label={o.locked ? `${o.label}, bloccato: ${TROPHY_INFO[o.locked].how}` : o.label} className={`ae-opt ${o.selected ? "on" : ""} ${o.locked ? "locked" : ""}`} onClick={() => pick(o)}>
                <Avatar avatar={o.avatar} size={56} frame={false} />
                <FitLine className="ae-opt-label" text={o.label} min={0.55} />
                {o.locked && <span className="ae-lock">🔒</span>}
              </button>
            ))}
          </div>
          {cat === "pelle" && <Swatches label="PELLE" colors={SKINS} value={a.skin} onPick={(i) => pick({ key: "", avatar: { ...a, skin: i }, label: "", selected: false })} />}
          {cat === "capelli" && <Swatches label="COLORE" colors={HAIR_COLORS} value={a.hairColor} onPick={(i) => pick({ key: "", avatar: { ...a, hairColor: i }, label: "", selected: false })} />}
          {cat === "barba" && <Swatches label="COLORE" colors={HAIR_COLORS} value={a.hairColor} onPick={(i) => pick({ key: "", avatar: { ...a, hairColor: i }, label: "", selected: false })} />}
          {cat === "maglia" && (
            <>
              <Swatches label="COLORE 1" colors={KIT_COLORS} value={a.kit1} onPick={(i) => pick({ key: "", avatar: { ...a, kit1: i }, label: "", selected: false })} />
              <Swatches label="COLORE 2" colors={KIT_COLORS} value={a.kit2} onPick={(i) => pick({ key: "", avatar: { ...a, kit2: i }, label: "", selected: false })} />
              <div className="ae-num">
                <span className="ae-sw-label">NUMERO</span>
                <button className="btn ghost sq" aria-label="Numero precedente" onClick={() => pick({ key: "", avatar: { ...a, num: (a.num + 99) % 100 }, label: "", selected: false })}>
                  −
                </button>
                <span className="ae-num-v">{a.num}</span>
                <button className="btn ghost sq" aria-label="Numero successivo" onClick={() => pick({ key: "", avatar: { ...a, num: (a.num + 1) % 100 }, label: "", selected: false })}>
                  +
                </button>
              </div>
            </>
          )}
          {cat === "testa" && a.head === 5 &&
            [0, 1, 2].map((k) => (
              <Swatches
                key={k}
                label={`BANDA ${k + 1}`}
                colors={KIT_COLORS}
                value={a.paint[k]!}
                onPick={(i) => {
                  const paint = [...a.paint] as AvatarData["paint"];
                  paint[k] = i;
                  pick({ key: "", avatar: { ...a, paint }, label: "", selected: false });
                }}
              />
            ))}
          {hint && <div className="ae-hint">{hint}</div>}
          <div className="ae-keys" aria-hidden>
            <kbd>←</kbd>
            <kbd>→</kbd> pezzo · <kbd>↑</kbd>
            <kbd>↓</kbd> categoria · <kbd>D</kbd> dado
          </div>
        </div>
      </div>
    </Page>
  );
}

import { memo, useLayoutEffect, useRef, useState, type CSSProperties } from "react";
import { Sprite } from "./sprites";

/** Pixel scenery drawn from character maps: clouds, sparkles, floodlights and the logo. */

const COLORS: Record<string, string> = { w: "#ffffff", L: "#bfe0ff", B: "#5f9fe0", k: "#021a48", c: "#e9edf6", d: "#c9d3e6", y: "#ffe27a" };

function Grid({ rows, size, className = "", style }: { rows: string[]; size: number; className?: string; style?: CSSProperties }) {
  const w = Math.max(...rows.map((r) => r.length));
  const rects: JSX.Element[] = [];
  rows.forEach((row, y) => {
    let x = 0;
    while (x < row.length) {
      const ch = row[x]!;
      let n = 1;
      while (x + n < row.length && row[x + n] === ch) n++;
      if (ch !== ".") rects.push(<rect key={`${x}-${y}`} x={x} y={y} width={n} height={1.02} fill={COLORS[ch]} />);
      x += n;
    }
  });
  return (
    <svg className={`sprite ${className}`} style={style} width={(size * w) / rows.length} height={size} viewBox={`0 0 ${w} ${rows.length}`} shapeRendering="crispEdges" aria-hidden>
      {rects}
    </svg>
  );
}

const pad = (s: string, n = 26) => s.padEnd(n, ".");
const CLOUD_A = [
  pad("........wwwww"),
  pad("......wwwwwwwwww..wwww"),
  pad("....wwwwwwwwwwwwwwwwwwww"),
  pad("..wwwwwwwwwwwwwwwwwwwwwwww"),
  pad(".wwwwwwwwwwwwwwwwwwwwwwwww"),
  pad(".LLLLLLLLLLLLLLLLLLLLLLLL"),
  pad("...BBBBBBBBBBBBBBBBBBB"),
];
const CLOUD_B = [pad("....wwww", 18), pad("..wwwwwwww.ww", 18), pad(".wwwwwwwwwwwww", 18), pad("wwwwwwwwwwwwwwww", 18), pad(".LLLLLLLLLLLLLL", 18), pad("...BBBBBBBBB", 18)];
const SPARKLE = ["...w...", "...w...", "...w...", "wwwwwww", "...w...", "...w...", "...w..."];

export function PixelCloud({ variant = "a", size = 84, className = "", style }: { variant?: "a" | "b"; size?: number; className?: string; style?: CSSProperties }) {
  return <Grid rows={variant === "a" ? CLOUD_A : CLOUD_B} size={size} className={className} style={style} />;
}

export function Sparkle({ size = 28, style }: { size?: number; style?: CSSProperties }) {
  return <Grid rows={SPARKLE} size={size} className="sparkle" style={style} />;
}

/** A floodlight tower of the stadium, as in the logo: two rows of three lamps on a frame, on a pole. */
const FLOODLIGHT = [
  "kkkkkkkkkkkkk",
  "kwwLkwwLkwwLk",
  "kwwLkwwLkwwLk",
  "kLLBkLLBkLLBk",
  "kkkkkkkkkkkkk",
  "kwwLkwwLkwwLk",
  "kwwLkwwLkwwLk",
  "kLLBkLLBkLLBk",
  "kkkkkkkkkkkkk",
  ".....kkk.....",
  ".....kBk.....",
  ".....kBk.....",
  ".....kBk.....",
];
export function Floodlight({ size = 90 }: { size?: number }) {
  return <Grid rows={FLOODLIGHT} size={size} className="flood" />;
}

/** The name of the game, in one place (the logo and the start screen read it). */
export const GAME_TITLE = "MANITA";

/** The brand images (v30, SPEC §14.6): the official logo as delivered, and the «5» with its laurel cut from it. */
const BRAND = `${import.meta.env.BASE_URL}brand/`;
export const BRAND_LOGO = `${BRAND}MANITA_01_duello_quiz.png`;
export const BRAND_MARK = `${BRAND}manita-mark.png`;

/**
 * The official MANITA logo, the original file and never redrawn: the frame shows its rounded square and hides the black
 * corners of the file. `drop` lets it land with a small bounce, then it floats (transform and opacity only).
 */
export function BrandLogo({ size = 360, drop = false, className = "" }: { size?: number; drop?: boolean; className?: string }) {
  return (
    <h1 className={`brand-logo ${drop ? "drop" : ""} ${className}`} style={{ "--logo": `${size}px` } as CSSProperties} aria-label={GAME_TITLE}>
      <img src={BRAND_LOGO} alt="" width={1254} height={1254} decoding="async" draggable={false} />
    </h1>
  );
}

/** The compact brand for headers and rails: the «5» of the logo and the name in pixel letters. */
export function BrandMark({ className = "" }: { className?: string }) {
  return (
    <div className={`brand-mark ${className}`} aria-label={GAME_TITLE} role="img">
      <img src={BRAND_MARK} alt="" width={256} height={256} decoding="async" draggable={false} />
      <span aria-hidden>{GAME_TITLE}</span>
    </div>
  );
}

/**
 * The game's logo: chunky lavender pixel letters with a dark outline and a stepped extrusion (two stacked layers).
 * v28: each letter is its own block, so the letters can drop in one after the other (`drop`), and with `fit` the size
 * follows the width of the parent: the name never runs off the screen, whatever its length.
 */
export function Logo({ size = 110, bob = true, drop = false, fit = false, text = GAME_TITLE }: { size?: number; bob?: boolean; drop?: boolean; fit?: boolean; text?: string }) {
  const ref = useRef<HTMLHeadingElement>(null);
  const [px, setPx] = useState(size);
  useLayoutEffect(() => {
    if (!fit) return setPx(size);
    const el = ref.current?.parentElement;
    if (!el) return;
    // a glyph of the pixel font is 1em wide; the outline and the spacing take about 0.08em more per letter
    const set = () => setPx(Math.max(24, Math.min(size, Math.floor((el.clientWidth * 0.94) / (text.length * 1.08 + 0.2)))));
    set();
    const ro = new ResizeObserver(set);
    ro.observe(el);
    return () => ro.disconnect();
  }, [fit, size, text]);
  return (
    <h1 ref={ref} className={`logo ${bob ? "bob" : ""} ${drop ? "drop" : ""}`} style={{ fontSize: px }} aria-label={text}>
      {[...text].map((ch, i) => (
        <span key={i} className="logo-ch" style={{ "--i": i } as CSSProperties} aria-hidden>
          <span className="logo-back">{ch}</span>
          <span className="logo-fill">{ch}</span>
        </span>
      ))}
    </h1>
  );
}

/**
 * A stadium at night (v30, MANITA): sky, sparkles, the two floodlights with their beams, a faint haze, the stands and the
 * pitch. `sunset` for the menu and the forms (the brighter bowl), `dusk` (darker, with the drifting ball) during the games.
 */
export const Backdrop = memo(function Backdrop({ variant = "dusk" }: { variant?: "dusk" | "sunset" }) {
  return (
    <div className={`backdrop ${variant}`} aria-hidden>
      <div className="sky" />
      <div className="bd-stars" />
      <div className="bd-stars far" />
      {[
        [7, 14, 0],
        [22, 36, 1.3],
        [41, 9, 2.1],
        [63, 24, 0.7],
        [78, 12, 1.8],
        [90, 38, 2.6],
        [13, 52, 3.1],
        [55, 46, 0.4],
      ].map(([x, y, d], k) => (
        <Sparkle key={k} size={k % 3 === 0 ? 30 : 20} style={{ left: `${x}%`, top: `${y}%`, animationDelay: `${d}s` }} />
      ))}
      <div className="bd-flood left">
        <Floodlight size={variant === "sunset" ? 96 : 70} />
      </div>
      <div className="bd-flood right">
        <Floodlight size={variant === "sunset" ? 96 : 70} />
      </div>
      <PixelCloud className="cloud c1" size={86} />
      <PixelCloud variant="b" className="cloud c2" size={64} />
      <PixelCloud className="cloud c3" size={110} />
      <PixelCloud variant="b" className="cloud c4" size={52} />
      <div className="bd-beam left" />
      <div className="bd-beam right" />
      <div className="bd-crowd" />
      <div className="bd-pitch" />
      {variant === "dusk" && (
        <div className="drift-ball">
          <Sprite name="ball" size={44} />
        </div>
      )}
    </div>
  );
});

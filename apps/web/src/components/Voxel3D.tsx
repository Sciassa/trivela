import { useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { ballModel, exposedFaces, frame, paint, paintOutline, paintShadow, radius, trophyModel, type Vec, type VoxelModel } from "./voxel";
import { useReducedMotion } from "../runtime/motion";
import { trophyVoxel } from "./trophyModels";
import type { Trophy } from "./avatar";
import type { TeamTrophy } from "../runtime/stats";

const BALL = ballModel(6);
const CUP = trophyModel();
/** Largest canvas for `res="auto"`: still cheap to paint 30 times a second. */
const MAX_RES = 720;

/**
 * A voxel model turning on itself (SPEC §14.2). The canvas is small (`res` pixels) and the page enlarges it with
 * nearest-neighbour sampling: the 3D keeps the pixel-art look. 30 frames a second at most; a single still frame when
 * the player asked for reduced motion. The drop shadow is painted in the canvas (a CSS drop-shadow filter on a canvas
 * that changes 30 times a second was recomputed on every frame), and the loop stops while the canvas is off screen.
 */
export function VoxelView({
  model,
  size,
  res: resProp = 80,
  rpm = 9,
  tilt = -0.3,
  movingLight = false,
  label,
  className = "",
  shadow = 0,
  sway = 0,
  bob = 0,
  outline = true,
}: {
  model: VoxelModel;
  size: number;
  /** Canvas pixels; "auto" follows the size on screen (stage scale × device pixels), for big, crisp avatars. */
  res?: number | "auto";
  rpm?: number;
  tilt?: number;
  /** The light turns the other way round the model: highlights run over it. */
  movingLight?: boolean;
  label: string;
  className?: string;
  /** Drop shadow below and to the right, in canvas pixels (0: none). */
  shadow?: number;
  /** Instead of turning round, sway left and right by this angle (radians): the avatar's bust. */
  sway?: number;
  /** Float up and down by this many canvas pixels (for 88): the shadow stays on the ground and shrinks (v27). */
  bob?: number;
  /** A dark pixel rim around the model (v27). */
  outline?: boolean;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const faces = useMemo(() => exposedFaces(model), [model]);
  const reduced = useReducedMotion();
  const auto = resProp === "auto";
  const [measured, setMeasured] = useState(() => Math.round(size * 1.5));
  const res = auto ? measured : resProp;
  useEffect(() => {
    const el = canvas.current;
    if (!auto || !el) return;
    // the real size on screen, transforms of the stage included, in device pixels (steps of 16 to avoid redraws)
    const measure = () => {
      const w = el.getBoundingClientRect().width * (window.devicePixelRatio || 1);
      if (w > 0) setMeasured(Math.min(MAX_RES, Math.max(64, Math.ceil(w / 16) * 16)));
    };
    measure();
    const ro = typeof ResizeObserver === "function" ? new ResizeObserver(measure) : null;
    ro?.observe(el);
    window.addEventListener("resize", measure);
    return () => {
      ro?.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, [auto]);
  useEffect(() => {
    const el = canvas.current;
    const ctx = el?.getContext("2d");
    if (!el || !ctx) return;
    // `shadow` is given for a canvas of 88 pixels: a bigger canvas gets a proportionally bigger shadow
    const k = auto ? res / 88 : 1;
    const sh = shadow * k;
    const lift = bob * k;
    const rim = outline ? Math.max(1, Math.round(k)) : 0;
    // room for the shadow, the float and the rim: the model a little smaller and higher
    const room = sh * 2 + lift * 2 + rim * 2;
    const scale = ((res / 2 - 1) / (radius(model) * 1.08)) * (room ? (res - room) / res : 1);
    const cy0 = res / 2 - sh / 2;
    const draw = (t: number) => {
      // a slow float, eased at both ends (a sine): the cup and the trophies hover over their shadow
      const up = lift ? (Math.sin((t / 1000) * Math.PI * 0.8) * 0.5 + 0.5) * lift : 0;
      const cy = cy0 - up;
      const spin = sway ? Math.sin((t / 60000) * rpm * Math.PI * 2) * sway : (t / 60000) * rpm * Math.PI * 2 + 0.6;
      const la = -spin * 0.6 + 0.9;
      const light: Vec = movingLight ? [Math.sin(la) * 0.9, 0.75, Math.cos(la) * 0.9 + 0.4] : [-0.55, 0.75, 0.65];
      ctx.clearRect(0, 0, res, res);
      const quads = frame(model, faces, spin, tilt, light, scale, res / 2, cy);
      if (sh) paintShadow(ctx, quads, sh * 0.35, sh + up, `rgba(0,0,0,${(0.38 - (lift ? (up / lift) * 0.14 : 0)).toFixed(3)})`);
      if (rim) paintOutline(ctx, quads, rim, "#0b0820");
      paint(ctx, quads, Math.max(0.6, k * 0.6));
    };
    // reduced motion, or a model that does not move (a locked trophy): one frame
    if (reduced || (rpm === 0 && !sway)) {
      draw(0);
      return;
    }
    let raf = 0;
    let last = -1e9;
    let visible = true;
    const loop = (t: number) => {
      if (t - last >= 33) {
        last = t;
        draw(t);
      }
      raf = visible ? requestAnimationFrame(loop) : 0;
    };
    const io = typeof IntersectionObserver === "function"
      ? new IntersectionObserver(([e]) => {
          visible = !!e?.isIntersecting;
          if (visible && !raf) raf = requestAnimationFrame(loop);
        })
      : null;
    io?.observe(el);
    raf = requestAnimationFrame(loop);
    return () => {
      io?.disconnect();
      cancelAnimationFrame(raf);
    };
  }, [model, faces, res, auto, rpm, tilt, movingLight, shadow, reduced, sway, bob, outline]);
  return <canvas ref={canvas} className={`voxel ${className}`} width={res} height={res} style={{ width: size, height: size }} role="img" aria-label={label} />;
}

/** A trophy in 3D (v23): turning when it is won, a still grey shape when it is not yet. */
export function TrophyVoxel({ id, size = 96, locked = false, label }: { id: Trophy | TeamTrophy; size?: number; locked?: boolean; label: string }) {
  const model = useMemo(() => trophyVoxel(id, locked), [id, locked]);
  return <VoxelView model={model} size={size} res="auto" rpm={locked ? 0 : 10} tilt={-0.22} movingLight={!locked} label={label} className={`trophy-voxel ${locked ? "locked" : ""}`} shadow={locked ? 0 : 5} bob={locked ? 0 : 2.5} />;
}

/** The waiting and loading screens: a voxel ball turning slowly. */
export function VoxelBall({ size = 96, className = "", res = 52 }: { size?: number; className?: string; res?: number }) {
  return <VoxelView model={BALL} size={size} res={res} rpm={11} tilt={-0.25} label="Caricamento" className={`voxel-ball ${className}`} shadow={className.includes("inline") ? 0 : 5} />;
}

/** The winner's golden cup, turning under a moving light. */
export function VoxelTrophy({ size = 200 }: { size?: number }) {
  return (
    <div className="voxel-trophy" style={{ width: size, height: size }}>
      <VoxelView model={CUP} size={size} res={96} rpm={8} tilt={-0.18} movingLight label="Coppa del vincitore" shadow={7} bob={4} />
    </div>
  );
}

/**
 * The controller's big button as a pixel-art 3D block (SPEC §14.2): seen from above at an angle, its stacked layers
 * form the stepped sides; pressing it sinks the top along the Z axis (transforms only).
 */
export function Buzz3D({ color, disabled, onPress, children }: { color: string; disabled: boolean; onPress: () => void; children: ReactNode }) {
  const [down, setDown] = useState(false);
  const timer = useRef(0);
  const release = () => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setDown(false), 90); // a quick tap still shows the press
  };
  useEffect(() => () => window.clearTimeout(timer.current), []);
  return (
    <button
      className={`buzz3d ${down ? "down" : ""}`}
      disabled={disabled}
      style={{ "--c": color } as CSSProperties}
      onPointerDown={(e) => {
        e.preventDefault();
        if (disabled) return;
        window.clearTimeout(timer.current);
        setDown(true);
        onPress();
      }}
      onPointerUp={release}
      onPointerCancel={release}
      onPointerLeave={release}
    >
      <span className="b3" aria-hidden>
        <span className="b3-plate" />
        {Array.from({ length: 7 }, (_, k) => (
          <span key={k} className="b3-layer" style={{ "--k": k, "--a": (0.62 - k * 0.07).toFixed(2) } as CSSProperties} />
        ))}
        <span className="b3-cap">
          <span className="b3-label">{children}</span>
        </span>
      </span>
      <span className="sr-only">{children}</span>
    </button>
  );
}

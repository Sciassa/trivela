import { memo, useMemo, type CSSProperties } from "react";
import { avatarModel, compose, decode, fromName, outline, runs, type Avatar as AvatarData, type Mood } from "./avatar";
import { VoxelView } from "./Voxel3D";

/** Resolve what a player shows: their chosen code, or the avatar their name gives. */
export function avatarOf(code: string | null | undefined, name = ""): AvatarData {
  return decode(code, fromName(name));
}

/**
 * The avatar in pixel art (SPEC §14.4): an SVG of 16×16 crisp pixels on a locker-wall background. The frame is always
 * the colour of the player's side (`side`), as on the L'Incrocio tiles: two players with the same shirt stay apart.
 */
export const Avatar = memo(function Avatar({
  avatar,
  size = 64,
  mood = "neutral",
  side = null,
  frame = true,
  className = "",
  style,
  label,
}: {
  avatar: AvatarData;
  size?: number;
  mood?: Mood;
  side?: 0 | 1 | "gold" | null;
  frame?: boolean;
  className?: string;
  style?: CSSProperties;
  label?: string;
}) {
  const [rects, edge] = useMemo(() => {
    const g = compose(avatar, mood);
    return [runs(g), outline(g)] as const;
  }, [avatar, mood]);
  const svg = (
    <svg width={size} height={size} viewBox="0 0 16 16" shapeRendering="crispEdges" role={label ? "img" : undefined} aria-label={label} aria-hidden={label ? undefined : true}>
      <rect width="16" height="16" fill="#0a2b63" />
      <rect width="16" height="6" fill="#123a80" />
      {[1, 4, 7, 10, 13].map((y) => (
        <rect key={y} y={y} width="16" height="1" fill="#08255a" />
      ))}
      {edge.map((p) => (
        <rect key={`o${p.x}-${p.y}`} x={p.x} y={p.y} width={1.02} height={1.02} fill="#010d25" opacity={0.85} />
      ))}
      {rects.map((r) => (
        <rect key={`${r.x}-${r.y}`} x={r.x} y={r.y} width={r.w} height={1.02} fill={r.c} />
      ))}
    </svg>
  );
  if (!frame) return <span className={`ava bare ${className}`} style={style}>{svg}</span>;
  const cls = side === 0 ? "p1" : side === 1 ? "p2" : side === "gold" ? "gold" : "";
  return (
    <span className={`ava ${cls} ${className}`} style={style}>
      {svg}
    </span>
  );
});

/** The avatar's bust in voxels, swaying gently (editor, start screen, winner's podium). */
export function AvatarBust({ avatar, size = 200, mood = "neutral", sway = 0.55, label = "Avatar" }: { avatar: AvatarData; size?: number; mood?: Mood; sway?: number; label?: string }) {
  const model = useMemo(() => avatarModel(avatar, mood), [avatar, mood]);
  return <VoxelView model={model} size={size} res="auto" sway={sway} tilt={-0.16} label={label} className="ava-bust" shadow={6} outline />;
}

/** The people on one side of a match, with their avatars (teams, or the side's name alone). */
export function sideMembers(config: { players: [string, string]; teams?: [{ name: string; avatar?: string }[], { name: string; avatar?: string }[]] }, side: 0 | 1): { name: string; avatar: AvatarData }[] {
  const team = config.teams?.[side];
  const list = team && team.length ? team : [{ name: config.players[side] }];
  return list.map((m) => ({ name: m.name, avatar: avatarOf("avatar" in m ? m.avatar : null, m.name) }));
}

/** The face of a side after the last events: happy on a right answer, a big smile on a goal or tris, sad, sweating. */
export function moodOf(events: readonly { type: string; player?: number }[], side: 0 | 1): Mood {
  let mood: Mood = "neutral";
  for (const e of events) {
    if (e.type === "timeout") mood = "sweat";
    if (e.player !== side) continue;
    if (e.type === "goal") return "cheer";
    if (e.type === "correct") mood = "happy";
    if (e.type === "wrong" || e.type === "miss" || e.type === "false_start") mood = "sad";
  }
  return mood;
}

/** One or two avatars of a side, overlapping a little (scoreboard, coin, results). */
export function TeamAvatars({ members, size, side, mood = "neutral", className = "" }: { members: { name: string; avatar: AvatarData }[]; size: number; side: 0 | 1; mood?: Mood; className?: string }) {
  return (
    <span className={`team-avas n${members.length} ${className}`}>
      {members.map((m, k) => (
        <Avatar key={k} avatar={m.avatar} size={members.length > 1 ? Math.round(size * 0.78) : size} side={side} mood={mood} label={m.name} />
      ))}
    </span>
  );
}

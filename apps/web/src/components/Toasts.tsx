import { createPortal } from "react-dom";
import { useToasts } from "../runtime/toast";
import { TrophyVoxel } from "./Voxel3D";
import { TROPHIES, type Trophy } from "./avatar";
import { TEAM_TROPHIES, type TeamTrophy } from "../runtime/stats";

const isTrophy = (t: string | undefined): t is Trophy | TeamTrophy => !!t && ((TROPHIES as readonly string[]).includes(t) || (TEAM_TROPHIES as readonly string[]).includes(t));

/** The toasts over every screen (a trophy unlocked, in 3D since v23): they rise from the top and leave by themselves. */
export function Toasts() {
  const list = useToasts();
  if (!list.length) return null;
  return createPortal(
    <div className="toasts" role="status" aria-live="polite">
      {list.map((t) => (
        <div key={t.id} className={`toast ${t.kind}`}>
          {isTrophy(t.trophy) && <TrophyVoxel id={t.trophy} size={64} label={t.title} />}
          <div>
            <b>{t.title}</b>
            <span>{t.text}</span>
          </div>
        </div>
      ))}
    </div>,
    document.body,
  );
}

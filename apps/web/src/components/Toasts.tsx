import { createPortal } from "react-dom";
import { useToasts } from "../runtime/toast";
import { Avatar } from "./Avatar";
import { DEFAULT_AVATAR, TROPHY_INFO, type Trophy } from "./avatar";

/** The toasts over every screen (a trophy unlocked): they rise from the top and leave by themselves. */
export function Toasts() {
  const list = useToasts();
  if (!list.length) return null;
  return createPortal(
    <div className="toasts" role="status" aria-live="polite">
      {list.map((t) => {
        const info = t.trophy ? TROPHY_INFO[t.trophy as Trophy] : null;
        return (
          <div key={t.id} className={`toast ${t.kind}`}>
            {info && <Avatar avatar={{ ...DEFAULT_AVATAR, hairColor: 0, [info.slot]: info.part }} size={48} side="gold" />}
            <div>
              <b>{t.title}</b>
              <span>{t.text}</span>
            </div>
          </div>
        );
      })}
    </div>,
    document.body,
  );
}

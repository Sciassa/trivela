import { useState } from "react";
import { createPortal } from "react-dom";
import { applyUpdate, useUpdateAvailable } from "../runtime/update";
import { ConfirmModal } from "./ui";

/**
 * «NUOVA VERSIONE · AGGIORNA» (SPEC §12.7, v21): a small bar at the top of every screen when a newer version of the
 * app is online. During a match it asks first (reloading ends the match on this device).
 */
export function UpdateBanner() {
  const available = useUpdateAvailable();
  const [hidden, setHidden] = useState(false);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  if (!available || hidden) return null;
  const go = () => {
    setBusy(true);
    void applyUpdate();
  };
  return createPortal(
    <>
      <div className="update-bar" role="status">
        <span className="update-dot" aria-hidden />
        <span className="update-text">
          <b>NUOVA VERSIONE</b> di TRIVELA
        </span>
        <button className="update-go" disabled={busy} onClick={() => (document.querySelector(".arena, .phone-shell") ? setAsking(true) : go())}>
          {busy ? "AGGIORNO…" : "AGGIORNA ▶"}
        </button>
        <button className="update-x" aria-label="Più tardi" onClick={() => setHidden(true)}>
          ✕
        </button>
      </div>
      {asking && (
        <ConfirmModal
          fixed
          title="AGGIORNARE ADESSO?"
          text="C'è una partita in corso: aggiornando l'app si chiude su questo dispositivo. Puoi anche aggiornare alla fine."
          confirm="AGGIORNA ORA"
          cancel="DOPO"
          danger={false}
          onConfirm={() => {
            setAsking(false);
            go();
          }}
          onCancel={() => setAsking(false)}
        />
      )}
    </>,
    document.body,
  );
}

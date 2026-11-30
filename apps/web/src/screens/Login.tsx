import { useState, type FormEvent } from "react";
import { audio } from "@trivela/audio";
import { Page } from "../components/ui";
import { AccountError, ACCOUNT_ERRORS, normalizeUsername } from "../runtime/account";

/**
 * Log in or create an account (SPEC §16): a player card with a username and a password, nothing else (no email, no
 * personal data). `onSubmit` does the work (main account or a seat for one match); the page only collects and checks.
 */
export function Login({
  title = "ACCEDI",
  online,
  onSubmit,
  onBack,
  onGuest,
}: {
  title?: string;
  /** Online accounts (Firebase) or local ones on this device: the note says which. */
  online: boolean;
  onSubmit: (username: string, password: string, create: boolean) => Promise<void>;
  onBack: () => void;
  onGuest?: () => void;
}) {
  const [create, setCreate] = useState(false);
  const [user, setUser] = useState("");
  const [pw, setPw] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submit = async (e?: FormEvent) => {
    e?.preventDefault();
    if (!normalizeUsername(user)) return setError(ACCOUNT_ERRORS["invalid-username"]);
    if (pw.length < 6) return setError(ACCOUNT_ERRORS["weak-password"]);
    setBusy(true);
    setError("");
    try {
      await onSubmit(user, pw, create);
      audio.play("coin");
    } catch (err) {
      setError(err instanceof AccountError || (err instanceof Error && err.message) ? (err as Error).message : ACCOUNT_ERRORS.unknown);
      audio.play("sad");
      setBusy(false);
    }
  };
  return (
    <Page
      title={title}
      onBack={onBack}
      className="login-page"
      cta={
        <button className="btn big" form="login-form" type="submit" disabled={busy}>
          {busy ? "UN ATTIMO…" : create ? "CREA ACCOUNT ▶" : "ENTRA ▶"}
        </button>
      }
    >
      <div className="login">
        <div className="seg2" role="tablist" aria-label="Accesso">
          <button role="tab" aria-selected={!create} className={!create ? "on" : ""} onClick={() => setCreate(false)}>
            ENTRA
          </button>
          <button role="tab" aria-selected={create} className={create ? "on" : ""} onClick={() => setCreate(true)}>
            CREA ACCOUNT
          </button>
        </div>
        <form id="login-form" className="id-card" onSubmit={(e) => void submit(e)}>
          <div className="id-head">
            <span>TESSERA GIOCATORE</span>
            <span>{online ? "ONLINE" : "SU QUESTO DISPOSITIVO"}</span>
          </div>
          <div className="id-body">
            <div className="id-photo" aria-hidden>
              ?
            </div>
            <div className="id-fields">
              <label className="id-field">
                <span>NOME UTENTE</span>
                <input
                  className="input"
                  value={user}
                  maxLength={16}
                  autoCapitalize="none"
                  autoCorrect="off"
                  spellCheck={false}
                  autoComplete="username"
                  placeholder="es. bomber_10"
                  onChange={(e) => setUser(e.target.value.replace(/\s/g, ""))}
                />
              </label>
              <label className="id-field">
                <span>PASSWORD</span>
                <span className="id-pw">
                  <input className="input" type={show ? "text" : "password"} value={pw} maxLength={64} autoComplete={create ? "new-password" : "current-password"} placeholder="almeno 6 caratteri" onChange={(e) => setPw(e.target.value)} />
                  <button type="button" className="id-show" onClick={() => setShow((s) => !s)} aria-pressed={show}>
                    {show ? "NASCONDI" : "MOSTRA"}
                  </button>
                </span>
              </label>
            </div>
          </div>
        </form>
        {error && (
          <div className="err" role="alert">
            {error}
          </div>
        )}
        <p className="login-note">
          {create
            ? "Niente email né dati personali: solo un nome e una password. Ricordala bene: senza email non si può recuperare."
            : online
              ? "Statistiche, avatar, trofei e domande già viste ti seguono su ogni dispositivo."
              : "Gli account online non sono ancora attivi: questo account resta su questo dispositivo."}
        </p>
        {onGuest && (
          <>
            <div className="or-line">OPPURE</div>
            <button className="btn ghost wide" onClick={onGuest}>
              GIOCA COME OSPITE
            </button>
          </>
        )}
      </div>
    </Page>
  );
}

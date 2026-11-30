import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { Toasts } from "./components/Toasts";
import { UpdateBanner } from "./components/UpdateBanner";
import { watchInstall } from "./runtime/install";
import { startUpdates } from "./runtime/update";
import "./styles.css";
import "./v21.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
    <Toasts />
    <UpdateBanner />
  </StrictMode>,
);

watchInstall();
// the service worker, and the «AGGIORNA» button when a newer version is online (SPEC §12.7)
startUpdates();

// Visual check of the phones used as controllers, held upright like an iPhone (v22): one room per game, the Screen on
// a computer and two phones; the phone on turn is shot as it is, then with the game's keyboard open.
// Usage: pnpm build && node tools/pads.mjs [game,game,...]   (screenshots in test-results/pads/)
// ONLY_GEN=pack:generator serves the Screen only the questions of that generator (e.g. formazione:wc_formazione).
import { spawn } from "node:child_process";
import { mkdirSync, readFileSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const webRequire = createRequire(new URL("../apps/web/package.json", import.meta.url));
const { chromium } = require("playwright");
const Aedes = webRequire("aedes");
const { WebSocketServer, createWebSocketStream } = webRequire("ws");
const PORT = 8797;
const BASE = `http://localhost:${PORT}`;
const OUT = "test-results/pads";
mkdirSync(OUT, { recursive: true });
const ALL = [...readFileSync(new URL("../packages/protocol/src/index.ts", import.meta.url), "utf8").match(/GAME_IDS = \[([^\]]*)\]/)[1].matchAll(/"(\w+)"/g)].map((m) => m[1]);
const games = (process.argv[2] ?? ALL.join(",")).split(",");

const broker = new (Aedes.default ?? Aedes)();
const http = createServer();
new WebSocketServer({ server: http }).on("connection", (ws) => broker.handle(createWebSocketStream(ws)));
await new Promise((res) => http.listen(0, res));
const RELAY = `ws://localhost:${http.address().port}`;
const server = spawn("pnpm", ["--filter", "@trivela/web", "exec", "vite", "preview", "--port", String(PORT), "--strictPort"], { stdio: "pipe", detached: true });
await new Promise((res, rej) => {
  server.stdout.on("data", (d) => String(d).includes("Local") && res());
  setTimeout(() => rej(new Error("preview timeout")), 30000);
});
const browser = await chromium.launch();
const SAFE = () =>
  document.addEventListener("DOMContentLoaded", () => {
    const st = document.createElement("style");
    st.textContent = ":root { --sat: 59px !important; --sab: 34px !important; }";
    document.head.append(st);
  });
/** v28: the phone's own keyboard, simulated: the visual viewport loses ~40% of the height while the field has focus. */
const PHONE_KB = () => {
  let kb = 0;
  const vv = new EventTarget();
  for (const [k, get] of Object.entries({ height: () => innerHeight - kb, width: () => innerWidth, offsetTop: () => 0, offsetLeft: () => 0, pageTop: () => 0, pageLeft: () => 0, scale: () => 1 }))
    Object.defineProperty(vv, k, { get });
  Object.defineProperty(window, "visualViewport", { value: vv, configurable: true });
  const set = (h) => {
    kb = h;
    vv.dispatchEvent(new Event("resize"));
  };
  addEventListener("resize", () => vv.dispatchEvent(new Event("resize")));
  document.addEventListener("focusin", (e) => e.target?.classList?.contains("native-in") && set(Math.round(Math.min(innerHeight * 0.4, 340))));
  document.addEventListener("focusout", (e) => e.target?.classList?.contains("native-in") && set(0));
};
const open = async (opts) => {
  const ctx = await browser.newContext(opts);
  await ctx.addInitScript(() => localStorage.setItem("trivela.news", "v30"));
  if (opts.hasTouch) await ctx.addInitScript(PHONE_KB);
  if (process.env.KB === "pixel") await ctx.addInitScript(() => localStorage.setItem("trivela.keyboard", "pixel"));
  // ONLY_GEN=formazione:wc_formazione: the Screen gets only that generator's questions of the pack (as in shots.mjs)
  if (process.env.ONLY_GEN) {
    const [pack, gen] = process.env.ONLY_GEN.split(":");
    await ctx.route(`**/games/${pack}.json*`, async (r) => {
      const res = await r.fetch();
      await r.fulfill({ response: res, json: (await res.json()).filter((it) => it.generator.startsWith(gen)) });
    });
  }
  const p = await ctx.newPage();
  p.on("pageerror", (e) => console.error("PAGE ERROR", e.message));
  return p;
};
const IPHONE = { viewport: { width: 393, height: 852 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 };
try {
  for (const g of games) {
    const rest = ALL.filter((x) => x !== g && x !== "incrocio").slice(0, 4);
    const screen = await open({ viewport: { width: 1366, height: 768 } });
    await screen.goto(`${BASE}/?relay=${encodeURIComponent(RELAY)}&games=${[g, ...rest].join(",")}`);
    await screen.getByText("PREMI START").click();
    await screen.locator(".h-root").waitFor();
    await screen.waitForTimeout(400);
    const card = screen.locator('.h-wide .h-mode[data-mode="room"]');
    await card.click();
    await card.click();
    await screen.getByText("IN LINEA").waitFor();
    const code = (await screen.locator(".code").first().textContent()).trim();
    const phones = [];
    for (const role of ["p1", "p2"]) {
      const p = await open(IPHONE);
      await p.context().addInitScript(SAFE);
      await p.goto(`${BASE}/?relay=${encodeURIComponent(RELAY)}#/join/${code}?r=${role}`);
      await p.getByText("COLLEGATO", { exact: true }).waitFor();
      phones.push(p);
    }
    // v21: each phone writes its own name in the waiting room
    for (const [p, name] of [[phones[0], "Anna"], [phones[1], "Bruno"]]) {
      await p.locator(".pad-me input").fill(name);
      await screen.locator(".lobby-slot.in b", { hasText: name.toUpperCase() }).waitFor({ timeout: 10000 });
    }
    await screen.getByText("INIZIA LA PARTITA ▶").click();
    for (const label of ["SI PARTE ▶", "VIA! ▶"]) for (const p of phones) await p.getByText(label).first().click({ timeout: 20000 });
    await screen.waitForTimeout(g === "mercato" || g === "giramondo" || g === "figurina" ? 9000 : 1500);
    if (g === "formazione") {
      for (const p of phones) if (await p.locator(".btn.p1").count()) await p.locator(".btn.p1").first().click();
      await screen.waitForTimeout(800);
    }
    for (const [k, p] of phones.entries()) await p.screenshot({ path: `${OUT}/${g}-p${k + 1}.png` });
    // the phone on turn: open the keyboard and type a few letters
    for (const [k, p] of phones.entries()) {
      const field = p.locator(".vk-field");
      if (await p.locator(".inc-cell:not([disabled])").count()) {
        await p.locator(".inc-cell:not([disabled])").first().tap();
        await p.waitForTimeout(300);
      }
      if (await p.locator(".buzz3d:not([disabled])").count()) {
        await p.locator(".buzz3d").tap();
        await p.waitForTimeout(800);
      }
      if (await field.count()) {
        await field.first().tap();
        if (await p.locator(".native-in").count()) await p.keyboard.type("Ross");
        else for (const ch of "ROSS") await p.locator(`.vk-key[data-key="${ch}"]`).tap();
        await p.waitForTimeout(700);
        await p.screenshot({ path: `${OUT}/${g}-p${k + 1}-kb.png` });
      }
    }
    await screen.screenshot({ path: `${OUT}/${g}-screen.png` });
    for (const p of [screen, ...phones]) await p.context().close();
    console.log("shot", g);
  }
} finally {
  await browser.close();
  process.kill(-server.pid);
  http.close();
}
process.exit(0);

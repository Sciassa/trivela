// End-to-end smoke test: single-screen match + rooms (Screen + phones) through a local MQTT relay.
// Usage: pnpm build && pnpm e2e   (screenshots in test-results/)
import { spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const webRequire = createRequire(new URL("../apps/web/package.json", import.meta.url));
const { chromium, devices } = require("playwright");
const Aedes = webRequire("aedes");
const { WebSocketServer, createWebSocketStream } = webRequire("ws");

const PORT = 8799;
const BASE = `http://localhost:${PORT}`;
mkdirSync("test-results", { recursive: true });

// the same kind of relay the public brokers offer, on localhost
const broker = new (Aedes.default ?? Aedes)();
const http = createServer();
new WebSocketServer({ server: http }).on("connection", (ws) => broker.handle(createWebSocketStream(ws)));
await new Promise((res) => http.listen(0, res));
const RELAY = `ws://localhost:${http.address().port}`;
const GAMES = "tiro_secco,maglia,mercato,decina,formazione";
const ROOM = `${BASE}/?relay=${encodeURIComponent(RELAY)}&games=${GAMES}`;

const server = spawn("pnpm", ["--filter", "@trivela/web", "exec", "vite", "preview", "--port", String(PORT), "--strictPort"], { stdio: "pipe", detached: true });
await new Promise((res, rej) => {
  server.stdout.on("data", (d) => String(d).includes("Local") && res());
  server.on("exit", (c) => rej(new Error(`preview exited ${c}`)));
  setTimeout(() => rej(new Error("preview timeout")), 30000);
});

const browser = await chromium.launch();
const errors = [];
const open = async (ctxOpts = {}, { news = false, keyboard = "pixel" } = {}) => {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, ...ctxOpts });
  // v28: the phone's own keyboard is the default on touch screens; the tests of the 8-bit keyboard choose it (the
  // option of the settings), the test of the phone's keyboard simulates it (PHONE_KB)
  if (keyboard === "pixel") await ctx.addInitScript(() => localStorage.setItem("trivela.keyboard", "pixel"));
  else await ctx.addInitScript(PHONE_KB);
  // the what's-new card shows once per device (v21): already seen, except where a test looks at it
  if (!news) await ctx.addInitScript(() => localStorage.setItem("trivela.news", "v21"));
  // record the vibrations asked by the app (SPEC §12.9)
  await ctx.addInitScript(() => {
    window.__vib = [];
    Object.defineProperty(Navigator.prototype, "vibrate", { configurable: true, value: (p) => (window.__vib.push(Array.isArray(p) ? p.join(",") : String(p)), true) });
  });
  const p = await ctx.newPage();
  p.on("pageerror", (e) => errors.push(`${e.message}`));
  p.on("console", (m) => m.type() === "error" && !m.text().includes("Failed to load resource") && errors.push(m.text()));
  p.dataRequests = [];
  p.on("request", (r) => r.url().includes("/data/") && p.dataRequests.push(r.url()));
  p.assetRequests = [];
  p.on("request", (r) => /\/(crests|photos)\//.test(r.url()) && p.assetRequests.push(r.url()));
  return p;
};
// the answers of a controller are the buttons pinned to the bottom of the phone
const PAD_OPT = ".phone-actions .btn:not(.next)";
const PHONE = { viewport: { width: 390, height: 780 }, hasTouch: true, isMobile: true };
let failed = false;
const check = (cond, msg) => {
  if (!cond) {
    failed = true;
    console.error("FAIL:", msg);
  } else console.log("ok:", msg);
};
/**
 * v28: the phone's keyboard, simulated (Playwright shows none): a visual viewport stands in for the real one and loses
 * the height of an iPhone keyboard while the hidden field of the game has the focus.
 */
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
/** v28: the keyboard waits for a tap on the answer field; open the 8-bit one if it is not up yet. */
const openVK = async (page) => {
  if (await page.locator(".vk-layer").count()) return;
  await page.locator(".vk-field:visible").first().tap();
  await page.locator(".vk-layer .vk-key").first().waitFor();
};
/** Type on the game's own keyboard (the 8-bit one, chosen in the settings). */
const typeVK = async (page, text) => {
  for (const ch of text.toUpperCase()) await page.locator(`.vk-key[data-key="${ch}"]`).tap();
};
const boxOf = async (loc) => (await loc.boundingBox()) ?? { x: 0, y: 0, width: 0, height: 0 };
const lobby = async () => {
  const screen = await open();
  await screen.goto(ROOM);
  await screen.getByText("PREMI START").click();
  await startMode(screen, "room");
  await screen.getByText("IN LINEA").waitFor();
  const code = (await screen.locator(".code").first().textContent()).trim();
  return { screen, code };
};
/** Open a mode from the start screen (v21): the list on wide screens (a second click plays), the sheet when upright. */
const startMode = async (page, mode, tap = false) => {
  const act = (loc) => (tap ? loc.tap() : loc.click());
  await page.locator(".h-root").waitFor();
  const wide = page.locator(`.h-wide .h-mode[data-mode="${mode}"]`);
  if (await wide.isVisible()) {
    if (!/\bon\b/.test((await wide.getAttribute("class")) ?? "")) await act(wide);
    await page.locator(`.h-wide .h-mode.on[data-mode="${mode}"]`).waitFor();
    await act(wide);
  } else {
    await act(page.locator(`.h-pcard[data-mode="${mode}"]`));
    await page.locator(`.h-pcard.on[data-mode="${mode}"]`).waitFor();
    await act(page.locator(".h-portrait .h-bigplay"));
  }
  await page.locator(".h-root").waitFor({ state: "detached" });
};
/** A guest writes their name on the phone (v23: the names come from the phones, the Screen has no fields for them). */
const nameOn = async (screen, phone, name) => {
  await phone.locator(".pad-me input").fill(name);
  await screen.locator(".lobby-slot.in b", { hasText: name.toUpperCase() }).waitFor({ timeout: 10000 });
};
const join = async (code, role, link) => {
  const p = await open(PHONE);
  await p.goto(link ?? `${BASE}/?relay=${encodeURIComponent(RELAY)}#/join/${code}?r=${role}`);
  await p.getByText("COLLEGATO", { exact: true }).waitFor();
  return p;
};

try {
  // ---------------- single-screen match
  const p = await open();
  await p.goto(`${BASE}/?games=${GAMES}`);
  await p.getByText("PREMI START").click();
  await startMode(p, "classic");
  await p.getByPlaceholder("Nome").first().fill("Anna");
  await p.getByPlaceholder("Nome").nth(1).fill("Bruno");
  check((await p.getByText(/argomento/i).count()) === 0, "no free-topic field in the setup");
  // league picker: everything is on by default, at least one league always stays on, the choice is remembered
  const chip = (name) => p.locator(".league-pick button", { hasText: name });
  check((await p.locator('.league-pick button[aria-pressed="true"]').count()) === 5, "all five leagues are selected by default");
  for (const n of ["Serie A", "Premier League", "LaLiga", "Bundesliga", "Ligue 1"]) await chip(n).click();
  check((await p.locator('.league-pick button[aria-pressed="true"]').count()) === 1, "the last league cannot be switched off");
  await chip("Serie A").click();
  await chip("Premier League").click();
  await chip("Serie A").click();
  await p.getByText("GIOCA ▶").click();
  // the coin toss: a coin with one face per player lands on the starter's face, and the name is written under it
  await p.locator(".coin-result").waitFor({ timeout: 15000 });
  const coin = await p.locator(".coin").getAttribute("class");
  const starter = (await p.locator(".coin-result span").innerText()).trim();
  check(/land-[01]/.test(coin) && starter.length > 0, `the coin is tossed and lands on who starts (${starter})`);
  await p.getByText("SI PARTE ▶").click({ timeout: 15000 });
  const gameFiles = p.dataRequests.filter((u) => u.includes("/data/games/"));
  check(gameFiles.length === 5, `the screen downloads only the 5 drawn games (${gameFiles.length} files)`);
  await p.getByText("VIA! ▶").click();
  await p.locator(".option").first().waitFor();
  check((await p.locator(".option.right").count()) === 0, "no highlighted answer before the reveal");
  // whose turn: the player on turn is lit, the other dimmed, the arena framed in his colour, the label on his side
  {
    await p.waitForTimeout(400); // the other player fades out in a quarter of a second
    const on = await p.evaluate(() => {
      const hud = document.querySelector(".hud");
      const t = hud?.className.match(/turn-p([12])/)?.[1];
      const other = document.querySelector(`.hud-player.p${t === "1" ? 2 : 1}`);
      return { t, dim: other ? Number(getComputedStyle(other).opacity) : 1, lit: !!document.querySelector(`.hud-player.p${t}.turn`), arena: document.querySelector(".arena")?.classList.contains(`turn-p${t}`), side: document.querySelector(".turnbar")?.classList.contains("side-p2") === (t === "2") };
    });
    check(on.t && on.lit && on.dim < 0.6 && on.arena && on.side, `the player on turn is lit, the other dimmed (${JSON.stringify(on)})`);
  }
  await p.locator(".option").first().click();
  await p.locator(".option.right").waitFor();
  await p.screenshot({ path: "test-results/local-reveal.png" });
  // the exit control is discreet, asks for a confirmation, and leaves the game running when cancelled
  await p.locator(".exit-btn").waitFor();
  const exitOpacity = await p.locator(".exit-btn").evaluate((el) => Number(getComputedStyle(el).opacity));
  check(exitOpacity < 0.6, `the exit button is half transparent until hovered (${exitOpacity})`);
  const optionsBefore = await p.locator(".option").count(); // four options
  await p.locator(".exit-btn").click();
  check(await p.getByText("SEI SICURO DI VOLER TERMINARE LA SFIDA?").isVisible(), "ending the match asks for a confirmation");
  await p.getByRole("button", { name: "CONTINUA" }).click();
  check([2, 4].includes(optionsBefore) && (await p.locator(".option").count()) === optionsBefore, "cancelling the confirmation leaves the game as it was");
  // a wrong answer is written in red for the whole room: the Screen shows what was tried
  let sawWrong = false;
  let sawPop = false;
  for (let q = 0; q < 4 && !sawWrong; q++) {
    const wrong = await p.locator(".option.wrongpick").count();
    if (wrong) {
      const tried = (await p.locator(".option.wrongpick").first().innerText()).replace(/^[ABCD]\s*/, "").trim();
      const said = await p.locator(".said-wrong").first();
      const text = await said.innerText();
      check(text.includes(tried), `the wrong option is shown on the Screen (${text.replace(/\n/g, " ")})`);
      const color = await said.evaluate((el) => getComputedStyle(el).color);
      check(color === "rgb(255, 59, 59)", `... and it is red (${color})`);
      sawWrong = true;
      break;
    }
    await p.locator(".btn.next").first().click();
    await p.locator(".option").first().waitFor();
    await p.locator(".option").first().click();
    await p.locator(".option.right").waitFor();
    if ((await p.locator(".option.wrongpick").count()) === 0 && (await p.locator(".pop-plus.up").count()) > 0) sawPop = true;
  }
  check(sawWrong, "a wrong answer was shown in red");
  if (sawPop) check(true, "a right answer makes a +N pop up");
  // ending the match for good goes back to the menu
  await p.locator(".exit-btn").click();
  await p.getByRole("button", { name: "SÌ, TERMINA" }).click();
  await p.locator(".h-root").waitFor();
  check(true, "confirming the exit goes back to the home menu");
  check(errors.length === 0, `no page errors in the single-screen match (${errors.join(" | ")})`);
  await p.context().close();

  // ---------------- Sfida Rapida (one game, 3 rounds each) and Allenamento (alone), single screen
  {
    const q = await open();
    await q.goto(BASE);
    await q.getByText("PREMI START").click();
    await startMode(q, "quick");
    await q.locator(".game-pick button", { hasText: "TIRO SECCO" }).click();
    await q.getByPlaceholder("Nome").first().fill("Anna");
    await q.getByPlaceholder("Nome").nth(1).fill("Bruno");
    await q.getByText("GIOCA ▶").click();
    await q.getByText(/SFIDA RAPIDA · 3 ROUND A TESTA/).waitFor({ timeout: 15000 });
    await q.getByText("SI PARTE ▶").click({ timeout: 15000 });
    await q.getByText("VIA! ▶").click();
    await q.locator(".option").first().waitFor();
    check((await q.locator(".turnbar .info").first().innerText()).includes("DOMANDA 1/6"), "sfida rapida: six questions, three each");
    const gameFiles = await q.evaluate(() => performance.getEntriesByType("resource").map((e) => e.name).filter((n) => n.includes("/data/games/")));
    check(gameFiles.length === 1, `sfida rapida downloads only the chosen game (${gameFiles.length})`);
    await q.context().close();

    const t = await open();
    await t.goto(BASE);
    await t.getByText("PREMI START").click();
    await startMode(t, "training");
    await t.getByText("LA DECINA").click();
    await t.getByPlaceholder(/Nome/).first().waitFor(); // screens change with a view transition, a frame later
    check((await t.getByPlaceholder("Nome").count()) === 1, "allenamento asks for one name only");
    await t.getByText("GIOCA ▶").click();
    await t.getByText("ALLENAMENTO", { exact: true }).first().waitFor({ timeout: 15000 });
    await t.getByText("SI PARTE ▶").click({ timeout: 15000 });
    await t.getByText("VIA! ▶").click();
    await t.locator(".slots").waitFor();
    check((await t.locator(".hud-player").count()) === 1, "allenamento shows a single player and no opponent");
    await t.screenshot({ path: "test-results/training.png" });
    check(errors.length === 0, `no page errors in sfida rapida / allenamento (${errors.join(" | ")})`);
    await t.context().close();
  }

  // ---------------- a phone held sideways (touch): in-game keyboard, grace period, rotation, safe areas
  {
    const m = await open({ viewport: { width: 844, height: 390 }, hasTouch: true, isMobile: true });
    await m.goto(`${BASE}/?games=decina,mercato,tiro_secco,maglia,formazione`);
    // a notch on the left, the camera on the right, the home bar below
    await m.evaluate(() => ["--sal:47px", "--sar:47px", "--sab:21px"].forEach((x) => document.documentElement.style.setProperty(...x.split(":"))));
    await m.getByText("PREMI START").tap();
    await m.locator(".h-root").waitFor();
    await m.waitForTimeout(600);
    check(await m.locator(".h-wide .h-bigplay").isVisible(), "the tap on PREMI START does not press the menu card under the finger");
    check(await m.evaluate(() => document.fullscreenElement !== null), "on a phone's browser the first tap goes full screen (no address bar)");
    // the test browser cannot be resized while in full screen: leave it, the app keeps working the same
    await m.evaluate(() => document.exitFullscreen());
    check(((await m.locator(".h-wide .h-q").first().textContent()) ?? "").includes("ON"), "the timer is on by default");
    const cards = await m.locator(".h-wide .h-mode, .h-wide .h-bigplay, .h-wide .h-rail-btn").evaluateAll((els) => els.map((e) => e.getBoundingClientRect()).every((b) => b.left >= 0 && b.right <= innerWidth && b.top >= 0 && b.bottom <= innerHeight));
    check(cards, "every card of the home fits a phone held sideways");
    await m.screenshot({ path: "test-results/home-phone.png" });
    await startMode(m, "classic", true);
    await m.getByText("GIOCA ▶").tap();
    await m.getByText("SI PARTE ▶").tap({ timeout: 15000 });
    await m.getByText("VIA! ▶").tap();
    const t0 = Date.now();
    await m.locator(".vk-field:visible").first().waitFor();
    await m.waitForTimeout(400);
    check((await m.locator(".vk-layer").count()) === 0, "v28: when a game starts the keyboard is closed: it waits for a tap on the field");
    await openVK(m);
    await m.locator(".vk-layer.over .vk-key").first().waitFor();
    check(true, "on a phone held sideways a tap on the field opens the keyboard with its own strip");
    const hud = await boxOf(m.locator(".hud-player.p1"));
    const q = await boxOf(m.locator('.vk-key[data-key="Q"]'));
    const okKey = await boxOf(m.locator('.vk-key[data-key="OK"]'));
    const exit = await boxOf(m.locator(".exit-btn"));
    check(hud.x >= 47 && q.x >= 47 && okKey.x + okKey.width <= 844 - 47 + 1 && okKey.y + okKey.height <= 390 - 21 + 1 && exit.x + exit.width <= 844 - 47 + 1,
      `scoreboard and keyboard stay clear of notch, camera and home bar (hud ${Math.round(hud.x)}, exit right ${Math.round(exit.x + exit.width)}, Q ${Math.round(q.x)}, INVIA right ${Math.round(okKey.x + okKey.width)}, bottom ${Math.round(okKey.y + okKey.height)})`);
    check(exit.width >= 48 && exit.height >= 48, `the exit button is at least 48×48 real pixels on a phone (${Math.round(exit.width)}×${Math.round(exit.height)})`);
    check((await m.evaluate(() => getComputedStyle(document.documentElement).touchAction)) === "manipulation", "double-tap zoom is off (touch-action: manipulation)");
    const between = await m.evaluate(() => {
      const r = document.querySelector('.vk-key[data-key="A"]').getBoundingClientRect();
      return document.elementFromPoint(r.left + r.width / 2, r.top - 2)?.closest(".vk-key")?.getAttribute("data-key");
    });
    check(between === "A" || between === "Q", `the gaps between keys still hit a key (${between})`);
    await typeVK(m, "Lewandowsky");
    check((await m.locator(".vk-mirror").innerText()).trim() === "Lewandowsky", "what is typed is written above the keys");
    const kb = await boxOf(m.locator(".vk"));
    const sg = await boxOf(m.locator(".vk-top .suggest button").first());
    check(sg.height > 0 && sg.y + sg.height <= kb.y + 1, "the suggestions are above the keys, never under them");
    check((await m.locator(".vk-prompt").innerText()).length > 10 && (await m.locator(".vk-ctx .timer-num").count()) === 1, "the strip shows the question and the countdown");
    await m.screenshot({ path: "test-results/phone-keyboard.png" });
    for (let k = 0; k < 11; k++) await m.locator('.vk-key[data-key="DEL"]').tap();
    await typeVK(m, "Mar");
    // grace period: the countdown runs out, ten more seconds to finish typing
    await m.locator('.vk-ctx .timer[data-grace="true"]').waitFor({ timeout: 40000 });
    const graceAt = Date.now() - t0;
    check((await m.evaluate(() => window.__vib)).includes("120,60,120"), "the phone vibrates when the ten extra seconds start");
    check(graceAt > 27000, `the grace period starts when the 30 seconds are over (${(graceAt / 1000).toFixed(1)} s)`);
    check((await m.locator(".lives").allInnerTexts()).every((x) => !x.includes("♡")), "no error is counted when the countdown runs out");
    await m.screenshot({ path: "test-results/phone-grace.png" });
    // v20 (SPEC §12.11): the match goes on with the phone upright, on a canvas laid out for it, and back again
    await m.setViewportSize({ width: 390, height: 844 });
    await m.locator(".stage.portrait-match").waitFor();
    // upright there is room: the keyboard docks under the board, the typed text is in the answer box (or in the strip)
    await m.locator(".vk-layer").waitFor({ timeout: 5000 });
    const typedUp = (await m.locator(".vk-mirror").count()) && (await m.locator(".vk-mirror").isVisible()) ? (await m.locator(".vk-mirror").innerText()).trim() : (await m.locator(".arena .input").first().evaluate((e) => e.value ?? e.textContent ?? "")).trim();
    check(!(await m.locator(".rotate-overlay").isVisible()) && typedUp === "Mar", `held upright, the match goes on (no rotate notice), keyboard and typed text still there (${typedUp})`);
    const upHud = await m.locator(".hud").boundingBox();
    check(upHud && upHud.width <= 391 && upHud.height < 200, `upright, the score bar fits the width of the phone (${Math.round(upHud?.width ?? 0)}×${Math.round(upHud?.height ?? 0)})`);
    await m.screenshot({ path: "test-results/phone-rotated.png" });
    await m.setViewportSize({ width: 844, height: 390 });
    await m.locator(".vk-layer.over").waitFor();
    check((await m.locator(".vk-mirror").innerText()).trim() === "Mar", "turned back, the typed text is still there");
    check((await m.locator('.vk-ctx .timer[data-grace="true"]').count()) === 1 && (await m.locator(".hud-score").first().innerText()) === "0", "turned back, countdown and scores are where they were");
    await typeVK(m, "io");
    check((await m.locator(".vk-mirror").innerText()).trim() === "Mario", "typing goes on during the grace period");
    await m.waitForFunction(() => [...document.querySelectorAll(".lives")].some((e) => e.textContent.includes("♡")), null, { timeout: 15000 });
    const lostAt = Date.now() - t0;
    check(lostAt - graceAt > 8000 && lostAt - graceAt < 12500, `the answer is lost only when the ten extra seconds are over too (${((lostAt - graceAt) / 1000).toFixed(1)} s)`);
    // the keys cover the board: the keyboard itself says whether the name just sent was right
    await openVK(m);
    await m.locator(".vk-layer.over .vk-key").first().waitFor();
    await typeVK(m, "Qwxz");
    await m.locator('.vk-key[data-key="OK"]').tap();
    // v28: in La Decina a wrong name passes the turn: the field goes, the keyboard closes with it, and the board says
    // it in red (the verdict on the keyboard is checked where the field stays, below)
    await m.locator(".vk-layer").waitFor({ state: "detached", timeout: 3000 });
    const said = m.getByText(/qwxz/i).first();
    await said.waitFor({ timeout: 3000 });
    check(await said.isVisible(), "a wrong name sent from the keyboard is written on the board once the turn passes and the keyboard closes");
    check((await m.evaluate(() => window.__vib)).includes("70,40,70,40,70"), "and the phone buzzes the 'wrong' pattern");
    await m.screenshot({ path: "test-results/phone-verdict.png" });
    await m.context().close();

    // a tablet has room: the keyboard is docked and the board stays in sight above it
    const tb = await open({ viewport: { width: 1024, height: 768 }, hasTouch: true, isMobile: true });
    await tb.goto(`${BASE}/?games=decina,mercato,tiro_secco,maglia,formazione`);
    await tb.getByText("PREMI START").tap();
    await startMode(tb, "classic", true);
    await tb.getByText("GIOCA ▶").tap();
    await tb.getByText("SI PARTE ▶").tap({ timeout: 15000 });
    await tb.getByText("VIA! ▶").tap();
    await openVK(tb);
    await tb.locator(".vk-layer.dock .vk-key").first().waitFor();
    await typeVK(tb, "Lewandowsky");
    await tb.locator(".vk-sugg .suggest button").first().waitFor();
    const tkb = await boxOf(tb.locator(".vk-base"));
    const wrap = await boxOf(tb.locator(".stage-wrap"));
    const fieldBox = await boxOf(tb.locator(".arena .vk-field"));
    const tsg = await boxOf(tb.locator(".vk-sugg .suggest button").first());
    const keys = await boxOf(tb.locator(".vk"));
    check(Math.abs(wrap.y + wrap.height - tkb.y) <= 2, "on a tablet the stage shrinks to end where the keyboard begins");
    check(fieldBox.y + fieldBox.height <= tkb.y + 1 && tsg.y >= tkb.y - 1 && tsg.y + tsg.height <= keys.y + 1 && (await tb.locator(".slots").isVisible()), "field and board above the docked keyboard, the suggestions on the keyboard just above the keys");
    await tb.screenshot({ path: "test-results/tablet-keyboard.png" });
    await tb.context().close();
    check(errors.length === 0, `no page errors with the in-game keyboard (${errors.join(" | ")})`);
  }

  // ---------------- v28: the phone's own keyboard, upright (simulated: the visual viewport shrinks while the field has the focus)
  {
    const n = await open({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }, { keyboard: "native" });
    await n.goto(`${BASE}/?games=decina,mercato,tiro_secco,maglia,formazione`);
    await n.getByText("PREMI START").tap();
    await startMode(n, "classic", true);
    await n.getByText("GIOCA ▶").tap();
    await n.getByText("SI PARTE ▶").tap({ timeout: 15000 });
    await n.getByText("VIA! ▶").tap();
    const field = n.locator(".arena .vk-field[data-native]");
    await field.waitFor();
    await n.waitForTimeout(500);
    const focused = () => n.evaluate(() => document.activeElement?.classList.contains("native-in") ?? false);
    check(!(await focused()) && !(await n.evaluate(() => document.documentElement.classList.contains("kb-open"))) && (await n.locator(".vk-layer").count()) === 0, "with the phone's keyboard nothing opens by itself when a game starts");
    const before = await boxOf(n.locator(".stage-wrap"));
    await field.tap();
    await n.waitForFunction(() => document.documentElement.classList.contains("kb-open"));
    check(await focused(), "a tap on the answer field gives the focus to the real field: the phone opens its keyboard");
    check((await n.locator(".native-in").evaluate((e) => [e.getAttribute("enterkeyhint"), e.getAttribute("autocorrect"), e.getAttribute("autocomplete"), parseFloat(getComputedStyle(e).fontSize)].join(","))) === "send,off,off,16", "the real field: INVIA on the keyboard, no autocorrect or autocomplete, 16 px (no zoom on iPhone)");
    await n.waitForTimeout(400);
    const after = await boxOf(n.locator(".stage-wrap"));
    check(after.height < before.height - 200, `the stage shrinks above the phone's keyboard (${Math.round(before.height)} → ${Math.round(after.height)})`);
    check((await n.evaluate(() => window.scrollY)) === 0, "the page does not scroll when the keyboard opens");
    await n.keyboard.type("Lewandowsky");
    check((await field.innerText()).trim() === "Lewandowsky", "what is typed on the phone's keyboard is written in the game's field");
    const sugg = n.locator(".arena .entry .suggest button").first();
    await sugg.waitFor({ timeout: 10000 });
    await n.waitForTimeout(700); // the board has settled to its new size
    const sb = await boxOf(sugg);
    const fb = await boxOf(field);
    check(sb.y + sb.height <= after.y + after.height + 1 && fb.y + fb.height <= after.y + after.height + 1 && (await n.locator(".dots, .slots").first().isVisible()), "field, suggestions and the board stay in sight above the keyboard");
    await sugg.tap();
    check(/Lewandowski/.test(await field.innerText()) && (await focused()), "a tap on a suggestion fills the field and the keyboard stays up");
    // INVIA in the game: the press does not take the focus (in La Decina the turn then passes, and the field goes)
    check((await n.locator(".arena .answer .btn").evaluate((b) => { const e = new PointerEvent("pointerdown", { bubbles: true, cancelable: true }); b.dispatchEvent(e); return e.defaultPrevented; })), "a press on INVIA does not take the focus from the field");
    await n.locator(".arena .answer .btn").tap();
    await n.screenshot({ path: "test-results/phone-native-keyboard.png" });
    // a tap on the board (not a button) closes it: the stage is whole again
    await n.locator(".native-in").evaluate((e) => e.blur());
    await n.waitForFunction(() => !document.documentElement.classList.contains("kb-open"));
    check(Math.abs((await boxOf(n.locator(".stage-wrap"))).height - before.height) <= 2, "with the keyboard down the stage is whole again");
    await n.context().close();
    check(errors.length === 0, `no page errors with the phone's keyboard (${errors.join(" | ")})`);
  }

  // ---------------- timer off: no countdown, clues by hand, "non lo so"
  {
    const o = await open();
    await o.goto(`${BASE}/?games=mercato,decina,tiro_secco,maglia,formazione`);
    await o.getByText("PREMI START").click();
    await o.locator(".h-wide .h-q", { hasText: "TIMER" }).click();
    await o.locator('.h-wide .h-q.year button[aria-label="Anno successivo"]').click();
    check((await o.locator(".h-wide .h-q.year span").innerText()) === "DAL 2014", "the year filter is set on the home screen");
    await o.reload();
    await o.getByText("PREMI START").click();
    check(((await o.locator(".h-wide .h-q", { hasText: "TIMER" }).innerText()) ?? "").includes("OFF") && (await o.locator(".h-wide .h-q.year span").innerText()) === "DAL 2014", "timer and year filter are remembered");
    await o.locator('.h-wide .h-q.year button[aria-label="Anno precedente"]').click();
    // the memory of the questions already played works out of sight (SPEC §5.3): nothing about it in the settings
    await o.locator(".h-rail-btn", { hasText: "ALTRO" }).click();
    await o.getByText("PROVA GLI EFFETTI").waitFor();
    check((await o.getByText(/MEMORIA/).count()) === 0, "the settings say nothing about the memory of the questions");
    await o.goBack();
    await startMode(o, "classic");
    await o.getByText(/TIMER SPENTO/).waitFor({ timeout: 5000 }).catch(() => undefined);
    check((await o.getByText(/TIMER SPENTO/).count()) === 1, "the set-up page says that the timer is off");
    // v18: the filter warning, counted on the manifest (only Serie A from 2024: some games have few questions or none)
    check((await o.locator(".filter-warn").count()) === 0, "with every league and no year, no filter warning");
    for (const lg of ["Premier League", "LaLiga", "Bundesliga", "Ligue 1"]) await o.locator(".league-pick button", { hasText: lg }).click();
    await o.getByPlaceholder("es. 2018").fill("2024");
    await o.locator(".filter-warn").waitFor({ timeout: 5000 });
    const warn = await o.locator(".filter-warn").innerText();
    check(/poche domande|non escono/.test(warn), `with only Serie A from 2024 the set-up warns about the games left with few questions (${warn.split("\n")[0]})`);
    await o.screenshot({ path: "test-results/filter-warning.png" });
    await o.getByPlaceholder("es. 2018").fill("");
    await o.locator(".league-pick button.all").click();
    await o.getByText("GIOCA ▶").click();
    await o.getByText("SI PARTE ▶").click({ timeout: 15000 });
    await o.getByText("VIA! ▶").click();
    await o.getByText("PROSSIMO INDIZIO ▶").waitFor({ timeout: 8000 });
    await o.waitForTimeout(9500);
    check((await o.locator(".clue.shown").count()) === 1 && (await o.locator(".timer:not(.idle)").count()) === 0, "timer off: no countdown, and no clue comes out by itself");
    await o.getByText("PROSSIMO INDIZIO ▶").click();
    check((await o.locator(".clue.shown").count()) === 2, "PROSSIMO INDIZIO uncovers one clue (and the points go down)");
    await o.keyboard.press("a");
    await o.getByText("NON LO SO").waitFor();
    await o.waitForTimeout(11000);
    check((await o.locator(".arena input.input").count()) === 1, "timer off: the answer has no time limit");
    await o.getByText("NON LO SO").click();
    await o.locator(".buzz-btn.p1", { hasText: "FUORI" }).waitFor();
    check(true, "timer off: the player can give up the answer");
    await o.screenshot({ path: "test-results/timer-off.png" });
    check(errors.length === 0, `no page errors with the timer off (${errors.join(" | ")})`);
    await o.context().close();
  }

  // ---------------- room without a host: Screen + two controllers
  {
    const { screen, code } = await lobby();
    check(/^[A-HJ-NP-Z]{5}$/.test(code), `room ${code} created without any server of ours`);
    const p1 = await join(code, "p1");
    const p2 = await join(code, "p2");
    await screen.locator('.qr-card.joined[data-role="p2"]').waitFor();
    await screen.screenshot({ path: "test-results/room-lobby.png", fullPage: true });
    await p1.screenshot({ path: "test-results/pad-wait.png" });
    const painted = (page, sel) => page.locator(sel).first().evaluate((c) => {
      const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data;
      let n = 0;
      for (let i = 3; i < d.length; i += 4) if (d[i] > 0) n++;
      return n / (c.width * c.height);
    });
    const cover = await painted(p1, "canvas.voxel");
    check(cover > 0.2 && cover < 0.9, `the waiting phone shows the voxel ball (${Math.round(cover * 100)}% of its canvas painted)`);
    check((await p1.locator("canvas.voxel").evaluate((c) => getComputedStyle(c).imageRendering)) === "pixelated", "the voxel canvas is enlarged with nearest-neighbour pixels");
    await nameOn(screen, p1, "Anna");
    await nameOn(screen, p2, "Bruno");
    await screen.getByText("INIZIA LA PARTITA ▶").click();
    // v18: the phones keep the ids of the questions of the match in their own history (to share it with the next Screen)
    await p1.waitForFunction(() => JSON.parse(localStorage.getItem("trivela.seen") ?? "[]").length > 0, null, { timeout: 15000 }).catch(() => undefined);
    const phoneSeen = await p1.evaluate(() => JSON.parse(localStorage.getItem("trivela.seen") ?? "[]").length);
    check(phoneSeen >= 5, `the phone remembers the questions of the match it plays (${phoneSeen} ids, no question and no solution)`);
    // consensus (SPEC §12.8): one phone alone does not move the game on
    await p1.getByText("SI PARTE ▶").click({ timeout: 15000 });
    await p1.getByText("1/2 · IN ATTESA DELL'AVVERSARIO…").waitFor({ timeout: 5000 });
    check(await p1.locator('.btn[data-vote="next"]').isDisabled(), "the first phone to press SI PARTE waits: 1/2, button disabled");
    await screen.locator(".vote-badge.live .vote-who.on").waitFor({ timeout: 5000 });
    check((await screen.locator(".vote-badge .vote-who.on").count()) === 1 && (await screen.locator(".draw-grid").count()) === 1, "the Screen shows one green check and stays on the draw");
    check((await screen.locator(".btn.next").count()) === 0, "with two phones the Screen has no AVANTI of its own");
    check((await p2.getByText(/SI PARTE ▶ · 1\/2/).count()) === 1, "the other phone sees that the opponent is ready");
    await screen.screenshot({ path: "test-results/room-vote-screen.png" });
    await p1.screenshot({ path: "test-results/pad-vote.png" });
    await p2.getByText(/SI PARTE ▶/).click();
    await p1.getByText("VIA! ▶").click({ timeout: 15000 });
    await p2.getByText(/VIA! ▶/).click();
    await screen.locator(".option").first().waitFor();
    check(true, "with both phones pressing, the game starts");
    check((await screen.locator(".arena input").count()) === 0, "the Screen shows no inputs when the phones are connected");
    // the controller of the player on turn shows the options
    await Promise.race([p1.locator(PAD_OPT).first().waitFor(), p2.locator(PAD_OPT).first().waitFor()]);
    const active = (await p1.locator(PAD_OPT).count()) ? p1 : p2;
    const idle = active === p1 ? p2 : p1;
    check((await idle.locator(PAD_OPT).count()) === 0, "only the player on turn can answer from the phone");
    await active.waitForTimeout(900);
    await active.screenshot({ path: "test-results/pad-turn.png" });
    const hasCorrect = await active.evaluate(() => document.body.innerHTML.includes("option right"));
    check((await active.locator(PAD_OPT).count()) === 4, "the four answers sit in the thumb area of the controller");
    const box = await active.locator(PAD_OPT).last().boundingBox();
    check(!!box && box.y + box.height <= 780 + 1 && box.height >= 56, `... fully visible without scrolling, tall enough to tap (${Math.round(box?.height ?? 0)} px)`);
    check(!hasCorrect, "the controller receives no solution before answering");
    await active.locator(PAD_OPT).first().click();
    await screen.locator(".option.right").waitFor();
    await screen.screenshot({ path: "test-results/room-screen-reveal.png" });
    check(true, "an answer given on the phone is judged and revealed on the Screen");
    const questionFiles = [...p1.dataRequests, ...p2.dataRequests].filter((u) => u.includes("/data/games/"));
    check(questionFiles.length === 0, "controllers download no question data (only the names index)");
    // go on to the buzzer game to check the buzz path: finish Tiro Secco (3 more questions) and La Maglia
    for (let n = 0; n < 60; n++) {
      if (await screen.locator(".hud-game", { hasText: "IL MERCATO" }).count()) break; // the intro of the buzzer game
      for (const ph of [p1, p2]) {
        if (await ph.locator(".btn.next").count()) await ph.locator(".btn.next").first().click().catch(() => undefined);
        else if (await ph.locator(PAD_OPT).count()) await ph.locator(PAD_OPT).first().click().catch(() => undefined);
        else if (await ph.locator(".numpad").count()) {
          await ph.getByRole("button", { name: "7", exact: true }).click().catch(() => undefined);
          await ph.getByRole("button", { name: "OK", exact: true }).click().catch(() => undefined);
        }
      }
      await screen.waitForTimeout(250);
    }
    await screen.waitForTimeout(600);
    for (const ph of [p1, p2]) if (await ph.getByText(/^VIA! ▶/).count()) await ph.getByText(/^VIA! ▶/).click();
    await p2.locator(".buzz3d:not(:disabled)").waitFor({ timeout: 15000 }).catch(async (e) => {
      await screen.screenshot({ path: "test-results/debug-screen.png" });
      await p1.screenshot({ path: "test-results/debug-p1.png" });
      await p2.screenshot({ path: "test-results/debug-p2.png" });
      throw e;
    });
    await screen.waitForTimeout(2600); // "PRONTI…" is over: the first clue is out
    await p2.screenshot({ path: "test-results/pad-buzzer.png" });
    await p2.locator(".buzz3d").dispatchEvent("pointerdown");
    check(await p2.locator(".buzz3d.down").count() === 1, "the 3D button sinks while it is pressed");
    const capZ = await p2.locator(".buzz3d .b3-cap").evaluate((e) => getComputedStyle(e).transform);
    check(capZ !== "none", `the top of the 3D button moves along Z (${capZ.slice(0, 40)}…)`);
    check((await p2.evaluate(() => window.__vib)).includes("50"), "pressing the buzzer vibrates once (50 ms)");
    await p1.waitForFunction(() => window.__vib.includes("30,50,30"), null, { timeout: 5000 });
    check(true, "the phone that was beaten to the buzzer vibrates twice (30, 50, 30)");
    await screen.getByText("RISPONDE!").waitFor();
    await p2.locator(".vk-field").waitFor();
    // the controller writes with the game's keyboard: the field is not an <input> (iPhone scrolled the page to a focused
    // field and left it shifted, with the taps a row off), so the system keyboard never opens
    const field = p2.locator(".vk-field");
    check((await field.evaluate((e) => e.tagName)) !== "INPUT" && (await p2.locator(".phone-shell input").count()) === 0, "with the 8-bit keyboard the answer field is not an input: the system keyboard never opens");
    await openVK(p2);
    await p2.locator(".vk-layer.dock .vk-key").first().waitFor();
    await typeVK(p2, "Lewandowsky");
    check((await field.innerText()) === "Lewandowsky", `the keys of the in-game keyboard write in the field (${await field.innerText()})`);
    // the spelling helper works on the phones too, without revealing anything
    await p2.locator(".suggest button").first().waitFor({ timeout: 15000 });
    check((await p2.locator(".suggest button").allInnerTexts()).some((t) => /Lewandowski/.test(t)), "the controller shows spelling suggestions");
    const kb = await boxOf(p2.locator(".vk"));
    const sg = await boxOf(p2.locator(".suggest button").first());
    check(sg.y + sg.height <= kb.y + 1 && sg.y >= 0, `the suggestions sit above the keys, in sight (${Math.round(sg.y + sg.height)} <= ${Math.round(kb.y)})`);
    // a tap on a suggestion writes the name, it does not send it
    await p2.locator(".suggest button").first().tap();
    check(/Lewandowski/.test(await field.innerText()) && (await p2.locator(".suggest button.on").count()) === 1, "a tap on a suggestion fills the field and marks it, without sending");
    // the page never scrolls under the phone (iPhone left it shifted up, with the taps a row off)
    check((await p2.evaluate(() => window.scrollY)) === 0 && (await p2.evaluate(() => document.documentElement.classList.contains("doc-locked"))), "the controller page is locked: the document never scrolls");
    const shell = await boxOf(p2.locator(".phone-shell"));
    const base = await boxOf(p2.locator(".vk-base"));
    check(Math.abs(shell.y + shell.height - base.y) <= 2, "the controller page ends where the keyboard (with its suggestions strip) begins");
    check(kb.y + kb.height <= 780 + 1 && (await boxOf(p2.locator('.vk-key[data-key="Q"]'))).height >= 38, "the keyboard fits the phone and its keys are big enough");
    await p2.locator(".suggest button", { hasText: "Robert Lewandowski" }).tap();
    check((await field.innerText()) === "Robert Lewandowski", "a suggestion can be tapped while the keyboard is open");
    await screen.screenshot({ path: "test-results/room-buzz.png" });
    await p2.screenshot({ path: "test-results/pad-answer.png" });
    check(true, "the buzzer pressed on a phone reaches the Screen");
    await screen.context().close();
    await p1.context().close();
    await p2.context().close();
  }

  // ---------------- a match at a distance (v23, SPEC §12.13): every player on their own device, no Screen
  {
    const host = await open();
    await host.goto(ROOM);
    await host.getByText("PREMI START").click();
    await startMode(host, "online");
    await host.getByText("IN LINEA").waitFor({ timeout: 15000 });
    const code = (await host.locator(".code").first().textContent()).trim();
    const link = await host.locator("[data-link]").getAttribute("data-link");
    check(link.includes(`#/join/${code}`) && link.includes("r=pad"), `the host gets a link to send (${code})`);
    await host.locator(".pad-team.s0").click();
    await host.locator(".pad-team.s0.on").waitFor({ timeout: 10000 });
    const guest = await open(PHONE);
    await guest.goto(`${BASE}/?relay=${encodeURIComponent(RELAY)}#/join/${code}?r=pad`);
    await guest.getByText("COLLEGATO", { exact: true }).waitFor();
    await guest.locator(".pad-team.s1").tap();
    await guest.locator(".pad-team.s1.on").waitFor({ timeout: 10000 });
    await host.getByText(/INIZIA LA SFIDA ▶ 1 CONTRO 1/).waitFor({ timeout: 10000 });
    check(true, "host on cyan, the other device on magenta: the match can start, 1 against 1");
    // a third device joins the magenta side: 1 against 2
    const mate = await open(PHONE);
    await mate.goto(`${BASE}/?relay=${encodeURIComponent(RELAY)}#/join/${code}?r=pad`);
    await mate.getByText("COLLEGATO", { exact: true }).waitFor();
    await mate.locator(".pad-team.s1").tap();
    await host.getByText(/INIZIA LA SFIDA ▶ 1 CONTRO 2/).waitFor({ timeout: 10000 });
    check(true, "a third device on the same side: 1 against 2");
    // v23: the side picks its colours (the main colour of the other side is taken) and, being two, a team name
    check(await guest.locator('.side-style .kit[aria-label^="CIANO"]').first().isDisabled(), "the main colour of the other side cannot be taken");
    await guest.locator('.side-style .kit[aria-label^="VERDE"]').first().tap();
    await mate.locator(".side-style .team-name").fill("I Falchi");
    await host.locator(".lobby-team.s1 h3", { hasText: "I FALCHI" }).waitFor({ timeout: 10000 });
    check(true, "colours and team name chosen on the phones reach the device that hosts the match");
    await host.getByText(/INIZIA LA SFIDA ▶/).click();
    // both devices show the whole board (the draw), and move on together
    await host.locator(".draw-grid").waitFor({ timeout: 20000 });
    await guest.locator(".draw-grid").waitFor({ timeout: 20000 });
    check((await guest.locator(".hud").count()) === 1 && (await mate.locator(".hud").count()) === 1, "every device shows the whole match, score bar included");
    const p2Color = await host.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue("--p2").trim());
    check(p2Color === "#5ee06a" && /I FALCHI/.test(await host.locator(".hud-player.p2 .hud-name").innerText()), `the match wears the chosen colours and name (${p2Color})`);
    await host.getByText("SI PARTE ▶").click({ timeout: 15000 });
    await host.locator('.btn.next.voted').waitFor({ timeout: 5000 });
    check((await host.locator(".draw-grid").count()) === 1, "one device alone does not move the match on: it waits for the other");
    await guest.getByText(/SI PARTE ▶/).tap();
    await host.getByText(/VIA! ▶/).click({ timeout: 15000 });
    await mate.getByText(/VIA! ▶/).tap({ timeout: 15000 });
    await host.locator(".option").first().waitFor({ timeout: 15000 });
    await guest.locator(".option").first().waitFor({ timeout: 15000 });
    check((await host.locator(".option.right").count()) === 0 && (await guest.locator(".option.right").count()) === 0, "no right answer is shown on any device before the reveal");
    check(guest.dataRequests.filter((u) => u.includes("/data/games/")).length === 0, "the guest device downloads no question pack (invariant 12)");
    // the device on turn answers, the other one can only look
    const hostTurn = (await host.locator(".hud-player.p1.turn").count()) === 1;
    const [onTurn, waiting] = hostTurn ? [host, guest] : [mate, host];
    check(/TOCCA A TE/.test(await onTurn.locator(".hud-player.turn .hud-tag").innerText()) && !/TOCCA A TE/.test(await waiting.locator(".hud-player.turn .hud-tag").innerText()), "«tocca a te» only on the devices of the side on turn");
    check((await waiting.locator(".option:not([disabled])").count()) === 0, "the device not on turn cannot answer");
    await onTurn.locator(".option").first().click();
    await waiting.locator(".option.right").waitFor({ timeout: 10000 });
    check(true, "an answer given on one device is shown on the other one");
    await host.waitForTimeout(900); // the board rescales smoothly after the reveal
    await host.screenshot({ path: "test-results/online-host.png" });
    await guest.screenshot({ path: "test-results/online-guest.png" });
    // any player may end the match for everybody, after a confirmation: back to the lobby
    await guest.locator(".exit-btn").tap();
    await guest.locator(".modal .btn.ko").tap();
    await host.getByText(/INIZIA LA SFIDA ▶/).waitFor({ timeout: 10000 });
    check(true, "ending the match on one device brings everybody back to the lobby");
    check(errors.length === 0, `no page errors in a match at a distance (${errors.join(" | ")})`);
    await host.context().close();
    await guest.context().close();
    await mate.context().close();
  }

  // ---------------- what's new and «AGGIORNA» (v21, SPEC §12.7, §14.5)
  {
    const n = await open({ viewport: { width: 393, height: 852 }, hasTouch: true, isMobile: true }, { news: true });
    await n.goto(BASE);
    await n.getByText("PREMI START").click();
    await n.locator(".news").waitFor({ timeout: 10000 });
    check((await n.locator(".news-item").count()) === 4, "the first visit of the new app shows what's new (account, avatar, teams, trophies)");
    await n.screenshot({ path: "test-results/news.png" });
    await n.locator(".news-cta .h-bigplay").click();
    await n.getByRole("tab", { name: "CREA ACCOUNT" }).waitFor({ timeout: 10000 });
    check(true, "... and its main button opens the account page");
    await n.goBack();
    await n.locator(".h-root").waitFor();
    await n.reload();
    await n.getByText("PREMI START").click();
    await n.locator(".h-root").waitFor();
    await n.waitForTimeout(800);
    check((await n.locator(".news").count()) === 0, "... only once: it does not come back");
    check((await n.locator(".update-bar").count()) === 0, "the same version online: no update button");
    // a newer build online: the button appears, and pressing it reloads the app
    await n.route("**/version.json*", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify({ build: "a-newer-build" }) }));
    await n.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
    await n.locator(".update-bar").waitFor({ timeout: 10000 });
    check(true, "a newer version online shows «NUOVA VERSIONE · AGGIORNA»");
    await n.screenshot({ path: "test-results/update.png" });
    await n.evaluate(() => (window.__beforeUpdate = true));
    await n.locator(".update-go").click();
    await n.waitForFunction(() => !window.__beforeUpdate, null, { timeout: 25000 });
    check(true, "... and AGGIORNA reloads the app on the new version");
    await n.context().close();
  }

  // ---------------- 2 contro 2 (v21, SPEC §3.10): four phones choose their teams in the lobby
  {
    const screen = await open();
    await screen.goto(`${BASE}/?relay=${encodeURIComponent(RELAY)}&games=mercato,tiro_secco,maglia,decina,formazione`);
    await screen.getByText("PREMI START").click();
    await startMode(screen, "room");
    await screen.getByText("IN LINEA").waitFor();
    const code = (await screen.locator(".code").first().textContent()).trim();
    const phones = [];
    for (const [k, n] of ["Anna", "Bea", "Carlo", "Dino"].entries()) {
      const ph = await open(PHONE);
      await ph.goto(`${BASE}/?relay=${encodeURIComponent(RELAY)}#/join/${code}?r=pad`);
      await ph.locator(".pad-team").first().waitFor({ timeout: 15000 });
      await ph.locator(".pad-me input").fill(n);
      await ph.locator(`.pad-team.s${k < 2 ? 0 : 1}`).click();
      await ph.locator(`.pad-team.s${k < 2 ? 0 : 1}.on`).waitFor({ timeout: 10000 });
      phones.push(ph);
    }
    await screen.locator(".lobby-slot.in").nth(3).waitFor({ timeout: 10000 });
    check((await screen.locator(".lobby-slot.in .ava").count()) === 4, "2v2: four phones in the lobby, each with its avatar");
    const lobbyText = await screen.locator(".lobby-teams").innerText();
    check(["ANNA", "BEA", "CARLO", "DINO"].every((n) => lobbyText.includes(n)), "the names typed on the phones appear on the Screen");
    const fifth = await open(PHONE);
    await fifth.goto(`${BASE}/?relay=${encodeURIComponent(RELAY)}#/join/${code}?r=pad`);
    await fifth.locator(".pad-team").first().waitFor({ timeout: 15000 });
    await fifth.waitForTimeout(800);
    check((await fifth.locator(".pad-team:disabled").count()) === 2, "a fifth phone finds both teams full (at most two per side)");
    await fifth.context().close();
    await screen.screenshot({ path: "test-results/room-lobby-2v2.png", fullPage: true });
    await screen.getByText(/INIZIA LA PARTITA ▶ 2 CONTRO 2/).click();
    await screen.locator(".hud-player.p1 .ava").nth(1).waitFor({ timeout: 15000 });
    check((await screen.locator(".hud-player.p1 .ava").count()) === 2 && (await screen.locator(".hud-player.p2 .ava").count()) === 2, "the scoreboard shows the two avatars of each team");
    // one press per team moves the game on (the votes are per side)
    for (const label of ["SI PARTE ▶", "VIA! ▶"]) {
      await phones[0].getByText(label).click({ timeout: 15000 });
      await phones[2].getByText(label).click({ timeout: 15000 });
    }
    await phones[1].locator(".buzz3d:not(:disabled)").waitFor({ timeout: 15000 });
    await screen.waitForTimeout(2600);
    await phones[1].locator(".buzz3d").dispatchEvent("pointerdown");
    await phones[1].locator(".vk-field").waitFor({ timeout: 10000 });
    await phones[0].waitForTimeout(600);
    check((await phones[0].locator(".vk-field").count()) === 0, "in a team only the teammate who buzzed gets the answer box");
    await screen.screenshot({ path: "test-results/room-2v2-buzz.png" });
    for (const ph of phones) check((ph.dataRequests ?? []).filter((u) => u.includes("/data/games/")).length === 0, "a team phone downloads no question data");
    await screen.context().close();
    for (const ph of phones) await ph.context().close();
  }

  // ---------------- room with a host: Screen + Regia
  {
    const { screen, code } = await lobby();
    // v21: the Regia joins only with its own QR, which carries its key; the bare code is not enough
    const sneaky = await open(PHONE);
    await sneaky.goto(`${BASE}/?relay=${encodeURIComponent(RELAY)}#/join/${code}?r=host`);
    await sneaky.waitForTimeout(2500);
    await screen.locator(".mode-pick button", { hasText: "CON CONDUTTORE" }).click();
    check((await screen.locator('.qr-card.joined[data-role="host"]').count()) === 0, "a phone with the room code but without the Regia's key is not accepted as Regia");
    await sneaky.context().close();
    const link = await screen.locator('.qr-card[data-role="host"]').getAttribute("data-link");
    check(/[?&]k=[0-9a-z]{8,}/.test(link ?? ""), "the Regia's QR carries its own key");
    const host = await join(code, "host", link);
    await screen.locator('.qr-card.joined[data-role="host"]').waitFor();
    await screen.getByText("INIZIA LA PARTITA ▶").click();
    await host.getByText("INIZIA ▶").click({ timeout: 15000 });
    await host.getByText("VIA AL GIOCO ▶").click();
    await host.locator(".solution-box").waitFor();
    const answerLine = (await host.locator(".solution-box").innerText()).split("\n").find((l) => l.startsWith("Risposta:")) ?? "";
    await host.screenshot({ path: "test-results/host.png", fullPage: true });
    check(/^Risposta: [ABCD]\) /.test(answerLine), "the Regia sees the solution");
    await screen.locator(".option").first().waitFor();
    check((await screen.locator(".option.right").count()) === 0, "the Screen does not show the answer before the reveal");
    check((await screen.locator(".btn.next").count()) === 0, "with a Regia connected only the host moves the game on");
    check(host.dataRequests.length === 0, "the Regia downloads no data at all");
    const end = await boxOf(host.locator(".phone-end"));
    check(end.width >= 48 && end.height >= 48, `the end button of the Regia is a 48 px target (${Math.round(end.width)}×${Math.round(end.height)})`);
    // timer controls: pause / play, +10 s, -10 s reach the Screen at once
    await host.locator(".timerpad").waitFor();
    const secs = async () => Number((await screen.locator(".timer-num").first().innerText()).replace(/\D/g, "") || "0");
    await host.getByText("II PAUSA").click();
    await screen.locator(".timer.paused").waitFor({ timeout: 5000 });
    const frozen = await screen.locator(".timer-pause").innerText();
    await screen.waitForTimeout(1500);
    check((await screen.locator(".timer-pause").innerText()) === frozen, `the Screen countdown stays frozen while paused (${frozen})`);
    check(await host.getByText("PLAY ▶").isVisible(), "the Regia offers PLAY while paused");
    await host.getByText("PLAY ▶").click();
    await screen.locator(".timer.paused").waitFor({ state: "detached", timeout: 5000 });
    const before = await secs();
    await host.getByText("+10 s").click();
    await screen.waitForFunction((b) => Number(document.querySelector(".timer-num")?.textContent) >= b + 8, before, { timeout: 5000 });
    check(true, "+10 s on the Regia adds ten seconds on the Screen");
    await host.getByText("−10 s").click();
    await screen.waitForFunction((b) => Number(document.querySelector(".timer-num")?.textContent) <= b + 1, before, { timeout: 5000 });
    check(true, "-10 s on the Regia removes ten seconds on the Screen");
    await host.locator(".btn.ok").first().click();
    await screen.locator(".option.right").waitFor();
    await screen.getByText("ESATTO!").waitFor();
    check(true, "the verdict given by the Regia reaches the Screen");
    await screen.locator(".pop-plus.up").first().waitFor({ timeout: 3000 });
    check((await screen.locator(".pop-plus.up").first().innerText()).includes("+2"), "a right answer makes a green +2 rise on the Screen");
    await screen.context().close();
    await host.context().close();
  }
  // ---------------- Sfida Rapida in a room: Screen + two controllers, a buzzer game, 3 rounds each
  {
    const { screen, code } = await lobby();
    const p1 = await join(code, "p1");
    const p2 = await join(code, "p2");
    await screen.locator('.qr-card.joined[data-role="p2"]').waitFor();
    await screen.getByRole("button", { name: "SFIDA RAPIDA" }).click();
    check(await screen.getByRole("button", { name: "SCEGLI IL GIOCO" }).isDisabled(), "the lobby asks for a game before starting a sfida rapida");
    await screen.locator(".game-pick button", { hasText: "IL MERCATO" }).click();
    await nameOn(screen, p1, "Anna");
    await nameOn(screen, p2, "Bruno");
    await screen.evaluate(() => localStorage.setItem("trivela.timer", "off")); // set on the home screen of the Screen
    await screen.getByText("INIZIA LA PARTITA ▶").click();
    await p1.getByText("SI PARTE ▶").click({ timeout: 15000 });
    await p2.getByText(/SI PARTE ▶/).click();
    await p1.getByText("VIA! ▶").click({ timeout: 15000 });
    await p2.getByText(/VIA! ▶/).click();
    await screen.getByText(/TRASFERIMENTO 1\/6/).waitFor({ timeout: 15000 });
    check(true, "sfida rapida in a room: six transfers, three rounds each");
    // timer off: PROSSIMO INDIZIO needs both phones
    await p1.getByText("PROSSIMO INDIZIO ▶").waitFor({ timeout: 8000 });
    check((await screen.locator(".clue.shown").count()) === 1, "timer off in a room: one clue, and nothing comes out by itself");
    await p1.getByText("PROSSIMO INDIZIO ▶").click();
    await p1.getByText("1/2 · IN ATTESA DELL'AVVERSARIO…").waitFor({ timeout: 5000 });
    await screen.locator(".vote-badge.live").waitFor({ timeout: 5000 });
    await screen.waitForTimeout(800);
    check((await screen.locator(".clue.shown").count()) === 1, "one phone asking for the next clue is not enough");
    check((await screen.locator(".vote-badge.live").innerText()).includes("PROSSIMO INDIZIO") && (await screen.locator(".vote-badge .vote-who.on").count()) === 1, "the Screen shows who asked for the next clue");
    await screen.screenshot({ path: "test-results/room-vote-clue.png" });
    await p2.getByText(/PROSSIMO INDIZIO ▶/).click();
    await screen.waitForFunction(() => document.querySelectorAll(".clue.shown").length === 2, null, { timeout: 5000 });
    check(true, "when the second phone asks too, the next clue comes out");
    check((await p1.getByText("PROSSIMO INDIZIO ▶").count()) === 1, "after the clue the buttons are free again");
    await screen.context().close();
    await p1.context().close();
    await p2.context().close();
  }
  // ---------------- Testa a Testa in a room: played from the controller, no value reaches Screen or phones before its turn
  {
    const { screen, code } = await lobby();
    const p1 = await join(code, "p1");
    const p2 = await join(code, "p2");
    await screen.locator('.qr-card.joined[data-role="p2"]').waitFor();
    await screen.getByRole("button", { name: "SFIDA RAPIDA" }).click();
    await screen.locator(".game-pick button", { hasText: "TESTA A TESTA" }).click();
    await nameOn(screen, p1, "Anna");
    await nameOn(screen, p2, "Bruno");
    await screen.getByText("INIZIA LA PARTITA ▶").click();
    await p1.getByText("SI PARTE ▶").click({ timeout: 15000 });
    await p2.getByText(/SI PARTE ▶/).click();
    await p1.getByText("VIA! ▶").click({ timeout: 15000 });
    await p2.getByText(/VIA! ▶/).click();
    await screen.locator(".tt-card.challenger").waitFor({ timeout: 15000 });
    await Promise.race([p1.locator(".duel-more").waitFor(), p2.locator(".duel-more").waitFor()]);
    const active = (await p1.locator(".duel-more").count()) ? p1 : p2;
    const idle = active === p1 ? p2 : p1;
    check((await idle.locator(".duel-more").count()) === 0, "Testa a Testa: only the player on turn gets PIÙ / MENO");
    const more = await boxOf(active.locator(".duel-more"));
    check(more.height >= 48, `PIÙ / MENO are big enough to tap (${Math.round(more.height)} px)`);
    check((await screen.locator(".tt-card.challenger .tt-value").innerText()).includes("???"), "the Screen shows ??? for the challenger's value");
    const before = (await screen.content()) + (await p1.content()) + (await p2.content());
    await active.screenshot({ path: "test-results/pad-testa.png" });
    // the duel: MORE every time, from whichever phone is on turn, until somebody is wrong or the chain ends
    let passed = false;
    for (let n = 0; n < 12 && !(await screen.locator(".tt-ladder").count()); n++) {
      const who = (await p1.locator(".duel-more").count()) ? p1 : (await p2.locator(".duel-more").count()) ? p2 : null;
      if (who) {
        if (n > 0 && who !== active) passed = true;
        await who.locator(".duel-more").click();
      }
      await screen.waitForTimeout(2300);
    }
    await screen.locator(".tt-ladder").waitFor({ timeout: 8000 });
    const labels = await screen.locator(".tt-ladder span").allInnerTexts();
    const shown = labels[0].split(" ").slice(-2).join(" ");
    const hidden = labels.slice(1).map((l) => l.split(" ").slice(-2).join(" ")).filter((l) => l !== shown);
    const leaked = hidden.filter((l) => before.includes(`>${l}<`));
    check(labels.length === 9 && leaked.length === 0, `Screen and phones got no value before it was compared (${leaked.join(", ") || "none"})`);
    const banner = await screen.locator(".tt-banner").innerText();
    check(/VINCE IL DUELLO \+3|CATENA COMPLETA/.test(banner), `the duel ends with a winner (+3) or a full chain (${banner})`);
    check(passed || /VINCE/.test(banner), "after a right guess the chain passes to the other phone");
    await screen.screenshot({ path: "test-results/room-testa-reveal.png" });
    await screen.context().close();
    await p1.context().close();
    await p2.context().close();
  }
  // ---------------- Le Bandiere in a room, timer OFF: the 5 seconds still run, Screen and phones stay in step
  {
    const { screen, code } = await lobby();
    const p1 = await join(code, "p1");
    const p2 = await join(code, "p2");
    await screen.locator('.qr-card.joined[data-role="p2"]').waitFor();
    await screen.getByRole("button", { name: "SFIDA RAPIDA" }).click();
    await screen.locator(".game-pick button", { hasText: "LE BANDIERE" }).click();
    await nameOn(screen, p1, "Anna");
    await nameOn(screen, p2, "Bruno");
    await screen.evaluate(() => localStorage.setItem("trivela.timer", "off"));
    await screen.getByText("INIZIA LA PARTITA ▶").click();
    await p1.getByText("SI PARTE ▶").click({ timeout: 15000 });
    await p2.getByText(/SI PARTE ▶/).click();
    await p1.getByText("VIA! ▶").click({ timeout: 15000 });
    await p2.getByText(/VIA! ▶/).click();
    await screen.locator(".flags-pitch.memo img.flag").first().waitFor({ timeout: 15000 });
    const t0 = Date.now();
    check((await screen.locator(".flags-pitch img.flag").count()) === 11, "Le Bandiere: eleven flags on the Screen's pitch");
    check((await screen.locator(".flags-pitch .pl-name").count()) === 0 && (await screen.locator(".option").count()) === 0, "... no names and no options during the 5 seconds");
    check((await p1.locator(PAD_OPT).count()) + (await p2.locator(PAD_OPT).count()) === 0, "... and nothing to press on the phones");
    await screen.screenshot({ path: "test-results/room-bandiere-memo.png" });
    await Promise.race([p1.locator(PAD_OPT).first().waitFor({ timeout: 9000 }), p2.locator(PAD_OPT).first().waitFor({ timeout: 9000 })]);
    const memo = (Date.now() - t0) / 1000;
    check(memo > 3.5 && memo < 7.5, `with the timer OFF the flags still go after 5 seconds (${memo.toFixed(1)} s)`);
    check((await screen.locator(".flags-pitch img.flag").count()) === 0 && (await screen.locator(".flags-pitch .flag-q").count()) === 11, "then the flags are hidden on the Screen");
    const active = (await p1.locator(PAD_OPT).count()) ? p1 : p2;
    check((await active.locator(PAD_OPT).count()) === 4, "the player on turn picks the team among four on the phone");
    await active.locator(PAD_OPT).first().click();
    await screen.locator(".flags-pitch .pl-name").first().waitFor({ timeout: 8000 });
    check((await screen.locator(".flags-pitch img.flag").count()) === 11 && (await screen.locator(".flags-pitch .pl-name").count()) === 11, "at the reveal flags and names come back on the Screen");
    const flagFiles = [...p1.dataRequests, ...p2.dataRequests].filter((u) => u.includes("/data/games/"));
    check(flagFiles.length === 0, "the phones download no question pack for Le Bandiere");
    await screen.context().close();
    await p1.context().close();
    await p2.context().close();
  }
  // ---------------- Indovina lo Stemma in a room: the transformed crest on the Screen, four clubs on the phone
  {
    const { screen, code } = await lobby();
    const p1 = await join(code, "p1");
    const p2 = await join(code, "p2");
    await screen.locator('.qr-card.joined[data-role="p2"]').waitFor();
    await screen.getByRole("button", { name: "SFIDA RAPIDA" }).click();
    await screen.locator(".game-pick button", { hasText: "INDOVINA LO STEMMA" }).click();
    await nameOn(screen, p1, "Anna");
    await nameOn(screen, p2, "Bruno");
    await screen.getByText("INIZIA LA PARTITA ▶").click();
    await p1.getByText("SI PARTE ▶").click({ timeout: 15000 });
    await p2.getByText(/SI PARTE ▶/).click();
    await p1.getByText("VIA! ▶").click({ timeout: 15000 });
    await p2.getByText(/VIA! ▶/).click();
    await screen.locator(".crest-board").waitFor({ timeout: 15000 });
    await screen.waitForTimeout(600);
    const shownBefore = await screen.locator(".crest-img:not(.original)").count();
    check(shownBefore === 1 && (await screen.locator(".crest-img.original").count()) === 0, "Indovina lo Stemma: the transformed crest on the Screen, never the original before the answer");
    check(screen.assetRequests.length <= 1, `... and the Screen has fetched only that picture (${screen.assetRequests.length})`);
    await Promise.race([p1.locator(PAD_OPT).first().waitFor({ timeout: 9000 }), p2.locator(PAD_OPT).first().waitFor({ timeout: 9000 })]);
    const active = (await p1.locator(PAD_OPT).count()) ? p1 : p2;
    check((await active.locator(PAD_OPT).count()) === 4, "the player on turn picks the club among four on the phone");
    await active.locator(PAD_OPT).first().click();
    await screen.locator(".crest-img.original").waitFor({ timeout: 8000 });
    check(/Wikimedia Commons|football-logos/.test(await screen.locator(".crest-credit").innerText()), "at the reveal the real crest comes with the credit of its file");
    // the phones may fetch the names index (the speller), never a pack, a crest or a photo
    const phoneFiles = [...p1.dataRequests, ...p2.dataRequests].filter((u) => /\/data\/games\/|assets-manifest/.test(u)).concat(p1.assetRequests, p2.assetRequests);
    check(phoneFiles.length === 0, `the phones download no pack, crest or photo (${phoneFiles.join(", ") || "none"})`);
    await screen.screenshot({ path: "test-results/room-stemma-reveal.png" });
    await screen.context().close();
    await p1.context().close();
    await p2.context().close();
  }
  // ---------------- Indovina la Figurina in a room: the photo in big pixels, sharper at each clue; the card only at the end
  {
    const { screen, code } = await lobby();
    const p1 = await join(code, "p1");
    const p2 = await join(code, "p2");
    await screen.locator('.qr-card.joined[data-role="p2"]').waitFor();
    await screen.getByRole("button", { name: "SFIDA RAPIDA" }).click();
    await screen.locator(".game-pick button", { hasText: "INDOVINA LA FIGURINA" }).click();
    await nameOn(screen, p1, "Anna");
    await nameOn(screen, p2, "Bruno");
    await screen.evaluate(() => localStorage.setItem("trivela.timer", "off"));
    await screen.getByText("INIZIA LA PARTITA ▶").click();
    await p1.getByText("SI PARTE ▶").click({ timeout: 15000 });
    await p2.getByText(/SI PARTE ▶/).click();
    await p1.getByText("VIA! ▶").click({ timeout: 15000 });
    await p2.getByText(/VIA! ▶/).click();
    await screen.locator(".fig-photo img").waitFor({ timeout: 15000 });
    await screen.waitForTimeout(600);
    const size = async () => screen.locator(".fig-photo img").evaluate((i) => [i.naturalWidth, i.naturalHeight].join("x"));
    check((await size()) === "12x16" && (await screen.locator(".fig-line.shown").count()) === 1, `Indovina la Figurina: first clue, the photo in 12x16 pixels (${await size()})`);
    check((await screen.locator(".pcard").count()) === 0 && (await screen.locator(".fig-name").innerText()).includes("?"), "... no card and no name on the Screen before the answer");
    check(screen.assetRequests.length === 1, `... and the Screen has fetched only that frame (${screen.assetRequests.length})`);
    await p1.getByText("PROSSIMO INDIZIO ▶").click({ timeout: 8000 });
    await p2.getByText(/PROSSIMO INDIZIO ▶/).click();
    await screen.waitForFunction(() => document.querySelectorAll(".fig-line.shown").length === 2, null, { timeout: 5000 });
    await screen.waitForTimeout(400);
    check((await size()) === "15x20" && (await screen.locator(".fig-line .pc-flag").count()) === 1, `the next clue sharpens the photo (${await size()}) and brings the flag`);
    await p2.locator(".buzz3d:not(:disabled)").waitFor({ timeout: 8000 });
    await p2.locator(".buzz3d").dispatchEvent("pointerdown");
    await p2.getByText("NON LO SO").click({ timeout: 8000 });
    await p1.locator(".buzz3d:not(:disabled)").waitFor({ timeout: 8000 });
    await p1.locator(".buzz3d").dispatchEvent("pointerdown");
    await p1.getByText("NON LO SO").click({ timeout: 8000 });
    await screen.locator(".pcard").waitFor({ timeout: 8000 });
    check((await screen.locator(".pcard .pc-name").innerText()).length > 3 && /Wikimedia Commons/.test(await screen.locator(".pcard .pc-credit").innerText()), "at the reveal the whole card: name, real photo and its credit");
    const phoneFiles = [...p1.dataRequests, ...p2.dataRequests].filter((u) => /\/data\/games\/|assets-manifest/.test(u)).concat(p1.assetRequests, p2.assetRequests);
    check(phoneFiles.length === 0, `the phones download no pack and no photo (${phoneFiles.join(", ") || "none"})`);
    await screen.screenshot({ path: "test-results/room-figurina-reveal.png" });
    await screen.context().close();
    await p1.context().close();
    await p2.context().close();
  }
  // ---------------- Like a native app on the phone (SPEC §12.10): upright menus, system «back», the tournament
  {
    const ph = await open({ ...devices["iPhone 15"] });
    await ph.goto(`${BASE}/`);
    await ph.getByText("PREMI START").click();
    await ph.locator(".h-portrait .h-bigplay").waitFor();
    check(!(await ph.locator(".rotate-overlay").isVisible()) && (await ph.locator(".stage.portrait").count()) === 1, "held upright, the menu works in a column: no rotate notice outside the matches");
    await startMode(ph, "classic");
    await ph.locator(".page-cta .btn").waitFor();
    const cta = await boxOf(ph.locator(".page-cta .btn"));
    const vh = ph.viewportSize().height;
    check(cta.y + cta.height <= vh && cta.y > vh - 160, `the main action sits in a bar at the bottom, in reach of the thumb (${Math.round(cta.y)} of ${vh})`);
    await ph.goBack();
    await ph.locator(".h-portrait .h-bigplay").waitFor({ timeout: 5000 });
    check((await ph.locator(".h-root").count()) === 1, "the system back goes back to the menu, it does not leave the app");
    await startMode(ph, "tournament");
    for (const n of ["Anna", "Bruno", "Carla", "Dario"]) {
      await ph.getByPlaceholder(/Nome del giocatore/).fill(n);
      await ph.keyboard.press("Enter");
    }
    check((await ph.locator(".t-chip").count()) === 4, "tournament: players are added one by one, as chips");
    await ph.getByText(/CREA IL TORNEO/).click();
    await ph.locator(".hiscore").waitFor();
    check((await ph.locator(".hs-row:not(.hs-head)").count()) === 4 && (await ph.getByRole("tab").count()) === 3, "tournament hub: the HI-SCORE table and three tabs (table, fixtures, bracket)");
    await ph.getByRole("tab", { name: "CALENDARIO" }).click();
    check((await ph.locator(".t-match").count()) === 6, "the fixtures: everybody against everybody, 6 matches for 4 players");
    await ph.getByText("GIOCA LA SFIDA ▶").click();
    await ph.locator(".vs-badge").waitFor();
    check((await ph.locator(".vs-plate").count()) === 2, "before every match, the face-off screen");
    await ph.goBack();
    await ph.locator(".hiscore, .t-fixtures").first().waitFor({ timeout: 5000 });
    check(true, "the system back closes the face-off and goes back to the tournament");
    await ph.goBack();
    await ph.locator(".h-portrait .h-bigplay").waitFor({ timeout: 5000 });
    check(/IN CORSO/.test(await ph.locator('.h-wide .h-mode[data-mode="tournament"]').textContent()), "back on the menu, the tournament card says it is under way");
    await ph.context().close();
  }
  // ---------------- L'Incrocio (SPEC §4.18): a grid drawn from the universe, a corner, a name, the turn passes
  {
    const q = await open();
    const errs = [];
    q.on("pageerror", (e) => errs.push(e.message));
    await q.goto(`${BASE}/?games=incrocio,tiro_secco,maglia,decina,dischetto`);
    await q.getByText("PREMI START").click();
    await startMode(q, "classic");
    await q.getByPlaceholder("Nome").first().fill("Anna");
    await q.getByPlaceholder("Nome").nth(1).fill("Bruno");
    await q.getByText("GIOCA ▶").click();
    await q.getByText("SI PARTE ▶").click({ timeout: 15000 });
    await q.getByText("VIA! ▶").click({ timeout: 15000 });
    await q.locator(".inc-goal3d").waitFor({ timeout: 8000 });
    check((await q.locator(".inc-cell").count()) === 9 && (await q.locator(".inc-plaque").count()) === 6, "L'Incrocio: a 3×3 goal with three criteria on the crossbar and three by the post");
    const turn1 = await q.locator(".turnbar .who").innerText();
    await q.locator(".inc-cell").nth(4).click();
    check((await q.locator(".inc-cell.sel").count()) === 1, "the player on turn picks a corner of the goal");
    await q.locator(".arena input.input").first().fill("Tizio Qualunque");
    await q.getByText("INVIA", { exact: true }).click();
    await q.waitForTimeout(2200);
    check((await q.locator(".inc-cell.taken").count()) === 0 && (await q.locator(".turnbar .who").innerText()) !== turn1, "a wrong name takes no cell and the turn passes");
    check(errs.length === 0, `no page errors in L'Incrocio (${errs.join(" | ")})`);
    await q.context().close();
  }

  // ---------------- Classic match with games chosen by hand and drafted (SPEC §5.4)
  {
    const q = await open();
    await q.goto(`${BASE}/`);
    await q.getByText("PREMI START").click();
    await startMode(q, "classic");
    await q.getByPlaceholder("Nome").first().fill("Anna");
    await q.getByPlaceholder("Nome").nth(1).fill("Bruno");
    await q.getByRole("button", { name: "A SCELTA" }).click();
    const pick = (g) => q.locator(".game-pick.choose button", { hasText: g }).click();
    for (const g of ["LE BANDIERE", "LA MAGLIA", "INDOVINA LO STEMMA", "TIRO SECCO"]) await pick(g);
    check(await q.getByRole("button", { name: /SCEGLIETE I GIOCHI \(4\/5\)/ }).isDisabled(), "a classic match with chosen games waits for all five");
    await pick("LA DECINA");
    await q.getByText("GIOCA ▶").click();
    await q.getByText("SI PARTE ▶").waitFor({ timeout: 15000 });
    const manual = (await q.locator(".draw-card.open .n").count()) && (await q.locator(".draw-card.open").allInnerTexts()).map((t) => t.split("\n")[1]);
    check(JSON.stringify(manual) === JSON.stringify(["LE BANDIERE", "LA MAGLIA", "INDOVINA LO STEMMA", "TIRO SECCO", "LA DECINA"]), `games chosen by hand are played in the order they were picked (${manual})`);
    check((await q.locator(".coin-toss").count()) === 1, "... and the coin still says who starts");
    await q.goto(`${BASE}/`);
    await q.getByText("PREMI START").click();
    await startMode(q, "classic");
    await q.getByPlaceholder("Nome").first().fill("Anna");
    await q.getByPlaceholder("Nome").nth(1).fill("Bruno");
    await q.getByRole("button", { name: "DRAFT" }).click();
    const first = /SCEGLIE PER PRIMO\s+Anna/.test(await q.locator(".draft-banner").innerText()) ? "Anna" : "Bruno";
    const second = first === "Anna" ? "Bruno" : "Anna";
    const turns = [];
    for (const g of ["INDOVINA LA FIGURINA", "LA FORMAZIONE", "IL GIRAMONDO", "TESTA A TESTA", "L'ASTA"]) {
      turns.push((await q.locator(".draft-banner").innerText()).match(/SCEGLIE\s+(Anna|Bruno)\s+·/)[1]);
      await pick(g);
    }
    check(JSON.stringify(turns) === JSON.stringify([first, second, first, second, first]), `draft: the drawn player picks first, then one each (${turns.join(", ")})`);
    await q.getByText("GIOCA ▶").click();
    await q.getByText("SI PARTE ▶").waitFor({ timeout: 15000 });
    const start = await q.locator(".draft-start").innerText();
    check(new RegExp(`PRIMA SCELTA:\\s*${first}.*INIZIA\\s*${second}`).test(start.replace(/\n/g, " ")), `... and the other player starts the match (${start.replace(/\n/g, " ")})`);
    const by = await q.locator(".draw-card.open .picked-by").allInnerTexts();
    check(JSON.stringify(by) === JSON.stringify([first, second, first, second, first]), "the draw shows who chose each game");
    await q.screenshot({ path: "test-results/draft-draw.png" });
    await q.context().close();
  }
  {
    // the PWA never precaches crests, photos or question packs (SPEC §0.8)
    const sw = (await import("node:fs")).readFileSync(new URL("../apps/web/dist/sw.js", import.meta.url), "utf8");
    const precached = [...sw.matchAll(/url:"([^"]+)"/g)].map((m) => m[1]);
    const heavy = precached.filter((u) => /^(crests|photos|flags|data)\//.test(u));
    check(precached.length > 0 && heavy.length === 0, `crests, photos and question packs stay out of the precache (${precached.length} files precached)`);
  }
  {
    const v = await open();
    await v.goto(`${BASE}/?voxel`);
    await v.waitForTimeout(400);
    const shots = [];
    for (let k = 0; k < 2; k++) {
      shots.push(await v.locator(".voxel-trophy canvas").evaluate((c) => c.toDataURL()));
      await v.waitForTimeout(600);
    }
    check(shots[0] !== shots[1], "the voxel cup turns (two frames differ)");
    await v.context().close();
  }
  check(errors.length === 0, `no page errors in rooms (${errors.join(" | ")})`);
} catch (e) {
  failed = true;
  console.error(e);
} finally {
  await browser.close();
  try {
    process.kill(-server.pid, "SIGTERM");
  } catch {
    server.kill();
  }
  broker.close();
  http.closeAllConnections();
  http.close();
}
process.exit(failed ? 1 : 0);

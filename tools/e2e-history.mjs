// One match, one entry (v30, SPEC §0.15): a real room (Screen + two phones through a local MQTT relay), one phone with a
// test account of the local backend (`?backend=local`, never Firebase). The match is played to the end; the phone then
// reloads and comes back into the same room while the finished match is still on the Screen; then a second, different
// match is played. Usage: pnpm build && node tools/e2e-history.mjs
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const webRequire = createRequire(new URL("../apps/web/package.json", import.meta.url));
const { chromium } = require("playwright");
const Aedes = webRequire("aedes");
const { WebSocketServer, createWebSocketStream } = webRequire("ws");

const PORT = 8797;
const BASE = `http://localhost:${PORT}`;
const broker = new (Aedes.default ?? Aedes)();
const http = createServer();
new WebSocketServer({ server: http }).on("connection", (ws) => broker.handle(createWebSocketStream(ws)));
await new Promise((r) => http.listen(0, r));
const RELAY = encodeURIComponent(`ws://localhost:${http.address().port}`);
const server = spawn("pnpm", ["--filter", "@trivela/web", "exec", "vite", "preview", "--port", String(PORT), "--strictPort"], { stdio: "pipe", detached: true });
await new Promise((res, rej) => {
  server.stdout.on("data", (d) => String(d).includes("Local") && res());
  server.on("exit", (c) => rej(new Error(`preview exited ${c}`)));
  setTimeout(() => rej(new Error("preview timeout")), 30000);
});
const browser = await chromium.launch();
let failed = 0;
const check = (cond, msg) => {
  console.log(`${cond ? "ok" : "FAIL"}: ${msg}`);
  if (!cond) failed += 1;
};
const open = async (opts = {}) => {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, ...opts });
  // both ids of the what's-new card: the same script can run against a build of main to show the defect
  await ctx.addInitScript(() => {
    if (location.protocol.startsWith("http")) localStorage.setItem("trivela.news", location.search.includes("oldnews") ? "v21" : "v30");
  });
  const p = await ctx.newPage();
  p.on("pageerror", (e) => console.log("PAGE ERROR", e.message));
  return p;
};
const NEWS = process.env.OLD_NEWS ? "&oldnews=1" : "";
const PHONE = { viewport: { width: 390, height: 780 }, hasTouch: true, isMobile: true };
const USER = "storico_e2e";
/** The test account as the phone has it saved (local backend): history and statistics. */
const saved = (phone) =>
  phone.evaluate((u) => {
    const pr = JSON.parse(localStorage.getItem("trivela.accounts.v1") ?? "{}").users?.[u]?.profile;
    return pr ? { history: pr.history.length, ids: pr.history.map((h) => h.id ?? null), matches: pr.stats.matches, results: pr.stats.wins + pr.stats.draws + pr.stats.losses, right: pr.stats.right, wrong: pr.stats.wrong } : null;
  }, USER);
const until = async (phone, n) => {
  for (let k = 0; k < 40; k++) {
    const s = await saved(phone);
    if (s && s.history >= n) return s;
    await phone.waitForTimeout(250);
  }
  return saved(phone);
};
/** A whole Sfida Rapida of Tiro Secco in a new room: the two phones join, answer and press on to the final score. */
const playRoom = async (anna, bruno) => {
  const screen = await open();
  await screen.goto(`${BASE}/?relay=${RELAY}&games=tiro_secco,maglia,mercato,decina,formazione${NEWS}`);
  await screen.getByText("PREMI START").click();
  await screen.locator(".h-root").waitFor();
  const mode = screen.locator('.h-wide .h-mode[data-mode="room"]');
  if (!/\bon\b/.test((await mode.getAttribute("class")) ?? "")) await mode.click();
  await screen.locator('.h-wide .h-mode.on[data-mode="room"]').waitFor();
  await mode.click();
  await screen.getByText("IN LINEA").waitFor();
  const code = (await screen.locator(".code").first().textContent()).trim();
  const link = (role) => `${BASE}/?backend=local&relay=${RELAY}${NEWS}#/join/${code}?r=${role}`;
  await anna.goto(link("p1"));
  await anna.getByText("COLLEGATO", { exact: true }).waitFor();
  await bruno.goto(link("p2"));
  await bruno.getByText("COLLEGATO", { exact: true }).waitFor();
  await screen.locator('.qr-card.joined[data-role="p2"]').waitFor();
  await bruno.locator(".pad-me input").fill("Bruno");
  await screen.locator(".lobby-slot.in b", { hasText: "BRUNO" }).waitFor({ timeout: 10000 });
  await screen.locator(".lobby-slot.in b", { hasText: USER.toUpperCase() }).waitFor({ timeout: 10000 });
  await screen.getByRole("button", { name: "SFIDA RAPIDA" }).click();
  await screen.locator(".game-pick button", { hasText: "TIRO SECCO" }).click();
  await screen.getByText("INIZIA LA PARTITA ▶").click();
  for (let n = 0; n < 400; n++) {
    if (await screen.locator(".final-score, .mo-score").count()) break;
    for (const ph of [anna, bruno]) {
      if (await ph.locator(".btn.next:not(:disabled)").count()) await ph.locator(".btn.next").first().click({ timeout: 2000 }).catch(() => undefined);
      else if (await ph.locator(".phone-actions .btn:not(.next):not(:disabled)").count()) await ph.locator(".phone-actions .btn:not(.next)").first().click({ timeout: 2000 }).catch(() => undefined);
    }
    await screen.waitForTimeout(250);
  }
  const over = (await screen.locator(".final-score, .mo-score").count()) > 0;
  return { screen, link, over };
};

try {
  // the test account, created on the phone itself (local backend)
  const anna = await open(PHONE);
  await anna.goto(`${BASE}/?backend=local${NEWS}`);
  await anna.getByText("PREMI START").tap();
  await anna.locator(".h-me:visible").first().tap();
  await anna.getByRole("tab", { name: "CREA ACCOUNT" }).tap();
  await anna.locator('input[autocomplete="username"]').fill(USER);
  await anna.locator('input[type="password"]').fill("segreto1");
  await anna.locator(".page-cta .btn").tap();
  await anna.locator(".h-root").waitFor();
  const start = await saved(anna);
  check(!!start && start.history === 0 && start.matches === 0, "a test account of the local backend, with no match yet");
  const bruno = await open(PHONE);

  // ---- first match
  const first = await playRoom(anna, bruno);
  check(first.over, "a real room (Screen and two phones through the relay) plays a match to the final score");
  const one = await until(anna, 1);
  check(one.history === 1 && one.matches === 1 && one.results === 1, `the finished match is in the account once: 1 entry, 1 match counted (${JSON.stringify(one)})`);
  check(one.right + one.wrong > 0, "... with its answers in the statistics");

  // ---- the phone reloads and comes back into the same room, the finished match still on the Screen
  await anna.reload();
  await anna.getByText("COLLEGATO", { exact: true }).waitFor();
  await anna.getByText("PARTITA FINITA").waitFor({ timeout: 10000 });
  await anna.waitForTimeout(2500);
  const again = await saved(anna);
  check(again.history === 1 && again.matches === 1 && again.results === 1, `after a reload the match is not written again (${JSON.stringify(again)})`);
  check(again.right === one.right && again.wrong === one.wrong, "... and its answers are not counted twice");
  // once more through the invitation link, as a phone that opens it again
  await anna.goto("about:blank");
  await anna.goto(first.link("p1"));
  await anna.getByText("PARTITA FINITA").waitFor({ timeout: 10000 });
  await anna.waitForTimeout(2500);
  const third = await saved(anna);
  check(third.history === 1 && third.matches === 1, `coming back through the link does not write it either (${JSON.stringify(third)})`);
  await first.screen.context().close();

  // ---- a second, different match: it must be recorded
  const second = await playRoom(anna, bruno);
  check(second.over, "a second match in a new room is played to the end");
  const two = await until(anna, 2);
  check(two.history === 2 && two.matches === 2 && two.results === 2, `the second match is recorded: 2 entries, 2 matches (${JSON.stringify(two)})`);
  if (!process.env.OLD_NEWS) check(two.ids.every(Boolean) && new Set(two.ids).size === 2, "each entry has its own identity");
  await second.screen.context().close();
} finally {
  await browser.close();
  try {
    process.kill(-server.pid, "SIGTERM");
  } catch {
    server.kill();
  }
  http.close();
  broker.close();
}
console.log(failed ? `${failed} FAILED` : "history: all ok");
process.exit(failed ? 1 : 0);

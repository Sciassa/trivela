// Visual check: plays a local match through every game at several viewports.
// Usage: pnpm build && node tools/shots.mjs [game,game,...]   (screenshots in test-results/shots/)
//   VP=pc|phone|tablet|portrait|iphone limits the viewport; LONG=1 plays with very long player names
//   iphone (v27): an iPhone 14 Pro held upright as an installed app, with touch: the game's keyboard opens, and each game
//   with a written answer is also shot with the keyboard up (<vp>-<game>-kb.png)
import { spawn } from "node:child_process";
import { mkdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const PORT = 8798;
const OUT = "test-results/shots";
mkdirSync(OUT, { recursive: true });
// every game of the catalogue: the ids are read from the shared protocol, so a new game is shot without editing this file
const ALL = [...readFileSync(new URL("../packages/protocol/src/index.ts", import.meta.url), "utf8").match(/GAME_IDS = \[([^\]]*)\]/)[1].matchAll(/"(\w+)"/g)].map((m) => m[1]);
const games = (process.argv[2] ?? ALL.join(",")).split(",");
const VIEWPORTS = { pc: { width: 1366, height: 768 }, phone: { width: 844, height: 390 }, tablet: { width: 1024, height: 768 }, portrait: { width: 393, height: 852 }, iphone: { width: 393, height: 852 } };
const ctxOf = (vp) => (vp === "iphone" ? { viewport: VIEWPORTS[vp], hasTouch: true, isMobile: true, deviceScaleFactor: 2 } : { viewport: VIEWPORTS[vp] });
const touch = (vp) => vp === "iphone";

const server = spawn("pnpm", ["--filter", "@trivela/web", "exec", "vite", "preview", "--port", String(PORT), "--strictPort"], { stdio: "pipe", detached: true });
await new Promise((res, rej) => {
  server.stdout.on("data", (d) => String(d).includes("Local") && res());
  setTimeout(() => rej(new Error("preview timeout")), 20000);
});
const browser = await chromium.launch();
const SAFE_AREAS = () =>
  document.addEventListener("DOMContentLoaded", () => {
    const st = document.createElement("style");
    st.textContent = ":root { --sat: 59px !important; --sab: 34px !important; }";
    document.head.append(st);
  });
const only = process.env.VP ? [process.env.VP] : Object.keys(VIEWPORTS).filter((v) => v !== "iphone");
/** Open a mode from the start screen (v21): the list on wide screens (a second click plays), the sheet when upright. */
const startMode = async (p, mode) => {
  await p.locator(".h-root").waitFor();
  await p.waitForTimeout(400); // the screen change (a view transition) is over
  const wide = p.locator(`.h-wide .h-mode[data-mode="${mode}"]`);
  if (await wide.isVisible()) {
    if (!/\bon\b/.test((await wide.getAttribute("class")) ?? "")) await wide.click();
    await p.locator(`.h-wide .h-mode.on[data-mode="${mode}"]`).waitFor();
    await wide.click();
  } else {
    await p.locator(".h-modechip").click();
    await p.locator(`.h-mcard[data-mode="${mode}"]`).click();
    await p.locator(".h-sheet .h-bigplay").click();
  }
  await p.locator(".h-root").waitFor({ state: "detached" });
};
/** The screens of v21 (accounts, avatar editor, profile, teams), with local accounts. */
const screens = async (vp) => {
  const ctx = await browser.newContext(ctxOf(vp));
  if (touch(vp)) await ctx.addInitScript(SAFE_AREAS);
  const p = await ctx.newPage();
  // the what's-new card, once, then the rest
  p.on("pageerror", (e) => console.error("PAGE ERROR", e.message));
  const shot = async (n) => {
    await p.waitForTimeout(700);
    await p.screenshot({ path: `${OUT}/${vp}-${n}.png` });
  };
  await p.goto(`http://localhost:${PORT}/?backend=local`);
  await p.getByText("PREMI START").click();
  await p.locator(".news").waitFor();
  await shot("news");
  await p.locator(".news-later").click();
  await shot("home-guest");
  await p.locator(".h-me:visible").first().click();
  await p.getByRole("tab", { name: "CREA ACCOUNT" }).click();
  await p.locator('input[autocomplete="username"]').fill("bomber_10");
  await p.locator('input[type="password"]').fill("segreto1");
  await shot("login");
  await p.locator(".page-cta .btn").click();
  await p.locator(".h-root").waitFor();
  await shot("home");
  await p.locator(".h-avatar:visible").click();
  await p.waitForTimeout(300);
  await p.screenshot({ path: `${OUT}/${vp}-home-tap.png` });
  if (vp === "portrait" || vp === "iphone") {
    await p.locator(".h-modechip").click();
    await shot("home-sheet");
    await p.locator(".h-close").click();
  }
  await p.locator(".h-tab:visible, .h-rail-btn:visible").filter({ hasText: "SPOGLIATOIO" }).click();
  await shot("avatar-editor");
  await p.getByRole("tab", { name: "MAGLIA" }).click();
  await shot("avatar-editor-maglia");
  await p.locator(".page-cta .btn.big").click();
  await p.locator(".h-root").waitFor();
  // v23: a profile with some history, solo and in a team (written in the local account, as a finished match would)
  await p.evaluate(() => {
    const store = JSON.parse(localStorage.getItem("trivela.accounts.v1"));
    const pr = store.users.bomber_10.profile;
    const games = ["tiro_secco", "decina", "incrocio", "maglia", "asta"];
    const entry = (k, r) => ({ at: Date.now() - k * 86400000, vs: ["MARIO", "ANNA + LUCA", "JACOPO"][k % 3], us: 8 - (k % 4), them: 4 + (k % 3), r, kind: k % 4 === 3 ? "quick" : "classic", games });
    pr.stats = { ...pr.stats, matches: 7, wins: 4, draws: 1, losses: 2, streak: 2, bestStreak: 3, right: 41, wrong: 17, tris: 1, games: { tiro_secco: { played: 5, right: 12, wrong: 4, points: 9 }, decina: { played: 4, right: 9, wrong: 5, points: 14 } } };
    pr.history = ["w", "w", "l", "d", "w", "l", "w"].map((r, k) => entry(k, r));
    pr.trophies = ["guanti_oro"];
    pr.v = 23;
    pr.rivals = { mario: { name: "MARIO", w: 3, d: 1, l: 1, last: "w", at: Date.now() } };
    pr.teams = {
      "bomber_10+mario": { key: "bomber_10+mario", mates: [{ username: "bomber_10", avatar: pr.avatar }, { username: "mario", avatar: "" }], name: "I LUPI", colors: ["oro", "viola"], stats: { ...pr.stats, matches: 4, wins: 3, draws: 0, losses: 1, bestStreak: 3, sweeps: 1, comebacks: 0 }, trophies: ["prima_stella", "tripletta", "cappotto"], history: ["w", "w", "w", "l"].map((r, k) => entry(k, r)), at: Date.now() },
      "bomber_10+jacopo": { key: "bomber_10+jacopo", mates: [{ username: "bomber_10", avatar: pr.avatar }, { username: "jacopo", avatar: "" }], name: "DINAMO PANCHINA", colors: ["verde", "bianco"], stats: { ...pr.stats, matches: 1, wins: 0, draws: 0, losses: 1, bestStreak: 0 }, trophies: [], history: [entry(5, "l")], at: Date.now() - 86400000 },
    };
    localStorage.setItem("trivela.accounts.v1", JSON.stringify(store));
  });
  await p.reload();
  await p.getByText("PREMI START").click();
  await p.locator(".h-root").waitFor();
  await p.locator(".h-me:visible").first().click();
  await shot("profile");
  await p.locator(".pf-trophies3d").scrollIntoViewIfNeeded();
  await shot("profile-trophies");
  await p.getByRole("tab", { name: /SQUADRE/ }).click();
  await p.locator(".pf-team-head").first().click();
  await shot("profile-teams");
  await p.locator(".pf-team-body .pf-trophies3d").scrollIntoViewIfNeeded();
  await shot("profile-team-trophies");
  await p.goBack();
  await startMode(p, "teams");
  await shot("setup-teams");
  await ctx.close();
};
try {
  for (const vp of only) {
    await screens(vp);
    for (let k = 0; k < games.length; k += 5) {
      const chunk = games.slice(k, k + 5);
      while (chunk.length < 5) chunk.push(ALL.find((g) => !chunk.includes(g)));
      const ctx = await browser.newContext(ctxOf(vp));
      await ctx.addInitScript(() => localStorage.setItem("trivela.news", "v21"));
      // upright like an iPhone with a Dynamic Island: the safe areas at the top and at the bottom (v22)
      if (vp === "portrait" || vp === "iphone") await ctx.addInitScript(SAFE_AREAS);
      const p = await ctx.newPage();
      p.on("pageerror", (e) => console.error("PAGE ERROR", e.message));
      await p.goto(`http://localhost:${PORT}/?games=${chunk.join(",")}`);
      await p.getByText("PREMI START").click();
      await p.waitForTimeout(900);
      if (k === 0) await p.screenshot({ path: `${OUT}/${vp}-menu.png` });
      await startMode(p, "classic");
      await p.getByPlaceholder("Nome").first().fill(process.env.LONG ? "Massimiliano Bellavista-Castelnuovo" : "Annalisa");
      await p.getByPlaceholder("Nome").nth(1).fill(process.env.LONG ? "Bartolomeo Castelnuovo di Sotto" : "Bruno");
      await p.waitForTimeout(600); // let the view transition between screens finish
      if (k === 0) await p.screenshot({ path: `${OUT}/${vp}-setup.png` });
      await p.getByText("GIOCA ▶").click();
      await p.getByText("SI PARTE ▶").waitFor({ timeout: 15000 });
      if (k === 0) await p.screenshot({ path: `${OUT}/${vp}-draw.png` });
      await p.getByText("SI PARTE ▶").click();
      for (const g of chunk) {
        await p.getByText("VIA! ▶").waitFor();
        await p.waitForTimeout(1300);
        if (g === games[0]) await p.screenshot({ path: `${OUT}/${vp}-intro.png` });
        await p.getByText("VIA! ▶").click();
        await p.waitForTimeout(g === "mercato" || g === "giramondo" || g === "figurina" ? 12500 : 900);
        if (g === "formazione") {
          await p.locator(".btn.p1").click();
          await p.waitForTimeout(600);
        }
        if (games.includes(g)) await p.screenshot({ path: `${OUT}/${vp}-${g}.png` });
        // rush to the end of the game: answer something / let time pass via the engine
        let shot = false;
        let endShot = false;
        let kbShot = false;
        for (let n = 0; n < 80; n++) {
          if (await p.getByText("VIA! ▶").count()) break;
          if (await p.getByText("FINE", { exact: true }).count()) break;
          const next = p.locator(".btn.next");
          if (await p.locator(".final-score, .mo-score").count()) {
            await p.waitForTimeout(900);
            await p.screenshot({ path: `${OUT}/${vp}-end.png` });
            if (process.env.DUMP) console.log(await p.locator(".hud").evaluate((e) => e.outerHTML.replace(/<svg.*?<\/svg>/gs, "")));
            endShot = true;
            break;
          }
          if (await next.count()) {
            if (!shot && games.includes(g) && (await p.locator(".copione").count())) {
              await p.waitForTimeout(700);
              await p.screenshot({ path: `${OUT}/${vp}-${g}-reveal.png` });
              shot = true;
            }
            await next.first().click();
            await p.waitForTimeout(250);
            continue;
          }
          if (await p.locator(".inc-cell:not(:disabled)").count() && !(await p.locator(".inc-cell.sel").count())) {
            // L'Incrocio: pick a corner (the answer box then opens; INVIA below writes a wrong name)
            await p.locator(".inc-cell:not(:disabled)").first().click();
          } else if (await p.locator(".option:not(:disabled)").count()) await p.locator(".option").first().click();
          else if (await p.locator(".tt-buttons .btn").count()) {
            // Testa a Testa: MORE every time; a shot of the first «right» pause, if any
            await p.locator(".tt-buttons .btn").first().click();
            await p.waitForTimeout(500);
            if (games.includes(g) && (await p.locator(".tt-banner.ok").count()) && !(await p.locator(".shot-ok").count())) {
              await p.screenshot({ path: `${OUT}/${vp}-${g}-right.png` });
              await p.evaluate(() => document.body.classList.add("shot-ok"));
            }
          }
          else if (await p.getByText("CONFERMA IL RISULTATO").count()) await p.getByText("CONFERMA IL RISULTATO").click();
          else if (await p.locator(".numpad").count()) {
            await p.keyboard.press("7");
            await p.keyboard.press("Enter");
          } else if (await p.getByText("PASSO").count()) await p.getByText("PASSO").click();
          else if (await p.locator(".end-turn").count()) {
            // MI ARRENDO / HO FINITO ask first (v22)
            await p.locator(".end-turn").first().click();
            await p.locator(".modal .btn.ko").click();
          }
          else if (touch(vp) && (await p.locator(".vk-field:visible").count())) {
            // a touch screen: the answer is written with the game's keyboard (the field opens it)
            if (!(await p.locator(".vk-layer").count())) await p.locator(".vk-field:visible").first().dispatchEvent("pointerdown");
            await p.locator(".vk-layer").waitFor();
            for (const k of "MARTIN") await p.locator(`.vk-key[data-key="${k}"]`).dispatchEvent("pointerdown");
            if (!kbShot && games.includes(g)) {
              await p.waitForTimeout(400);
              await p.screenshot({ path: `${OUT}/${vp}-${g}-kb.png` });
              kbShot = true;
            }
            await p.locator('.vk-key[data-key="OK"]').dispatchEvent("pointerdown");
          }
          else if (await p.getByText("INVIA", { exact: true }).count()) {
            const inp = p.locator(".arena input.input").first();
            if (await inp.count()) await inp.fill("Tizio Qualunque");
            await p.getByText("INVIA", { exact: true }).click();
          } else if (await p.getByText("TIRA!").count()) {
            // on touch screens the field is the game's own (no <input>): between two turns there is only the button
            const inp = p.locator(".arena input.input").first();
            if (await inp.count()) await inp.fill("Tizio Qualunque");
            await p.getByText("TIRA!").click();
          } else if (await p.locator(".buzz-btn.p1:not(:disabled)").count()) {
            await p.keyboard.press("a");
          } else if (await p.locator(".buzz-btn.p2:not(:disabled)").count()) {
            await p.keyboard.press("l");
          }
          await p.waitForTimeout(350);
        }
        if (endShot || (await p.getByText("FINE", { exact: true }).count())) break;
      }
      await p.waitForTimeout(1200);
      await ctx.close();
    }
  }
} finally {
  await browser.close();
  try {
    process.kill(-server.pid, "SIGTERM");
  } catch {
    server.kill();
  }
}

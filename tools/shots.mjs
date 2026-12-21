// Visual check: plays a local match through every game at several viewports.
// Usage: pnpm build && node tools/shots.mjs [game,game,...]   (screenshots in test-results/shots/)
//   VP=pc|phone|tablet|portrait|iphone|tablet-up|desktop limits the viewport (v30: a tablet held upright, a 1080p screen); LONG=1 plays with very long player names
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
const VIEWPORTS = { pc: { width: 1366, height: 768 }, phone: { width: 844, height: 390 }, tablet: { width: 1024, height: 768 }, portrait: { width: 393, height: 852 }, iphone: { width: 393, height: 852 }, "tablet-up": { width: 768, height: 1024 }, desktop: { width: 1920, height: 1080 } };
// v28: the phones held upright, from the smallest to the largest (VP=phones shoots them all); the iPhones have safe areas
const PHONES = { "ip-se": { width: 375, height: 667, notch: false }, "ip-14": { width: 390, height: 844, notch: true }, "ip-14pro": { width: 393, height: 852, notch: true }, "ip-max": { width: 430, height: 932, notch: true }, "and-xs": { width: 360, height: 640, notch: false }, "and-s": { width: 360, height: 740, notch: false }, "and-l": { width: 412, height: 915, notch: false } };
Object.assign(VIEWPORTS, Object.fromEntries(Object.entries(PHONES).map(([k, v]) => [k, { width: v.width, height: v.height }])));
const touch = (vp) => vp === "iphone" || vp in PHONES;
const upright = (vp) => vp === "portrait" || touch(vp);
const notched = (vp) => vp === "portrait" || vp === "iphone" || PHONES[vp]?.notch;
const ctxOf = (vp) => (touch(vp) ? { viewport: VIEWPORTS[vp], hasTouch: true, isMobile: true, deviceScaleFactor: 2 } : { viewport: VIEWPORTS[vp] });
/**
 * v28: no text may wrap where it should not. On every shot, list (1) the FitLine labels that had to be cut, (2) words
 * broken across two lines anywhere, (3) labels, headers and buttons that take more than one line, (4) empty brackets
 * anywhere in the text (M02). Written to audit.txt.
 */
const AUDIT = [];
const audit = async (p, name) => {
  const found = await p.evaluate(() => {
    const out = [];
    const visible = (el) => {
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight && getComputedStyle(el).visibility !== "hidden";
    };
    const label = (el) => (el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 60);
    for (const el of document.querySelectorAll(".one-line[data-fit=cut]")) if (visible(el)) out.push(`cut: ${label(el)}`);
    // lines of a text node: the tops of its characters. A word split between two lines is always wrong; a label, header
    // or button whose text runs on two lines is wrong too (paragraphs, questions and notes may wrap between words)
    const LABELS = "button, .btn, h1, h2, h3, .hud-name, .hud-tag, .inc-plaque, .tag, .chip, .turn-name, .badge";
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const t = n.textContent || "";
      const el = n.parentElement;
      if (t.trim().length < 2 || !el || !visible(el) || el.closest("[aria-hidden=true], .scanlines, script, style, .vk, .one-line")) continue;
      let prevTop = null;
      let lines = 1;
      let broken = false;
      for (let i = 0; i < t.length; i++) {
        range.setStart(n, i);
        range.setEnd(n, i + 1);
        const r = range.getClientRects()[0];
        if (!r || r.width === 0) continue;
        if (prevTop !== null && r.top > prevTop + r.height * 0.6) {
          lines += 1;
          // a break right after a hyphen («Bassi-Argentina») is a break between words, not a split word
          if (/[^\s-]/.test(t[i - 1] || " ") && /\S/.test(t[i])) broken = true;
        }
        prevTop = r.top;
      }
      const where = `${el.tagName.toLowerCase()}.${String(el.className).split(" ")[0]}`;
      if (broken) out.push(`broken word: «${t.trim().slice(0, 50)}» (${where})`);
      else if (lines > 1 && el.closest(LABELS)) out.push(`wrapped: «${t.trim().slice(0, 50)}» (${where})`);
    }
    // M02: (4) empty brackets anywhere in the page text, hidden prompts included («Italia ()» when a lineup has no
    // formation); a missing value is left out, never shown as «()»
    // (React writes «{name} ({formation})» as several text nodes: join the text children of each element)
    for (const el of document.body.querySelectorAll("*")) {
      if (el.closest("script, style")) continue;
      const own = [...el.childNodes].filter((c) => c.nodeType === Node.TEXT_NODE).map((c) => c.textContent).join("");
      if (/\(\s*\)/.test(own)) out.push(`empty brackets: «${own.trim().replace(/\s+/g, " ").slice(0, 50)}» (${el.tagName.toLowerCase()}.${String(el.className).split(" ")[0]})`);
    }
    return [...new Set(out)];
  });
  if (found.length) AUDIT.push(`${name}\n  ${found.join("\n  ")}`);
};
const snap = async (p, name, opts = {}) => {
  await p.screenshot({ path: `${OUT}/${name}.png`, ...opts });
  await audit(p, name);
};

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
/**
 * v28: the phone's keyboard, simulated. Playwright shows no keyboard: a visual viewport stands in for the real one and
 * loses the height of an iPhone keyboard (with its bar) while the hidden field of the game has the focus.
 */
const PHONE_KB = () => {
  const real = window.visualViewport;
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
  void real;
};
const only = process.env.VP === "phones" ? Object.keys(PHONES) : process.env.VP ? process.env.VP.split(",") : ["pc", "phone", "tablet", "portrait"];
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
    await p.locator(`.h-pcard[data-mode="${mode}"]`).click();
    await p.locator(`.h-pcard.on[data-mode="${mode}"]`).waitFor();
    await p.locator(".h-portrait .h-bigplay").click();
  }
  await p.locator(".h-root").waitFor({ state: "detached" });
};
/** The screens of v21 (accounts, avatar editor, profile, teams), with local accounts. */
const screens = async (vp) => {
  const ctx = await browser.newContext(ctxOf(vp));
  if (notched(vp)) await ctx.addInitScript(SAFE_AREAS);
  const p = await ctx.newPage();
  // the what's-new card, once, then the rest
  p.on("pageerror", (e) => console.error("PAGE ERROR", e.message));
  const shot = async (n) => {
    await p.waitForTimeout(700);
    await snap(p, `${vp}-${n}`);
  };
  await p.goto(`http://localhost:${PORT}/?backend=local`);
  await p.getByText("PREMI START").waitFor();
  await p.waitForTimeout(1600); // the letters of the logo have landed
  await snap(p, `${vp}-start`);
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
  await snap(p, `${vp}-home-tap`);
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
      await ctx.addInitScript(() => localStorage.setItem("trivela.news", "v30"));
      // upright like an iPhone with a Dynamic Island: the safe areas at the top and at the bottom (v22)
      if (notched(vp)) await ctx.addInitScript(SAFE_AREAS);
      if (touch(vp)) await ctx.addInitScript(PHONE_KB);
      if (process.env.KB === "pixel") await ctx.addInitScript(() => localStorage.setItem("trivela.keyboard", "pixel"));
      // ONLY_GEN=formazione:wc_formazione: that pack serves only the questions of that generator (a check of new content
      // in the browser; the files are not touched)
      if (process.env.ONLY_GEN) {
        const [pack, gen] = process.env.ONLY_GEN.split(":");
        await ctx.route(`**/games/${pack}.json*`, async (r) => {
          const res = await r.fetch();
          await r.fulfill({ response: res, json: (await res.json()).filter((it) => it.generator.startsWith(gen)) });
        });
      }
      const p = await ctx.newPage();
      p.on("pageerror", (e) => console.error("PAGE ERROR", e.message));
      await p.goto(`http://localhost:${PORT}/?games=${chunk.join(",")}`);
      await p.getByText("PREMI START").click();
      await p.waitForTimeout(900);
      if (k === 0) await snap(p, `${vp}-menu`);
      await startMode(p, "classic");
      await p.getByPlaceholder("Nome").first().fill(process.env.LONG ? "Massimiliano Bellavista-Castelnuovo" : "Annalisa");
      await p.getByPlaceholder("Nome").nth(1).fill(process.env.LONG ? "Bartolomeo Castelnuovo di Sotto" : "Bruno");
      await p.waitForTimeout(600); // let the view transition between screens finish
      if (k === 0) await snap(p, `${vp}-setup`);
      await p.getByText("GIOCA ▶").click();
      await p.getByText("SI PARTE ▶").waitFor({ timeout: 15000 });
      if (k === 0) await snap(p, `${vp}-draw`);
      await p.getByText("SI PARTE ▶").click();
      for (const g of chunk) {
        await p.getByText("VIA! ▶").waitFor();
        await p.waitForTimeout(1300);
        if (g === games[0]) await snap(p, `${vp}-intro`);
        await p.getByText("VIA! ▶").click();
        await p.waitForTimeout(g === "mercato" || g === "giramondo" || g === "figurina" ? 12500 : 900);
        if (g === "formazione") {
          await p.locator(".btn.p1").click();
          await p.waitForTimeout(600);
        }
        if (games.includes(g)) await snap(p, `${vp}-${g}`);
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
            await snap(p, `${vp}-end`);
            if (process.env.DUMP) console.log(await p.locator(".hud").evaluate((e) => e.outerHTML.replace(/<svg.*?<\/svg>/gs, "")));
            endShot = true;
            break;
          }
          if (await next.count()) {
            if (!shot && games.includes(g) && (await p.locator(".copione").count())) {
              await p.waitForTimeout(700);
              await snap(p, `${vp}-${g}-reveal`);
              shot = true;
            }
            await next.first().click();
            await p.waitForTimeout(250);
            continue;
          }
          if (await p.locator(".inc-cell:not(:disabled)").count() && !(await p.locator(".inc-cell.sel").count())) {
            // L'Incrocio: pick a corner (the answer box then opens; INVIA below writes a wrong name)
            await p.locator(".inc-cell:not(:disabled)").first().click();
          } else if (!kbShot && games.includes(g) && touch(vp) && (await p.locator(".vk-field[data-native]:visible").count())) {
            // v28: once per game, before the turn is closed: the board with the phone's keyboard down, then up while typing
            await snap(p, `${vp}-${g}-closed`);
            await p.locator(".vk-field:visible").first().tap();
            await p.locator(".native-in").evaluate((el) => el === document.activeElement || el.focus());
            await p.keyboard.type("Martin");
            await p.waitForTimeout(500);
            await snap(p, `${vp}-${g}-kb`);
            if (process.env.DUMPBOX) console.log(await p.evaluate((sel) => sel.split(",").map((q) => [q, ...[...document.querySelectorAll(q)].slice(0, 3).map((e) => { const r = e.getBoundingClientRect(); return `${Math.round(r.top)}-${Math.round(r.bottom)} h${e.offsetHeight} w${e.offsetWidth}`; })]), process.env.DUMPBOX));
            kbShot = true;
            await p.keyboard.press("Enter");
          } else if (await p.locator(".option:not(:disabled)").count()) await p.locator(".option").first().click();
          else if (await p.locator(".tt-buttons .btn").count()) {
            // Testa a Testa: MORE every time; a shot of the first «right» pause, if any
            await p.locator(".tt-buttons .btn").first().click();
            await p.waitForTimeout(500);
            if (games.includes(g) && (await p.locator(".tt-banner.ok").count()) && !(await p.locator(".shot-ok").count())) {
              await snap(p, `${vp}-${g}-right`);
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
          else if (touch(vp) && (await p.locator(".vk-field[data-native]:visible").count())) {
            // v28: the phone's keyboard opens with a tap on the field (simulated: the visual viewport shrinks)
            await p.locator(".vk-field:visible").first().tap();
            await p.locator(".native-in").evaluate((el) => el === document.activeElement || el.focus());
            await p.keyboard.type("Martin");
            await p.keyboard.press("Enter");
          }
          else if (process.env.KB === "pixel" && touch(vp) && (await p.locator(".vk-field:visible").count())) {
            // a touch screen with the 8-bit keyboard (KB=pixel): the field opens it (with the phone's keyboard a field
            // seen for a moment without its native mirror is not the 8-bit one: the loop waits for the next state)
            if (!(await p.locator(".vk-layer").count())) await p.locator(".vk-field:visible").first().dispatchEvent("pointerdown");
            await p.locator(".vk-layer").waitFor();
            for (const k of "MARTIN") await p.locator(`.vk-key[data-key="${k}"]`).dispatchEvent("pointerdown");
            if (!kbShot && games.includes(g)) {
              await p.waitForTimeout(400);
              await snap(p, `${vp}-${g}-kb`);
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
  const { writeFileSync } = await import("node:fs");
  writeFileSync(`${OUT}/audit.txt`, AUDIT.join("\n") + "\n");
  console.log(AUDIT.length ? `audit: ${AUDIT.length} shots with text problems (see ${OUT}/audit.txt)` : "audit: no text problems");
  await browser.close();
  try {
    process.kill(-server.pid, "SIGTERM");
  } catch {
    server.kill();
  }
}

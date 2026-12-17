// Renders the brand images and the icons of the installable app from the official MANITA logo (SPEC §14.6).
// The logo is never redrawn: every image here is a crop and a resize of apps/web/public/brand/MANITA_01_duello_quiz.png.
// Usage: node tools/icons.mjs   (writes apps/web/public/brand/ and apps/web/public/icons/)
import { spawnSync } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const SRC = "apps/web/public/brand/MANITA_01_duello_quiz.png";
const logo = `data:image/png;base64,${readFileSync(SRC).toString("base64")}`;
mkdirSync("apps/web/public/icons", { recursive: true });
// the rounded square of the artwork in the 1254×1254 original (outside it the file is black), and its corner radius
const FRAME = { x: 60, y: 61, size: 1126, radius: 290 };
// the «5» with its laurel, the compact mark (header, favicon), centred on the navy of the brand
const MARK = { x: 430, y: 88, w: 396, h: 218 };
const NAVY = "#01153e";
const STADIUM = "#010d25";
const OUT = [
  { file: "brand/manita-mark.png", size: 256, kind: "mark" },
  { file: "icons/icon-192.png", size: 192, kind: "frame" },
  { file: "icons/icon-512.png", size: 512, kind: "frame" },
  // maskable: Android may crop to a circle or a squircle, so the whole logo stays inside the safe zone (the inner 80%),
  // on the navy of the stadium: nothing of the «5» or of the name is ever cut
  { file: "icons/maskable-512.png", size: 512, kind: "padded", scale: 0.74 },
  // iOS rounds the icon itself and wants it opaque: the whole logo, a hair inside the edge
  { file: "icons/apple-touch-icon.png", size: 180, kind: "padded", scale: 0.96 },
  { file: "icons/favicon-48.png", size: 48, kind: "mark" },
];
const QUANTIZE = `import sys
from PIL import Image
p = sys.argv[1]
im = Image.open(p).convert("RGBA")
im.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(p, optimize=True)`;
const browser = await chromium.launch();
try {
  const page = await browser.newPage();
  await page.setContent("<html><body></body></html>");
  for (const { file, size, kind, scale = 1 } of OUT) {
    const data = await page.evaluate(
      async ({ logo, size, kind, scale, FRAME, MARK, NAVY, STADIUM }) => {
        const img = new Image();
        img.src = logo;
        await img.decode();
        const c = document.createElement("canvas");
        c.width = c.height = size;
        const g = c.getContext("2d");
        g.imageSmoothingEnabled = true;
        g.imageSmoothingQuality = "high";
        if (kind === "frame") {
          const r = (FRAME.radius / FRAME.size) * size;
          g.beginPath();
          g.roundRect(0, 0, size, size, r);
          g.clip();
          g.drawImage(img, FRAME.x, FRAME.y, FRAME.size, FRAME.size, 0, 0, size, size);
        } else if (kind === "padded") {
          g.fillStyle = STADIUM;
          g.fillRect(0, 0, size, size);
          const w = size * scale;
          const o = (size - w) / 2;
          g.beginPath();
          g.roundRect(o, o, w, w, (FRAME.radius / FRAME.size) * w);
          g.clip();
          g.drawImage(img, FRAME.x, FRAME.y, FRAME.size, FRAME.size, o, o, w, w);
        } else {
          g.fillStyle = NAVY;
          g.fillRect(0, 0, size, size);
          const w = size * 0.94;
          const h = (w * MARK.h) / MARK.w;
          g.drawImage(img, MARK.x, MARK.y, MARK.w, MARK.h, (size - w) / 2, (size - h) / 2, w, h);
        }
        return c.toDataURL("image/png");
      },
      { logo, size, kind, scale, FRAME, MARK, NAVY, STADIUM },
    );
    const path = `apps/web/public/${file}`;
    writeFileSync(path, Buffer.from(data.split(",")[1], "base64"));
    // 256 colours, like the original: a quarter of the weight (Pillow, a dependency of the data pipeline)
    const q = spawnSync("python3", ["-c", QUANTIZE, path], { stdio: "inherit" });
    if (q.status !== 0) console.warn("not quantized (python3 with Pillow missing):", path);
    console.log("wrote", path);
  }
} finally {
  await browser.close();
}

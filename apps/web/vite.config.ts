import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

/**
 * Installable app (SPEC §12.7): added to the home screen, TRIVELA opens full screen, without the browser's bars.
 * The service worker precaches the app shell; question packs are fetched on demand and cached as they are used,
 * so the lazy loading of SPEC §0.4 is unchanged (phones never download them).
 */
/**
 * The id of this build (v21): written in the app and in `version.json`. An open app asks for `version.json` now and
 * then (never cached): a different id means a newer version is online and the «AGGIORNA» button appears (SPEC §12.7).
 */
const BUILD_ID = `${new Date().toISOString().slice(0, 16).replace(/[-:T]/g, "")}-${Math.random().toString(36).slice(2, 6)}`;

function versionFile(): Plugin {
  return {
    name: "trivela-version",
    generateBundle() {
      this.emitFile({ type: "asset", fileName: "version.json", source: JSON.stringify({ build: BUILD_ID }) });
    },
  };
}

export default defineConfig({
  define: { __BUILD_ID__: JSON.stringify(BUILD_ID) },
  plugins: [
    react(),
    versionFile(),
    VitePWA({
      registerType: "autoUpdate",
      injectRegister: false, // registered by runtime/update.ts, which shows the «AGGIORNA» button
      manifest: {
        id: "./",
        name: "TRIVELA — il quiz per maniaci del calcio",
        short_name: "TRIVELA",
        description: "Quiz calcistico arcade 1 contro 1, su uno schermo o con i telefoni.",
        lang: "it",
        start_url: "./",
        scope: "./",
        display: "fullscreen",
        display_override: ["fullscreen", "standalone"],
        // the Screen is played sideways, the Regia and the controllers upright: the app follows the phone
        orientation: "any",
        background_color: "#0b0b1a",
        theme_color: "#0b0b1a",
        categories: ["games", "sports", "entertainment"],
        icons: [
          { src: "icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
          { src: "icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
          { src: "icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
          { src: "icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
        ],
      },
      workbox: {
        globPatterns: ["**/*.{js,css,html,svg,png,webmanifest}"],
        // question packs and flags are fetched when a game needs them, never precached (SPEC §12.7)
        globIgnores: ["data/**", "flags/**", "crests/**", "photos/**", "assets/firebase-*.js"], // the accounts SDK is loaded only when used (SPEC §16)
        navigateFallback: "index.html",
        cleanupOutdatedCaches: true,
        clientsClaim: true,
        skipWaiting: true,
        runtimeCaching: [
          {
            // the flags of Le Bandiere: they never change, kept once seen
            urlPattern: ({ url }) => url.pathname.includes("/flags/"),
            handler: "CacheFirst",
            options: { cacheName: "trivela-flags", expiration: { maxEntries: 200 } },
          },
          {
            // crests and player photos (SPEC §0.8): fetched only when a question or a card shows them, a few hundred at most
            urlPattern: ({ url }) => url.pathname.includes("/crests/") || url.pathname.includes("/photos/"),
            handler: "CacheFirst",
            options: { cacheName: "trivela-assets", expiration: { maxEntries: 300, maxAgeSeconds: 60 * 60 * 24 * 90 } },
          },
          {
            // a game pack is asked for with the version of the data (?v=…): the same address never changes content, so
            // from the second match on it comes from the cache, instantly and without data traffic (v18)
            urlPattern: ({ url }) => url.pathname.includes("/data/games/") && url.searchParams.has("v"),
            handler: "CacheFirst",
            options: { cacheName: "trivela-packs", expiration: { maxEntries: 30 } },
          },
          {
            // manifest and names index change with every data update: the network first, the cache when offline
            urlPattern: ({ url }) => url.pathname.includes("/data/"),
            handler: "NetworkFirst",
            options: { cacheName: "trivela-data", networkTimeoutSeconds: 5, expiration: { maxEntries: 40 } },
          },
          {
            urlPattern: ({ url }) => url.origin === "https://fonts.googleapis.com" || url.origin === "https://fonts.gstatic.com",
            handler: "CacheFirst",
            options: { cacheName: "trivela-fonts", expiration: { maxEntries: 20, maxAgeSeconds: 60 * 60 * 24 * 365 }, cacheableResponse: { statuses: [0, 200] } },
          },
        ],
      },
    }),
  ],
  base: "./",
});

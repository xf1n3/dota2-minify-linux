// Capture product screenshots for README and replica/clone-screens.
// Usage: node support/capture_screens.mjs   (from the e2e directory)
import { chromium } from "playwright-core";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
import { createRequire } from "module";

const require = createRequire(import.meta.url);
const { startApp, REPO } = require("./server.js");

const OUT_REPLICA = path.join(REPO, "replica/clone-screens");
const OUT_DOCS = path.join(REPO, "docs/assets");
fs.mkdirSync(OUT_REPLICA, { recursive: true });
fs.mkdirSync(OUT_DOCS, { recursive: true });

async function waitApp(page) {
  await page.waitForFunction(
    () => document.querySelectorAll(".mod-card").length > 0 && (!document.getElementById("loading-screen") || document.getElementById("loading-screen").classList.contains("fade-out")),
    null,
    { timeout: 15000 }
  );
}

async function shot(page, name, docsName) {
  const file = path.join(OUT_REPLICA, name);
  await page.screenshot({ path: file, fullPage: false });
  if (docsName) fs.copyFileSync(file, path.join(OUT_DOCS, docsName));
  console.log("saved", path.relative(REPO, file));
}

const app = await startApp({ offline: false });
const chromiumPath = process.env.CHROMIUM_PATH || (fs.existsSync("/usr/bin/chromium") ? "/usr/bin/chromium" : undefined);
const browser = await chromium.launch({ ...(chromiumPath ? { executablePath: chromiumPath } : {}), headless: true, args: ["--no-sandbox"] });
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  const runtimeErrors = [];
  page.on("pageerror", (e) => runtimeErrors.push(e.message));
  await page.goto(app.url, { waitUntil: "domcontentloaded" });
  await waitApp(page);
  // hide the startup modal if it somehow appears
  const later = page.locator(".modal-foot button", { hasText: "Later" });
  if (await later.count()) await later.first().click();
  await page.waitForTimeout(300);
  await shot(page, "S01-mods.png", "screenshot-mods.png");

  // details modal
  await page.locator("#mod-search").fill("Misc Optimization");
  await page.locator('.mod-card[data-mod="Misc Optimization"] .link-btn').click();
  await page.locator(".modal .details-preview").waitFor({ state: "visible" });
  await page.waitForTimeout(300);
  await shot(page, "S02-mod-details.png", "screenshot-details.png");
  await page.locator(".modal-close").click();
  await page.locator("#mod-search").fill("");
  await page.waitForTimeout(200);

  // settings
  await page.locator('#main-tabs [data-tab="settings"]').click();
  await page.locator(".settings-section").first().waitFor({ state: "visible" });
  await page.waitForTimeout(300);
  await shot(page, "S03-settings.png", "screenshot-settings.png");

  // patch flow
  await page.locator('#main-tabs [data-tab="mods"]').click();
  await page.locator("#mod-search").fill("Remove Sprays");
  const card = page.locator('.mod-card[data-mod="Remove Sprays"]');
  await card.locator('input[type="checkbox"]').check({ force: true });
  await page.locator("#btn-patch").click();
  await page.locator(".log-line", { hasText: "Patch successful!" }).waitFor({ state: "visible", timeout: 30000 });
  await page.waitForTimeout(400);
  await shot(page, "S04-terminal.png", "screenshot-terminal.png");

  // community plugin (network enabled so cards load; fall back to error state after timeout)
  await page.locator('#plugin-tabs [data-tab="community"]').click();
  const community = page.frameLocator("#plugin-frame-community");
  await community.locator("#cm-title").waitFor({ state: "visible" });
  await page.waitForFunction(
    () => {
      const frame = document.getElementById("plugin-frame-community");
      try {
        const doc = frame.contentDocument;
        return doc && (doc.querySelectorAll(".cm-card").length > 0 || !doc.getElementById("cm-error").hidden);
      } catch (_e) {
        return false;
      }
    },
    null,
    { timeout: 15000 }
  ).catch(() => {});
  await page.waitForTimeout(400);
  await shot(page, "S05-community.png", "screenshot-community.png");

  // d2pfx plugin
  await page.locator('#plugin-tabs [data-tab="d2pfx"]').click();
  const d2pfx = page.frameLocator("#plugin-frame-d2pfx");
  await d2pfx.locator("#dp-title").waitFor({ state: "visible" });
  await page.waitForFunction(
    () => {
      const frame = document.getElementById("plugin-frame-d2pfx");
      try {
        const doc = frame.contentDocument;
        return doc && (doc.querySelectorAll(".dp-card").length > 0 || !doc.getElementById("dp-error").hidden);
      } catch (_e) {
        return false;
      }
    },
    null,
    { timeout: 20000 }
  ).catch(() => {});
  await page.waitForTimeout(800);
  await shot(page, "S06-d2pfx.png", "screenshot-d2pfx.png");

  // mobile
  const mobile = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const mobilePage = await mobile.newPage();
  await mobilePage.goto(app.url, { waitUntil: "domcontentloaded" });
  await waitApp(mobilePage);
  await mobilePage.waitForTimeout(300);
  await shot(mobilePage, "S07-mobile-mods.png");
  await mobile.close();
  console.log("pageerrors:", runtimeErrors.slice(0, 5));
} finally {
  await browser.close();
  await app.stop();
}

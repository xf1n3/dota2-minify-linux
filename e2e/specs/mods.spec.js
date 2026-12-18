const { test, expect } = require("@playwright/test");
const AxeBuilder = require("@axe-core/playwright").default;
const { startApp } = require("../support/server");
const { openApp, modCard } = require("../support/ui");

let app;

test.beforeAll(async () => {
  app = await startApp();
});

test.afterAll(async () => {
  if (app) await app.stop();
});

test.describe.configure({ mode: "serial" });

test("F01 mods grid renders, searches and shows an empty state", async ({ page }) => {
  const errors = await openApp(page, app.url);
  await expect(page).toHaveTitle("dota2-minify-linux");
  await expect(page.locator(".mod-card")).toHaveCount(33);
  await expect(page.locator("#version-chip")).toHaveText("2.0.2");
  await expect(page.locator("#mods-meta")).toContainText("33 mods");
  // system mods are hidden from the grid
  await expect(page.locator('.mod-card[data-mod="#base"]')).toHaveCount(0);

  // search filters the grid
  await page.locator("#mod-search").fill("sprays");
  await expect(page.locator(".mod-card")).toHaveCount(1);
  await expect(modCard(page, "Remove Sprays")).toBeVisible();
  await expect(page.locator("#mods-meta")).toContainText("33 mods");

  // no matches -> empty state with clear action
  await page.locator("#mod-search").fill("zzzz-no-such-mod");
  await expect(page.locator(".mod-card")).toHaveCount(0);
  await expect(page.locator("#mods-empty")).toBeVisible();
  await expect(page.locator("#mods-empty-title")).toHaveText("Nothing matches that search");
  await page.locator("#mods-empty-clear").click();
  await expect(page.locator(".mod-card")).toHaveCount(33);
  await expect(page.locator("#mod-search")).toHaveValue("");

  // clear button in the search box
  await page.locator("#mod-search").fill("ambient");
  await expect(page.locator(".mod-card")).toHaveCount(1);
  await page.locator("#mod-search-clear").click();
  await expect(page.locator(".mod-card")).toHaveCount(33);
  expect(errors).toEqual([]);
});

test("F02 toggling a mod persists across reloads", async ({ page }) => {
  await openApp(page, app.url);
  const card = await modCard(page, "Remove Sprays");
  const checkbox = card.locator('input[type="checkbox"]');
  await expect(checkbox).not.toBeChecked();
  await expect(card).not.toHaveClass(/active/);
  await card.locator(".mod-thumb").click();
  await expect(checkbox).toBeChecked();
  await expect(card).toHaveClass(/active/);
  await expect(page.locator("#mods-meta")).toContainText("1 on");

  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelectorAll(".mod-card").length > 0 && !document.getElementById("loading-screen"));
  const reloaded = await modCard(page, "Remove Sprays");
  await expect(reloaded.locator('input[type="checkbox"]')).toBeChecked();
  await expect(reloaded).toHaveClass(/active/);
});

test("F02 locked workshop mods cannot be toggled but details still open", async ({ page }) => {
  await openApp(page, app.url);
  await page.locator("#mod-search").fill("Transparent HUD");
  const card = await modCard(page, "Transparent HUD");
  await expect(card.locator(".badge-lock")).toBeVisible();
  const checkbox = card.locator('input[type="checkbox"]');
  await expect(checkbox).toBeDisabled();
  await expect(checkbox).not.toBeChecked();
  await card.locator(".link-btn").click();
  await expect(page.locator(".modal-title")).toHaveText("Transparent HUD");
  await expect(page.locator(".details-preview")).toBeVisible();
  await page.locator(".modal-close").click();
  await expect(page.locator(".modal-overlay")).toHaveCount(0);
});

test("F02 mod details modal shows notes, preview, methods and switches files", async ({ page }) => {
  await openApp(page, app.url);
  await page.locator("#mod-search").fill("Misc Optimization");
  const card = await modCard(page, "Misc Optimization");
  await card.locator(".link-btn").click();
  const modal = page.locator(".modal");
  await expect(modal.locator(".modal-title")).toHaveText("Misc Optimization");
  await expect(modal.locator(".details-preview")).toHaveAttribute("src", /^data:image\/png;base64,/);
  await expect(modal.locator(".details-notes")).toContainText("ambient world particles");
  const pills = modal.locator(".method-pill");
  await expect(pills).toHaveCount(2);
  await expect(pills.filter({ hasText: "blacklist.txt" })).toBeVisible();
  await expect(pills.filter({ hasText: "manifest.json" })).toBeVisible();
  // default method is shown first
  await expect(modal.locator(".viewer-head")).toContainText("blacklist.txt");
  await expect(modal.locator(".viewer .code-block")).toContainText("particles/world_environmental_fx");
  // switch to manifest.json
  await pills.filter({ hasText: "manifest.json" }).click();
  await expect(modal.locator(".viewer-head")).toContainText("manifest.json");
  await expect(modal.locator(".viewer .code-block")).toContainText('"disable_courier_particles"');
  // escape closes and returns focus to the trigger button
  await page.keyboard.press("Escape");
  await expect(page.locator(".modal-overlay")).toHaveCount(0);
  await expect(card.locator(".link-btn")).toBeFocused();
  // the focused card stays usable with the keyboard
  await page.locator("#mod-search").fill("");
});

test("F02 mod details tree viewer shows files", async ({ page }) => {
  await openApp(page, app.url);
  await page.locator("#mod-search").fill("Stat Site Buttons");
  const card = await modCard(page, "Stat Site Buttons");
  await card.locator(".link-btn").click();
  const modal = page.locator(".modal");
  await expect(modal.locator(".method-pill").filter({ hasText: "files_uncompiled" })).toBeVisible();
  await expect(modal.locator(".tree")).toContainText("files_uncompiled");
  await modal.locator(".method-pill").filter({ hasText: "manifest.json" }).click();
  await expect(modal.locator(".viewer .code-block")).toContainText("enable_web_buttons");
  await page.locator(".modal-close").click();
});

test("F03 keyboard shortcuts cycle tabs and mods page has no serious axe issues", async ({ page }) => {
  const errors = await openApp(page, app.url);
  await page.locator("#mod-search").focus();
  await page.keyboard.press("Control+Tab");
  await expect(page.locator("#pane-terminal")).toBeVisible();
  await expect(page.locator('#main-tabs [data-tab="terminal"]')).toHaveClass(/active/);
  await page.keyboard.press("Control+Tab");
  await expect(page.locator("#pane-settings")).toBeVisible();
  await page.keyboard.press("Control+Shift+Tab");
  await expect(page.locator("#pane-terminal")).toBeVisible();
  await page.locator('#main-tabs [data-tab="mods"]').click();
  await expect(page.locator("#pane-mods")).toBeVisible();

  const results = await new AxeBuilder({ page }).analyze();
  const serious = results.violations.filter((v) => ["critical", "serious"].includes(v.impact));
  expect(serious.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`)).toEqual([]);
  expect(errors).toEqual([]);
});

const { test, expect } = require("@playwright/test");
const AxeBuilder = require("@axe-core/playwright").default;
const { startApp } = require("../support/server");
const { openApp, openSettingsTab, modCard } = require("../support/ui");

let app;

test.beforeAll(async () => {
  app = await startApp();
});

test.afterAll(async () => {
  if (app) await app.stop();
});

test("F08 mobile width (390px): no horizontal overflow, modal fits, settings usable", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const errors = await openApp(page, app.url);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
  await expect(page.locator("#btn-patch")).toBeVisible();
  await expect(page.locator("#btn-uninstall")).toBeVisible();
  await expect(page.locator("#mod-search")).toBeVisible();
  await expect(page.locator(".mod-card").first()).toBeVisible();
  const gridColumns = await page.locator("#mod-grid").evaluate((el) => getComputedStyle(el).gridTemplateColumns.split(" ").length);
  expect(gridColumns).toBe(1);

  // details modal fits inside the viewport and its body scrolls
  const card = modCard(page, "Misc Optimization");
  await card.locator(".link-btn").click();
  const modal = page.locator(".modal");
  await expect(modal).toBeVisible();
  const box = await modal.boundingBox();
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(391);
  expect(box.y).toBeGreaterThanOrEqual(0);
  expect(box.y + box.height).toBeLessThanOrEqual(845);
  await page.locator(".modal-close").click();

  // settings pane does not overflow horizontally and large controls stay usable
  await openSettingsTab(page);
  const settingsOverflow = await page.locator("#settings-scroll").evaluate((el) => el.scrollWidth - el.clientWidth);
  expect(settingsOverflow).toBeLessThanOrEqual(1);
  await expect(page.locator('.setting-row[data-key="theme"] select')).toBeVisible();
  const themeBox = await page.locator('.setting-row[data-key="theme"] select').boundingBox();
  expect(themeBox.x + themeBox.width).toBeLessThanOrEqual(391);
  expect(errors).toEqual([]);
});

test("F08 keyboard only: toggle a mod, open/close details, modal focus stays inside", async ({ page }) => {
  const errors = await openApp(page, app.url);
  const card = modCard(page, "Minify Base Attacks");
  // untickable mods are disabled, use a tickable one
  const tickable = modCard(page, "Remove Sprays");
  const checkbox = tickable.locator('input[type="checkbox"]');
  await checkbox.focus();
  await page.keyboard.press("Space");
  await expect(tickable).toHaveClass(/active/);
  await expect(tickable.locator('input[type="checkbox"]')).toBeChecked();
  // focus stays on the toggle after the grid re-renders
  await expect(tickable.locator('input[type="checkbox"]')).toBeFocused();

  const detailsBtn = tickable.locator(".link-btn");
  await detailsBtn.focus();
  await page.keyboard.press("Enter");
  const modal = page.locator(".modal");
  await expect(modal.locator(".modal-title")).toHaveText("Remove Sprays");
  for (let i = 0; i < 8; i += 1) {
    await page.keyboard.press("Tab");
    const inside = await page.evaluate(() => {
      const el = document.querySelector(".modal");
      return Boolean(el && el.contains(document.activeElement));
    });
    expect(inside).toBe(true);
  }
  await page.keyboard.press("Escape");
  await expect(page.locator(".modal-overlay")).toHaveCount(0);
  await expect(detailsBtn).toBeFocused();
  await expect(card).toHaveCount(1);
  // Ctrl+Tab still cycles tabs after closing the dialog
  await page.keyboard.press("Control+Tab");
  await expect(page.locator("#pane-terminal")).toBeVisible();
  expect(errors).toEqual([]);
});

test("F08 settings and terminal pages have no serious axe accessibility violations", async ({ page }) => {
  await openApp(page, app.url);
  await openSettingsTab(page);
  await page.locator("details.advanced summary").click();
  const settingsResults = await new AxeBuilder({ page }).analyze();
  const settingsSerious = settingsResults.violations.filter((v) => ["critical", "serious"].includes(v.impact));
  expect(settingsSerious.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`)).toEqual([]);

  await page.locator('#main-tabs [data-tab="terminal"]').click();
  const terminalResults = await new AxeBuilder({ page }).analyze();
  const terminalSerious = terminalResults.violations.filter((v) => ["critical", "serious"].includes(v.impact));
  expect(terminalSerious.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`)).toEqual([]);
});

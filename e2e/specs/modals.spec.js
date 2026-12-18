const fs = require("fs");
const path = require("path");
const { test, expect } = require("@playwright/test");
const { startApp } = require("../support/server");
const { openApp, waitForApp, modCard } = require("../support/ui");

test("F06 about modal: README and license tabs, escape and focus restore", async ({ page }) => {
  const app = await startApp();
  try {
    const errors = await openApp(page, app.url);
    await page.locator("#btn-about").click();
    const modal = page.locator(".modal");
    await expect(modal.locator(".modal-title")).toHaveText("About dota2-minify-linux");
    await expect(modal.locator(".md")).toContainText("dota2-minify-linux");
    await expect(modal.locator(".about-credits")).toContainText("Egezenn");
    await modal.locator(".about-tabs button", { hasText: "License" }).click();
    await expect(modal.locator(".license-text")).toContainText("GNU GENERAL PUBLIC LICENSE");
    await modal.locator(".about-tabs button", { hasText: "README" }).click();
    await expect(modal.locator(".md")).toContainText(/dota 2 mod patcher/i);
    // close button returns focus to the about button
    await modal.locator(".modal-close").click();
    await expect(page.locator(".modal-overlay")).toHaveCount(0);
    await expect(page.locator("#btn-about")).toBeFocused();
    // Escape closes too
    await page.locator("#btn-about").click();
    await expect(modal.locator(".modal-title")).toHaveText("About dota2-minify-linux");
    await page.keyboard.press("Escape");
    await expect(page.locator(".modal-overlay")).toHaveCount(0);
    expect(errors).toEqual([]);
  } finally {
    await app.stop();
  }
});

test("F06 workshop prompt appears on first launch, can be ignored and reopened from the header", async ({ page }) => {
  const app = await startApp({ ignoreWorkshopPrompt: false });
  try {
    const errors = await openApp(page, app.url);
    const modal = page.locator(".modal");
    await expect(modal.locator(".modal-title")).toHaveText("Workshop Tools are not installed", { timeout: 10000 });
    await expect(modal.locator(".modal-body")).toContainText("resourcecompiler");
    await modal.locator(".modal-foot button", { hasText: "Don't ask again" }).click();
    await expect(page.locator(".modal-overlay")).toHaveCount(0);
    // after reload it stays ignored
    await page.reload({ waitUntil: "domcontentloaded" });
    await waitForApp(page);
    await page.waitForTimeout(1200);
    await expect(page.locator(".modal-overlay")).toHaveCount(0);
    // clicking the header Workshop Tools button opens the prompt again; Later closes it
    await page.locator("#btn-workshop").click();
    await expect(modal.locator(".modal-title")).toHaveText("Workshop Tools are not installed");
    await modal.locator(".modal-foot button", { hasText: "Later" }).click();
    await expect(page.locator(".modal-overlay")).toHaveCount(0);
    expect(errors).toEqual([]);
  } finally {
    await app.stop();
  }
});

test("F06 legacy mods modal imports old folders from a previous installation", async ({ page }) => {
  const app = await startApp({
    beforeStart(home) {
      const legacy = path.join(home, "mods_old_1", "ImportedLegacy");
      fs.mkdirSync(legacy, { recursive: true });
      fs.writeFileSync(path.join(legacy, "manifest.json"), JSON.stringify({ name: "Imported Legacy" }), "utf8");
      fs.writeFileSync(path.join(legacy, "notes.md"), "<!-- lang:en -->\n\nOld mod notes\n", "utf8");
    },
  });
  try {
    const errors = await openApp(page, app.url);
    const modal = page.locator(".modal");
    await expect(modal.locator(".modal-title")).toHaveText("Import old mods", { timeout: 10000 });
    await expect(modal.locator(".modal-list")).toContainText("mods_old_1/ImportedLegacy");
    await modal.locator(".modal-foot button", { hasText: "Import" }).click();
    await expect(page.locator(".modal-overlay")).toHaveCount(0);
    await expect(page.locator(".toast").filter({ hasText: "Old mods imported" })).toBeVisible();
    await expect(page.locator(".mod-card")).toHaveCount(33);
    await page.locator("#mod-search").fill("ImportedLegacy");
    await expect(modCard(page, "ImportedLegacy")).toBeVisible();
    expect(fs.existsSync(path.join(app.home, "mods_old_1"))).toBe(false);
    expect(errors).toEqual([]);
  } finally {
    await app.stop();
  }
});

test("F06 legacy mods modal discard removes old folders", async ({ page }) => {
  const app = await startApp({
    beforeStart(home) {
      const legacy = path.join(home, "mods_old_1", "StaleMod");
      fs.mkdirSync(legacy, { recursive: true });
      fs.writeFileSync(path.join(legacy, "notes.md"), "old", "utf8");
    },
  });
  try {
    await openApp(page, app.url);
    const modal = page.locator(".modal");
    await expect(modal.locator(".modal-title")).toHaveText("Import old mods", { timeout: 10000 });
    await modal.locator(".modal-foot button", { hasText: "Discard" }).click();
    await expect(page.locator(".modal-overlay")).toHaveCount(0);
    await expect(page.locator(".mod-card")).toHaveCount(33);
    expect(fs.existsSync(path.join(app.home, "mods_old_1"))).toBe(false);
  } finally {
    await app.stop();
  }
});

test("F06 modal focus is trapped and escape closes the uninstall dialog", async ({ page }) => {
  const app = await startApp();
  try {
    await openApp(page, app.url);
    await page.locator("#btn-uninstall").click();
    const modal = page.locator(".modal");
    await expect(modal.locator(".modal-title")).toHaveText("Uninstall mods");
    for (let i = 0; i < 10; i += 1) {
      await page.keyboard.press("Tab");
      const inside = await page.evaluate(() => {
        const el = document.querySelector(".modal");
        return Boolean(el && el.contains(document.activeElement));
      });
      expect(inside).toBe(true);
    }
    await page.keyboard.press("Escape");
    await expect(page.locator(".modal-overlay")).toHaveCount(0);
    await expect(page.locator("#btn-uninstall")).toBeFocused();
  } finally {
    await app.stop();
  }
});

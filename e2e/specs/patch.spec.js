const fs = require("fs");
const path = require("path");
const { test, expect } = require("@playwright/test");
const { startApp, inspectPak } = require("../support/server");
const { openApp, modCard } = require("../support/ui");

test.use({ permissions: ["clipboard-read", "clipboard-write"] });

let app;

test.beforeAll(async () => {
  app = await startApp();
});

test.afterAll(async () => {
  if (app) await app.stop();
});

test("F03 core loop: enable a mod, patch, inspect the pak, copy/clear logs and uninstall", async ({ page }) => {
  const errors = await openApp(page, app.url);

  // 1. enable a tickable mod
  const card = modCard(page, "Remove Sprays");
  await expect(card).toBeVisible();
  await card.locator('input[type="checkbox"]').check({ force: true });
  await expect(card).toHaveClass(/active/);
  await expect(page.locator("#mods-meta")).toContainText("1 on");

  // 2. run the patch
  await page.locator("#btn-patch").click();
  await expect(page.locator("#pane-terminal")).toBeVisible();
  await expect(page.locator("#btn-patch")).toBeDisabled();
  await expect(page.locator("#patch-label")).toHaveText("PATCHING...");
  await expect(page.locator(".log-line").filter({ hasText: "Patch successful!" })).toBeVisible({ timeout: 25000 });
  await expect(page.locator("#btn-patch")).toBeEnabled();
  await expect(page.locator("#patch-label")).toHaveText("PATCH");
  await expect(page.locator("#terminal-status")).toHaveText("Idle");

  const terminalText = await page.locator("#terminal-body").innerText();
  expect(terminalText).toContain("Installing Remove Sprays");
  expect(terminalText).toContain("Compiling VPK");
  expect(terminalText).toContain("Patch successful!");

  // 3. the pak was really created with blanked files and metadata
  const pakPath = path.join(app.gameDir, "dota_russian", "pak66_dir.vpk");
  expect(fs.existsSync(pakPath)).toBe(true);
  const info = inspectPak(pakPath);
  expect(info.metadata).toBe(true);
  expect(info.blank_vpcf_ok).toBe(true);
  expect(info.blank_vsnd_ok).toBe(true);
  expect(info.unchanged_files_untouched).toBe(true);

  // 4. copy log, toggle autoscroll, clear terminal
  await page.locator("#terminal-copy").click();
  await expect(page.locator(".toast").filter({ hasText: "Copied to clipboard" })).toBeVisible();
  const clipboard = await page.evaluate(() => navigator.clipboard.readText());
  expect(clipboard).toContain("Patch successful!");
  await page.locator("#terminal-autoscroll").uncheck({ force: true });
  await expect(page.locator("#terminal-autoscroll")).not.toBeChecked();
  await page.locator("#terminal-autoscroll").check({ force: true });
  await page.locator("#terminal-clear").click();
  await expect(page.locator(".terminal-empty")).toBeVisible();
  await expect(page.locator(".log-line")).toHaveCount(0);

  // 5. uninstall modal: cancel keeps the pak
  await page.locator("#btn-uninstall").click();
  await expect(page.locator(".modal-title")).toHaveText("Uninstall mods");
  await expect(page.locator(".check-card")).toContainText("Also wipe the whole language folders");
  await page.locator(".modal-foot button", { hasText: "Cancel" }).click();
  await expect(page.locator(".modal-overlay")).toHaveCount(0);
  expect(fs.existsSync(pakPath)).toBe(true);

  // 6. uninstall for real
  await page.locator("#btn-uninstall").click();
  await page.locator(".modal-foot .btn-danger").click();
  await expect(page.locator("#pane-terminal")).toBeVisible();
  await expect(
    page.locator(".log-line").filter({ hasText: "All paks created by dota2-minify-linux were removed." })
  ).toBeVisible({ timeout: 15000 });
  await expect(page.locator("#btn-patch")).toBeEnabled();
  expect(fs.existsSync(pakPath)).toBe(false);
  expect(errors).toEqual([]);
});

test("F03 patch again writes a pak and survives a page reload", async ({ page }) => {
  await openApp(page, app.url);
  // the state from the previous test is persisted: Remove Sprays is still enabled
  const card = modCard(page, "Remove Sprays");
  await expect(card.locator('input[type="checkbox"]')).toBeChecked();
  await page.locator("#btn-patch").click();
  await expect(page.locator(".log-line").filter({ hasText: "Patch successful!" })).toBeVisible({ timeout: 25000 });
  const pakPath = path.join(app.gameDir, "dota_russian", "pak66_dir.vpk");
  expect(fs.existsSync(pakPath)).toBe(true);
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelectorAll(".mod-card").length > 0 && !document.getElementById("loading-screen"));
  const status = await page.evaluate(async () => await window.pywebview.api.is_patching());
  expect(status).toBe(false);
});

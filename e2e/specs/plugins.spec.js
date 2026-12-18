const { test, expect } = require("@playwright/test");
const { startApp } = require("../support/server");
const { openApp, openSettingsTab, switchTab } = require("../support/ui");

let app;

test.beforeAll(async () => {
  // offline: requests from Python go to a dead local proxy, browser external fetches are aborted
  app = await startApp({ offline: true });
});

test.afterAll(async () => {
  if (app) await app.stop();
});

test("F07 community and D2PFX tabs load inside iframes with working API bridge (offline error states)", async ({ page }) => {
  const errors = await openApp(page, app.url);
  await expect(page.locator('#plugin-tabs [data-tab="community"]')).toBeVisible();
  await expect(page.locator('#plugin-tabs [data-tab="d2pfx"]')).toBeVisible();

  // ---- Community plugin
  await page.locator('#plugin-tabs [data-tab="community"]').click();
  await expect(page.locator("#pane-plugins")).toBeVisible();
  const community = page.frameLocator("#plugin-frame-community");
  await expect(community.locator("#cm-title")).toHaveText("Community");
  await expect(community.locator(".cm-filter")).toHaveCount(4);
  await expect(community.locator(".cm-filter").nth(0)).toContainText("All");
  await expect(community.locator(".cm-filter").nth(1)).toContainText("Mods");
  await expect(community.locator(".cm-filter").nth(2)).toContainText("Themes");
  await expect(community.locator(".cm-filter").nth(3)).toContainText("Plugins");
  await expect(community.locator("#cm-search")).toHaveAttribute("placeholder", "Search packages...");
  await expect(community.locator("#cm-error")).toBeVisible({ timeout: 12000 });
  await expect(community.locator("#cm-error")).toContainText("Could not load the community catalogue:");
  // retry keeps working (shows loading then the error again)
  await community.locator("#cm-error button").click();
  await expect(community.locator("#cm-error button")).toBeVisible({ timeout: 12000 });

  // the iframe can reach the parent's backend API through the proxy
  const bridge = await community.locator("body").evaluate(async () => {
    const api = window.parent.pywebview.api;
    const version = await api.get_version();
    const installed = await api.call_plugin_api("d2pfx", "get_installed_mods");
    return { version, installed };
  });
  expect(bridge.version).toBe("2.0.2");
  expect(bridge.installed).toEqual([]);

  // ---- D2PFX plugin
  await page.locator('#plugin-tabs [data-tab="d2pfx"]').click();
  const d2pfx = page.frameLocator("#plugin-frame-d2pfx");
  await expect(d2pfx.locator("#dp-title")).toHaveText("D2PFX Browser");
  await expect(d2pfx.locator("#dp-mod-search")).toHaveAttribute("placeholder", "Search mods...");
  await expect(d2pfx.locator("#dp-cat-search")).toHaveAttribute("placeholder", "Search categories...");
  await expect(d2pfx.locator("#dp-sort option")).toHaveCount(5);
  await expect(d2pfx.locator("#dp-only-installed")).toBeDisabled();
  await expect(d2pfx.locator("#dp-only-installed")).toContainText("Installed only (0)");
  await expect(d2pfx.locator("#dp-error")).toBeVisible({ timeout: 12000 });
  await expect(d2pfx.locator("#dp-error")).toContainText("Could not load categories:");
  await expect(d2pfx.locator("#dp-error button")).toBeVisible();
  await expect(d2pfx.locator("#dp-scroll")).toContainText("Select a category");
  await d2pfx.locator("#dp-error button").click();
  await expect(d2pfx.locator("#dp-error button")).toBeVisible({ timeout: 12000 });
  expect(errors).toEqual([]);
});

test("F07 plugin interfaces follow the interface language", async ({ page }) => {
  await openApp(page, app.url);
  await openSettingsTab(page);
  await page.locator('.setting-row[data-key="locale"] select').selectOption("ru");
  await expect(page.locator("#pane-settings .section-heading")).toHaveText("Настройки");
  await expect(page.locator('#plugin-tabs [data-tab="community"]')).toContainText("Сообщество");
  await page.locator('#plugin-tabs [data-tab="community"]').click();
  const community = page.frameLocator("#plugin-frame-community");
  await expect(community.locator("#cm-title")).toHaveText("Сообщество");
  await expect(community.locator(".cm-filter").nth(1)).toContainText("Моды");
  await expect(community.locator("#cm-search")).toHaveAttribute("placeholder", "Поиск пакетов...");
  await expect(community.locator("#cm-error")).toContainText("Не удалось загрузить каталог сообщества", { timeout: 12000 });

  await page.locator('#plugin-tabs [data-tab="d2pfx"]').click();
  const d2pfx = page.frameLocator("#plugin-frame-d2pfx");
  await expect(d2pfx.locator("#dp-title")).toHaveText("Браузер D2PFX");
  await expect(d2pfx.locator("#dp-mod-search")).toHaveAttribute("placeholder", "Поиск модов...");
  await expect(d2pfx.locator("#dp-error")).toContainText("Не удалось загрузить категории:", { timeout: 12000 });

  // back to English
  await switchTab(page, "settings");
  await page.locator('.setting-row[data-key="locale"] select').selectOption("en");
  await expect(page.locator("#pane-settings .section-heading")).toHaveText("Settings");
  await expect(community.locator("#cm-title")).toHaveText("Community");
  await expect(d2pfx.locator("#dp-title")).toHaveText("D2PFX Browser");
});

const { test, expect } = require("@playwright/test");
const { startApp } = require("../support/server");
const { openApp, waitForApp, openSettingsTab, switchTab, modCard } = require("../support/ui");

let app;

test.beforeAll(async () => {
  app = await startApp();
});

test.afterAll(async () => {
  if (app) await app.stop();
});

test.describe.configure({ mode: "serial" });

test("F04 application settings: theme, advanced, reset, interface and game language", async ({ page }) => {
  const errors = await openApp(page, app.url);
  await openSettingsTab(page);
  await expect(page.locator(".settings-section-title")).toContainText(["Application settings", "D2PFX settings"]);

  const native = page.locator('.settings-section[data-group="native"]');
  await expect(native.locator(".setting-label").first()).toHaveText("Interface language");
  // combos use human-friendly labels while keeping raw values
  const themeSelect = native.locator('.setting-row[data-key="theme"] select');
  await expect(themeSelect).toHaveValue("dark");
  await expect(themeSelect.locator("option")).toHaveText(["Dark", "Light"]);
  const localeSelect = page.locator('.setting-row[data-key="locale"] select');
  await expect(localeSelect.locator('option[value="ru"]')).toHaveText("Русский");
  const gameSelect = page.locator('.setting-row[data-key="output_locale"] select');
  await expect(gameSelect.locator('option[value="english"]')).toHaveText("English");

  // theme switches immediately and persists
  const themeCss = () => page.locator("#minify-theme").evaluate((el) => el.textContent || "");
  await themeSelect.selectOption("light");
  await expect.poll(themeCss).toContain("color-scheme: light");
  await page.reload({ waitUntil: "domcontentloaded" });
  await waitForApp(page);
  await openSettingsTab(page);
  await expect(page.locator('.setting-row[data-key="theme"] select')).toHaveValue("light");
  expect(await themeCss()).toContain("color-scheme: light");

  // advanced settings
  await page.locator("details.advanced summary").click();
  await expect(page.locator('details.advanced .setting-row[data-key="steam_id"]')).toBeVisible();
  await expect(page.locator('details.advanced .setting-row[data-key="apply_for_all"]')).toBeVisible();
  await expect(page.locator('details.advanced .setting-row[data-key="opt_out_vpk_metadata"]')).toBeVisible();
  await expect(page.locator('details.advanced .setting-row[data-key="non_chunked_vpk"]')).toBeVisible();

  // changing a native setting, then reset restores defaults (patch_on_launch off, theme dark)
  const patchToggle = page.locator('.setting-row[data-key="patch_on_launch"] input[type="checkbox"]');
  await expect(patchToggle).not.toBeChecked();
  await patchToggle.check({ force: true });
  await expect(patchToggle).toBeChecked();
  await page.locator('.settings-section[data-group="native"] .settings-section-head button').click();
  await expect(patchToggle).not.toBeChecked();
  await expect(page.locator('.setting-row[data-key="theme"] select')).toHaveValue("dark");
  await expect.poll(themeCss).toContain("color-scheme: dark");
  await expect(page.locator(".toast").filter({ hasText: "Section reset to defaults" })).toBeVisible();

  // interface language switches the whole UI live and persists
  await page.locator('.setting-row[data-key="locale"] select').selectOption("ru");
  await expect(page.locator("#pane-settings .section-heading")).toHaveText("Настройки");
  await expect(page.locator('#main-tabs [data-tab="mods"]')).toContainText("Моды");
  await expect(page.locator("#patch-label")).toHaveText("ПАТЧИТЬ");
  await expect(page.locator('#plugin-tabs [data-tab="community"]')).toContainText("Сообщество");
  await expect(page.locator(".settings-section-title").first()).toHaveText("Настройки приложения");

  // game language persists across reloads
  await page.locator('.setting-row[data-key="output_locale"] select').selectOption("turkish");
  await page.reload({ waitUntil: "domcontentloaded" });
  await waitForApp(page);
  await openSettingsTab(page);
  await expect(page.locator('.setting-row[data-key="output_locale"] select')).toHaveValue("turkish");
  await expect(page.locator(".section-heading")).toHaveText("Настройки");

  // switch the UI back to English
  await page.locator('.setting-row[data-key="locale"] select').selectOption("en");
  await expect(page.locator("#patch-label")).toHaveText("PATCH");
  await expect(page.locator("#pane-settings .section-heading")).toHaveText("Settings");
  expect(errors).toEqual([]);
});

test("F05 mod settings and plugin settings appear, persist and reset", async ({ page }) => {
  const errors = await openApp(page, app.url);
  await page.locator("#mod-search").fill("Custom Fonts");
  const card = modCard(page, "Custom Fonts");
  await card.locator('input[type="checkbox"]').check({ force: true });
  await expect(card).toHaveClass(/active/);

  await openSettingsTab(page);
  const section = page.locator(".settings-section").filter({ hasText: "Custom Fonts settings" });
  await expect(section).toBeVisible();
  const input = section.locator('.setting-row[data-key="mod:Custom Fonts:font_string"] input');
  await expect(input).toHaveValue("Calibri");
  await expect(section.locator('.setting-row[data-key="mod:Custom Fonts:select_font"] button')).toContainText("Choose custom font file");
  await expect(section.locator(".settings-section-head button")).toContainText("Reset");

  // change a value, blur, reload: value persists
  await input.fill("Inter");
  await input.press("Tab");
  await page.waitForTimeout(250);
  await page.reload({ waitUntil: "domcontentloaded" });
  await waitForApp(page);
  await openSettingsTab(page);
  const sectionAfter = page.locator(".settings-section").filter({ hasText: "Custom Fonts settings" });
  await expect(sectionAfter.locator('.setting-row[data-key="mod:Custom Fonts:font_string"] input')).toHaveValue("Inter");

  // reset mod section restores manifest default
  await sectionAfter.locator(".settings-section-head button").click();
  await expect(sectionAfter.locator('.setting-row[data-key="mod:Custom Fonts:font_string"] input')).toHaveValue("Calibri");

  // disabling the mod hides its settings section
  await switchTab(page, "mods");
  await page.locator("#mod-search").fill("Custom Fonts");
  const cardAfter = modCard(page, "Custom Fonts");
  await cardAfter.locator('input[type="checkbox"]').uncheck({ force: true });
  await expect(cardAfter).not.toHaveClass(/active/);
  await openSettingsTab(page);
  await expect(page.locator(".settings-section").filter({ hasText: "Custom Fonts settings" })).toHaveCount(0);

  // plugin settings (D2PFX): 3 checkboxes, persist across reload
  const pluginSection = page.locator('.settings-section[data-group="plugin-d2pfx"]');
  await expect(pluginSection).toBeVisible();
  await expect(pluginSection.locator(".setting-row")).toHaveCount(3);
  const animeToggle = pluginSection.locator('.setting-row[data-key="d2pfx_filter_anime"] input[type="checkbox"]');
  await expect(animeToggle).not.toBeChecked();
  await animeToggle.check({ force: true });
  await expect(animeToggle).toBeChecked();
  await page.reload({ waitUntil: "domcontentloaded" });
  await waitForApp(page);
  await openSettingsTab(page);
  await expect(
    page.locator('.settings-section[data-group="plugin-d2pfx"] .setting-row[data-key="d2pfx_filter_anime"] input')
  ).toBeChecked();
  expect(errors).toEqual([]);
});

const { expect } = require("@playwright/test");

async function openApp(page, url, options = {}) {
  const errors = [];
  page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() !== "error") return;
    const text = message.text();
    if (/Failed to load resource|ERR_FAILED|ERR_ABORTED|net::ERR|404 \(Not Found\)/i.test(text)) return;
    errors.push(`console: ${text}`);
  });
  if (options.blockExternal !== false) {
    await page.route(/^https?:\/\/(?!127\.0\.0\.1|localhost)/i, (route) => route.abort());
  }
  await page.goto(url, { waitUntil: "domcontentloaded" });
  await waitForApp(page);
  return errors;
}

async function waitForApp(page) {
  await page.waitForFunction(
    () => {
      const loader = document.getElementById("loading-screen");
      return (!loader || loader.classList.contains("fade-out")) && document.querySelectorAll(".mod-card").length > 0;
    },
    null,
    { timeout: 12000 }
  );
}

async function dismissStartupModal(page) {
  const later = page.locator(".modal-foot button", { hasText: /Later|Позже/ });
  if (await later.count()) {
    await later.first().click();
    await expect(page.locator(".modal-overlay")).toHaveCount(0);
  }
}

async function switchTab(page, tabId) {
  await page.locator(`#main-tabs [data-tab="${tabId}"]`).click();
}

async function openSettingsTab(page) {
  await switchTab(page, "settings");
  await expect(page.locator("#pane-settings")).toBeVisible();
  await expect(page.locator(".settings-section").first()).toBeVisible();
}

function modCard(page, name) {
  return page.locator(`.mod-card[data-mod="${name}"]`);
}

module.exports = { openApp, waitForApp, dismissStartupModal, switchTab, openSettingsTab, modCard, expect };

/* dota2-minify-linux main web UI. Runs in pywebview and in --host browser mode. */
(function () {
  "use strict";

  const D2ML = window.D2ML;
  const { call } = D2ML;
  const icons = D2ML.icons;
  const escapeHtml = D2ML.escapeHtml;
  const renderMarkdown = D2ML.renderMarkdown;

  const state = {
    lang: "en",
    dict: {},
    appVersion: "2.0.2",
    themeCss: "",
    activeTab: "mods",
    mods: [],
    modSearch: "",
    logs: [],
    isPatching: false,
    autoScroll: true,
    downloads: [],
    dismissedDownloads: new Set(),
    pluginTabs: [],
    pluginContents: {},
    pluginSignature: "",
    settings: { schema: [], values: {} },
    settingsLoaded: false,
    details: null,
    about: { tab: "readme", readme: "", license: "", loading: false },
    workshopBusy: false,
    pollingTimer: null,
    renderedLogCount: 0,
    renderedLogFirstKey: "",
    renderedLogLastKey: "",
    pluginFramePromises: new Map(),
    updatingSettings: false,
    patchRequestPending: false,
  };

  // ------------------------------------------------------------------ //
  // tiny DOM helpers
  // ------------------------------------------------------------------ //
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [key, value] of Object.entries(attrs)) {
        if (value === undefined || value === null || value === false) continue;
        if (key === "class") node.className = value;
        else if (key === "text") node.textContent = value;
        else if (key === "html") node.innerHTML = value;
        else if (key === "dataset") Object.assign(node.dataset, value);
        else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2).toLowerCase(), value);
        else if (key.startsWith("aria") || key.startsWith("data-") || ["role", "title", "type", "tabindex", "for", "id", "value", "placeholder", "disabled", "checked", "hidden", "selected", "min", "max", "step", "src", "alt", "loading", "decoding", "autocomplete", "spellcheck", "name"].includes(key)) {
          if (value === true) node.setAttribute(key, "");
          else if (value !== false) node.setAttribute(key, String(value));
        } else {
          try { node[key] = value; } catch (_e) { node.setAttribute(key, String(value)); }
        }
      }
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  function icon(name, size = 18) {
    return D2ML.icon(name, size);
  }

  function localizeText(text) {
    if (typeof text !== "string") return "";
    if (text.startsWith("&")) {
      const key = text.slice(1);
      return state.dict[key] || state.dict[text] || key;
    }
    return text;
  }

  function t(key, ...args) {
    let text = state.dict[key];
    if (text === undefined) text = key;
    args.forEach((arg, index) => {
      text = text.replaceAll(`{${index}}`, String(arg));
    });
    return text;
  }

  function formatBytes(bytes) {
    const value = Number(bytes) || 0;
    if (value < 1024) return `${value} B`;
    if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
    return `${(value / (1024 * 1024)).toFixed(1)} MB`;
  }

  function errorMessage(error) {
    if (!error) return "Unknown error";
    if (typeof error === "string") return error;
    return error.message || String(error);
  }

  // ------------------------------------------------------------------ //
  // toasts
  // ------------------------------------------------------------------ //
  function toast(message, type = "info", duration = 3600) {
    const stack = $("#toast-stack");
    if (!stack) return;
    const iconName = type === "error" ? "alert" : type === "success" ? "check" : "info";
    const node = el("div", { class: `toast ${type}`, role: "status" });
    node.innerHTML = icon(iconName, 16);
    node.append(el("span", { text: message }));
    stack.appendChild(node);
    window.setTimeout(() => {
      node.style.opacity = "0";
      node.style.transition = "opacity 180ms ease";
      window.setTimeout(() => node.remove(), 200);
    }, duration);
  }

  // ------------------------------------------------------------------ //
  // theme
  // ------------------------------------------------------------------ //
  function injectThemeIntoFrame(frame, css) {
    try {
      if (!frame || !frame.contentDocument) return;
      const doc = frame.contentDocument;
      const themeCss = css !== undefined ? css : state.themeCss;
      let styleEl = doc.getElementById("minify-theme");
      if (!styleEl) {
        styleEl = doc.createElement("style");
        styleEl.id = "minify-theme";
        (doc.head || doc.documentElement).appendChild(styleEl);
      }
      if (styleEl.textContent !== themeCss) styleEl.textContent = themeCss;
    } catch (_e) {
      /* cross-origin iframe: server-side injection already added the theme */
    }
  }

  async function applyTheme(themeName) {
    try {
      const css = await call("get_theme_css", themeName || null);
      state.themeCss = css || "";
      let styleEl = document.getElementById("minify-theme");
      if (!styleEl) {
        styleEl = document.createElement("style");
        styleEl.id = "minify-theme";
        document.head.appendChild(styleEl);
      }
      styleEl.textContent = state.themeCss;
      $$("iframe.plugin-frame").forEach((frame) => injectThemeIntoFrame(frame, state.themeCss));
    } catch (error) {
      console.error("Could not apply theme:", error);
    }
  }

  async function initTheme() {
    try {
      const initialized = await call("get_state", "system_theme_init");
      if (!initialized) {
        const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
        const initial = prefersDark ? "dark" : "light";
        await call("set_setting", "theme", initial);
        await call("set_state", "system_theme_init", true);
        await applyTheme(initial);
      } else {
        await applyTheme();
      }
    } catch (_error) {
      await applyTheme();
    }
  }

  // ------------------------------------------------------------------ //
  // header + tabs
  // ------------------------------------------------------------------ //
  function applyI18n() {
    $$("[data-i18n]").forEach((node) => {
      node.textContent = t(node.dataset.i18n);
    });
    $$("[data-i18n-title]").forEach((node) => {
      const value = t(node.dataset.i18nTitle);
      node.title = value;
      node.setAttribute("aria-label", value);
    });
    $$("[data-i18n-placeholder]").forEach((node) => {
      node.placeholder = t(node.dataset.i18nPlaceholder);
    });
    $$("[data-i18n-aria]").forEach((node) => {
      node.setAttribute("aria-label", t(node.dataset.i18nAria));
    });
    document.title = "dota2-minify-linux";
  }

  function displayPluginName(plugin) {
    const key = `tab_${plugin.id}`;
    if (state.dict[key]) return state.dict[key];
    return localizeText(plugin.name) || plugin.id;
  }

  function renderHeaderState() {
    $("#version-chip").textContent = state.appVersion;
    const patchBtn = $("#btn-patch");
    const uninstallBtn = $("#btn-uninstall");
    const label = $("#patch-label");
    const busy = state.isPatching || state.workshopBusy;
    patchBtn.disabled = busy;
    uninstallBtn.disabled = busy;
    patchBtn.classList.toggle("busy", busy);
    label.textContent = busy ? t("button_patching") : t("button_patch");
    const dot = $("#terminal-dot");
    const statusText = $("#terminal-status");
    dot.classList.toggle("busy", busy);
    statusText.textContent = busy ? t("status_patching") : t("terminal_status_idle");
    const uninstallLabel = uninstallBtn.querySelector("[data-i18n='button_uninstall']");
    if (uninstallLabel) uninstallLabel.textContent = t("button_uninstall");
  }

  function allTabs() {
    return ["mods", "terminal", "settings", ...state.pluginTabs.map((plugin) => plugin.id)];
  }

  function switchTab(tabId) {
    if (!allTabs().includes(tabId)) tabId = "mods";
    state.activeTab = tabId;
    $$("#main-tabs .tab-btn").forEach((btn) => {
      const active = btn.dataset.tab === tabId;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    $$(".pane").forEach((pane) => {
      pane.classList.remove("active");
      pane.hidden = true;
    });
    if (tabId === "mods") {
      const pane = $("#pane-mods");
      pane.hidden = false;
      pane.classList.add("active");
    } else if (tabId === "terminal") {
      const pane = $("#pane-terminal");
      pane.hidden = false;
      pane.classList.add("active");
      renderTerminal();
      if (state.autoScroll) {
        const body = $("#terminal-body");
        body.scrollTop = body.scrollHeight;
      }
    } else if (tabId === "settings") {
      const pane = $("#pane-settings");
      pane.hidden = false;
      pane.classList.add("active");
      if (!state.settingsLoaded) loadSettings();
    } else {
      const pane = $("#pane-plugins");
      pane.hidden = false;
      pane.classList.add("active");
      const wrap = ensurePluginWrap(tabId);
      $$(".plugin-wrap", pane).forEach((item) => {
        const selected = item.dataset.pluginId === tabId;
        item.hidden = !selected;
        item.style.display = selected ? "flex" : "none";
      });
      if (wrap) {
        const frame = wrap.querySelector("iframe.plugin-frame");
        if (frame) injectThemeIntoFrame(frame);
        else loadPluginFrame(tabId);
      }
    }
    broadcastToPlugins({ type: "TAB_ACTIVE", tab: tabId });
  }

  function cycleTab(forward) {
    const tabs = allTabs();
    const index = tabs.indexOf(state.activeTab);
    const offset = forward ? 1 : -1;
    const next = tabs[(Math.max(index, 0) + offset + tabs.length) % tabs.length];
    switchTab(next);
  }

  function broadcastToPlugins(message) {
    $$("iframe.plugin-frame").forEach((frame) => {
      try {
        frame.contentWindow.postMessage(message, "*");
      } catch (_e) {
        /* ignore */
      }
    });
  }

  // ------------------------------------------------------------------ //
  // plugin tabs
  // ------------------------------------------------------------------ //
  function createPluginWrap(plugin) {
    const wrap = el("div", {
      class: "plugin-wrap",
      dataset: { pluginId: plugin.id },
      style: "display:none;flex-direction:column;width:100%;height:100%;min-height:0;",
    });
    wrap.hidden = true;
    return wrap;
  }

  function ensurePluginWrap(pluginId) {
    const plugin = state.pluginTabs.find((p) => p.id === pluginId);
    if (!plugin) return null;
    const pane = $("#pane-plugins");
    if (!pane) return null;
    let wrap = pane.querySelector(`.plugin-wrap[data-plugin-id="${CSS.escape(pluginId)}"]`);
    if (!wrap) {
      wrap = createPluginWrap(plugin);
      pane.appendChild(wrap);
    }
    return wrap;
  }

  function loadPluginFrame(pluginId) {
    const plugin = state.pluginTabs.find((p) => p.id === pluginId);
    if (!plugin) return Promise.resolve(null);
    let wrap = ensurePluginWrap(pluginId);
    if (!wrap) return Promise.resolve(null);
    const existing = wrap.querySelector("iframe.plugin-frame");
    if (existing) return Promise.resolve(existing);
    if (state.pluginFramePromises.has(pluginId)) return state.pluginFramePromises.get(pluginId);
    const promise = (async () => {
      let content = state.pluginContents[pluginId];
      if (content === undefined) {
        try {
          content = (await call("get_plugin_content", pluginId)) || "";
        } catch (error) {
          console.error(`Plugin content failed for ${pluginId}:`, error);
          content = "";
        }
        state.pluginContents[pluginId] = content;
      }
      if (!state.pluginTabs.some((p) => p.id === pluginId)) return null;
      wrap = ensurePluginWrap(pluginId);
      if (!wrap) return null;
      const loaded = wrap.querySelector("iframe.plugin-frame");
      if (loaded) return loaded;
      const frame = el("iframe", {
        id: `plugin-frame-${pluginId}`,
        class: "plugin-frame",
        title: displayPluginName(plugin),
      });
      frame.setAttribute("allowtransparency", "true");
      if (content) {
        frame.srcdoc = content;
      } else if (plugin.entry_point && !String(plugin.entry_point).startsWith("file://")) {
        frame.src = plugin.entry_point;
      }
      frame.addEventListener("load", () => {
        injectThemeIntoFrame(frame);
        if (state.activeTab === pluginId) {
          try {
            frame.contentWindow.postMessage({ type: "TAB_ACTIVE", tab: pluginId }, "*");
          } catch (_e) {}
        }
        try {
          frame.contentWindow.postMessage({ type: "LOCALE_CHANGED", lang: state.lang, dict: state.dict }, "*");
        } catch (_e) {}
      });
      wrap.appendChild(frame);
      if (state.activeTab === pluginId) {
        wrap.hidden = false;
        wrap.style.display = "flex";
      }
      return frame;
    })();
    state.pluginFramePromises.set(pluginId, promise);
    promise.finally(() => {
      if (state.pluginFramePromises.get(pluginId) === promise) state.pluginFramePromises.delete(pluginId);
    });
    return promise;
  }

  function refreshPluginTabs() {
    const tabs = state.pluginTabs || [];
    const signature = JSON.stringify(tabs.map((p) => [p.id, p.name, p.entry_point || ""]));
    if (signature === state.pluginSignature) {
      renderHeaderState();
      return;
    }
    state.pluginSignature = signature;
    state.pluginContents = {};
    state.pluginFramePromises.clear();
    const header = $("#plugin-tabs");
    const pane = $("#pane-plugins");
    header.innerHTML = "";
    pane.innerHTML = "";
    for (const plugin of tabs) {
      const btn = el("button", {
        class: `tab-btn ${state.activeTab === plugin.id ? "active" : ""}`,
        type: "button",
        role: "tab",
        dataset: { tab: plugin.id },
        "aria-selected": state.activeTab === plugin.id ? "true" : "false",
      });
      btn.innerHTML = icon(plugin.id === "community" ? "puzzle" : plugin.id === "d2pfx" ? "sparkles" : "layers", 16);
      btn.append(el("span", { text: displayPluginName(plugin) }));
      btn.addEventListener("click", () => switchTab(plugin.id));
      header.appendChild(btn);
      pane.appendChild(createPluginWrap(plugin));
    }
    if (state.activeTab !== "mods" && state.activeTab !== "terminal" && state.activeTab !== "settings") {
      if (!tabs.some((p) => p.id === state.activeTab)) state.activeTab = "mods";
      else {
        switchTab(state.activeTab);
        return;
      }
    }
    if (state.activeTab === "mods" || state.activeTab === "terminal" || state.activeTab === "settings") {
      // keep panes right
      switchTab(state.activeTab);
    }
  }

  async function loadPluginTabs() {
    try {
      const tabs = (await call("get_plugin_tabs")) || [];
      state.pluginTabs = Array.isArray(tabs) ? tabs : [];
      refreshPluginTabs();
    } catch (error) {
      console.error("Failed to load plugin tabs:", error);
    }
  }

  // ------------------------------------------------------------------ //
  // mods tab
  // ------------------------------------------------------------------ //
  function initialLetter(name) {
    const cleaned = String(name || "").replace(/^[^a-zA-Z0-9]+/, "");
    return (cleaned.charAt(0) || String(name || "?").charAt(0) || "?").toUpperCase();
  }

  const modCardRecords = new Map();

  function findMod(name) {
    return (state.mods || []).find((mod) => mod.name === name);
  }

  function createModCard(mod) {
    const record = {
      name: mod.name,
      el: null,
      mod: null,
      previewSrc: undefined,
      previewNode: null,
      badges: null,
      badgeSignature: null,
      footerName: null,
      detailsBtn: null,
      checkbox: null,
      thumb: null,
      switchLabel: null,
    };
    const card = el("article", { class: "mod-card", dataset: { mod: mod.name } });
    const thumb = el("button", { class: "mod-thumb", type: "button" });
    const badges = el("div", { class: "mod-badges", "aria-hidden": "true" });
    thumb.appendChild(badges);
    thumb.addEventListener("click", () => {
      const current = findMod(record.name);
      if (!current) return;
      if (current.untickable || current.always) openDetailsModal(current.name);
      else toggleMod(current);
    });

    const footer = el("div", { class: "mod-footer" });
    const footerName = el("span", { class: "mod-name" });
    const actions = el("div", { class: "mod-foot-actions" });
    const detailsBtn = el("button", { class: "link-btn", type: "button" });
    detailsBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      openDetailsModal(record.name);
    });
    actions.appendChild(detailsBtn);

    const switchLabel = el("label", { class: "switch" });
    const checkbox = el("input", { type: "checkbox" });
    checkbox.addEventListener("click", (event) => event.stopPropagation());
    checkbox.addEventListener("change", () => {
      const current = findMod(record.name);
      if (current) toggleMod(current, checkbox.checked);
    });
    switchLabel.appendChild(checkbox);
    switchLabel.appendChild(el("span", { class: "track" }));
    actions.appendChild(switchLabel);
    footer.appendChild(footerName);
    footer.appendChild(actions);
    card.appendChild(thumb);
    card.appendChild(footer);

    record.el = card;
    record.thumb = thumb;
    record.badges = badges;
    record.footerName = footerName;
    record.detailsBtn = detailsBtn;
    record.checkbox = checkbox;
    record.switchLabel = switchLabel;
    updateModCard(record, mod);
    return record;
  }

  function updateModCard(record, mod) {
    record.mod = mod;
    const locked = !!mod.untickable;
    const active = !!mod.enabled && !locked;
    const displayName = mod.display_name || mod.name;
    const nextClass = `mod-card ${active ? "active" : "off"} ${locked ? "locked" : ""} ${mod.always ? "always" : ""}`;
    if (record.el.className !== nextClass) record.el.className = nextClass;
    const badgeText = [mod.always ? t("label_always_on") : null, locked ? t("label_needs_workshop") : null]
      .filter(Boolean)
      .join(", ");
    const thumbLabel = badgeText ? `${displayName} — ${badgeText}` : displayName;
    record.thumb.setAttribute("aria-label", thumbLabel);
    record.thumb.title = thumbLabel;

    const nextPreview = mod.preview === undefined ? record.previewSrc : mod.preview;
    if (nextPreview !== record.previewSrc) {
      record.previewSrc = nextPreview;
      if (record.previewNode) record.previewNode.remove();
      if (nextPreview) {
        record.previewNode = el("img", {
          class: "mod-preview",
          src: nextPreview,
          alt: "",
          loading: "lazy",
          decoding: "async",
        });
      } else {
        record.previewNode = el("div", {
          class: "mod-preview-placeholder",
          text: initialLetter(displayName),
          "aria-hidden": "true",
        });
      }
      record.thumb.insertBefore(record.previewNode, record.badges);
    } else if (!nextPreview && record.previewNode) {
      if (record.previewNode.classList.contains("mod-preview-placeholder")) {
        record.previewNode.textContent = initialLetter(displayName);
      }
    }

    const badgeSignature = `${mod.always ? 1 : 0}|${locked ? 1 : 0}|${t("label_always_on")}|${t("label_needs_workshop")}`;
    if (badgeSignature !== record.badgeSignature) {
      record.badgeSignature = badgeSignature;
      record.badges.innerHTML = "";
      if (mod.always) record.badges.appendChild(el("span", { class: "badge badge-always", text: t("label_always_on") }));
      if (locked) {
        const lockBadge = el("span", { class: "badge badge-lock" });
        lockBadge.innerHTML = `${icon("lock", 11)}<span>${escapeHtml(t("label_needs_workshop"))}</span>`;
        record.badges.appendChild(lockBadge);
      }
    }

    record.footerName.textContent = displayName;
    record.footerName.title = displayName;
    record.detailsBtn.textContent = t("button_details");
    record.switchLabel.title = t("label_enabled") + " / " + t("label_disabled");
    record.checkbox.checked = active;
    record.checkbox.disabled = !!mod.always || locked;
    record.checkbox.setAttribute("aria-label", `${t("label_enabled")}: ${displayName}`);
  }

  function renderMods() {
    const grid = $("#mod-grid");
    const empty = $("#mods-empty");
    const meta = $("#mods-meta");
    const query = state.modSearch.trim().toLowerCase();
    const mods = state.mods || [];
    const seen = new Set();
    const visibleNodes = [];
    for (const mod of mods) {
      seen.add(mod.name);
      let record = modCardRecords.get(mod.name);
      if (!record) {
        record = createModCard(mod);
        modCardRecords.set(mod.name, record);
      } else {
        updateModCard(record, mod);
      }
      if (!query || `${mod.display_name || ""} ${mod.name}`.toLowerCase().includes(query)) {
        visibleNodes.push(record.el);
      }
    }
    for (const [name, record] of modCardRecords) {
      if (!seen.has(name)) {
        record.el.remove();
        modCardRecords.delete(name);
      }
    }
    const currentNodes = Array.from(grid.children);
    if (currentNodes.length !== visibleNodes.length || currentNodes.some((node, index) => node !== visibleNodes[index])) {
      const fragment = document.createDocumentFragment();
      for (const node of visibleNodes) fragment.appendChild(node);
      grid.replaceChildren(fragment);
    }
    const enabledCount = mods.filter((mod) => mod.enabled).length;
    meta.innerHTML = "";
    meta.append(el("span", { text: t("mods_count", mods.length) }));
    meta.append(el("span", { class: "meta-pill accent", text: t("mods_enabled_count", enabledCount) }));
    $("#mod-search-clear").hidden = !state.modSearch;

    if (!visibleNodes.length) {
      grid.hidden = true;
      empty.hidden = false;
      $("#mods-empty-title").textContent = mods.length ? t("mods_search_empty_title") : t("mods_none").split(".")[0];
      $("#mods-empty-body").textContent = mods.length ? t("mods_search_empty_body") : t("mods_none");
      $("#mods-empty-clear").hidden = !mods.length || !query;
      return;
    }
    grid.hidden = false;
    empty.hidden = true;
  }

  function rememberModFocus() {
    const active = document.activeElement;
    if (!active || !active.closest) return null;
    const card = active.closest(".mod-card");
    if (!card) return null;
    let kind = null;
    if (active.matches && active.matches('input[type="checkbox"]')) kind = "checkbox";
    else if (active.classList.contains("link-btn")) kind = "details";
    else if (active.classList.contains("mod-thumb")) kind = "thumb";
    return kind ? { mod: card.dataset.mod, kind } : null;
  }

  function restoreModFocus(token) {
    if (!token) return;
    const card = document.querySelector(`.mod-card[data-mod="${CSS.escape(token.mod)}"]`);
    if (!card) return;
    const selector = token.kind === "checkbox" ? 'input[type="checkbox"]' : token.kind === "details" ? ".link-btn" : ".mod-thumb";
    const target = card.querySelector(selector);
    if (!target || target.disabled) return;
    try {
      target.focus({ preventScroll: true });
    } catch (_e) {}
  }

  async function toggleMod(mod, forced) {
    if (mod.always || mod.untickable) return;
    const next = typeof forced === "boolean" ? forced : !mod.enabled;
    if (next === mod.enabled) return;
    const focusToken = rememberModFocus() || { mod: mod.name, kind: "checkbox" };
    mod.enabled = next;
    renderMods();
    restoreModFocus(focusToken);
    try {
      await call("set_mods", { [mod.name]: next });
      await Promise.all([refreshMods(false), refreshSettings(true)]);
    } catch (error) {
      mod.enabled = !next;
      renderMods();
      restoreModFocus(focusToken);
      toast(`${t("toast_request_failed")}: ${errorMessage(error)}`, "error");
    }
  }

  async function refreshMods(includePreviews = false) {
    const focusToken = rememberModFocus();
    try {
      const previousPreviews = new Map((state.mods || []).map((mod) => [mod.name, mod.preview]));
      const mods = await call("get_mods", includePreviews);
      let list = Array.isArray(mods) ? mods : [];
      if (!includePreviews) {
        let needsPreviews = false;
        list = list.map((item) => {
          if (!Object.prototype.hasOwnProperty.call(item, "preview")) {
            if (!previousPreviews.has(item.name)) needsPreviews = true;
            return {
              ...item,
              preview: previousPreviews.has(item.name) ? previousPreviews.get(item.name) : null,
            };
          }
          return item;
        });
        if (needsPreviews) {
          const full = await call("get_mods");
          if (Array.isArray(full)) list = full;
        }
      }
      state.mods = list;
      renderMods();
      restoreModFocus(focusToken);
    } catch (error) {
      console.error("Failed to refresh mods:", error);
    }
  }

  // ------------------------------------------------------------------ //
  // terminal
  // ------------------------------------------------------------------ //
  function logEntryKey(entry) {
    if (!entry) return "";
    return `${entry.timestamp || ""}\u0000${entry.type || ""}\u0000${entry.text || ""}`;
  }

  function addLogLine(entry) {
    const type = entry.type || "info";
    const line = el("div", { class: `log-line log-${type}` });
    line.appendChild(el("span", { class: "log-time", text: `[${entry.timestamp || ""}]` }));
    line.appendChild(el("span", { class: "log-text", text: entry.text || "" }));
    return line;
  }

  function resetTerminalRender() {
    state.renderedLogCount = 0;
    state.renderedLogFirstKey = "";
    state.renderedLogLastKey = "";
    const body = $("#terminal-body");
    if (body) body.innerHTML = "";
  }

  function renderTerminal() {
    const body = $("#terminal-body");
    if (!body) return;
    const logs = state.logs || [];
    const autoscroll = $("#terminal-autoscroll");
    if (autoscroll) autoscroll.checked = state.autoScroll;
    const count = state.renderedLogCount;
    const firstKey = logs.length ? logEntryKey(logs[0]) : "";
    const lastKey = logs.length ? logEntryKey(logs[logs.length - 1]) : "";
    let changed = false;

    if (!logs.length) {
      if (count !== 0 || !body.querySelector(".terminal-empty")) {
        body.innerHTML = "";
        body.appendChild(el("div", { class: "terminal-empty", text: t("terminal_empty") }));
        changed = true;
      }
      state.renderedLogCount = 0;
      state.renderedLogFirstKey = "";
      state.renderedLogLastKey = "";
    } else {
      const canAppend =
        count > 0 &&
        count <= logs.length &&
        firstKey === state.renderedLogFirstKey &&
        logEntryKey(logs[count - 1]) === state.renderedLogLastKey;
      if (canAppend) {
        if (count < logs.length) {
          const emptyNode = body.querySelector(".terminal-empty");
          if (emptyNode) emptyNode.remove();
          const fragment = document.createDocumentFragment();
          for (let i = count; i < logs.length; i += 1) fragment.appendChild(addLogLine(logs[i]));
          body.appendChild(fragment);
          changed = true;
        }
        state.renderedLogCount = logs.length;
        state.renderedLogLastKey = lastKey;
      } else {
        body.innerHTML = "";
        const fragment = document.createDocumentFragment();
        for (const entry of logs) fragment.appendChild(addLogLine(entry));
        body.appendChild(fragment);
        state.renderedLogCount = logs.length;
        state.renderedLogFirstKey = firstKey;
        state.renderedLogLastKey = lastKey;
        changed = true;
      }
    }
    if (changed && state.autoScroll) body.scrollTop = body.scrollHeight;
    renderHeaderState();
  }

  // ------------------------------------------------------------------ //
  // downloads
  // ------------------------------------------------------------------ //
  function renderDownloads() {
    const stack = $("#download-stack");
    if (!stack) return;
    stack.innerHTML = "";
    for (const item of state.downloads) {
      if (state.dismissedDownloads.has(item.id)) continue;
      const total = Number(item.total_bytes) || 0;
      const downloaded = Number(item.downloaded_bytes) || 0;
      const percent = total > 0 ? Math.min(100, Math.round((downloaded / total) * 100)) : 0;
      const status = item.status || "downloading";
      const node = el("div", {
        class: `download-item ${status} ${total === 0 && status === "downloading" ? "indeterminate" : ""}`,
      });
      const head = el("div", { class: "download-head" });
      head.appendChild(el("span", { class: "download-name", text: item.name || item.id || "Download" }));
      const closeBtn = el("button", { class: "download-close", type: "button", "aria-label": t("button_dismiss") });
      closeBtn.innerHTML = icons.x;
      closeBtn.addEventListener("click", () => dismissDownload(item.id));
      head.appendChild(closeBtn);
      node.appendChild(head);
      const bar = el("div", { class: "download-bar" });
      const fill = el("div", { class: "download-bar-fill" });
      fill.style.width = `${percent}%`;
      bar.appendChild(fill);
      node.appendChild(bar);
      const meta = el("div", { class: "download-meta" });
      let statusText = t("status_downloading");
      if (status === "finished") statusText = "✓";
      else if (status === "error") statusText = item.error || t("toast_request_failed");
      else if (total > 0) statusText = `${formatBytes(downloaded)} / ${formatBytes(total)}`;
      meta.appendChild(el("span", { text: total > 0 && status === "downloading" ? `${percent}%` : "" }));
      meta.appendChild(el("span", { text: statusText }));
      node.appendChild(meta);
      stack.appendChild(node);
    }
  }

  function dismissDownload(id) {
    state.dismissedDownloads.add(id);
    state.downloads = state.downloads.filter((item) => item.id !== id);
    renderDownloads();
  }

  function upsertDownload(data) {
    if (!data || !data.id) return;
    const index = state.downloads.findIndex((item) => item.id === data.id);
    if (index === -1) {
      state.downloads.push({ ...data });
    } else {
      const previous = state.downloads[index];
      const merged = { ...previous, ...data };
      if (
        previous.name === merged.name &&
        previous.downloaded_bytes === merged.downloaded_bytes &&
        previous.total_bytes === merged.total_bytes &&
        previous.status === merged.status &&
        previous.error === merged.error
      ) {
        return;
      }
      state.downloads[index] = merged;
    }
    renderDownloads();
    if (data.status === "finished" || data.status === "error") {
      const id = data.id;
      window.setTimeout(() => dismissDownload(id), 4000);
    }
  }

  function mergeDownloads(list) {
    if (!Array.isArray(list)) return;
    const knownStatus = new Map(state.downloads.map((d) => [d.id, d.status]));
    for (const item of list) {
      if (!item || !item.id) continue;
      const previous = knownStatus.get(item.id);
      upsertDownload(item);
      if ((item.status === "finished" || item.status === "error") && previous && previous === "downloading") {
        // upsertDownload already scheduled dismissal
      }
    }
  }

  // ------------------------------------------------------------------ //
  // settings tab
  // ------------------------------------------------------------------ //
  async function loadSettings() {
    try {
      if (state.updatingSettings) return;
      state.updatingSettings = true;
      const res = await call("get_settings");
      state.settings = res && res.schema ? res : { schema: [], values: {} };
      state.settingsLoaded = true;
      renderSettings();
    } catch (error) {
      console.error("Failed to load settings:", error);
      toast(`${t("toast_request_failed")}: ${errorMessage(error)}`, "error");
    } finally {
      state.updatingSettings = false;
    }
  }

  async function refreshSettings(render = true) {
    try {
      const res = await call("get_settings");
      state.settings = res && res.schema ? res : { schema: [], values: {} };
      state.settingsLoaded = true;
      if (render) renderSettings();
    } catch (error) {
      console.error("Failed to refresh settings:", error);
    }
  }

  function settingText(item) {
    return localizeText(item.text || item.key);
  }

  function renderSettings() {
    const container = $("#settings-sections");
    container.innerHTML = "";
    const schema = state.settings.schema || [];
    const values = state.settings.values || {};
    const native = schema.filter((item) => !item.mod && !item.plugin);
    const groups = [];
    const nativeBasic = native.filter((item) => !item.advanced);
    const nativeAdvanced = native.filter((item) => item.advanced);
    if (nativeBasic.length || nativeAdvanced.length) {
      groups.push({ id: "native", kind: "native", title: t("settings_section_app"), icon: "sliders", items: nativeBasic, advanced: nativeAdvanced });
    }
    const modOrder = [];
    const modMap = new Map();
    for (const item of schema.filter((i) => i.mod)) {
      if (!modMap.has(item.mod)) {
        modMap.set(item.mod, { id: `mod-${item.mod}`, kind: "mod", mod: item.mod, title: t("settings_section_mod", item.mod_display_name || item.mod), icon: "layers", items: [] });
        modOrder.push(item.mod);
      }
      modMap.get(item.mod).items.push(item);
    }
    for (const mod of modOrder) groups.push(modMap.get(mod));
    const pluginOrder = [];
    const pluginMap = new Map();
    for (const item of schema.filter((i) => i.plugin)) {
      if (!pluginMap.has(item.plugin)) {
        const tab = state.pluginTabs.find((p) => p.id === item.plugin);
        const name = tab ? displayPluginName(tab) : item.plugin;
        pluginMap.set(item.plugin, { id: `plugin-${item.plugin}`, kind: "plugin", plugin: item.plugin, title: t("settings_section_plugin", name), icon: "puzzle", items: [] });
        pluginOrder.push(item.plugin);
      }
      pluginMap.get(item.plugin).items.push(item);
    }
    for (const pluginKey of pluginOrder) groups.push(pluginMap.get(pluginKey));

    $("#settings-empty").hidden = groups.length > 0;
    for (const group of groups) {
      const section = el("section", { class: "settings-section", dataset: { group: group.id } });
      const head = el("div", { class: "settings-section-head" });
      const title = el("h3", { class: "settings-section-title" });
      title.innerHTML = icon(group.icon, 16);
      title.append(el("span", { text: group.title }));
      head.appendChild(title);
      if (group.kind === "native" || group.kind === "mod") {
        const resetBtn = el("button", { class: "btn btn-sm btn-ghost", type: "button" });
        resetBtn.innerHTML = `${icon("refresh", 13)}<span>${escapeHtml(t("button_reset"))}</span>`;
        resetBtn.addEventListener("click", () => resetSection(group));
        head.appendChild(resetBtn);
      }
      section.appendChild(head);
      const body = el("div", { class: "settings-section-body" });
      for (const item of group.items) body.appendChild(buildSettingRow(item, values[item.value_key], group));
      if (group.advanced && group.advanced.length) {
        const adv = el("details", { class: "advanced" });
        const summary = el("summary", { text: t("label_advanced") });
        adv.appendChild(summary);
        for (const item of group.advanced) adv.appendChild(buildSettingRow(item, values[item.value_key], group));
        body.appendChild(adv);
      }
      section.appendChild(body);
      container.appendChild(section);
    }
  }

  function buildSettingRow(item, value, group) {
    const row = el("div", { class: "setting-row", dataset: { key: item.value_key } });
    const labelWrap = el("div", { class: "setting-label-wrap" });
    const label = el("span", { class: "setting-label", text: settingText(item) });
    labelWrap.appendChild(label);
    if (item.force) labelWrap.appendChild(el("span", { class: "setting-hint", text: t("settings_force_hint") }));
    if (item.type === "button") {
      // button-only rows: label on the left, action button on the right
    }
    const control = el("div", { class: "setting-control" });
    control.appendChild(buildSettingControl(item, value, group));
    row.appendChild(labelWrap);
    row.appendChild(control);
    return row;
  }

  function parseNumber(item, raw) {
    const num = item.var_type === "float" ? parseFloat(raw) : parseInt(raw, 10);
    return Number.isFinite(num) ? num : item.default;
  }

  function saveSetting(item, value, group) {
    const work = (async () => {
      try {
        if (group.kind === "mod") await call("set_setting", item.key, value, group.mod);
        else await call("set_setting", item.key, value);
        state.settings.values[item.value_key] = value;
        broadcastToPlugins({ type: "SETTINGS_CHANGED", key: item.key, value });
        if (group.kind === "native") await afterNativeSetting(item.key, value);
      } catch (error) {
        toast(`${t("settings_failed")}: ${errorMessage(error)}`, "error");
        await refreshSettings(true);
      }
    })();
    return work;
  }

  async function afterNativeSetting(key, value) {
    if (key === "theme") {
      await applyTheme(value);
    } else if (key === "locale") {
      await changeLocale(value);
    } else if (key === "output_locale") {
      await refreshMods();
    }
  }

  async function changeLocale(lang) {
    try {
      await call("set_locale", lang);
      state.lang = lang;
      const dict = await call("get_localization", lang);
      state.dict = dict || {};
      applyI18n();
      renderHeaderState();
      updatePluginTabLabels();
      renderMods();
      resetTerminalRender();
      renderTerminal();
      renderSettings();
      renderDownloads();
      if (state.details) {
        openDetailsModal(state.details.name, true);
      }
      broadcastToPlugins({ type: "LOCALE_CHANGED", lang, dict: state.dict });
    } catch (error) {
      toast(`${t("toast_request_failed")}: ${errorMessage(error)}`, "error");
    }
  }

  function updatePluginTabLabels() {
    state.pluginTabs.forEach((plugin) => {
      const btn = $(`#plugin-tabs .tab-btn[data-tab="${CSS.escape(plugin.id)}"]`);
      if (btn) {
        const span = btn.querySelector("span:last-child");
        if (span) span.textContent = displayPluginName(plugin);
      }
      const frame = document.getElementById(`plugin-frame-${plugin.id}`);
      if (frame) frame.title = displayPluginName(plugin);
    });
  }

  function prettyOptionLabel(item, rawValue, rawLabel) {
    if (typeof rawValue === "object" && rawValue !== null) return String(rawLabel ?? "");
    const value = String(rawValue ?? "");
    if (item && item.key === "locale") {
      const names = { en: "English", ru: "Русский", es: "Español", tr: "Türkçe", uk: "Українська" };
      if (names[value]) return names[value];
      return value.toUpperCase();
    }
    const text = String(rawLabel ?? value);
    if (!text) return text;
    return text.charAt(0).toUpperCase() + text.slice(1);
  }

  function buildSettingControl(item, value, group) {
    if (item.type === "checkbox") {
      const label = el("label", { class: "switch" });
      const input = el("input", { type: "checkbox", checked: !!value, "aria-label": settingText(item) });
      input.addEventListener("change", () => saveSetting(item, input.checked, group));
      label.appendChild(input);
      label.appendChild(el("span", { class: "track" }));
      return label;
    }
    if (item.type === "inputbox" || item.type === "text") {
      const input = el("input", { class: "setting-input", type: "text", value: value ?? "", "aria-label": settingText(item), spellcheck: "false", autocomplete: "off" });
      input.addEventListener("change", () => saveSetting(item, input.value, group));
      return input;
    }
    if (item.type === "combo") {
      const select = el("select", { class: "setting-select", "aria-label": settingText(item) });
      const items = item.items || [];
      for (const option of items) {
        const optValue = typeof option === "object" && option !== null ? option.value : option;
        const optLabel = typeof option === "object" && option !== null ? option.label : option;
        const opt = el("option", { value: String(optValue), text: prettyOptionLabel(item, optValue, optLabel) });
        if (String(optValue) === String(value)) opt.selected = true;
        select.appendChild(opt);
      }
      if (!items.some((option) => String(typeof option === "object" ? option.value : option) === String(value)) && value !== undefined && value !== null && value !== "") {
        const opt = el("option", { value: String(value), text: prettyOptionLabel(item, value, value), selected: true });
        select.appendChild(opt);
      }
      select.addEventListener("change", () => saveSetting(item, select.value, group));
      return select;
    }
    if (item.type === "number") {
      const input = el("input", {
        class: "setting-input",
        type: "number",
        value: value ?? item.default ?? 0,
        step: item.step ?? (item.var_type === "float" ? 0.1 : 1),
        "aria-label": settingText(item),
      });
      if (item.min !== undefined) input.min = item.min;
      if (item.max !== undefined) input.max = item.max;
      input.addEventListener("change", () => saveSetting(item, parseNumber(item, input.value), group));
      return input;
    }
    if (item.type === "slider") {
      const wrap = el("div", { class: "range-wrap" });
      const input = el("input", {
        type: "range",
        min: item.min ?? 0,
        max: item.max ?? 100,
        step: item.step ?? (item.var_type === "float" ? 0.1 : 1),
        value: value ?? item.default ?? item.min ?? 0,
        "aria-label": settingText(item),
      });
      const out = el("span", { class: "range-value", text: String(value ?? item.default ?? item.min ?? 0) });
      input.addEventListener("input", () => {
        out.textContent = input.value;
      });
      input.addEventListener("change", () => {
        const parsed = parseNumber(item, input.value);
        out.textContent = String(parsed);
        saveSetting(item, parsed, group);
      });
      wrap.appendChild(input);
      wrap.appendChild(out);
      return wrap;
    }
    if (item.type === "color") {
      const wrap = el("div", { class: "color-wrap" });
      const current = String(value || item.default || "#000000ff");
      const picker = el("input", { type: "color", value: /^#[0-9a-fA-F]{6}/.test(current) ? current.slice(0, 7) : "#000000", "aria-label": settingText(item) });
      const text = el("input", { class: "setting-input", type: "text", value: current, "aria-label": settingText(item), spellcheck: "false", autocomplete: "off" });
      picker.addEventListener("change", () => {
        const alpha = /^#[0-9a-fA-F]{8}$/.test(text.value.trim()) ? text.value.trim().slice(7) : "";
        const next = picker.value + alpha;
        text.value = next;
        saveSetting(item, next, group);
      });
      text.addEventListener("change", () => {
        if (/^#[0-9a-fA-F]{6}/.test(text.value.trim())) picker.value = text.value.trim().slice(0, 7);
        saveSetting(item, text.value.trim(), group);
      });
      wrap.appendChild(picker);
      wrap.appendChild(text);
      return wrap;
    }
    if (item.type === "list") {
      const wrap = el("div", { class: "list-editor" });
      const list = Array.isArray(value) ? [...value] : Array.isArray(item.default) ? [...item.default] : [];
      const commit = async (next) => {
        list.length = 0;
        list.push(...next);
        await saveSetting(item, [...next], group);
        renderSettings();
      };
      for (let index = 0; index < list.length; index += 1) {
        const entry = list[index];
        const row = el("div", { class: "list-item" });
        row.appendChild(el("span", { text: String(entry) }));
        const removeBtn = el("button", { class: "btn btn-sm btn-ghost", type: "button", text: t("button_remove") });
        removeBtn.addEventListener("click", () => {
          const next = list.filter((_, i) => i !== index);
          commit(next);
        });
        row.appendChild(removeBtn);
        wrap.appendChild(row);
      }
      const addRow = el("div", { class: "list-add" });
      const addInput = el("input", { class: "setting-input", type: "text", placeholder: t("placeholder_add_item"), "aria-label": t("placeholder_add_item") });
      const addBtn = el("button", { class: "btn btn-sm", type: "button", text: t("button_add") });
      const addItem = () => {
        const text = addInput.value.trim();
        if (!text) return;
        commit([...list, text]);
      };
      addBtn.addEventListener("click", addItem);
      addInput.addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
          event.preventDefault();
          addItem();
        }
      });
      addRow.appendChild(addInput);
      addRow.appendChild(addBtn);
      wrap.appendChild(addRow);
      return wrap;
    }
    if (item.type === "button") {
      const btn = el("button", { class: "btn btn-sm", type: "button" });
      btn.innerHTML = `${icon("play", 13)}<span>${escapeHtml(settingText(item))}</span>`;
      btn.addEventListener("click", async () => {
        if (state.isPatching) return;
        btn.disabled = true;
        try {
          if (group.kind === "mod") {
            state.autoScroll = true;
            const ok = await call("run_mod_function", group.mod, item.key);
            if (ok) {
              toast(t("toast_function_done"), "success");
            } else {
              toast(t("toast_function_failed"), "error");
            }
            await Promise.all([refreshSettings(true), refreshMods()]);
          }
        } catch (error) {
          toast(`${t("toast_function_failed")}: ${errorMessage(error)}`, "error");
        } finally {
          btn.disabled = false;
        }
      });
      return btn;
    }
    return el("span", { class: "setting-hint", text: String(value ?? "") });
  }

  async function resetSection(group) {
    try {
      if (group.kind === "native") await call("reset_native_settings");
      else if (group.kind === "mod") await call("reset_mod_settings", group.mod);
      await Promise.all([refreshSettings(true), refreshMods(), applyTheme()]);
      toast(t("settings_reset_done"), "success");
    } catch (error) {
      toast(`${t("toast_request_failed")}: ${errorMessage(error)}`, "error");
    }
  }

  // ------------------------------------------------------------------ //
  // modal system
  // ------------------------------------------------------------------ //
  let currentModal = null;
  let lastFocusedBeforeModal = null;

  function showModal(config) {
    if (currentModal) closeModal(false, true);
    lastFocusedBeforeModal = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    currentModal = config;
    renderModal();
  }

  function updateModal(patch) {
    if (!currentModal) return;
    Object.assign(currentModal, patch);
    renderModal();
  }

  function refreshModal() {
    if (currentModal) renderModal();
  }

  function closeModal(invokeOnClose = true, silent = false) {
    if (!currentModal) return;
    const modal = currentModal;
    currentModal = null;
    const root = $("#modal-root");
    root.innerHTML = "";
    document.removeEventListener("keydown", modalKeydown, true);
    if (invokeOnClose && typeof modal.onClose === "function") {
      try {
        modal.onClose();
      } catch (error) {
        console.error(error);
      }
    }
    if (!silent && lastFocusedBeforeModal && document.body.contains(lastFocusedBeforeModal)) {
      try {
        lastFocusedBeforeModal.focus({ preventScroll: true });
      } catch (_e) {}
    }
    lastFocusedBeforeModal = null;
  }

  function renderModal() {
    if (!currentModal) return;
    const config = currentModal;
    const root = $("#modal-root");
    root.innerHTML = "";
    const overlay = el("div", { class: "modal-overlay", role: "presentation" });
    const modal = el("div", {
      class: `modal modal-${config.size || "sm"}`,
      role: "dialog",
      "aria-modal": "true",
      "aria-labelledby": "modal-title",
    });
    const head = el("div", { class: "modal-head" });
    const title = el("h2", { class: "modal-title", id: "modal-title" });
    title.innerHTML = icon(config.icon || "info", 18);
    title.append(el("span", { text: config.title || "" }));
    head.appendChild(title);
    if (config.dismissible !== false) {
      const closeBtn = el("button", { class: "modal-close", type: "button", "aria-label": t("button_close") });
      closeBtn.innerHTML = icons.x;
      closeBtn.addEventListener("click", () => closeModal(true));
      head.appendChild(closeBtn);
    }
    modal.appendChild(head);
    const body = el("div", { class: "modal-body", id: "modal-body" });
    const bodyContent = typeof config.body === "function" ? config.body() : config.body;
    if (bodyContent instanceof Node) body.appendChild(bodyContent);
    else if (bodyContent) body.innerHTML = String(bodyContent);
    modal.appendChild(body);
    const foot = el("div", { class: "modal-foot", id: "modal-foot" });
    const footerItems = typeof config.footer === "function" ? config.footer() : config.footer;
    if (Array.isArray(footerItems)) {
      for (const item of footerItems) {
        if (item) foot.appendChild(item);
      }
    } else if (footerItems instanceof Node) {
      foot.appendChild(footerItems);
    }
    if (foot.childElementCount) modal.appendChild(foot);
    overlay.appendChild(modal);
    if (config.dismissible !== false) {
      overlay.addEventListener("mousedown", (event) => {
        if (event.target === overlay) closeModal(true);
      });
    }
    root.appendChild(overlay);
    document.addEventListener("keydown", modalKeydown, true);
    window.setTimeout(() => {
      const focusTarget =
        modal.querySelector("[data-autofocus]") ||
        modal.querySelector(".modal-body button, .modal-body input, .modal-body select, .modal-body textarea") ||
        modal.querySelector(".modal-foot .btn-primary, .modal-foot .btn-danger, .modal-foot button") ||
        modal.querySelector(".modal-close");
      if (focusTarget) {
        try {
          focusTarget.focus({ preventScroll: true });
        } catch (_e) {}
      }
    }, 0);
  }

  function modalKeydown(event) {
    if (!currentModal) return;
    if (event.key === "Escape") {
      if (currentModal.dismissible !== false) {
        event.preventDefault();
        event.stopPropagation();
        closeModal(true);
      }
      return;
    }
    if (event.key === "Tab") {
      const modal = $("#modal-root .modal");
      if (!modal) return;
      const focusable = $$('button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])', modal).filter(
        (node) => node.offsetParent !== null || node === document.activeElement
      );
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
  }

  function modalButton(label, className, handler, options = {}) {
    const attrs = { class: `btn ${className || ""}`.trim(), type: "button" };
    if (options.autofocus) attrs["data-autofocus"] = "true";
    if (options.id) attrs.id = options.id;
    if (options.icon) {
      const btn = el("button", attrs);
      btn.innerHTML = icon(options.icon, 15);
      btn.append(el("span", { text: label }));
      btn.addEventListener("click", handler);
      return btn;
    }
    const btn = el("button", attrs, label);
    btn.addEventListener("click", handler);
    return btn;
  }

  // ------------------------------------------------------------------ //
  // mod details modal
  // ------------------------------------------------------------------ //
  function methodIcon(method) {
    if (method.type === "tree") return "folder";
    if (method.type === "python") return "terminal";
    if (method.name === "styling.css") return "image";
    if (method.name === "manifest.json") return "sliders";
    return "file";
  }

  function countTree(node) {
    if (node.type === "file") return 1;
    return (node.children || []).reduce((sum, child) => sum + countTree(child), 0);
  }

  function buildTree(node, depth = 0) {
    if (node.type === "directory") {
      const details = el("details");
      details.open = depth < 2;
      const summary = el("summary");
      summary.innerHTML = `${icon("folderOpen", 14)}<span>${escapeHtml(node.name || "root")}</span>`;
      const count = countTree(node);
      summary.appendChild(el("span", { class: "tree-size", text: `${count} file${count === 1 ? "" : "s"}` }));
      details.appendChild(summary);
      const children = el("div", { class: "tree-children" });
      for (const child of node.children || []) children.appendChild(buildTree(child, depth + 1));
      details.appendChild(children);
      return details;
    }
    const item = el("div", { class: "tree-item" });
    item.innerHTML = `${icon("file", 14)}<span>${escapeHtml(node.name || "")}</span>`;
    item.appendChild(el("span", { class: "tree-size", text: formatBytes(node.size) }));
    return item;
  }

  function buildViewer(method) {
    const viewer = el("div", { class: "viewer" });
    const head = el("div", { class: "viewer-head" });
    head.appendChild(el("span", { text: method.name || "" }));
    head.appendChild(el("span", { text: method.badge || "" }));
    viewer.appendChild(head);
    const body = el("div", { class: "viewer-body" });
    if (method.type === "tree") {
      const tree = el("div", { class: "tree" });
      tree.appendChild(buildTree(method.tree || { name: method.name, type: "directory", children: [] }, 0));
      body.appendChild(tree);
    } else {
      const content = method.content ?? "";
      if (!String(content).trim()) {
        body.appendChild(el("div", { class: "viewer-empty", text: t("label_empty_file") }));
      } else {
        body.appendChild(el("pre", { class: "code-block", text: String(content) }));
      }
    }
    viewer.appendChild(body);
    return viewer;
  }

  function buildDetailsBody() {
    const details = state.details;
    if (!details) return el("div");
    if (details.loading) {
      return el("div", { class: "modal-loading" }, el("span", { class: "spinner" }), el("span", { text: t("label_loading") }));
    }
    if (details.error) {
      return el("p", { class: "modal-text", text: details.error });
    }
    const data = details.data || {};
    const wrap = el("div");
    if (data.preview) {
      wrap.appendChild(el("img", { class: "details-preview", src: data.preview, alt: `${data.display_name || data.name || ""} preview` }));
    }
    wrap.appendChild(el("div", { class: "details-section-title", text: t("label_notes") }));
    const notes = el("div", { class: "details-notes md" });
    if (data.notes) notes.innerHTML = renderMarkdown(data.notes);
    else notes.appendChild(el("p", { class: "modal-text", text: t("label_no_notes") }));
    wrap.appendChild(notes);

    const methods = data.methods || [];
    if (methods.length) {
      wrap.appendChild(el("div", { class: "details-section-title", text: t("label_mod_files") }));
      const pills = el("div", { class: "method-pills", role: "tablist" });
      for (const method of methods) {
        const pill = el("button", {
          class: `method-pill ${details.method === method.name ? "active" : ""}`,
          type: "button",
          role: "tab",
          "aria-selected": details.method === method.name ? "true" : "false",
        });
        pill.innerHTML = `${icon(methodIcon(method), 13)}<span>${escapeHtml(method.name)}</span>`;
        if (method.badge) pill.appendChild(el("span", { class: "method-badge", text: method.badge }));
        pill.addEventListener("click", () => {
          details.method = method.name;
          refreshModal();
        });
        pills.appendChild(pill);
      }
      wrap.appendChild(pills);
      const activeMethod = methods.find((method) => method.name === details.method) || methods[0];
      wrap.appendChild(buildViewer(activeMethod));
    }
    return wrap;
  }

  async function openDetailsModal(name, silent = false) {
    if (!silent) state.details = { name, data: null, loading: true, method: null, error: null };
    else if (state.details) state.details = { ...state.details, loading: false };
    if (!silent) {
      showModal({
        title: localizeText(name),
        icon: "layers",
        size: "xl",
        dismissible: true,
        body: buildDetailsBody,
        footer: () => [modalButton(t("button_close"), "", () => closeModal(true))],
        onClose: () => {
          state.details = null;
        },
      });
    } else {
      refreshModal();
    }
    try {
      const data = await call("get_mod_details", name, state.lang);
      if (!state.details || state.details.name !== name) return;
      state.details.data = data;
      state.details.loading = false;
      state.details.method = data.methods && data.methods.length ? data.methods[0].name : null;
      updateModal({ title: data.display_name || localizeText(name) });
    } catch (error) {
      if (!state.details || state.details.name !== name) return;
      state.details.loading = false;
      state.details.error = `${t("toast_request_failed")}: ${errorMessage(error)}`;
      refreshModal();
    }
  }

  // ------------------------------------------------------------------ //
  // uninstall / workshop / legacy / about / update / announcements
  // ------------------------------------------------------------------ //
  function openUninstallModal() {
    if (state.isPatching) return;
    let removeAll = false;
    showModal({
      title: t("modal_uninstall_title"),
      icon: "trash",
      size: "sm",
      body: () => {
        const wrap = el("div");
        wrap.appendChild(el("p", { class: "modal-text", text: t("modal_uninstall_message") }));
        const checkCard = el("label", { class: "check-card" });
        const checkbox = el("input", { type: "checkbox", checked: removeAll });
        checkbox.addEventListener("change", () => {
          removeAll = checkbox.checked;
        });
        checkCard.appendChild(checkbox);
        checkCard.appendChild(el("span", { text: t("modal_uninstall_remove_everything") }));
        wrap.appendChild(checkCard);
        return wrap;
      },
      footer: () => [
        modalButton(t("modal_uninstall_cancel"), "", () => closeModal(true)),
        modalButton(t("modal_uninstall_confirm"), "btn-danger", () => {
          const removeEverything = removeAll;
          closeModal(false);
          handleUninstallConfirm(removeEverything);
        }),
      ],
    });
  }

  function openWorkshopNeededModal() {
    showModal({
      title: t("modal_workshop_needed_title"),
      icon: "wrench",
      size: "md",
      body: () => el("p", { class: "modal-text", text: t("modal_workshop_needed_message") }),
      footer: () => [
        modalButton(t("modal_workshop_cancel"), "", () => closeModal(true)),
        modalButton(t("button_skip"), "", () => {
          closeModal(true);
          triggerPatch();
        }),
        modalButton(t("modal_workshop_extract"), "btn-primary", () => {
          closeModal(true);
          handleWorkshopExtract();
        }, { autofocus: true }),
      ],
    });
  }

  function openWorkshopDownloadModal() {
    showModal({
      title: t("modal_workshop_download_title"),
      icon: "download",
      size: "md",
      body: () => el("p", { class: "modal-text", text: t("modal_workshop_download_message") }),
      footer: () => [
        modalButton(t("modal_workshop_download_ignore"), "btn-ghost", async () => {
          try {
            await call("set_state", "ignore_workshop_download", true);
          } catch (_e) {}
          closeModal(true);
        }),
        modalButton(t("modal_workshop_download_later"), "", () => closeModal(true)),
        modalButton(t("modal_workshop_download_confirm"), "btn-primary", async () => {
          closeModal(true);
          await downloadWorkshopTools();
        }, { autofocus: true }),
      ],
    });
  }

  async function downloadWorkshopTools() {
    if (state.workshopBusy) return;
    state.workshopBusy = true;
    state.autoScroll = true;
    switchTab("terminal");
    renderHeaderState();
    try {
      const ok = await call("download_workshop_tools");
      if (ok) {
        toast(t("toast_workshop_installed"), "success");
        await refreshMods();
      } else {
        toast(t("toast_workshop_download_failed"), "error");
      }
    } catch (error) {
      toast(`${t("toast_workshop_download_failed")}: ${errorMessage(error)}`, "error");
    } finally {
      state.workshopBusy = false;
      renderHeaderState();
    }
  }

  async function checkLegacyMods() {
    try {
      const entries = await call("get_legacy_mods");
      if (!Array.isArray(entries) || !entries.length) return false;
      showModal({
        title: t("modal_legacy_title"),
        icon: "folder",
        size: "md",
        dismissible: false,
        body: () => {
          const wrap = el("div");
          wrap.appendChild(el("p", { class: "modal-text", text: t("modal_legacy_message") }));
          const list = el("ul", { class: "modal-list" });
          entries.forEach((entry) => list.appendChild(el("li", { text: entry })));
          wrap.appendChild(list);
          return wrap;
        },
        footer: () => [
          modalButton(t("button_discard"), "btn-ghost", () => finishLegacyMods(false)),
          modalButton(t("button_import"), "btn-primary", () => finishLegacyMods(true), { autofocus: true }),
        ],
      });
      return true;
    } catch (error) {
      console.error("Legacy mod check failed:", error);
      return false;
    }
  }

  async function finishLegacyMods(importMods) {
    closeModal(false);
    try {
      await call("import_legacy_mods", importMods);
      if (importMods) {
        toast(t("toast_import_done"), "success");
        await Promise.all([refreshMods(), refreshSettings(true)]);
      }
    } catch (error) {
      toast(`${t("toast_request_failed")}: ${errorMessage(error)}`, "error");
    }
    checkWorkshopPrompt();
  }

  function openAboutModal() {
    state.about = { tab: "readme", readme: "", license: "", loading: true };
    showModal({
      title: t("modal_about_title"),
      icon: "info",
      size: "lg",
      body: buildAboutBody,
      footer: () => [modalButton(t("button_close"), "", () => closeModal(true))],
    });
    (async () => {
      try {
        const res = await call("get_readme_content");
        state.about.readme = (res && res.readme) || "";
        state.about.license = (res && res.license) || "";
      } catch (error) {
        state.about.readme = "";
        state.about.license = "";
      }
      state.about.loading = false;
      if (currentModal && currentModal.title === t("modal_about_title")) refreshModal();
    })();
  }

  function buildAboutBody() {
    const wrap = el("div");
    const tabs = el("div", { class: "about-tabs" });
    for (const [key, label] of [["readme", t("modal_about_readme")], ["license", t("modal_about_license")]]) {
      const btn = el("button", { class: `method-pill ${state.about.tab === key ? "active" : ""}`, type: "button", text: label });
      btn.addEventListener("click", () => {
        state.about.tab = key;
        refreshModal();
      });
      tabs.appendChild(btn);
    }
    wrap.appendChild(tabs);
    if (state.about.loading) {
      wrap.appendChild(el("div", { class: "modal-loading" }, el("span", { class: "spinner" }), el("span", { text: t("label_loading") })));
      return wrap;
    }
    if (state.about.tab === "readme") {
      const md = el("div", { class: "md" });
      md.innerHTML = renderMarkdown(state.about.readme || "dota2-minify-linux");
      wrap.appendChild(md);
    } else {
      wrap.appendChild(el("div", { class: "license-text", text: state.about.license || "GPL-3.0-or-later" }));
    }
    wrap.appendChild(el("div", { class: "about-credits", text: t("modal_about_credits") }));
    return wrap;
  }

  // ---- announcements + updates --------------------------------------
  function announcementId(ann) {
    if (!ann || !ann.time) return "";
    return String(ann.time).replace(/[-+]/g, "").split("=")[0].trim();
  }

  function announcementTimeOk(timeStr) {
    if (!timeStr) return false;
    const now = Math.floor(Date.now() / 1000);
    const str = String(timeStr).trim();
    try {
      if (str.includes("-")) return now <= parseInt(str.replace("-", "").trim(), 10);
      if (str.includes("+")) return now >= parseInt(str.replace("+", "").trim(), 10);
      if (str.includes("=")) {
        const [a, b] = str.split("=");
        return now >= parseInt(a.trim(), 10) && now <= parseInt(b.trim(), 10);
      }
      return true;
    } catch (_e) {
      return false;
    }
  }

  function announcementVersionOk(versions, current) {
    if (!versions || (Array.isArray(versions) && !versions.length)) return true;
    if (!current) return true;
    const allowed = Array.isArray(versions) ? versions.map((v) => String(v).trim()) : String(versions).split(",").map((v) => v.trim());
    return allowed.some((v) => current === v || current.startsWith(v));
  }

  async function fetchWithTimeout(url, options = {}, timeout = 4000) {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), timeout);
    try {
      return await fetch(url, { ...options, signal: controller.signal });
    } finally {
      window.clearTimeout(timer);
    }
  }

  async function checkAnnouncements() {
    try {
      const res = await fetchWithTimeout("https://raw.githubusercontent.com/xf1n3/dota2-minify-linux/main/docs/announcements.json", { headers: { Accept: "application/json" } });
      if (!res.ok) return false;
      const data = await res.json();
      if (!Array.isArray(data) || !data.length) return false;
      const seen = (await call("get_state", "announcements_seen")) || [];
      const pending = data.filter((ann) => {
        if (!ann || typeof ann !== "object" || !ann.text || !ann.time) return false;
        const id = announcementId(ann);
        if (!id || (Array.isArray(seen) && seen.includes(id))) return false;
        if (!announcementTimeOk(ann.time)) return false;
        if (!announcementVersionOk(ann.versions, state.appVersion)) return false;
        return true;
      });
      if (!pending.length) return false;
      const ids = pending.map(announcementId).filter(Boolean);
      showModal({
        title: t("modal_announcement_title"),
        icon: "sparkles",
        size: "md",
        body: () => {
          const wrap = el("div");
          for (const ann of pending) {
            const block = el("div", { class: "details-notes md", style: "margin-bottom:10px;" });
            if (ann.title) block.appendChild(el("h3", { text: ann.title }));
            block.appendChild(el("p", { text: ann.text }));
            const urls = Array.isArray(ann.urls) ? ann.urls : ann.url ? [ann.url] : [];
            for (const url of urls) {
              const btn = modalButton(url, "btn-sm", () => call("open_url", url), { icon: "external" });
              btn.style.marginTop = "6px";
              block.appendChild(btn);
            }
            wrap.appendChild(block);
          }
          return wrap;
        },
        footer: () => [
          modalButton(t("modal_announcement_close"), "btn-primary", async () => {
            try {
              const currentSeen = (await call("get_state", "announcements_seen")) || [];
              const merged = Array.from(new Set([...(Array.isArray(currentSeen) ? currentSeen : []), ...ids]));
              await call("set_state", "announcements_seen", merged);
            } catch (_e) {}
            closeModal(false);
            await checkUpdatesAndWorkshop();
          }, { autofocus: true }),
        ],
        onClose: () => {
          checkUpdatesAndWorkshop();
        },
      });
      return true;
    } catch (_error) {
      return false;
    }
  }

  function cleanVersion(v) {
    return String(v || "").replace(/^(?:minify-?|v)+/i, "").trim();
  }

  function compareVersions(a, b) {
    const parse = (value) => {
      const [main, ...preParts] = cleanVersion(value).split("-");
      return { nums: main.split(".").map((n) => parseInt(n, 10) || 0), pre: preParts.join("-") };
    };
    const p1 = parse(a);
    const p2 = parse(b);
    const length = Math.max(p1.nums.length, p2.nums.length);
    for (let i = 0; i < length; i += 1) {
      const x = p1.nums[i] || 0;
      const y = p2.nums[i] || 0;
      if (x > y) return 1;
      if (x < y) return -1;
    }
    if (!p1.pre && p2.pre) return 1;
    if (p1.pre && !p2.pre) return -1;
    if (p1.pre && p2.pre) return p1.pre.localeCompare(p2.pre);
    return 0;
  }

  async function checkUpdates() {
    try {
      let frozen = false;
      try {
        frozen = await call("is_frozen");
      } catch (_e) {
        frozen = false;
      }
      if (!frozen) return false;
      const optIntoRcs = Boolean(state.settings.values && state.settings.values.opt_into_rcs);
      const res = await fetchWithTimeout("https://api.github.com/repos/xf1n3/dota2-minify-linux/releases?per_page=10", {
        headers: { Accept: "application/vnd.github+json" },
      });
      if (!res.ok) return false;
      const releases = await res.json();
      if (!Array.isArray(releases) || !releases.length) return false;
      const ignored = await call("get_state", "ignored_update");
      const current = state.appVersion;
      for (const rel of releases) {
        if (!rel || typeof rel !== "object") continue;
        const remote = cleanVersion(rel.tag_name || "");
        if (!remote) continue;
        const isPre = Boolean(rel.prerelease);
        const currentIsPre = String(current).toLowerCase().includes("rc");
        if (isPre && !optIntoRcs && !currentIsPre) continue;
        if (compareVersions(remote, current) > 0) {
          if (ignored && cleanVersion(ignored) === remote) return false;
          const title = rel.name || `Release v${remote}`;
          const body = rel.body || "";
          const url = rel.html_url || "https://github.com/xf1n3/dota2-minify-linux/releases";
          showModal({
            title: t("modal_update_title"),
            icon: "download",
            size: "md",
            body: () => {
              const wrap = el("div");
              wrap.appendChild(el("p", { class: "modal-text", text: t("modal_update_message", remote) }));
              if (title) wrap.appendChild(el("p", { class: "modal-text", text: title }));
              if (body) {
                const md = el("div", { class: "details-notes md" });
                md.innerHTML = renderMarkdown(body);
                wrap.appendChild(md);
              }
              return wrap;
            },
            footer: () => [
              modalButton(t("modal_update_ignore"), "btn-ghost", async () => {
                try {
                  await call("set_state", "ignored_update", remote);
                } catch (_e) {}
                closeModal(false);
                checkWorkshopPrompt();
              }),
              modalButton(t("modal_update_later"), "", () => {
                closeModal(false);
                checkWorkshopPrompt();
              }),
              modalButton(t("button_open_releases"), "btn-primary", () => {
                call("perform_update", url);
                closeModal(false);
                checkWorkshopPrompt();
              }, { autofocus: true }),
            ],
            onClose: () => {
              checkWorkshopPrompt();
            },
          });
          return true;
        }
      }
      return false;
    } catch (_error) {
      return false;
    }
  }

  async function checkUpdatesAndWorkshop() {
    const showedUpdate = await checkUpdates();
    if (!showedUpdate) await checkWorkshopPrompt();
  }

  async function checkWorkshopPrompt() {
    try {
      const installed = await call("is_workshop_installed");
      if (installed === false) {
        const ignored = await call("get_state", "ignore_workshop_download");
        if (!ignored) openWorkshopDownloadModal();
      }
    } catch (error) {
      console.error("Workshop availability check failed:", error);
    }
  }

  async function runStartupChecks() {
    const showedLegacy = await checkLegacyMods();
    if (showedLegacy) return;
    const showedAnnouncement = await checkAnnouncements();
    if (showedAnnouncement) return;
    await checkUpdatesAndWorkshop();
  }

  // ------------------------------------------------------------------ //
  // patch / uninstall actions
  // ------------------------------------------------------------------ //
  function triggerPatch() {
    if (state.isPatching) return;
    state.isPatching = true;
    state.patchRequestPending = true;
    state.autoScroll = true;
    switchTab("terminal");
    renderHeaderState();
    call("start_patch")
      .then((res) => {
        if (res && res.status === "already_running") {
          state.isPatching = true;
          renderHeaderState();
        }
      })
      .catch((error) => {
        state.isPatching = false;
        renderHeaderState();
        toast(`${t("toast_request_failed")}: ${errorMessage(error)}`, "error");
      })
      .finally(() => {
        state.patchRequestPending = false;
      });
  }

  async function handlePatch() {
    if (state.isPatching) return;
    try {
      const needsWorkshop = await call("check_workshop_tools_needed");
      if (needsWorkshop) {
        openWorkshopNeededModal();
        return;
      }
    } catch (error) {
      console.error("Workshop tools check failed:", error);
    }
    triggerPatch();
  }

  async function handleWorkshopExtract() {
    if (state.isPatching) return;
    state.isPatching = true;
    state.autoScroll = true;
    switchTab("terminal");
    renderHeaderState();
    try {
      await call("extract_workshop_tools");
    } catch (error) {
      console.error("Workshop extraction failed:", error);
    }
    state.isPatching = false;
    triggerPatch();
  }

  function handleUninstallConfirm(removeEverything) {
    if (state.isPatching) return;
    state.isPatching = true;
    state.patchRequestPending = true;
    state.autoScroll = true;
    switchTab("terminal");
    renderHeaderState();
    call("start_uninstall", removeEverything)
      .then((res) => {
        if (res && res.status === "already_running") {
          state.isPatching = true;
          renderHeaderState();
        }
      })
      .catch((error) => {
        state.isPatching = false;
        renderHeaderState();
        toast(`${t("toast_request_failed")}: ${errorMessage(error)}`, "error");
      })
      .finally(() => {
        state.patchRequestPending = false;
      });
  }

  let refreshAfterTaskTimer = null;
  function refreshAfterTask() {
    if (refreshAfterTaskTimer) return;
    refreshAfterTaskTimer = window.setTimeout(async () => {
      refreshAfterTaskTimer = null;
      await Promise.all([refreshMods(false), refreshSettings(true)]);
    }, 120);
  }

  // ------------------------------------------------------------------ //
  // backend events + polling
  // ------------------------------------------------------------------ //
  function setupGlobalHooks() {
    window.onLogReceived = (entry) => {
      if (!entry) return;
      if (entry.type === "clear") {
        state.logs = [];
      } else {
        state.logs.push(entry);
      }
      renderTerminal();
    };
    window.onPatchStatusChange = (status) => {
      const wasBusy = state.isPatching;
      state.isPatching = Boolean(status);
      renderHeaderState();
      if (wasBusy && !state.isPatching) refreshAfterTask();
    };
    window.onDownloadProgress = (data) => {
      upsertDownload(data);
    };
    window.onModsRefreshed = () => {
      refreshMods();
    };
  }

  function startHostedPolling() {
    if (!D2ML.isHosted() || state.pollingTimer) return;
    let pollInFlight = false;
    state.pollingTimer = window.setInterval(async () => {
      if (pollInFlight || !window.pywebview || !window.pywebview.api) return;
      pollInFlight = true;
      try {
        const [logs, downloads, patching] = await Promise.all([
          call("get_logs").catch(() => null),
          call("get_downloads").catch(() => null),
          call("is_patching").catch(() => state.isPatching),
        ]);
        if (Array.isArray(logs)) {
          state.logs = logs;
          renderTerminal();
        }
        if (Array.isArray(downloads)) mergeDownloads(downloads);
        if (typeof patching === "boolean" && !state.workshopBusy && !state.patchRequestPending) {
          const wasBusy = state.isPatching;
          if (patching !== state.isPatching) {
            state.isPatching = patching;
            renderHeaderState();
          }
          if (wasBusy && !patching) refreshAfterTask();
        }
      } catch (_error) {
        /* backend might be shutting down */
      } finally {
        pollInFlight = false;
      }
    }, 650);
  }

  function handlePluginMessage(event) {
    const data = event && event.data;
    if (!data || typeof data !== "object") return;
    if (data.type === "CYCLE_TAB") cycleTab(data.forward !== false);
    else if (data.type === "REFRESH_MODS") {
      refreshMods();
      refreshSettings(true);
    } else if (data.type === "REFRESH_PLUGIN_TABS") {
      state.pluginSignature = "";
      loadPluginTabs();
    } else if (data.type === "REFRESH_THEME") {
      applyTheme();
    }
  }

  function handleGlobalKeydown(event) {
    if (event.ctrlKey && event.key === "Tab") {
      event.preventDefault();
      event.stopPropagation();
      cycleTab(!event.shiftKey);
    }
  }

  // ------------------------------------------------------------------ //
  // static wiring
  // ------------------------------------------------------------------ //
  function wireStaticEvents() {
    $("#brand-logo").innerHTML = icons.logo;
    $("#btn-workshop").innerHTML = icon("wrench", 19);
    $("#btn-debug").innerHTML = icon("bug", 19);
    $("#btn-config").innerHTML = icon("folder", 19);
    $("#btn-about").innerHTML = icon("info", 19);
    $("#btn-github").innerHTML = icon("github", 19);
    $("#btn-docs").innerHTML = icon("book", 19);
    $("#btn-shutdown").innerHTML = icon("power", 19);
    if (D2ML.isHosted()) $("#btn-shutdown").hidden = false;

    $$("[data-icon]").forEach((node) => {
      const name = node.dataset.icon;
      if (!node.dataset.icon) return;
      if (name === "search" || name === "trash" || name === "copy" || name === "refresh" || name === "play" || name === "layers") {
        node.innerHTML = icons[name] || "";
      } else if (!node.querySelector("svg")) {
        node.innerHTML = icons[name] || "";
      }
    });
    $("#mod-search-clear").innerHTML = icons.x;
    $$("#main-tabs .tab-btn").forEach((btn) => {
      const span = btn.querySelector(".tab-icon");
      if (span && span.dataset.icon) span.innerHTML = icons[span.dataset.icon] || "";
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });
    $$(".primary-actions .tab-icon, .btn-sm .tab-icon").forEach((span) => {
      if (span && span.dataset.icon) span.innerHTML = icons[span.dataset.icon] || "";
    });
    void icons; // keep reference for future use

    $("#btn-patch").addEventListener("click", handlePatch);
    $("#btn-uninstall").addEventListener("click", openUninstallModal);
    $("#btn-workshop").addEventListener("click", async () => {
      try {
        const installed = await call("is_workshop_installed");
        if (!installed) {
          openWorkshopDownloadModal();
          return;
        }
        const needed = await call("check_workshop_tools_needed");
        toast(needed ? t("toast_workshop_extract_needed") : t("toast_workshop_installed"), needed ? "info" : "success");
      } catch (error) {
        toast(`${t("toast_request_failed")}: ${errorMessage(error)}`, "error");
      }
    });
    $("#btn-debug").addEventListener("click", async () => {
      try {
        const res = await call("create_debug_zip");
        if (res && res.success) toast(t("toast_debug_zip_ok"), "success");
        else toast(t("toast_debug_zip_failed"), "error");
      } catch (error) {
        toast(`${t("toast_debug_zip_failed")}: ${errorMessage(error)}`, "error");
      }
    });
    $("#btn-config").addEventListener("click", () => call("open_config_directory").catch(() => {}));
    $("#btn-about").addEventListener("click", openAboutModal);
    $("#btn-github").addEventListener("click", () => call("open_url", "https://github.com/xf1n3/dota2-minify-linux").catch(() => {}));
    $("#btn-docs").addEventListener("click", () => call("open_url", "https://github.com/xf1n3/dota2-minify-linux#readme").catch(() => {}));
    $("#btn-shutdown").addEventListener("click", () => {
      call("shutdown_host").catch(() => {});
      document.body.innerHTML = `<div style="display:flex;align-items:center;justify-content:center;height:100vh;font-family:sans-serif;color:#888">${escapeHtml(t("tooltip_close_server"))} ✓</div>`;
    });

    $("#mod-search").addEventListener("input", (event) => {
      state.modSearch = event.target.value || "";
      renderMods();
    });
    $("#mod-search-clear").addEventListener("click", () => {
      state.modSearch = "";
      $("#mod-search").value = "";
      renderMods();
      $("#mod-search").focus();
    });
    $("#mods-empty-clear").addEventListener("click", () => {
      state.modSearch = "";
      $("#mod-search").value = "";
      renderMods();
    });
    $("#terminal-autoscroll").addEventListener("change", (event) => {
      state.autoScroll = event.target.checked;
      if (state.autoScroll) {
        const body = $("#terminal-body");
        body.scrollTop = body.scrollHeight;
      }
    });
    $("#terminal-copy").addEventListener("click", async () => {
      const text = state.logs.map((entry) => `[${entry.timestamp || ""}] ${entry.text || ""}`).join("\n");
      try {
        await navigator.clipboard.writeText(text);
        toast(t("toast_copied"), "success");
      } catch (_error) {
        const area = document.createElement("textarea");
        area.value = text;
        document.body.appendChild(area);
        area.select();
        try {
          document.execCommand("copy");
          toast(t("toast_copied"), "success");
        } catch (_e2) {}
        area.remove();
      }
    });
    $("#terminal-clear").addEventListener("click", async () => {
      try {
        await call("clear_logs");
      } catch (_e) {}
      state.logs = [];
      renderTerminal();
    });
    $("#settings-refresh").addEventListener("click", async () => {
      await Promise.all([loadSettings(), refreshMods(), loadPluginTabs()]);
      toast(t("toast_reload_done"), "success", 1800);
    });
    window.addEventListener("message", handlePluginMessage);
    window.addEventListener("keydown", handleGlobalKeydown);
  }

  function dismissLoader() {
    const loader = document.getElementById("loading-screen");
    if (!loader) return;
    loader.classList.add("fade-out");
    window.setTimeout(() => loader.remove(), 260);
    document.body.classList.add("loaded");
  }

  function renderAll() {
    applyI18n();
    renderHeaderState();
    renderMods();
    renderTerminal();
    renderSettings();
    renderDownloads();
    switchTab(state.activeTab || "mods");
  }

  // ------------------------------------------------------------------ //
  // boot
  // ------------------------------------------------------------------ //
  function whenApiReady() {
    return new Promise((resolve) => {
      let done = false;
      const finish = () => {
        if (done) return;
        done = true;
        resolve();
      };
      if (window.pywebview && window.pywebview.api) {
        finish();
        return;
      }
      window.addEventListener("pywebviewready", finish, { once: true });
      const started = Date.now();
      const poll = () => {
        if (done) return;
        if (window.pywebview && window.pywebview.api) {
          finish();
          return;
        }
        if (Date.now() - started > 12000) {
          finish();
          return;
        }
        window.setTimeout(poll, 60);
      };
      window.setTimeout(poll, 60);
    });
  }

  async function loadInitialData() {
    try {
      const version = await call("get_version");
      if (version) state.appVersion = String(version).trim();
    } catch (_e) {}
    try {
      const lang = (await call("get_current_locale")) || "en";
      state.lang = lang;
      state.dict = (await call("get_localization", lang)) || {};
    } catch (error) {
      console.error("Localization failed:", error);
    }
    const results = await Promise.allSettled([
      call("get_logs"),
      call("is_patching"),
      call("get_mods"),
    ]);
    if (results[0].status === "fulfilled" && Array.isArray(results[0].value)) state.logs = results[0].value;
    if (results[1].status === "fulfilled") state.isPatching = Boolean(results[1].value);
    if (results[2].status === "fulfilled" && Array.isArray(results[2].value)) state.mods = results[2].value;
    await loadPluginTabs();
  }

  async function boot() {
    wireStaticEvents();
    setupGlobalHooks();
    try {
      await whenApiReady();
      await initTheme();
      await loadInitialData();
      renderAll();
      dismissLoader();
      startHostedPolling();
      if (!state.dict || !Object.keys(state.dict).length) {
        toast("Localization failed to load", "error");
      }
      loadSettings().catch(() => {});
      window.setTimeout(() => {
        runStartupChecks().catch((error) => console.error(error));
      }, 350);
    } catch (error) {
      console.error("Boot failed:", error);
      dismissLoader();
      const app = document.getElementById("app");
      if (app) {
        app.innerHTML = `<div class="empty-state" style="height:100vh"><span class="empty-icon">${icons.alert}</span><h2>UI failed to start</h2><p>${escapeHtml(errorMessage(error))}</p></div>`;
      }
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();

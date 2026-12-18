/* Bridge between the web UI and the Python backend.
 * - Inside pywebview, window.pywebview.api is injected by the runtime.
 * - In --host mode we expose a fetch-based proxy at window.pywebview.api so the
 *   same code (and plugin iframes) can call the backend. */
(function () {
  const hosted = typeof window.__D2ML_TOKEN__ === "string" && window.__D2ML_TOKEN__.length > 0;

  async function httpCall(method, args) {
    const response = await fetch("/api", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-D2ML-Token": window.__D2ML_TOKEN__ || "",
      },
      body: JSON.stringify({ method, args: args || [] }),
    });
    let payload = null;
    try {
      payload = await response.json();
    } catch (error) {
      throw new Error(`Bad response from local server (${response.status})`);
    }
    if (!response.ok || (payload && payload.error)) {
      throw new Error((payload && payload.error) || `Request failed (${response.status})`);
    }
    return payload ? payload.result : null;
  }

  if (hosted && !(window.pywebview && window.pywebview.api)) {
    const proxy = new Proxy(
      {},
      {
        get(_target, property) {
          if (typeof property !== "string") return undefined;
          return (...args) => httpCall(property, args);
        },
      }
    );
    window.pywebview = { api: proxy };
  }

  function isHosted() {
    return window.location.protocol === "http:" || window.location.protocol === "https:";
  }

  async function call(method, ...args) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api[method] !== "function") {
      if (hosted) return httpCall(method, args);
      throw new Error("Backend API is not ready yet.");
    }
    return await api[method](...args);
  }

  window.D2ML = window.D2ML || {};
  window.D2ML.hosted = hosted;
  window.D2ML.httpCall = httpCall;
  window.D2ML.isHosted = isHosted;
  window.D2ML.call = call;
})();

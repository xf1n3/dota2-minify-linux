/* Small original line-icon set for the UI (hand-drawn shapes, currentColor). */
(function () {
  const S = (inner, viewBox = "0 0 24 24") =>
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${viewBox}" width="100%" height="100%" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inner}</svg>`;

  const icons = {
    logo: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="100%" height="100%" aria-hidden="true">
      <defs>
        <linearGradient id="d2ml-logo-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#9a8cff"/><stop offset="1" stop-color="#4fd6e8"/>
        </linearGradient>
      </defs>
      <rect x="4" y="4" width="56" height="56" rx="16" fill="#141826"/>
      <path d="M32 10 L52 30 L39 30 L39 50 L25 50 L25 30 L12 30 Z" fill="none" stroke="url(#d2ml-logo-g)" stroke-width="5" stroke-linejoin="round"/>
      <path d="M25 38 L39 38" stroke="url(#d2ml-logo-g)" stroke-width="5" stroke-linecap="round"/>
      <circle cx="47" cy="17" r="4" fill="#4fd6e8"/>
    </svg>`,
    grid: S('<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>'),
    terminal: S('<rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M7 9.5l3 2.8-3 2.8"/><path d="M12.5 15.5h4.5"/>'),
    sliders: S('<path d="M4 7h9"/><circle cx="16" cy="7" r="2.2"/><path d="M20 7h-1.8"/><path d="M4 12h2"/><circle cx="8.5" cy="12" r="2.2"/><path d="M11 12h9"/><path d="M4 17h10"/><circle cx="16.5" cy="17" r="2.2"/><path d="M19 17h1"/>'),
    puzzle: S('<path d="M9.5 4.5a2 2 0 0 1 4 0V6h3a1.5 1.5 0 0 1 1.5 1.5v3h1.5a2 2 0 0 1 0 4H18v3a1.5 1.5 0 0 1-1.5 1.5h-3V17.5a2 2 0 0 0-4 0V19h-3A1.5 1.5 0 0 1 5 17.5v-3h1.5a2 2 0 0 0 0-4H5v-3A1.5 1.5 0 0 1 6.5 6h3z"/>'),
    sparkles: S('<path d="M12 3.5l1.7 4.6 4.6 1.7-4.6 1.7L12 16.1l-1.7-4.6-4.6-1.7 4.6-1.7z"/><path d="M18.5 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/><path d="M5.5 16.5l.5 1.3 1.3.5-1.3.5-.5 1.3-.5-1.3L3.7 18.3l1.3-.5z"/>'),
    wrench: S('<path d="M14.5 6.5a4 4 0 0 0-5.2 3.7L4.8 14.7a1.8 1.8 0 0 0 0 2.5l2 2a1.8 1.8 0 0 0 2.5 0l4.5-4.5a4 4 0 0 0 3.7-5.2l-2.6 2.6-2.4-.6-.6-2.4z"/>'),
    bug: S('<rect x="8" y="7" width="8" height="11" rx="4"/><path d="M9.5 7V5.8a2.5 2.5 0 0 1 5 0V7"/><path d="M3.8 10h4.2M16 10h4.2M3.8 14.5H8M16 14.5h4.2M5 19l3-2M19 19l-3-2"/>'),
    info: S('<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5"/><circle cx="12" cy="7.8" r="0.6" fill="currentColor"/>'),
    folder: S('<path d="M3.5 7.5A2 2 0 0 1 5.5 5.5h4l2 2h7a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>'),
    github: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="100%" height="100%" fill="currentColor" aria-hidden="true"><path d="M12 2.2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.7c-2.78.6-3.37-1.18-3.37-1.18-.45-1.16-1.11-1.47-1.11-1.47-.91-.62.07-.61.07-.61 1 .07 1.53 1.03 1.53 1.03.9 1.53 2.35 1.09 2.92.83.09-.65.35-1.09.63-1.34-2.22-.25-4.56-1.11-4.56-4.94 0-1.09.39-1.98 1.03-2.68-.1-.25-.45-1.27.1-2.65 0 0 .84-.27 2.75 1.02a9.55 9.55 0 0 1 5 0c1.91-1.29 2.75-1.02 2.75-1.02.55 1.38.2 2.4.1 2.65.64.7 1.03 1.59 1.03 2.68 0 3.84-2.34 4.69-4.57 4.94.36.31.68.92.68 1.85v2.74c0 .27.18.58.69.48A10 10 0 0 0 12 2.2z"/></svg>`,
    book: S('<path d="M4.5 5.5A2 2 0 0 1 6.5 3.5H19v15H6.5a2 2 0 0 0-2 2z"/><path d="M4.5 18.5a2 2 0 0 1 2-2H19"/><path d="M8.5 7.5h6M8.5 10.5h4"/>'),
    x: S('<path d="M6 6l12 12M18 6L6 18"/>'),
    search: S('<circle cx="10.8" cy="10.8" r="6.3"/><path d="M15.5 15.5L20 20"/>'),
    refresh: S('<path d="M19.5 12a7.5 7.5 0 0 1-13.1 5"/><path d="M4.5 12a7.5 7.5 0 0 1 13.1-5"/><path d="M18 3.5v4h-4"/><path d="M6 20.5v-4h4"/>'),
    trash: S('<path d="M4.5 7h15"/><path d="M9 7V4.8h6V7"/><path d="M6.5 7l.8 12a1.5 1.5 0 0 0 1.5 1.4h6.4a1.5 1.5 0 0 0 1.5-1.4l.8-12"/><path d="M10 11v5.5M14 11v5.5"/>'),
    play: S('<path d="M8 5.5l10 6.5-10 6.5z"/>'),
    check: S('<path d="M5 12.5l4.5 4.5L19 7.5"/>'),
    chevronRight: S('<path d="M9 6l6 6-6 6"/>'),
    chevronDown: S('<path d="M6 9l6 6 6-6"/>'),
    copy: S('<rect x="8.5" y="8.5" width="11" height="11" rx="2"/><path d="M15.5 8.5v-3a1.5 1.5 0 0 0-1.5-1.5H6.5A1.5 1.5 0 0 0 5 5.5V13a1.5 1.5 0 0 0 1.5 1.5h2"/>'),
    download: S('<path d="M12 4v11"/><path d="M7.5 11l4.5 4.5L16.5 11"/><path d="M5 19.5h14"/>'),
    external: S('<path d="M13.5 5H19v5.5"/><path d="M19 5l-8 8"/><path d="M17.5 13.5V18a1.5 1.5 0 0 1-1.5 1.5H6A1.5 1.5 0 0 1 4.5 18V8A1.5 1.5 0 0 1 6 6.5h4.5"/>'),
    power: S('<path d="M12 4v7"/><path d="M7.2 7.2a7 7 0 1 0 9.6 0"/>'),
    lock: S('<rect x="5.5" y="10.5" width="13" height="9.5" rx="2"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/>'),
    alert: S('<path d="M12 4.5l8.5 15h-17z"/><path d="M12 10v4"/><circle cx="12" cy="16.8" r="0.6" fill="currentColor"/>'),
    file: S('<path d="M6.5 3.5h7l4.5 4.5V19a1.5 1.5 0 0 1-1.5 1.5H6.5A1.5 1.5 0 0 1 5 19V5A1.5 1.5 0 0 1 6.5 3.5z"/><path d="M13.5 3.5V8H18"/>'),
    folderOpen: S('<path d="M3.5 8V6.5a2 2 0 0 1 2-2h4l2 2h6a2 2 0 0 1 2 2V10"/><path d="M4 10h16.5l-1.8 8.2a1.5 1.5 0 0 1-1.5 1.1H6.2a1.5 1.5 0 0 1-1.5-1.2z"/>'),
    image: S('<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><circle cx="8.5" cy="9.5" r="1.6"/><path d="M4 17l4.5-4 3.5 3 2.5-2.5 5 4.5"/>'),
    layers: S('<path d="M12 3.5l8.5 4.5L12 12.5 3.5 8z"/><path d="M3.5 12L12 16.5 20.5 12"/><path d="M3.5 16L12 20.5 20.5 16"/>'),
  };

  window.D2ML = window.D2ML || {};
  window.D2ML.icons = icons;
  window.D2ML.icon = function (name, size = 18) {
    const svg = icons[name] || icons.info;
    return `<span class="icon" style="width:${size}px;height:${size}px" aria-hidden="true">${svg}</span>`;
  };
})();

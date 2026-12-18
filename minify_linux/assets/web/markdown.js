/* Tiny safe Markdown renderer for mod notes, README and plugin descriptions. */
(function () {
  function escapeHtml(text) {
    return String(text ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(url) {
    const trimmed = String(url || "").trim();
    if (/^(https?:\/\/|mailto:)/i.test(trimmed)) return trimmed;
    return "#";
  }

  function inline(text) {
    let out = escapeHtml(text);
    // images -> links (we do not auto-load remote images from notes)
    out = out.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (_, alt, url) => {
      return `<a href="${safeUrl(url)}" target="_blank" rel="noopener noreferrer">${alt || url}</a>`;
    });
    out = out.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, url) => {
      return `<a href="${safeUrl(url)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
    });
    out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
    out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    out = out.replace(/__([^_]+)__/g, "<strong>$1</strong>");
    out = out.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
    out = out.replace(/(^|[^_])_([^_\n]+)_/g, "$1<em>$2</em>");
    out = out.replace(/~~([^~]+)~~/g, "<del>$1</del>");
    return out;
  }

  function renderMarkdown(source) {
    const text = String(source ?? "").replace(/\r\n/g, "\n");
    if (!text.trim()) return "";
    const lines = text.split("\n");
    const html = [];
    let paragraph = [];
    let listType = null;
    let inCode = false;
    let codeLines = [];
    let quoteLines = [];

    const flushParagraph = () => {
      if (paragraph.length) {
        html.push(`<p>${paragraph.map(inline).join("<br>")}</p>`);
        paragraph = [];
      }
    };
    const flushList = () => {
      if (listType) {
        html.push(`</${listType}>`);
        listType = null;
      }
    };
    const flushQuote = () => {
      if (!quoteLines.length) return;
      let alertType = null;
      const first = quoteLines[0].trim();
      const alertMatch = first.match(/^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*$/i);
      if (alertMatch) {
        alertType = alertMatch[1].toUpperCase();
        quoteLines.shift();
      }
      const inner = renderMarkdown(quoteLines.join("\n"));
      if (alertType) {
        html.push(`<div class="md-alert md-alert-${alertType.toLowerCase()}"><span class="md-alert-title">${alertType}</span>${inner}</div>`);
      } else {
        html.push(`<blockquote>${inner}</blockquote>`);
      }
      quoteLines = [];
    };
    const flushAll = () => {
      flushParagraph();
      flushList();
      flushQuote();
    };

    for (const rawLine of lines) {
      const line = rawLine.replace(/\s+$/, "");
      if (line.trim().startsWith("```")) {
        if (inCode) {
          html.push(`<pre class="md-code"><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
          codeLines = [];
          inCode = false;
        } else {
          flushAll();
          inCode = true;
        }
        continue;
      }
      if (inCode) {
        codeLines.push(rawLine);
        continue;
      }
      if (line.trim().startsWith("&gt;") || line.trim().startsWith(">")) {
        flushParagraph();
        flushList();
        quoteLines.push(line.replace(/^\s*>\s?/, ""));
        continue;
      } else {
        flushQuote();
      }
      if (!line.trim()) {
        flushParagraph();
        flushList();
        continue;
      }
      const heading = line.match(/^(#{1,6})\s+(.*)$/);
      if (heading) {
        flushAll();
        const level = heading[1].length;
        html.push(`<h${level}>${inline(heading[2])}</h${level}>`);
        continue;
      }
      if (/^\s*([-*_])\s*(\1\s*){2,}$/.test(line)) {
        flushAll();
        html.push("<hr>");
        continue;
      }
      const ul = line.match(/^\s*[-*+]\s+(.*)$/);
      const ol = line.match(/^\s*\d+[.)]\s+(.*)$/);
      if (ul || ol) {
        flushParagraph();
        flushQuote();
        const wanted = ul ? "ul" : "ol";
        if (listType !== wanted) {
          flushList();
          html.push(`<${wanted}>`);
          listType = wanted;
        }
        html.push(`<li>${inline((ul || ol)[1])}</li>`);
        continue;
      }
      if (listType) flushList();
      paragraph.push(line.trim());
    }
    if (inCode) {
      html.push(`<pre class="md-code"><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
    }
    flushAll();
    return html.join("\n");
  }

  window.D2ML = window.D2ML || {};
  window.D2ML.escapeHtml = escapeHtml;
  window.D2ML.renderMarkdown = renderMarkdown;
})();

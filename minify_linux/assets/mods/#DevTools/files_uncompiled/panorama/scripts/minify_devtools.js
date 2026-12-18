"use strict";

function XmlInspectorEscape(value) {
  return String(value).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function XmlInspectorDescribe(panel, depth) {
  if (!panel || depth > 14) return "";
  var pad = new Array(depth + 1).join("  ");
  var tag = panel.paneltype || "Panel";
  var attrs = "";
  if (panel.id) attrs += " id=\"" + panel.id + "\"";
  if (panel.actualclassnames) attrs += " class=\"" + panel.actualclassnames + "\"";
  ["text", "src", "scaling", "layoutfile", "visible", "hittest"].forEach(function (key) {
    var value = panel[key];
    if (value !== undefined && value !== null && String(value) !== "") {
      attrs += " " + key + "=\"" + XmlInspectorEscape(value) + "\"";
    }
  });
  var out = pad + "<" + tag + attrs + ">\n";
  var childCount = panel.GetChildCount ? panel.GetChildCount() : 0;
  var limit = Math.min(childCount, 40);
  for (var i = 0; i < limit; i++) {
    try {
      out += XmlInspectorDescribe(panel.GetChild(i), depth + 1);
    } catch (e) {}
  }
  out += pad + "</" + tag + ">\n";
  return out;
}

function ToggleXmlInspectorPopup() {
  var popup = $("#XmlInspectorPopup");
  if (!popup) return;
  var show = !popup.visible;
  popup.visible = show;
  if (show) {
    var entry = $("#XmlInspectorEntry");
    if (entry) {
      try {
        entry.text = XmlInspectorDescribe($.GetContextPanel(), 0).slice(0, 120000);
      } catch (e) {
        entry.text = "Inspector error: " + e;
      }
    }
  }
}

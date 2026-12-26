/*
 * ویجت چت پشتیبانی FleetVision — یک خط کد برای سایت شما:
 *
 *   <script src="http://AGENT_HOST/static/agent/widget.js" defer></script>
 *
 * تنظیمات اختیاری (attribute روی تگ script):
 *   data-url      آدرس کامل صفحه چت (پیش‌فرض: همان هاستی که اسکریپت از آن لود شده + /chat/)
 *   data-title    عنوان بالای پنجره (پیش‌فرض: پشتیبانی FleetVision)
 *   data-position left یا right (پیش‌فرض: left — مناسب سایت‌های راست‌به‌چپ)
 */
(function () {
  "use strict";

  var script =
    document.currentScript ||
    (function () {
      var s = document.getElementsByTagName("script");
      for (var i = s.length - 1; i >= 0; i--) if (s[i].src && s[i].src.indexOf("widget.js") !== -1) return s[i];
      return null;
    })();
  if (!script) return;

  var cfg = {
    url: script.getAttribute("data-url") || new URL(script.src).origin + "/chat/",
    title: script.getAttribute("data-title") || "پشتیبانی FleetVision",
    position: (script.getAttribute("data-position") || "left").toLowerCase() === "right" ? "right" : "left",
  };

  var SIDE = cfg.position;
  var PANEL_W = 380;
  var PANEL_H = 560;

  var isOpen = false;
  var firstOpen = true;

  // ---------- استایل ----------
  var css =
    "" +
    "#fvw-bubble{position:fixed;bottom:22px;" +
    SIDE +
    ":22px;width:60px;height:60px;border-radius:50%;background:linear-gradient(135deg,#1d6ceb,#123f9e);" +
    "color:#fff;border:none;cursor:pointer;box-shadow:0 8px 24px rgba(16,66,166,.35);z-index:2147483000;" +
    "display:flex;align-items:center;justify-content:center;transition:transform .15s ease}" +
    "#fvw-bubble:hover{transform:scale(1.06)}" +
    "#fvw-bubble svg{width:30px;height:30px;fill:#fff}" +
    "#fvw-bubble .fvw-x{display:none}" +
    "#fvw-bubble.open .fvw-x{display:block}#fvw-bubble.open .fvw-chat{display:none}" +
    "#fvw-panel{position:fixed;bottom:94px;" + SIDE + ":22px;width:" + PANEL_W + "px;height:" + PANEL_H +
    "px;max-width:calc(100vw - 32px);max-height:calc(100vh - 130px);background:#fff;border-radius:16px;" +
    "overflow:hidden;box-shadow:0 18px 50px rgba(10,30,80,.28);z-index:2147483001;display:none;" +
    "flex-direction:column;opacity:0;transform:translateY(14px);transition:opacity .18s ease,transform .18s ease}" +
    "#fvw-panel.open{display:flex;opacity:1;transform:translateY(0)}" +
    "#fvw-head{background:linear-gradient(135deg,#1d6ceb,#123f9e);color:#fff;padding:12px 16px;" +
    "display:flex;align-items:center;justify-content:space-between;direction:rtl}" +
    "#fvw-head b{font-size:14px;font-weight:700}" +
    "#fvw-head span{font-size:11px;opacity:.85;display:block;margin-top:2px}" +
    "#fvw-close{background:transparent;border:none;color:#fff;font-size:20px;cursor:pointer;line-height:1;padding:4px}" +
    "#fvw-frame{flex:1;width:100%;border:0;background:#f5f7fb}" +
    "@media(max-width:480px){#fvw-panel{width:calc(100vw - 16px);height:calc(100vh - 110px);" + SIDE + ":8px;bottom:92px;border-radius:12px}}";

  var style = document.createElement("style");
  style.textContent = css;
  document.head.appendChild(style);

  // ---------- دکمهٔ حباب ----------
  var bubble = document.createElement("button");
  bubble.id = "fvw-bubble";
  bubble.setAttribute("aria-label", "باز کردن چت پشتیبانی");
  bubble.innerHTML =
    '<svg class="fvw-chat" viewBox="0 0 24 24"><path d="M12 3C6.9 3 2.8 6.4 2.8 10.6c0 2.4 1.3 4.5 3.4 5.9-.1 1-.5 2.2-1.4 3.3 1.9-.3 3.4-1 4.4-1.7.9.2 1.8.3 2.8.3 5.1 0 9.2-3.4 9.2-7.7S17.1 3 12 3z"/></svg>' +
    '<svg class="fvw-x" viewBox="0 0 24 24"><path d="M18.3 5.7L12 12l6.3 6.3-1.4 1.4L10.6 13.4 4.3 19.7 2.9 18.3 9.2 12 2.9 5.7 4.3 4.3l6.3 6.3 6.3-6.3z"/></svg>';
  document.body.appendChild(bubble);

  // ---------- پنل ----------
  var panel = document.createElement("div");
  panel.id = "fvw-panel";
  panel.setAttribute("role", "dialog");
  panel.innerHTML =
    '<div id="fvw-head"><div><b>' + cfg.title + "</b><span>پاسخگویی هوشمند، ۲۴ ساعته</span></div>" +
    '<button id="fvw-close" aria-label="بستن">&times;</button></div>' +
    '<iframe id="fvw-frame" title="' + cfg.title + '"></iframe>';
  document.body.appendChild(panel);

  var frame = panel.querySelector("#fvw-frame");

  function openPanel() {
    if (firstOpen) {
      frame.src = cfg.url + (cfg.url.indexOf("?") === -1 ? "?widget=1" : "&widget=1");
      firstOpen = false;
    }
    panel.classList.add("open");
    bubble.classList.add("open");
    isOpen = true;
    try {
      sessionStorage.setItem("fvw-open", "1");
    } catch (e) {}
    setTimeout(function () {
      try {
        frame.contentWindow.focus();
      } catch (e) {}
    }, 250);
  }

  function closePanel() {
    panel.classList.remove("open");
    bubble.classList.remove("open");
    isOpen = false;
    try {
      sessionStorage.setItem("fvw-open", "0");
    } catch (e) {}
  }

  bubble.addEventListener("click", function () {
    isOpen ? closePanel() : openPanel();
  });
  panel.querySelector("#fvw-close").addEventListener("click", closePanel);

  // اگر صفحه رفرش شد و پنجره باز بوده، باز بماند
  try {
    if (sessionStorage.getItem("fvw-open") === "1") openPanel();
  } catch (e) {}
})();

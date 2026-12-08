(function () {
  "use strict";

  // Mobile Top Navigation Drawer
  const navToggle = document.getElementById("nav-toggle-btn");
  const navMenu = document.getElementById("nav-menu-wrap");

  if (navToggle && navMenu) {
    navToggle.addEventListener("click", function () {
      const expanded = navToggle.getAttribute("aria-expanded") === "true";
      navToggle.setAttribute("aria-expanded", String(!expanded));
      navMenu.classList.toggle("is-open", !expanded);
    });

    navMenu.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        navToggle.setAttribute("aria-expanded", "false");
        navMenu.classList.remove("is-open");
      });
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && navMenu.classList.contains("is-open")) {
        navToggle.setAttribute("aria-expanded", "false");
        navMenu.classList.remove("is-open");
      }
    });
  }

  // Universal Clipboard Copy Helper
  function copyTextToClipboard(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).catch(function () {
        return fallbackCopy(text);
      });
    }
    return Promise.resolve(fallbackCopy(text));
  }

  function fallbackCopy(text) {
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.setAttribute("readonly", "");
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.select();
    try {
      document.execCommand("copy");
    } catch (_) {
      // Ignore copy restriction errors in headless checks
    }
    document.body.removeChild(textarea);
  }

  document.addEventListener("click", function (e) {
    const btn = e.target.closest("[data-copy], [data-copy-target]");
    if (!btn) return;

    let text = btn.getAttribute("data-copy") || "";
    const targetSelector = btn.getAttribute("data-copy-target");
    if (targetSelector) {
      const targetEl = document.querySelector(targetSelector);
      if (targetEl) {
        text = targetEl.textContent || "";
      }
    }
    if (!text) return;

    const originalLabel = btn.getAttribute("data-original-label") || btn.textContent;
    if (!btn.getAttribute("data-original-label")) {
      btn.setAttribute("data-original-label", originalLabel);
    }

    copyTextToClipboard(text.trim()).then(function () {
      btn.classList.add("is-copied");
      btn.textContent = "已复制 ✓";
      clearTimeout(btn._copyTimer);
      btn._copyTimer = setTimeout(function () {
        btn.classList.remove("is-copied");
        btn.textContent = originalLabel;
      }, 1800);
    });
  });
})();

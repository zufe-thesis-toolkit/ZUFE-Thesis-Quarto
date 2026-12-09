(function () {
  "use strict";

  /* =========================================================
     1. Mobile Top Navigation Drawer
     ========================================================= */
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

  /* =========================================================
     2. Universal Clipboard Copy Helper (Line-Number Safe)
     ========================================================= */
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
    } catch (_) {}
    document.body.removeChild(textarea);
  }

  function extractCleanCode(targetEl) {
    const lineEls = targetEl.querySelectorAll(".code-line-content");
    if (lineEls.length > 0) {
      return Array.from(lineEls)
        .map(function (el) { return el.textContent || ""; })
        .join("\n");
    }
    return targetEl.textContent || "";
  }

  document.addEventListener("click", function (e) {
    const btn = e.target.closest("[data-copy], [data-copy-target]");
    if (!btn) return;

    let text = btn.getAttribute("data-copy") || "";
    const targetSelector = btn.getAttribute("data-copy-target");
    if (targetSelector) {
      const targetEl = document.querySelector(targetSelector);
      if (targetEl) {
        text = extractCleanCode(targetEl);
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

  /* =========================================================
     3. Shared Floating Syntax Popover & Scoped Real-PDF Highlighting
        (Active across index.html, docs.html, and guide.html)
     ========================================================= */
  const allHotspots = Array.from(document.querySelectorAll(".qmd-hotspot[data-sync]"));
  const allPdfBoxes = Array.from(document.querySelectorAll(".pdf-hl-box[data-pdf-zone]"));

  if (allHotspots.length > 0) {
    const popover = document.createElement("div");
    popover.className = "syntax-popover";
    popover.id = "syntax-popover";
    popover.setAttribute("role", "tooltip");
    popover.innerHTML =
      '<div class="syntax-popover-head">' +
        '<span class="syntax-popover-code" id="syntax-pop-code"></span>' +
        '<span class="syntax-popover-tag" id="syntax-pop-tag"></span>' +
      "</div>" +
      '<p class="syntax-popover-desc" id="syntax-pop-desc"></p>';
    document.body.appendChild(popover);

    const popCode = document.getElementById("syntax-pop-code");
    const popTag = document.getElementById("syntax-pop-tag");
    const popDesc = document.getElementById("syntax-pop-desc");

    function positionPopoverAbove(anchorEl) {
      if (!anchorEl) return;
      const rect = anchorEl.getBoundingClientRect();
      const popWidth = Math.min(360, popover.offsetWidth || 310);
      const halfW = popWidth / 2;

      let cx = rect.left + rect.width / 2;
      cx = Math.max(16 + halfW, Math.min(window.innerWidth - 16 - halfW, cx));

      const placeBelow = rect.top < 155;
      popover.classList.toggle("is-below", placeBelow);
      popover.style.left = cx + "px";
      popover.style.top = (placeBelow ? rect.bottom : rect.top) + "px";
    }

    function clearAllSync() {
      allHotspots.forEach(function (h) { h.classList.remove("is-active"); });
      allPdfBoxes.forEach(function (b) { b.classList.remove("is-active"); });
      popover.classList.remove("is-visible");
    }

    allHotspots.forEach(function (spot) {
      spot.addEventListener("mouseenter", function () {
        const container = spot.closest(".split-showcase, .doc-split") || document;
        const zoneKey = spot.getAttribute("data-sync") || "";
        const groupId = spot.getAttribute("data-group");
        const localSpots = Array.from(container.querySelectorAll(".qmd-hotspot[data-sync]"));
        const localBoxes = Array.from(container.querySelectorAll(".pdf-hl-box[data-pdf-zone]"));

        clearAllSync();

        let anchorSpot = spot;
        if (groupId) {
          const groupMembers = localSpots.filter(function (s) {
            return s.getAttribute("data-group") === groupId;
          });
          groupMembers.forEach(function (s) { s.classList.add("is-active"); });
          if (groupMembers.length > 0) anchorSpot = groupMembers[0];
        } else {
          spot.classList.add("is-active");
        }

        let matchedPdf = false;
        localBoxes.forEach(function (box) {
          const zones = (box.getAttribute("data-pdf-zone") || "").split(/\s+/);
          if (zones.includes(zoneKey)) {
            box.classList.add("is-active");
            matchedPdf = true;
          }
        });

        const codeTxt = anchorSpot.getAttribute("data-tip-code") || spot.getAttribute("data-tip-code") || "";
        const descTxt = anchorSpot.getAttribute("data-tip-desc") || spot.getAttribute("data-tip-desc") || "";
        const customTag = anchorSpot.getAttribute("data-tip-tag") || spot.getAttribute("data-tip-tag");

        if (codeTxt && descTxt) {
          popCode.textContent = codeTxt;
          popTag.textContent = customTag || (matchedPdf ? "联动 PDF" : "全局配置");
          popDesc.textContent = descTxt;
          popover.classList.add("is-visible");
          positionPopoverAbove(anchorSpot);
        }
      });

      spot.addEventListener("mouseleave", clearAllSync);
    });

    allPdfBoxes.forEach(function (box) {
      box.addEventListener("mouseenter", function () {
        const container = box.closest(".split-showcase, .doc-split") || document;
        const primaryZone = (box.getAttribute("data-pdf-zone") || "").split(/\s+/)[0];
        const localSpots = Array.from(container.querySelectorAll(".qmd-hotspot[data-sync]"));

        clearAllSync();
        box.classList.add("is-active");

        const matchingSpots = localSpots.filter(function (h) {
          return h.getAttribute("data-sync") === primaryZone;
        });
        matchingSpots.forEach(function (h) { h.classList.add("is-active"); });

        if (matchingSpots.length > 0) {
          const meta = matchingSpots[0];
          popCode.textContent = meta.getAttribute("data-tip-code") || "";
          popTag.textContent = "对应左侧源码";
          popDesc.textContent = meta.getAttribute("data-tip-desc") || "";
          popover.classList.add("is-visible");
          positionPopoverAbove(box);
        }
      });

      box.addEventListener("mouseleave", clearAllSync);
    });

    window.addEventListener("scroll", function () {
      if (!popover.classList.contains("is-visible")) return;
      const hovered = document.querySelector(".qmd-hotspot.is-active:hover, .pdf-hl-box.is-active:hover");
      if (hovered) {
        positionPopoverAbove(hovered);
      } else {
        clearAllSync();
      }
    }, { passive: true });
  }
})();

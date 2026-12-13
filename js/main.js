(function () {
  "use strict";

  // The parser can start the primary request before this script loads.
  // Switch all width candidates together. Removing <source> restores the
  // original relative src and srcset, including after a screen rotation.
  const primary = "https://gh-proxy.org/";
  const backup = "https://ghfast.top/";
  const imageTimeout = 6000;

  function watchImage(img, releaseBatch) {
    const source = img.parentElement.querySelector("source");
    const useProxy = window.matchMedia(source.media).matches;
    let timer, resizeTimer;

    function stopTimer() {
      clearTimeout(timer);
      timer = null;
    }

    function startTimer() {
      if (timer) return;
      timer = setTimeout(function () {
        stopTimer();
        // Keep retrying this image without holding up the rest of the page.
        releaseBatch();
        if (!img.complete || !img.naturalWidth) tryNextSource();
      }, imageTimeout);
    }

    // A new srcset candidate selected on rotation can fail without an error
    // event. Check the settled selection and ignore superseded requests.
    function onResize() {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(function () {
        if (img.complete && img.naturalWidth) return;
        startTimer();
        const candidates = source.srcset;
        img.decode().catch(function () {
          if (source.isConnected && source.srcset === candidates && img.complete && !img.naturalWidth) {
            tryNextSource();
          }
        });
      }, 150);
    }

    function tryNextSource() {
      stopTimer();
      if (!useProxy || !source.isConnected) {
        releaseBatch();
        return;
      }
      if (source.srcset.startsWith(primary)) {
        source.srcset = source.srcset.replaceAll(primary, backup);
        startTimer();
      } else {
        clearTimeout(resizeTimer);
        window.removeEventListener("resize", onResize);
        source.remove();
        startTimer();
      }
    }

    img.addEventListener("load", function () {
      stopTimer();
      releaseBatch();
    });
    img.addEventListener("error", tryNextSource);
    if (useProxy && img.srcset) window.addEventListener("resize", onResize);
    if (!img.complete) {
      startTimer();
    } else if (!img.naturalWidth) {
      tryNextSource();
    } else {
      releaseBatch();
    }
  }

  // The reading order, a jump link and fast scrolling can all request the
  // same picture. Share one promise and one set of fallback handlers.
  const imageSelector = "picture[data-accelerated] img";
  const imageJobs = new Map();
  const nearViewport = "IntersectionObserver" in window && new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      if (entry.isIntersecting) startImage(entry.target);
    });
  }, { rootMargin: "400px 0px" });

  function startImage(img) {
    if (imageJobs.has(img)) return imageJobs.get(img);
    if (nearViewport) nearViewport.unobserve(img);
    if (img.loading === "lazy") img.loading = "eager";
    const job = new Promise(function (resolve) {
      watchImage(img, resolve);
    });
    imageJobs.set(img, job);
    return job;
  }

  function prioritizeSection() {
    const section = document.getElementById(location.hash.slice(1));
    if (!section) return;
    section.querySelectorAll(imageSelector).forEach(function (img) {
      img.fetchPriority = "high";
      startImage(img);
    });
  }

  async function loadPageImages() {
    const [first, ...remaining] = document.querySelectorAll("main " + imageSelector);
    const badges = document.querySelectorAll("footer " + imageSelector);
    if (nearViewport) {
      document.querySelectorAll(imageSelector).forEach(function (img) {
        if (img.loading === "lazy") nearViewport.observe(img);
      });
    }
    prioritizeSection();
    if (first) await startImage(first);
    await Promise.all(remaining.map(startImage));
    badges.forEach(startImage);
  }

  window.addEventListener("hashchange", prioritizeSection);
  loadPageImages();

  // Share only the display tag. The PDF viewer obtains its checksum directly
  // from GitHub, independently of this cache and the fallback mirror.
  const versionBadge = document.querySelector(".brand-version");
  if (versionBadge) {
    const key = "zufe-thesis-quarto.latest-release";
    const ttl = 60 * 60 * 1000;
    const endpoint = "https://api.github.com/repos/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest";
    const tagPattern = /^v\d+\.\d+\.\d+$/;
    let current;
    let timer;
    let refreshing = false;

    function readCache() {
      try {
        const item = JSON.parse(localStorage.getItem(key));
        if (item && typeof item.tag === "string" && tagPattern.test(item.tag) &&
            Number.isSafeInteger(item.time) && item.time <= Date.now()) {
          return item;
        }
      } catch {
        // Storage may be disabled or contain invalid JSON.
      }
    }

    async function fetchTag(url, timeout) {
      const controller = new AbortController();
      const deadline = setTimeout(() => controller.abort(), timeout);
      try {
        const response = await fetch(url, {
          signal: controller.signal, referrerPolicy: "no-referrer", priority: "low"
        });
        if (!response.ok) return;
        const release = await response.json();
        const tag = release.tag_name;
        if (typeof tag === "string" && tagPattern.test(tag) && !release.draft && !release.prerelease) {
          return tag;
        }
      } catch {
        // Keep the last successful tag on timeout, network or response errors.
      } finally {
        clearTimeout(deadline);
      }
    }

    async function updateVersion() {
      clearTimeout(timer);
      const cached = readCache();
      if (cached && (!current || cached.time > current.time)) current = cached;
      if (current) versionBadge.textContent = current.tag;
      if (document.hidden || refreshing) return;
      const remaining = current && current.time + ttl - Date.now();
      if (remaining > 0) {
        timer = setTimeout(updateVersion, remaining);
        return;
      }

      refreshing = true;
      const previous = current;
      const tag = await fetchTag(endpoint, 3000) || await fetchTag(primary + endpoint, 6000);
      refreshing = false;
      // A different tab may have completed its refresh while we were waiting.
      if (current !== previous) return updateVersion();
      if (tag) {
        versionBadge.textContent = tag;
        current = { tag, time: Date.now() };
        try {
          localStorage.setItem(key, JSON.stringify(current));
        } catch {
          // The in-memory value still works for this page.
        }
      }
      timer = setTimeout(updateVersion, tag ? ttl : 5 * 60 * 1000);
    }

    updateVersion();
    document.addEventListener("visibilitychange", updateVersion);
    window.addEventListener("online", updateVersion);
    window.addEventListener("storage", event => {
      if (event.key === key) updateVersion();
    });
  }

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

  // Only ZIP downloads use proxies. CLI commands keep the original GitHub URL.
  const download = document.querySelector(".template-download");
  if (download) {
    // Without JavaScript the original link still downloads the official ZIP.
    const fallback = download.querySelector("a");
    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = fallback.className;
    if (fallback.id) trigger.id = fallback.id;
    trigger.append(...fallback.childNodes);
    fallback.replaceWith(trigger);
    const panel = document.createElement("span");
    panel.id = "download-routes";
    panel.hidden = true;
    panel.setAttribute("role", "group");
    panel.setAttribute("aria-label", "下载线路");
    const routes = [
      ["国内加速（推荐）", "GH-Proxy", "bolt.svg", "https://gh-proxy.org/"],
      ["国内备用", "GHFast", "bolt.svg", "https://ghfast.top/"],
      ["官方直连", "GitHub", "mark-github-16.svg", ""]
    ];
    routes.forEach(function ([label, provider, icon, prefix]) {
      const link = document.createElement("a");
      link.href = prefix + fallback.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = label;
      const name = document.createElement("span");
      const logo = new Image(16, 16);
      logo.src = "./assets/download/" + icon;
      logo.alt = "";
      name.append(logo, provider);
      link.appendChild(name);
      panel.appendChild(link);
    });
    download.appendChild(panel);
    trigger.setAttribute("aria-controls", panel.id);
    trigger.setAttribute("aria-expanded", "false");

    function setOpen(open) {
      panel.hidden = !open;
      trigger.setAttribute("aria-expanded", String(open));
      if (!open) return;
      const rect = download.getBoundingClientRect();
      const left = Math.max(12, Math.min(rect.left, window.innerWidth - panel.offsetWidth - 12));
      panel.style.left = (left - rect.left) + "px";
      const below = window.innerHeight - rect.bottom;
      panel.classList.toggle("is-above", below < panel.offsetHeight + 12 && rect.top > below);
    }

    trigger.addEventListener("click", function () {
      setOpen(panel.hidden);
    });
    trigger.addEventListener("keydown", function (event) {
      if (event.key === "ArrowDown") {
        event.preventDefault();
        setOpen(true);
        panel.firstElementChild.focus();
      }
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !panel.hidden) {
        if (panel.contains(document.activeElement)) trigger.focus();
        setOpen(false);
      }
    });
    function closeOutside(event) {
      if (!panel.hidden && !download.contains(event.target)) setOpen(false);
    }
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("focusin", closeOutside);
    panel.addEventListener("click", function (event) {
      if (event.target.closest("a")) {
        setOpen(false);
        trigger.focus({ preventScroll: true });
      }
    });
    window.addEventListener("resize", function () {
      if (!panel.hidden) setOpen(true);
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
     3. Multi-Page Real-PDF Pager (manual flip + auto-flip on hover)
     ========================================================= */
  function getPages(pager) {
    return Array.from(pager.querySelectorAll(".pdf-page"));
  }

  function setPdfPage(pager, idx) {
    const pages = getPages(pager);
    if (!pages.length) return;
    idx = Math.max(0, Math.min(pages.length - 1, idx));
    pages.forEach(function (pg, i) {
      pg.classList.toggle("is-current", i === idx);
      pg.classList.toggle("is-before", i < idx);
      pg.classList.toggle("is-after", i > idx);
      pg.setAttribute("aria-hidden", i === idx ? "false" : "true");
    });
    pager.querySelectorAll("[data-page-go]").forEach(function (tab) {
      const on = Number(tab.getAttribute("data-page-go")) === idx;
      tab.classList.toggle("is-active", on);
      tab.setAttribute("aria-selected", String(on));
    });
    const label = pager.querySelector("[data-pager-label]");
    if (label) label.textContent = pages[idx].getAttribute("data-page-label") || "";
    const prev = pager.querySelector('[data-page-step="-1"]');
    const next = pager.querySelector('[data-page-step="1"]');
    if (prev) prev.disabled = idx === 0;
    if (next) next.disabled = idx === pages.length - 1;
    pager._pageIdx = idx;
  }

  document.querySelectorAll("[data-pdf-pager]").forEach(function (pager) {
    setPdfPage(pager, 0);
    pager.addEventListener("click", function (e) {
      const go = e.target.closest("[data-page-go]");
      const step = e.target.closest("[data-page-step]");
      if (go) setPdfPage(pager, Number(go.getAttribute("data-page-go")));
      if (step) setPdfPage(pager, (pager._pageIdx || 0) + Number(step.getAttribute("data-page-step")));
    });
  });

  /* Flip the pager (if any) to a page containing the zone; prefer the current page. */
  function revealZone(container, zoneKey) {
    const pager = container.querySelector ? container.querySelector("[data-pdf-pager]") : null;
    if (!pager) return;
    const pages = getPages(pager);
    const hasZone = function (pg) {
      return Array.from(pg.querySelectorAll(".pdf-hl-box[data-pdf-zone]")).some(function (b) {
        return (b.getAttribute("data-pdf-zone") || "").split(/\s+/).includes(zoneKey);
      });
    };
    const cur = pager._pageIdx || 0;
    if (pages[cur] && hasZone(pages[cur])) return;
    const target = pages.findIndex(hasZone);
    if (target >= 0) setPdfPage(pager, target);
  }

  /* =========================================================
     4. Shared Floating Syntax Popover & Scoped Real-PDF Highlighting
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

        revealZone(container, zoneKey);

        let matchedPdf = false;
        localBoxes.forEach(function (box) {
          const page = box.closest(".pdf-page");
          if (page && !page.classList.contains("is-current")) return;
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

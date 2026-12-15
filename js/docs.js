(function () {
  "use strict";

  // Mobile Sidebar Drawer
  const drawerBtn = document.getElementById("docs-drawer-toggle");
  const sidebar = document.getElementById("docs-sidebar");

  if (drawerBtn && sidebar) {
    drawerBtn.addEventListener("click", function () {
      const open = sidebar.classList.toggle("is-open");
      drawerBtn.setAttribute("aria-expanded", String(open));
    });

    sidebar.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        sidebar.classList.remove("is-open");
        drawerBtn.setAttribute("aria-expanded", "false");
      });
    });
  }

  // ScrollSpy + Immediate Click Activation
  const sections = Array.from(document.querySelectorAll(".doc-section[id]"));
  const navAnchors = Array.from(document.querySelectorAll(".sidebar-link"));
  let clickLockUntil = 0;

  function setActiveNav(hash) {
    navAnchors.forEach(function (a) {
      a.classList.toggle("is-active", a.getAttribute("href") === hash);
    });
  }

  navAnchors.forEach(function (a) {
    a.addEventListener("click", function () {
      const href = a.getAttribute("href");
      if (href && href.startsWith("#")) {
        clickLockUntil = Date.now() + 520;
        setActiveNav(href);
      }
    });
  });

  if ("IntersectionObserver" in window && sections.length > 0) {
    const observer = new IntersectionObserver(
      function (entries) {
        if (Date.now() < clickLockUntil) return;
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            setActiveNav("#" + entry.target.id);
          }
        });
      },
      { rootMargin: "-90px 0px -68% 0px", threshold: 0 }
    );
    sections.forEach(function (sec) {
      observer.observe(sec);
    });
  }

  // Instant Search (/ or Ctrl+K)
  const searchInput = document.getElementById("docs-search-input");
  const searchEmpty = document.getElementById("docs-search-empty");
  const searchReset = document.getElementById("docs-search-reset");
  const paramRows = Array.from(document.querySelectorAll("[data-param-row]"));

  function applySearch() {
    if (!searchInput) return;
    const q = searchInput.value.trim().toLowerCase();
    let visible = 0;

    sections.forEach(function (sec) {
      if (!q) {
        sec.classList.remove("is-hidden-by-search");
        visible += 1;
        return;
      }
      const match = (sec.textContent || "").toLowerCase().includes(q);
      sec.classList.toggle("is-hidden-by-search", !match);
      if (match) visible += 1;
    });

    paramRows.forEach(function (row) {
      if (!q) {
        row.classList.remove("is-row-hidden");
        return;
      }
      row.classList.toggle("is-row-hidden", !(row.textContent || "").toLowerCase().includes(q));
    });

    const optSec = document.getElementById("sec-options");
    if (q && optSec && paramRows.some(function (r) { return !r.classList.contains("is-row-hidden"); })) {
      if (optSec.classList.contains("is-hidden-by-search")) {
        optSec.classList.remove("is-hidden-by-search");
        visible += 1;
      }
    }

    if (searchEmpty) {
      searchEmpty.style.display = visible === 0 ? "block" : "none";
    }
  }

  if (searchInput) {
    searchInput.addEventListener("input", applySearch);
    // Reveal a filtered section before the browser follows its anchor.
    document.addEventListener("click", function (e) {
      const link = e.target.closest('a[href^="#"]');
      if (!link || !searchInput.value || e.ctrlKey || e.metaKey || e.shiftKey) return;
      const target = document.getElementById(link.hash.slice(1));
      if (!target || !target.closest(".is-hidden-by-search")) return;
      searchInput.value = "";
      applySearch();
    });
    document.addEventListener("keydown", function (e) {
      const tag = document.activeElement ? document.activeElement.tagName : "";
      if (((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") || (tag !== "INPUT" && e.key === "/")) {
        e.preventDefault();
        searchInput.focus();
        searchInput.select();
      }
    });
  }

  if (searchReset && searchInput) {
    searchReset.addEventListener("click", function () {
      searchInput.value = "";
      applySearch();
      searchInput.focus();
    });
  }
})();

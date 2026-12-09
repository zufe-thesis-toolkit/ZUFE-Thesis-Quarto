(function () {
  "use strict";

  /* =========================================================
     1. Rich Interactive 3D Parallax Tilt + Specular Glare on Hero Screenshot
     ========================================================= */
  const heroStage = document.getElementById("hero-tilt-stage");
  const heroShot = document.getElementById("hero-perspective-shot");

  if (heroStage && heroShot && window.matchMedia("(min-width: 961px)").matches) {
    let resetTimer = null;

    heroStage.addEventListener("mouseenter", function () {
      clearTimeout(resetTimer);
      heroShot.classList.remove("is-resetting");
      heroShot.classList.add("is-interacting");
      heroShot.style.setProperty("--glare-opacity", "1");
    });

    heroStage.addEventListener("mousemove", function (e) {
      const rect = heroStage.getBoundingClientRect();
      const nx = (e.clientX - rect.left) / rect.width;   // 0 .. 1
      const ny = (e.clientY - rect.top) / rect.height;   // 0 .. 1

      // Smooth 3D tilt anchored around the signature side-perspective angle
      const tiltY = -14 + nx * 20;   // -14deg .. +6deg
      const tiltX = 8 - ny * 15;     // +8deg .. -7deg
      const shadowX = Math.round(-tiltY * 1.6);
      const shadowY = Math.round(22 + tiltX * 1.2);

      heroShot.style.setProperty("--tilt-y", tiltY.toFixed(2) + "deg");
      heroShot.style.setProperty("--tilt-x", tiltX.toFixed(2) + "deg");
      heroShot.style.setProperty("--tilt-scale", "1.028");
      heroShot.style.setProperty("--shadow-x", shadowX + "px");
      heroShot.style.setProperty("--shadow-y", shadowY + "px");
      heroShot.style.setProperty("--glare-x", (nx * 100).toFixed(1) + "%");
      heroShot.style.setProperty("--glare-y", (ny * 100).toFixed(1) + "%");
    });

    heroStage.addEventListener("mouseleave", function () {
      heroShot.classList.remove("is-interacting");
      heroShot.classList.add("is-resetting");
      heroShot.style.setProperty("--tilt-y", "-12.5deg");
      heroShot.style.setProperty("--tilt-x", "2.5deg");
      heroShot.style.setProperty("--tilt-scale", "1");
      heroShot.style.setProperty("--shadow-x", "22px");
      heroShot.style.setProperty("--shadow-y", "28px");
      heroShot.style.setProperty("--glare-opacity", "0");

      resetTimer = setTimeout(function () {
        heroShot.classList.remove("is-resetting");
      }, 540);
    });
  }

  /* =========================================================
     2. Floating Syntax Explanation Popover & Synchronized Real-PDF Highlighting
     ========================================================= */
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

  const hotspots = Array.from(document.querySelectorAll(".qmd-hotspot[data-sync]"));
  const pdfBoxes = Array.from(document.querySelectorAll(".pdf-hl-box[data-pdf-zone]"));

  function positionPopoverAbove(anchorEl) {
    if (!anchorEl) return;
    const rect = anchorEl.getBoundingClientRect();
    const popWidth = Math.min(320, popover.offsetWidth || 290);
    const halfW = popWidth / 2;

    let cx = rect.left + rect.width / 2;
    cx = Math.max(16 + halfW, Math.min(window.innerWidth - 16 - halfW, cx));

    // Place above the hovered token; flip below if too close to sticky header (84px)
    const placeBelow = rect.top < 155;
    popover.classList.toggle("is-below", placeBelow);
    popover.style.left = cx + "px";
    popover.style.top = (placeBelow ? rect.bottom : rect.top) + "px";
  }

  function activateSync(zoneKey, sourceEl, customMetaEl) {
    const metaEl = customMetaEl || sourceEl;
    const codeTxt = (metaEl && metaEl.getAttribute("data-tip-code")) || "";
    const tagTxt = (metaEl && metaEl.getAttribute("data-tip-tag")) || "联动 PDF";
    const descTxt = (metaEl && metaEl.getAttribute("data-tip-desc")) || "";

    hotspots.forEach(function (h) {
      const match = h === sourceEl || (!sourceEl && h.getAttribute("data-sync") === zoneKey);
      h.classList.toggle("is-active", match);
    });

    pdfBoxes.forEach(function (box) {
      const zones = (box.getAttribute("data-pdf-zone") || "").split(/\s+/);
      box.classList.toggle("is-active", zones.includes(zoneKey));
    });

    if (codeTxt && descTxt && sourceEl) {
      popCode.textContent = codeTxt;
      popTag.textContent = tagTxt;
      popDesc.textContent = descTxt;
      popover.classList.add("is-visible");
      positionPopoverAbove(sourceEl);
    }
  }

  function clearSync() {
    hotspots.forEach(function (h) { h.classList.remove("is-active"); });
    pdfBoxes.forEach(function (b) { b.classList.remove("is-active"); });
    popover.classList.remove("is-visible");
  }

  hotspots.forEach(function (spot) {
    spot.addEventListener("mouseenter", function () {
      activateSync(spot.getAttribute("data-sync"), spot, spot);
    });
    spot.addEventListener("mouseleave", clearSync);
  });

  pdfBoxes.forEach(function (box) {
    box.addEventListener("mouseenter", function () {
      const primaryZone = (box.getAttribute("data-pdf-zone") || "").split(/\s+/)[0];
      const matchingSpot = hotspots.find(function (h) {
        return h.getAttribute("data-sync") === primaryZone;
      });
      if (matchingSpot) {
        hotspots.forEach(function (h) {
          h.classList.toggle("is-active", h.getAttribute("data-sync") === primaryZone);
        });
        box.classList.add("is-active");
        popCode.textContent = matchingSpot.getAttribute("data-tip-code") || "";
        popTag.textContent = "对应左侧 QMD 语法";
        popDesc.textContent = matchingSpot.getAttribute("data-tip-desc") || "";
        popover.classList.add("is-visible");
        positionPopoverAbove(box);
      }
    });
    box.addEventListener("mouseleave", clearSync);
  });

  window.addEventListener("scroll", function () {
    if (popover.classList.contains("is-visible")) {
      clearSync();
    }
  }, { passive: true });

  /* =========================================================
     3. Git Auto-Carousel Diff Viewer (Exact 5 Fixed Rows Each — Zero Height Jump)
     ========================================================= */
  const gitWindow = document.getElementById("git-diff-window");
  const gitSceneBtns = Array.from(document.querySelectorAll("[data-git-scene]"));
  const gitCommitFile = document.getElementById("git-commit-file");
  const gitDiffBody = document.getElementById("git-diff-tbody");

  const sceneOrder = ["prose", "formula", "bib"];
  let currentSceneIdx = 0;
  let carouselTimer = null;
  let isPaused = false;

  // Every single scene has EXACTLY 5 single-line rows so height never changes by 1px!
  const gitScenes = {
    prose: {
      file: "article/introduction.qmd",
      rows: [
        { oldN: "3", newN: "3", type: "ctx", sign: " ", html: "## 研究背景" },
        { oldN: "4", newN: "4", type: "ctx", sign: " ", html: "" },
        {
          oldN: "5",
          newN: "",
          type: "del",
          sign: "-",
          html: '论文内容与版式<span class="diff-inline-del">混杂在同一文件中，手工改编号易出错</span>。',
        },
        {
          oldN: "",
          newN: "5",
          type: "add",
          sign: "+",
          html: '论文内容与版式<span class="diff-inline-add">分别维护，修订时保留稳定的引用标识</span>。',
        },
        {
          oldN: "6",
          newN: "6",
          type: "ctx",
          sign: " ",
          html: "Quarto 提供 Markdown 入口，LaTeX 承担最终排版 [@quarto]。",
        },
      ],
    },
    formula: {
      file: "article/method.qmd",
      rows: [
        { oldN: "23", newN: "23", type: "ctx", sign: " ", html: "构建含双向固定效应的基准回归方程：" },
        { oldN: "24", newN: "24", type: "ctx", sign: " ", html: "$$" },
        {
          oldN: "25",
          newN: "",
          type: "del",
          sign: "-",
          html: 'y_{it} = \\alpha + \\beta X_{it} + <span class="diff-inline-del">\\varepsilon_{it}</span>',
        },
        {
          oldN: "",
          newN: "25",
          type: "add",
          sign: "+",
          html: 'y_{it} = \\alpha + \\beta X_{it} + <span class="diff-inline-add">\\mu_i + \\lambda_t + \\varepsilon_{it}</span>',
        },
        { oldN: "26", newN: "26", type: "ctx", sign: " ", html: "$$ {#eq-model}" },
      ],
    },
    bib: {
      file: "references.bib",
      rows: [
        { oldN: "9", newN: "9", type: "ctx", sign: " ", html: "}" },
        { oldN: "", newN: "10", type: "add", sign: "+", html: '<span class="diff-inline-add">@online{quarto,</span>' },
        { oldN: "", newN: "11", type: "add", sign: "+", html: "  author  = {{Posit PBC}}," },
        { oldN: "", newN: "12", type: "add", sign: "+", html: "  title   = {Quarto}, url = {https://quarto.org/}" },
        { oldN: "", newN: "13", type: "add", sign: "+", html: "}" },
      ],
    },
  };

  let switchTimeout = null;

  function populateDiffRows(scene) {
    if (gitCommitFile) {
      gitCommitFile.textContent = scene.file;
      gitCommitFile.classList.remove("is-switching");
    }
    gitDiffBody.classList.remove("diff-tbody-FadeOut");
    gitDiffBody.innerHTML = scene.rows
      .map(function (r, idx) {
        const cls = r.type === "del" ? "diff-row is-del" : r.type === "add" ? "diff-row is-add" : "diff-row";
        const delay = (idx * 28) + "ms";
        return (
          '<tr class="' + cls + '" style="animation-delay:' + delay + ';">' +
            '<td class="diff-num">' + r.oldN + "</td>" +
            '<td class="diff-num">' + r.newN + "</td>" +
            '<td class="diff-sign">' + r.sign + "</td>" +
            '<td class="diff-code">' + r.html + "</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  function renderGitScene(key, animate) {
    const scene = gitScenes[key] || gitScenes.prose;
    if (!gitDiffBody) return;
    currentSceneIdx = Math.max(0, sceneOrder.indexOf(key));

    gitSceneBtns.forEach(function (b) {
      const active = b.getAttribute("data-git-scene") === key;
      b.classList.remove("is-active");
      if (active) {
        void b.offsetWidth;
        b.classList.add("is-active");
      }
    });

    clearTimeout(switchTimeout);
    if (!animate) {
      populateDiffRows(scene);
      return;
    }

    if (gitCommitFile) gitCommitFile.classList.add("is-switching");
    gitDiffBody.classList.add("diff-tbody-FadeOut");
    switchTimeout = setTimeout(function () {
      populateDiffRows(scene);
    }, 125);
  }

  function startCarousel() {
    clearInterval(carouselTimer);
    carouselTimer = setInterval(function () {
      if (isPaused) return;
      const nextIdx = (currentSceneIdx + 1) % sceneOrder.length;
      renderGitScene(sceneOrder[nextIdx], true);
    }, 3600);
  }

  gitSceneBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      const key = btn.getAttribute("data-git-scene") || "prose";
      if (sceneOrder[currentSceneIdx] === key) return;
      renderGitScene(key, true);
      startCarousel();
    });
  });

  if (gitWindow) {
    gitWindow.addEventListener("mouseenter", function () {
      isPaused = true;
      gitWindow.classList.add("is-paused");
    });
    gitWindow.addEventListener("mouseleave", function () {
      isPaused = false;
      gitWindow.classList.remove("is-paused");
    });
  }

  renderGitScene("prose", false);
  startCarousel();
})();

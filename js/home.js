(function () {
  "use strict";

  /* =========================================================
     1. Rich Interactive 3D Parallax Tilt + Specular Glare on Hero Screenshot
     ========================================================= */
  const heroStage = document.getElementById("hero-tilt-stage");
  const heroShot = document.getElementById("hero-perspective-shot");

  if (heroStage && heroShot) {
    const canTilt = window.matchMedia("(min-width: 961px) and (prefers-reduced-motion: no-preference)");
    let resetTimer = null;

    heroStage.addEventListener("mouseenter", function () {
      if (!canTilt.matches) return;
      clearTimeout(resetTimer);
      heroShot.classList.remove("is-resetting");
      heroShot.classList.add("is-interacting");
      heroShot.style.setProperty("--glare-opacity", "1");
    });

    heroStage.addEventListener("mousemove", function (e) {
      if (!canTilt.matches) return;
      const rect = heroStage.getBoundingClientRect();
      const nx = (e.clientX - rect.left) / rect.width;
      const ny = (e.clientY - rect.top) / rect.height;

      const tiltY = -14 + nx * 20;
      const tiltX = 8 - ny * 15;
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

    function resetTilt() {
      if (!heroShot.classList.contains("is-interacting")) return;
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
    }

    heroStage.addEventListener("mouseleave", resetTilt);
    canTilt.addEventListener("change", resetTilt);
  }

  /* =========================================================
     2. Git Animated Auto-Carousel Diff Viewer (Fixed 5-Row Height)
     ========================================================= */
  const gitWindow = document.getElementById("git-diff-window");
  const gitSceneBtns = Array.from(document.querySelectorAll("[data-git-scene]"));
  const gitCommitFile = document.getElementById("git-commit-file");
  const gitDiffBody = document.getElementById("git-diff-tbody");

  const sceneOrder = ["prose", "formula", "bib"];
  let currentSceneIdx = 0;
  let carouselTimer = null;
  let switchTimeout = null;
  let isPaused = false;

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

  function populateDiffRows(scene) {
    if (gitCommitFile) {
      gitCommitFile.textContent = scene.file;
      gitCommitFile.classList.remove("is-switching");
    }
    gitDiffBody.classList.remove("diff-tbody-FadeOut");
    gitDiffBody.innerHTML = scene.rows
      .map(function (r, idx) {
        const cls = r.type === "del" ? "diff-row is-del" : r.type === "add" ? "diff-row is-add" : "diff-row";
        const delay = idx * 28 + "ms";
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

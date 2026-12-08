(function () {
  "use strict";

  const gitSceneBtns = document.querySelectorAll("[data-git-scene]");
  const gitCommitFile = document.getElementById("git-commit-file");
  const gitDiffBody = document.getElementById("git-diff-tbody");

  const gitScenes = {
    prose: {
      file: "article/introduction.qmd",
      rows: [
        { oldN: "3", newN: "3", type: "ctx", sign: " ", html: "## 研究背景" },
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
          html: '论文内容与版式<span class="diff-inline-add">分别维护，修订时保留稳定的交叉引用标识</span>。',
        },
        {
          oldN: "6",
          newN: "6",
          type: "ctx",
          sign: " ",
          html: "Quarto 提供 Markdown 编排入口，LaTeX 承担最终排版 [@quarto; @knuth1984]。",
        },
      ],
    },
    formula: {
      file: "article/method.qmd",
      rows: [
        { oldN: "24", newN: "24", type: "ctx", sign: " ", html: "$$" },
        {
          oldN: "25",
          newN: "",
          type: "del",
          sign: "-",
          html: 'y_{i,t} = \\alpha + \\beta X_{i,t} + <span class="diff-inline-del">\\varepsilon_{i,t}</span>',
        },
        {
          oldN: "",
          newN: "25",
          type: "add",
          sign: "+",
          html: 'y_{i,t} = \\alpha + \\beta X_{i,t} + <span class="diff-inline-add">\\mu_i + \\lambda_t + \\varepsilon_{i,t}</span>',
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

  function renderGitScene(key) {
    const scene = gitScenes[key] || gitScenes.prose;
    if (!gitDiffBody) return;
    if (gitCommitFile) gitCommitFile.textContent = scene.file;
    gitDiffBody.innerHTML = scene.rows
      .map(function (r) {
        const cls = r.type === "del" ? "diff-row is-del" : r.type === "add" ? "diff-row is-add" : "diff-row";
        return (
          '<tr class="' + cls + '">' +
            '<td class="diff-num">' + r.oldN + "</td>" +
            '<td class="diff-num">' + r.newN + "</td>" +
            '<td class="diff-sign">' + r.sign + "</td>" +
            '<td class="diff-code">' + r.html + "</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  gitSceneBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      const key = btn.getAttribute("data-git-scene") || "prose";
      gitSceneBtns.forEach(function (b) {
        b.classList.toggle("is-active", b === btn);
      });
      renderGitScene(key);
    });
  });

  renderGitScene("prose");
})();

// SPDX-License-Identifier: AGPL-3.0-or-later
// Run from the thesis root with "quarto run preview/live.ts". All generated
// sources and pages are private to this process, including the Quarto build.
import { connect, installed } from "./tinymist.ts";

const windows = Deno.build.os === "windows";
const bin = Deno.env.get("QUARTO_BIN_PATH");
if (!bin) throw Error("请从论文根目录运行 quarto run preview/live.ts");
const quarto = bin + (windows ? "/quarto.exe" : "/quarto");
const typst = Deno.env.get("QUARTO_TYPST") || Deno.execPath().replace(/deno(\.exe)?$/i, "typst$1");
const entry = Deno.args[0] ?? "index.qmd";
if (!/^[^./\\-][^/\\]*\.qmd$/i.test(entry) || !Deno.lstatSync(entry).isFile) {
  throw Error("请指定论文根目录中的 QMD 入口文件。");
}

type Source = { stamp: string; text?: string };
type Sources = Map<string, Source>;
const decoder = new TextDecoder();
const pdfjs = Deno.env.get("QUARTO_SHARE_PATH") + "/formats/pdf/pdfjs/";
const viewer = Deno.readTextFileSync(pdfjs + "web/viewer.html").replace(
  "</body>",
  () => Deno.readTextFileSync(new URL("viewer.html", import.meta.url)) + "</body>",
);
const temp = Deno.makeTempDirSync({ prefix: "zufe-preview-" });
const work = temp + "/project";
let stage: Sources = new Map();
let compiled = "";
const marker = "/*zufe-" + crypto.randomUUID() + ":";
let revision = 0;
let pdf: Uint8Array<ArrayBuffer> | undefined;
let generation = 0;
let pending = true;
let wake: (() => void) | undefined;
let published = Promise.withResolvers<void>();
let status = "正在准备预览…";

function invalidate() {
  pending = true;
  wake?.();
}

// Snapshot only thesis inputs. Ignore user caches, other projects and symlinks.
// Read QMD contents even when an editor preserves size and modification time.
function snapshot(): Sources {
  const files: Sources = new Map();
  function walk(dir: string) {
    for (const item of Deno.readDirSync(dir || ".")) {
      if (item.name.startsWith(".") || item.isSymlink) continue;
      const path = dir + item.name;
      if (item.isDirectory) {
        if (item.name !== "node_modules" && !/^(_output|output|preview|tests|scripts|docs)$/.test(path)) {
          walk(path + "/");
        }
      } else if (
        item.isFile && (path.startsWith("_extensions/") ||
          /\.(qmd|md|bib|bibtex|json|ya?ml|csl|png|jpe?g|gif|webp|svg|pdf|typ|csv|txt|lua|py|cpp|cc|cxx|hpp|h|c|java|jl|r|m|sql|js|ts|rs|go|sh|tex)$/i
            .test(path))
      ) {
        if (path === entry.replace(/qmd$/i, "typ") || path === entry.replace(/qmd$/i, "pdf")) continue;
        const { size, mtime } = Deno.statSync(path);
        const text = /\.(qmd|md)$/i.test(path) ? Deno.readTextFileSync(path) : undefined;
        files.set(path, { stamp: size + "/" + mtime?.getTime(), text });
      }
    }
  }
  walk("");
  return files;
}

function changed(next: Sources) {
  return [...new Set([...stage.keys(), ...next.keys()])].filter((name) =>
    stage.get(name)?.text !== next.get(name)?.text ||
    ((!compiled || next.get(name)?.text === undefined) && stage.get(name)?.stamp !== next.get(name)?.stamp)
  );
}

// Convert both revisions together. Only splice a fragment if the old one
// matches Quarto's output exactly. Unknown constructs go through Quarto.
async function convert(blocks: string[]) {
  const file = temp + "/fragments.md";
  Deno.writeTextFileSync(file, blocks.join("\n\n"));
  const pandoc = Deno.execPath().replace(/deno(\.exe)?$/i, "pandoc$1");
  let result;
  try {
    result = await new Deno.Command(pandoc, {
      args: ["--sandbox", "--from=markdown", "--to=typst", "--wrap=none", file],
    }).output();
  } catch (err) {
    if (err instanceof Deno.errors.NotFound) return;
    throw err;
  }
  if (!result.success || result.stderr.length) return;
  const output = decoder.decode(result.stdout).trim().split(/\r?\n\r?\n/);
  if (output.length === blocks.length) return output;
}

async function equation(before: string, after: string, id: string) {
  if (/[$%#@]|{{<|\\(def|newcommand|label|tag|input|include)\b/.test(before + "\n" + after)) return;
  const math = await convert([before, after].map((s) => `$$\n${s}\n$$`));
  if (!math?.every((s) => /^\$ [^$\n]+ \$$/.test(s))) return;
  const from = math[0] + "<" + id + ">";
  if (!compiled.includes("\n" + from) || compiled.indexOf(from) !== compiled.lastIndexOf(from)) return;
  return spliceLine(from, math[1] + "<" + id + ">");
}

// The template puts plain cover values in a JSON string. Keep structured YAML,
// anonymous papers and references to metadata on the full Quarto path.
function cover(before: string, after: string, prefix: string[]) {
  const scalar =
    /^(author|title|  (?:title-en|subtitle(?:-en)?|department|major|supervisor|class|student-id)): (?:"([\p{L}\p{N} ，。：、（）]+)"|(\p{Script=Han}+))$/u;
  const a = before.match(scalar), b = after.match(scalar);
  if (!a || !b || a[1] !== b[1]) return;
  if (a[1].startsWith(" ") && prefix.findLast((line) => /^\S/.test(line)) !== "zufe-thesis:") return;
  const key = a[1].trim(), value = b[2] ?? b[3];
  if (value.trim() !== value || value.includes("  ")) return;
  for (const file of stage.values()) if (file.text && /{{<\s*meta\b/i.test(file.text)) return;
  const encoded = compiled.match(/^#show: thesis\.with\(info: json\(bytes\(("(?:\\.|[^"\\])*")\)\)/m)?.[1];
  if (!encoded) return;
  const info = JSON.parse(JSON.parse(encoded));
  if (info.anonymous !== false || info[key] !== (a[2] ?? a[3])) return;
  info[key] = value;
  return spliceLine(encoded, JSON.stringify(JSON.stringify(info)));
}

// Paragraphs can split or join. Include the preceding paragraph as
// an anchor when a complete paragraph is inserted or deleted.
async function paragraphs(old: string, current: string) {
  const a = old.trimEnd().split(/\r?\n\r?\n/), b = current.trimEnd().split(/\r?\n\r?\n/);
  const limit = Math.min(a.length, b.length);
  let i = 0, tail = 0;
  while (i < limit && a[i] === b[i]) i++;
  while (i + tail < limit && a.at(-1 - tail) === b.at(-1 - tail)) tail++;
  if (i + tail === limit) i--;
  if (i < 0) return;
  const from = a.slice(i, a.length - tail), to = b.slice(i, b.length - tail);
  const blocks = [...from, ...to];
  // Keep cross-references, custom commands and structural Markdown on the
  // full path. Pandoc handles simple inline math and bibliography citations.
  const plain = /^[\p{L}\p{N}][\p{L}\p{N}，。：；、？！“”‘’（）《》… ]*$/u;
  const inline = /\$[a-zA-Z0-9 +*/^_().=-]+\$|\[@[a-zA-Z][a-zA-Z0-9]*\]/g;
  if (!blocks.every((s) => plain.test(s.replace(inline, "x")) && !s.endsWith(" ") && !s.includes("  "))) {
    return;
  }
  const output = blocks.every((s) => plain.test(s)) ? blocks : await convert(blocks);
  if (!output) return;
  const text = output.slice(0, from.length).join("\n\n");
  if (!unambiguous(old, from.join("\n\n"), text) || !compiled.includes("\n" + text)) return;
  const end = compiled.slice(compiled.indexOf(text) + text.length);
  if (!end.startsWith("\n") && !end.startsWith(marker)) return;
  return spliceLine(text, output.slice(from.length).join("\n\n"));
}

function unambiguous(old: string, text: string, output = text) {
  const unique = (s: string, part: string) => s.includes(part) && s.indexOf(part) === s.lastIndexOf(part);
  if (!unique(old, text) || !unique(compiled, output)) return false;
  let matches = 0;
  for (const file of stage.values()) if (file.text?.includes(text) && ++matches > 1) return false;
  return true;
}

// Only patch unambiguous values. Quarto handles changes to document structure.
async function patch(next: Sources, names: string[]): Promise<string | undefined> {
  if (names.length !== 1 || !compiled) return;
  const name = names[0];
  const old = stage.get(name)?.text;
  const current = next.get(name)?.text;
  if (!old || !current || name.startsWith("_extensions/")) return;
  const lines = old.split(/\r?\n/), edited = current.split(/\r?\n/);
  let i = 0;
  while (i < lines.length && lines[i] === edited[i]) i++;
  const prefix = lines.slice(0, i);
  const single = lines.length === edited.length && i < lines.length &&
    lines.every((s, n) => n === i || s === edited[n]);
  if (prefix[0]?.trim() === "---" && !prefix.slice(1).some((s) => /^(---|\.\.\.)\s*$/.test(s))) {
    if (single && name === entry) return cover(lines[i], edited[i], prefix);
    return;
  }
  const id = lines[i + 1]?.match(/^\$\$ +\{#(eq-[\p{L}\p{N}._-]+)\}\s*$/u)?.[1];
  if (
    single && id && lines[i - 1] === "$$" && prefix.filter((s) => /^\s*[`~]{3,}/.test(s)).length % 2 === 0
  ) {
    return equation(lines[i], edited[i], id);
  }
  if (prefix.filter((s) => /^\s*([`~]{3,}|\$\$)/.test(s)).length % 2) return;
  if (!single) return paragraphs(old, current);
  if (!lines[i - 1] && !lines[i + 1] && /\$|\[@/.test(lines[i] + edited[i])) {
    const fragment = await paragraphs(old, current);
    if (fragment) return fragment;
  }
  if (lines[i].match(/\s*$/)?.[0] !== edited[i].match(/\s*$/)?.[0]) return;
  const before = lines[i].trimEnd(), after = edited[i].trimEnd();
  if (before.startsWith("#")) {
    const heading = /^(#{1,3}) (\p{Script=Han}+)(?: \{#(sec-[\w.-]+)\})?$/u;
    const a = before.match(heading), b = after.match(heading);
    if (!a || !b || a[1] !== b[1] || a[3] !== b[3]) return;
    const line = (m: RegExpMatchArray) => "=".repeat(m[1].length) + " " + m[2] + "\n<" + (m[3] || m[2]) + ">";
    if (!a[3] && (compiled.includes("<" + b[2] + ">") || compiled.includes("<" + a[2] + "-1>"))) return;
    if (!unambiguous(old, before, line(a)) || !compiled.includes("\n" + line(a))) return;
    return spliceLine(line(a), line(b));
  }
  if (!/^[\p{L}\p{N}@]/u.test(before) || !/^[\p{L}\p{N}@]/u.test(after)) return;
  // A run can sit between citations or math. It must be unique in both the
  // source set and the unwrapped writer output. Require unchanged delimiters.
  const literal = /[\p{L}\p{N}，。：；、？！“”‘’（）《》… ]+/gu;
  const runs = [...before.matchAll(literal)], replacements = [...after.matchAll(literal)];
  if (runs.length !== replacements.length) return;
  const pos = runs.findIndex((r, n) => r[0] !== replacements[n][0]);
  if (pos < 0) return;
  const run = runs[pos], text = replacements[pos][0];
  const offset = run.index!;
  if (
    before.slice(0, offset) + text + before.slice(offset + run[0].length) !== after ||
    /[\x60$#@<>{}\\=/:.-]/.test(before[offset - 1] ?? "") ||
    text.startsWith(" ") !== run[0].startsWith(" ") || text.endsWith(" ") !== run[0].endsWith(" ") ||
    /  /.test(text) || text.trim().length < 2 || run[0].trim().length < 4
  ) return;
  if (!unambiguous(old, run[0])) return;
  return spliceLine(run[0], text);
}

function spliceLine(from: string, text: string) {
  // Force a fresh parse for equal-length substitutions (乙 → 丙) while
  // keeping the invalidated region local to the edited line. The marker
  // lives in our private .typ file and is replaced on the next edit.
  const start = compiled.indexOf(from);
  const end = compiled.indexOf("\n", start + from.length);
  if (end < 0) return;
  const tail = compiled.slice(start + from.length, end).split(marker, 1)[0];
  return compiled.slice(0, start) + text + tail + marker + (++revision) + "*/" + compiled.slice(end);
}

const tinymist = installed(typst);
let fallback = false;
let compiler: ReturnType<typeof connect> | undefined;
async function* completions(proc: Deno.ChildProcess) {
  let pending = "";
  for await (const chunk of proc.stderr.pipeThrough(new TextDecoderStream())) {
    const lines = (pending + chunk).split("\n");
    pending = lines.pop()!;
    for (const line of lines) {
      if (/^\[\d+:\d+:\d+\] compiled with errors/.test(line)) {
        throw Error("排版失败，请检查最近的修改。");
      }
      if (/^\[\d+:\d+:\d+\] compiled (successfully|with warnings)/.test(line)) yield;
      if (line.includes("error:")) console.error(line);
    }
  }
  throw Error("Typst 已退出，请检查终端输出。");
}

async function stop() {
  fallback = false;
  if (!compiler) return;
  const { proc } = compiler;
  compiler = undefined;
  try {
    proc.kill();
  } catch (e) {
    // Deno throws TypeError if it has already reaped the child.
    const exited = e instanceof TypeError && e.message.includes("already terminated");
    if (!exited && !(e instanceof Deno.errors.NotFound)) throw e;
  }
  await proc.status;
}

async function rebuild(warm: boolean) {
  status = "正在重新解析论文…";
  if (!warm) {
    await stop();
    try {
      Deno.removeSync(work, { recursive: true });
    } catch (e) {
      if (!(e instanceof Deno.errors.NotFound)) throw e;
    }
    Deno.mkdirSync(work);
  }
  // A fresh Quarto pass needs the latest text of *all* chapters, including
  // changes that so far have only reached the running Typst compiler.
  for (const [path, value] of stage) {
    if (warm && value.text === undefined) continue;
    const parent = path.lastIndexOf("/");
    if (parent >= 0) Deno.mkdirSync(work + "/" + path.slice(0, parent), { recursive: true });
    if (value.text !== undefined) Deno.writeTextFileSync(work + "/" + path, value.text);
    else Deno.copyFileSync(path, work + "/" + path);
  }
  const render = await new Deno.Command(quarto, {
    cwd: work,
    env: { ZUFE_PREVIEW: "1" },
    args: [
      "render",
      entry,
      "--to",
      "zufe-thesis-pdf",
      "--no-execute",
      "--wrap=none",
      "-M",
      "output-ext:typ",
      "--output-dir",
      "_preview",
      "-o",
      "zufe.typ",
      "--quiet",
    ],
  }).output();
  if (!render.success) {
    console.error(decoder.decode(render.stderr), decoder.decode(render.stdout));
    throw Error("Quarto 解析失败，请查看终端，修正后保存。");
  }
  const source = Deno.readTextFileSync(work + "/_preview/zufe.typ");
  if (!warm) return source;
  // Preserve unchanged lines, including their private revision comments.
  // Removing a comment at the top would invalidate the layout down to the edit.
  const old = compiled.split("\n"), lines = source.split("\n");
  for (let i = 0; i < lines.length && old[i]?.split(marker, 1)[0] === lines[i]; i++) lines[i] = old[i];
  for (let i = 1; i <= lines.length && old.at(-i)?.split(marker, 1)[0] === lines.at(-i); i++) {
    lines[lines.length - i] = old.at(-i)!;
  }
  return lines.join("\n");
}

function watch(paths: string[]) {
  const args = [
    "watch",
    "--input",
    "zufe-preview=true",
    "--root",
    ".",
    "--diagnostic-format",
    "short",
    ...paths.flatMap((path) => ["--font-path", path]),
    ".live.typ",
    ".live.pdf",
  ];
  const proc = new Deno.Command(typst, { cwd: work, args, stderr: "piped" }).spawn();
  const results = completions(proc);
  return {
    proc,
    async render() {
      await results.next();
    },
  };
}

async function compile(src: string): Promise<Uint8Array<ArrayBuffer>> {
  const exe = fallback ? undefined : await tinymist;
  // A missing entry keeps Tinymist polling and invalidating its layout cache.
  if (!compiler || !exe) Deno.writeTextFileSync(work + "/.live.typ", src);
  let timer;
  try {
    if (!compiler) {
      const fonts = [...stage.keys()].find((p) => p.endsWith("/zufe-thesis/pdf/template.typ"));
      const paths = [Deno.env.get("QUARTO_SHARE_PATH") + "/formats/typst/fonts"];
      if (fonts) paths.push(work + "/" + fonts.replace(/template\.typ$/, "zufe-quarto-assets/fonts"));
      compiler = exe ? connect(exe, work, paths) : watch(paths);
    }
    await Promise.race([
      compiler.render(src),
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(Error("预览超时，请重新保存。")), exe ? 5000 : 60000);
      }),
    ]);
    return Deno.readFileSync(work + "/.live.pdf");
  } catch (error) {
    if (!exe) throw error;
    console.warn("切换到 Quarto 内置 Typst。", String(error));
    await stop();
    // If both engines reject a draft, retry Tinymist on the next valid save.
    fallback = true;
    return compile(src);
  } finally {
    clearTimeout(timer);
  }
}

async function update() {
  const next = snapshot();
  const names = changed(next);
  if (!names.length) return;
  const start = performance.now();
  const partial = await patch(next, names);
  const warm = !!compiled && names.every((n) => stage.get(n)?.text !== undefined && next.has(n));
  stage = next;
  status = "正在更新…";
  const src = partial || await rebuild(warm);
  if (warm && src === compiled) {
    status = "";
    return;
  }
  pdf = await compile(src);
  compiled = src;
  generation++;
  status = "";
  console.log((partial ? "增量" : "整篇") + " · " + Math.round(performance.now() - start) + " ms");
}

// VS Code tails the Quarto log to discover the PDF viewer and to reveal it
// again on Preview. Never pass the editor's session to a child render.
const log = Deno.env.get("ZUFE_PREVIEW_LOG");
const token = Deno.env.get("ZUFE_PREVIEW_TOKEN");
Deno.env.delete("ZUFE_PREVIEW_LOG");
Deno.env.delete("ZUFE_PREVIEW_TOKEN");
function announce(url = "") {
  if (log) Deno.writeTextFileSync(log, "Output created: index.pdf\n" + url, { append: true });
}

function control(url: URL) {
  if (url.pathname === "/4231F431-58D3-4320-9713-994558E4CC45") {
    setTimeout(shutdown, 0);
    return new Response("stopped");
  }
  if (url.pathname !== "/" + token) return;
  const path = url.searchParams.get("path") ?? "";
  const format = url.searchParams.get("format");
  const root = Deno.cwd() + "/";
  const chapter = path.startsWith(root + "article/") && path.endsWith(".qmd") && !path.includes("/../");
  if ((path !== root + entry && !chapter) || (format && format !== "zufe-thesis-pdf")) {
    return new Response("restart", { status: 409 });
  }
  invalidate();
  announce();
  return new Response("rendered");
}

// Serve only Quarto's bundled PDF.js and the current in-memory PDF.
const route = "/" + crypto.randomUUID() + "/";
const mime: Record<string, string> = {
  js: "text/javascript",
  css: "text/css",
  svg: "image/svg+xml",
  gif: "image/gif",
  png: "image/png",
  properties: "text/plain",
  bcmap: "application/octet-stream",
  cur: "image/x-icon",
};
const server = Deno.serve({
  hostname: "127.0.0.1",
  port: 0,
  onListen({ port }) {
    const url = "http://127.0.0.1:" + port + route + "web/viewer.html";
    if (log) announce("Browse at " + url + "\n");
    else console.log("预览链接（在浏览器中打开）\n" + url);
  },
}, async (req) => {
  const url = new URL(req.url);
  const missing = () => new Response(null, { status: 404 });
  if (req.method !== "GET") return missing();
  if (!url.pathname.startsWith(route)) {
    if (
      token && !req.headers.has("origin") && !req.headers.has("sec-fetch-site") &&
      url.hostname === "127.0.0.1"
    ) {
      return control(url) ?? missing();
    }
    return missing();
  }
  const item = url.pathname.slice(route.length);
  const headers = { "Cache-Control": "no-store", "Referrer-Policy": "no-referrer" };
  if (item === "web/state") {
    // Wait for the next frame instead of adding a polling interval to every edit.
    if (pdf && url.searchParams.get("after") === String(generation)) {
      let timer;
      await Promise.race([published.promise, new Promise((r) => timer = setTimeout(r, 5000))]);
      clearTimeout(timer);
    }
    return Response.json({ status, generation: pdf ? generation : 0 }, { headers });
  }
  if (item === "web/index.pdf" && pdf) {
    return new Response(pdf, { headers: { ...headers, "Content-Type": "application/pdf" } });
  }
  if (item === "web/viewer.html") {
    return new Response(viewer, { headers: { ...headers, "Content-Type": "text/html; charset=utf-8" } });
  }
  const type = mime[item.split(".").pop()!];
  if (type && /^(web|build)\/[\w./-]+$/.test(item) && !item.includes("..")) {
    try {
      return new Response(await Deno.readFile(pdfjs + item), { headers: { "Content-Type": type } });
    } catch (e) {
      if (!(e instanceof Deno.errors.NotFound)) throw e;
    }
  }
  return missing();
});

// React to saves immediately. A slow scan also covers file systems that do
// not forward all change notifications across a container mount.
let changes: Deno.FsWatcher | undefined;
let closed = false;
async function listen() {
  try {
    changes = Deno.watchFs(".");
    for await (const event of changes) {
      if (event.kind !== "access") invalidate();
    }
  } catch (err) {
    if (!closed) console.warn("将改用轮询检查文件变化。", err);
    changes = undefined;
  }
}

function shutdown() {
  if (closed) return;
  closed = true;
  invalidate();
  published.resolve();
  changes?.close();
  server.shutdown();
}
Deno.addSignalListener("SIGINT", shutdown);
if (!windows) {
  Deno.addSignalListener("SIGTERM", shutdown);
  Deno.addSignalListener("SIGHUP", shutdown);
}
try {
  listen();
  while (!closed) {
    if (!pending) {
      let timer;
      await new Promise<void>((resolve) => {
        wake = resolve;
        timer = setTimeout(resolve, changes ? 1000 : 100);
      });
      clearTimeout(timer);
      wake = undefined;
      if (closed) break;
    }
    pending = false;
    const previous = pdf;
    try {
      await update();
    } catch (err) {
      pdf = undefined;
      compiled = "";
      status = String(err);
      console.error(status);
      await stop();
    }
    if (pdf !== previous) {
      published.resolve();
      published = Promise.withResolvers<void>();
    }
  }
} finally {
  await stop();
  Deno.removeSync(temp, { recursive: true });
}

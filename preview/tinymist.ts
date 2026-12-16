// SPDX-License-Identifier: AGPL-3.0-or-later
// An installed Tinymist can compile in memory, without typst watch's 100 ms
// file-event delay. Both sources must match Quarto's Typst version.
import { existsSync } from "node:fs";
import { Buffer } from "node:buffer";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

function executable() {
  const bundled = "/opt/zufe/editor/tinymist";
  if (Deno.build.os === "linux" && existsSync(bundled)) return bundled;
  const home = Deno.env.get("HOME") ?? Deno.env.get("USERPROFILE");
  if (!home) return;
  const folder = Deno.env.get("VSCODE_AGENT_FOLDER") || home + "/.vscode";
  const extensions = folder + "/extensions/";
  const registry = JSON.parse(Deno.readTextFileSync(extensions + "extensions.json"));
  const entry = registry.find((e: { identifier: { id: string } }) =>
    e.identifier.id === "myriad-dreamin.tinymist"
  );
  const dir = entry?.relativeLocation;
  if (!dir || !/^myriad-dreamin\.tinymist-[\w.-]+$/.test(dir)) return;
  return extensions + dir + "/out/tinymist" + (Deno.build.os === "windows" ? ".exe" : "");
}

export async function installed(typst: string) {
  if (Deno.env.get("QUARTO_TYPST")) return;
  try {
    const exe = executable();
    if (!exe) return;
    async function version(bin: string) {
      const result = await new Deno.Command(bin, { args: ["--version"], signal: AbortSignal.timeout(2000) })
        .output();
      return new TextDecoder().decode(result.stdout);
    }
    const [cli, server] = await Promise.all([version(typst), version(exe)]);
    const expected = cli.match(/^typst (\S+)/)?.[1];
    if (expected && server.match(/^Typst Version:\s+(\S+)/m)?.[1] === expected) return exe;
  } catch {
    // Quarto alone is sufficient.
  }
}

export function connect(exe: string, root: string, fontPaths: string[]) {
  const proc = new Deno.Command(exe, {
    args: ["lsp"],
    cwd: root,
    stdin: "piped",
    stdout: "piped",
    stderr: "null",
  }).spawn();
  const output = proc.stdout.getReader(), input = proc.stdin.getWriter();
  const file = join(root, ".live.typ");
  let buffer = Buffer.alloc(0), id = 0, version = 0;

  // LSP frames use byte counts. Notifications can precede each command reply.
  async function send(method: string, params: unknown, request = false) {
    const json = JSON.stringify({ jsonrpc: "2.0", id: request ? ++id : undefined, method, params });
    await input.write(Buffer.from("Content-Length: " + Buffer.byteLength(json) + "\r\n\r\n" + json));
    if (!request) return;
    while (true) {
      const split = buffer.indexOf("\r\n\r\n");
      if (split >= 0) {
        const size = Number(buffer.toString("ascii", 0, split).match(/Content-Length: (\d+)/i)?.[1]);
        if (!size) throw Error("Tinymist 响应无效");
        const end = split + 4 + size;
        if (buffer.length >= end) {
          const message = JSON.parse(buffer.toString("utf8", split + 4, end));
          buffer = buffer.subarray(end);
          if (message.id !== id || message.method) continue;
          if (message.error) throw Error(message.error.message);
          return message.result;
        }
      }
      const { value, done } = await output.read();
      if (done) throw Error("Tinymist 已退出");
      buffer = Buffer.concat([buffer, value]);
    }
  }

  async function render(text: string) {
    const textDocument = { uri: pathToFileURL(file).href, version: ++version };
    if (version === 1) {
      await send("initialize", {
        processId: Deno.pid,
        rootUri: pathToFileURL(root).href,
        capabilities: {},
        initializationOptions: {
          rootPath: root,
          fontPaths,
          typstExtraArgs: ["--input", "zufe-preview=true"],
          exportPdf: "never",
        },
      }, true);
      await send("initialized", {});
      await send("textDocument/didOpen", { textDocument: { ...textDocument, languageId: "typst", text } });
    } else {
      await send("textDocument/didChange", { textDocument, contentChanges: [{ text }] });
    }
    const result = await send("workspace/executeCommand", {
      command: "tinymist.exportPdf",
      arguments: [file, {}],
    }, true);
    if (result?.path !== join(root, ".live.pdf")) throw Error("Tinymist 未生成预览");
  }
  return { proc, render };
}

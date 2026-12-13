"use strict";

// Keep the version, Release digest and no-script download in index.html in sync.
const version = "v2.2.0";
const sha256 = "a427eff680f3d294f609cd4b0d04888c4a1dff8010b4861dc34f7744fce08034";
const filename = "zufe-thesis-example-" + version + ".pdf";
const release = "https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/download/" + version + "/" + filename;

async function fetchSample() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 12000);
  try {
    const response = await fetch("https://gh-proxy.org/" + release, {
      signal: controller.signal,
      referrerPolicy: "no-referrer"
    });
    if (!response.ok) throw new Error("PDF unavailable");
    const bytes = await response.arrayBuffer();
    const hash = await crypto.subtle.digest("SHA-256", bytes);
    const actual = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
    if (actual !== sha256) throw new Error("PDF checksum mismatch");
    return bytes;
  } finally {
    clearTimeout(timer);
  }
}

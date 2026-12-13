"use strict";

const repository = "zufe-thesis-toolkit/ZUFE-Thesis-Quarto";

// Keep the deadline active until the response body has been read.
async function readResponse(url, format, timeout) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  try {
    const response = await fetch(url, {
      signal: controller.signal,
      referrerPolicy: "no-referrer"
    });
    if (!response.ok) throw new Error("Request failed: " + response.status);
    return await response[format]();
  } finally {
    clearTimeout(timer);
  }
}

async function latestSample() {
  // The sample filename includes the release tag. Take both the URL and the
  // digest from GitHub so the download mirror cannot supply its own checksum.
  const release = await readResponse("https://api.github.com/repos/" + repository + "/releases/latest", "json", 6000);
  const tag = release.tag_name;
  const filename = "zufe-thesis-example-" + tag + ".pdf";
  const asset = release.assets.find(item => item.name === filename && item.state === "uploaded");
  const url = "https://github.com/" + repository + "/releases/download/" + tag + "/" + filename;
  if (!/^[a-zA-Z0-9][a-zA-Z0-9._-]*$/.test(tag) || asset?.browser_download_url !== url ||
      !/^sha256:[0-9a-f]{64}$/.test(asset.digest)) {
    throw new Error("No verified thesis sample in the latest release");
  }
  return { filename, url, digest: asset.digest };
}

async function fetchSample(sample) {
  const bytes = await readResponse("https://gh-proxy.org/" + sample.url, "arrayBuffer", 12000);
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  const actual = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
  if ("sha256:" + actual !== sample.digest) throw new Error("PDF checksum mismatch");
  return bytes;
}

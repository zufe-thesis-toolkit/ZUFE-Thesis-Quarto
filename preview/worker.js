"use strict";

importScripts("./sample.js?v=20261214a");

self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));

async function preview() {
  let sample;
  try {
    sample = await latestSample();
    const bytes = await fetchSample(sample);
    return new Response(bytes, {
      headers: {
        "Content-Type": "application/pdf",
        "Content-Disposition": 'inline; filename="' + sample.filename + '"',
        "Cache-Control": "no-store"
      }
    });
  } catch {
    return Response.redirect(self.registration.scope + (sample ? "?error=pdf" : "?error=release"));
  }
}

self.addEventListener("fetch", event => {
  // Keep existing shared ?pdf links working. The new route bypasses older
  // workers that still serve a pinned PDF during their first update.
  const url = event.request.url.split("#")[0];
  const scope = self.registration.scope;
  if (event.request.mode === "navigate" && (url === scope + "?latest" || url === scope + "?pdf")) {
    event.respondWith(preview());
  }
});

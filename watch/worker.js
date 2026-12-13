"use strict";

// Only this video needs GitHub's binary asset request header. Forward each
// byte range as a stream so playback and seeking never wait for the full MP4.
const asset = "https://gh-proxy.org/https://api.github.com/repositories/1456110949/releases/assets/875919383";
const localVideo = self.registration.scope + "full.mp4";

self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));

async function streamVideo(request) {
  const headers = new Headers({ Accept: "application/octet-stream" });
  const range = request.headers.get("Range");
  if (range) headers.set("Range", range);

  const response = await fetch(asset, {
    headers,
    credentials: "omit",
    referrerPolicy: "no-referrer",
    signal: request.signal
  });
  if (!response.ok || (range && response.status !== 206)) return Response.error();

  const result = new Headers({ "Content-Type": "video/mp4", "Cache-Control": "no-store" });
  for (const key of ["Content-Length", "Content-Range", "Accept-Ranges"]) {
    if (response.headers.has(key)) result.set(key, response.headers.get(key));
  }
  return new Response(response.body, { status: response.status, headers: result });
}

self.addEventListener("fetch", event => {
  if (event.request.method === "GET" && event.request.url === localVideo) {
    event.respondWith(streamVideo(event.request));
  }
});

"use strict";

importScripts("./sample.js?v=2.2.0");

self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));

self.addEventListener("fetch", event => {
  if (event.request.mode !== "navigate" || event.request.url.split("#")[0] !== self.registration.scope + "?pdf") return;

  // The Release and its mirrors force downloads. Serve only this verified
  // document inline, without copying it to Pages or a service worker cache.
  event.respondWith(fetchSample().then(bytes => new Response(bytes, {
    headers: {
      "Content-Type": "application/pdf",
      "Content-Disposition": 'inline; filename="' + filename + '"'
    }
  })).catch(() => Response.redirect(self.registration.scope + "?error")));
});

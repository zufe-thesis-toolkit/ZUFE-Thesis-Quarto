(function () {
  "use strict";

  const video = document.querySelector("video");
  const fast = video.querySelector("source").src;
  const sources = {
    ghfast: fast,
    "gh-proxy": "./full.mp4",
    github: fast.slice("https://ghfast.top/".length)
  };
  // Pin a single route for independent playback checks. Normal visits fail over.
  const requested = new URLSearchParams(location.search).get("route");
  const routes = Object.hasOwn(sources, requested) ? [requested] : Object.keys(sources);
  let timer;
  let position = 0;
  let switching = false;

  async function enableProxy() {
    const worker = navigator.serviceWorker;
    if (!worker) return false;
    await worker.register("./worker.js");
    await worker.ready;
    if (!worker.controller) {
      await new Promise(resolve => worker.addEventListener("controllerchange", resolve, { once: true }));
    }
    return !!worker.controller;
  }

  function stopTimer() {
    clearTimeout(timer);
  }

  function watchPlayback() {
    stopTimer();
    if (!video.paused && !video.ended) timer = setTimeout(nextRoute, 12000);
  }

  async function start() {
    try {
      await video.play();
    } catch (error) {
      // Native media errors select the next source. Autoplay policy only
      // changes how we start playback, never which source we use.
      if (error.name !== "NotAllowedError" || video.muted) return;
      video.muted = true;
      try {
        await video.play();
      } catch { /* The native play button stays available. */ }
    }
  }

  async function nextRoute() {
    if (switching) return;
    switching = true;
    stopTimer();
    if (video.currentTime > 0) position = video.currentTime;
    video.pause();

    while (routes.length) {
      const route = routes.shift();
      if (route === "gh-proxy") {
        const timeout = new Promise(resolve => setTimeout(resolve, 4000, false));
        if (!await Promise.race([enableProxy().catch(() => false), timeout])) continue;
      }
      video.src = sources[route];
      if (position) video.currentTime = position;
      switching = false;
      start();
      return;
    }

    video.hidden = true;
    document.querySelector("[role=status]").hidden = false;
  }

  video.addEventListener("error", nextRoute);
  for (const name of ["play", "waiting", "seeking"]) video.addEventListener(name, watchPlayback);
  for (const name of ["playing", "pause", "ended"]) video.addEventListener(name, stopTimer);
  video.addEventListener("seeked", function () {
    if (video.readyState >= HTMLMediaElement.HAVE_FUTURE_DATA) stopTimer();
  });
  nextRoute();
})();

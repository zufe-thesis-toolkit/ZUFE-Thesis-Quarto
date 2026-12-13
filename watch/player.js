(async function () {
  "use strict";

  const video = document.querySelector("video");
  const repository = "zufe-thesis-toolkit/.github";
  const releases = "https://github.com/" + repository + "/releases/";
  const official = "https://api.github.com/repos/" + repository + "/releases";
  // The named .github path is blocked on this mirror. Use the repository ID.
  const mirror = "https://gh-proxy.org/https://api.github.com/repositories/1456110949/releases";
  const filename = "ZUFE-Thesis-Quarto.mp4";
  const captionName = "ZUFE-Thesis-Quarto.vtt";

  async function read(url, timeout, captions = false) {
    const controller = new AbortController();
    const deadline = setTimeout(() => controller.abort(), timeout);
    try {
      const response = await fetch(url, {
        signal: controller.signal,
        referrerPolicy: "no-referrer",
        headers: captions ? { Accept: "application/octet-stream" } : {},
        cache: "no-cache"
      });
      if (!response.ok) return;
      return await (captions ? response.text() : response.json());
    } catch {
      // A slow or unavailable metadata endpoint must not block playback.
    } finally {
      clearTimeout(deadline);
    }
  }

  function selectDemo(release) {
    if (!release || release.draft || release.prerelease || !Array.isArray(release.assets)) return;
    const tag = release.tag_name;
    if (typeof tag !== "string" || !/^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(tag)) return;
    const base = releases + "download/" + tag + "/";
    function asset(name) {
      return release.assets.find(item => item?.name === name && item.state === "uploaded" &&
        Number.isSafeInteger(item.id) && item.id > 0 && item.browser_download_url === base + name);
    }
    const movie = asset(filename);
    if (movie) return { movie, captions: asset(captionName), page: releases + "tag/" + tag };
  }

  async function latestDemo() {
    for (const [api, timeout] of [[official, 2500], [mirror, 3500]]) {
      const latest = await read(api + "/latest", timeout);
      if (!latest) continue;
      const demo = selectDemo(latest);
      if (demo) return demo;

      // The organization may publish a different project between two demos.
      const recent = await read(api, timeout);
      if (Array.isArray(recent)) {
        for (const release of recent) {
          const previous = selectDemo(release);
          if (previous) return previous;
        }
      }
    }
  }

  async function addCaptions({ movie, captions }) {
    let src;
    if (captions && captions.size <= 512 * 1024) {
      const text = await read(mirror + "/assets/" + captions.id, 6000, true);
      if (text && /^WEBVTT(?:\s|$)/.test(text)) {
        src = URL.createObjectURL(new Blob([text], { type: "text/vtt" }));
      }
    }
    // The original release predates separate caption assets. Only its exact
    // video matches the bundled track, even if a file is replaced in place.
    if (!src && movie.digest === "sha256:ce80eae1bb2851e0d3b9642e65f8f13d2c654937ef830bdeca97e4bcc8b01992") {
      src = "./full.vtt";
    }
    if (!src) return;
    const track = document.createElement("track");
    track.kind = "subtitles";
    track.srclang = "zh";
    track.label = "简体中文";
    track.src = src;
    video.appendChild(track);
  }

  // Resolve once per visit. Seeks and route changes must use the same cut.
  const demo = await latestDemo();
  const url = demo ? demo.movie.browser_download_url : releases + "latest/download/" + filename;
  if (demo) {
    document.querySelector("[role=status] a:last-child").href = demo.page;
    addCaptions(demo);
  }
  const sources = {
    ghfast: "https://ghfast.top/" + url,
    "gh-proxy": demo && "./full.mp4?asset=" + demo.movie.id,
    github: url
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
    const script = new URL("./worker.js?v=20261214b", location.href).href;
    await worker.register(script);
    if (worker.controller?.scriptURL === script) return true;
    await new Promise(resolve => worker.addEventListener("controllerchange", resolve, { once: true }));
    return worker.controller?.scriptURL === script;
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
      if (!sources[route]) continue;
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

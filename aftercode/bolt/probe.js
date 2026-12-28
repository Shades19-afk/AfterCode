(() => {
  if (window !== top) return;
  const entries = {};
  let truncated = false, cls = 0, windowStart = 0, lastShift = 0, sum = 0;
  for (const type of ["layout-shift", "longtask", "largest-contentful-paint", "event", "long-animation-frame"]) {
    if (!PerformanceObserver.supportedEntryTypes.includes(type)) continue;
    entries[type] = [];
    new PerformanceObserver(list => {
      for (const e of list.getEntries()) {
        if (type === "layout-shift") {
          if (e.hadRecentInput) continue;
          if (!lastShift || e.startTime - lastShift >= 1000 || e.startTime - windowStart >= 5000) {
            windowStart = e.startTime;
            sum = 0;
          }
          lastShift = e.startTime;
          cls = Math.max(cls, sum += e.value);
        }
        if (type === "event" && !e.interactionId) continue;
        if (entries[type].length >= 200) {truncated = true; continue;}
        entries[type].push([e.startTime, e.value ?? e.duration]);
      }
    }).observe({type, buffered:true, durationThreshold:16});
  }
  const frames = [], scrolls = [];
  let last;
  function frame(t) {
    if (last !== undefined && t > last) {
      if (frames.length < 1800) frames.push([last,t-last]);
      else truncated = true;
    }
    last = t;
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  addEventListener("scroll", () => {
    if (scrolls.length < 200) scrolls.push(performance.now());
    else truncated = true;
  }, true);
  Object.defineProperty(window, "__aftercodeLab", {value: () => {
    const n = performance.getEntriesByType("navigation")[0];
    return {
      time:performance.timeOrigin, truncated, frames, scrolls,
      responseEnd:n.responseEnd, load:n.loadEventEnd, dom:n.domContentLoadedEventEnd, ttfb:n.responseStart,
      fcp:performance.getEntriesByName("first-contentful-paint","paint")[0]?.startTime,
      lcp:entries["largest-contentful-paint"]?.at(-1)?.[0],
      cls:entries["layout-shift"] ? cls : undefined,
      shifts:entries["layout-shift"], tasks:entries.longtask,
      events:entries.event, loaf:entries["long-animation-frame"],
      animations:document.getAnimations().filter(a=>a.playState==="running").length,
      nodes:document.getElementsByTagName("*").length,
      resources:performance.getEntriesByType("resource").slice(0,150).map(r=>({
        url:r.name.slice(0,2048),start:r.startTime,duration:r.duration,
        blocking:r.renderBlockingStatus==="blocking"
      })),
      images:Array.from(document.images).slice(0,150).map(i=>({
        url:i.currentSrc.slice(0,2048),natural:i.naturalWidth,width:i.clientWidth,
        below:i.getBoundingClientRect().top>innerHeight*2
      }))
    };
  }});
})();

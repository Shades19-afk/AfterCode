const one = (s) => document.querySelector(s),
  all = (s) => [...document.querySelectorAll(s)];
const menu = one("#directory"),
  toggle = one("#menu"),
  guide = one("#open-guide");
toggle.onclick = () => {
  menu.showModal();
  toggle.setAttribute("aria-expanded", "true");
};
one("#close").onclick = () => menu.close();
menu.onclose = () => {
  toggle.setAttribute("aria-expanded", "false");
  toggle.focus();
};
addEventListener("pagehide", () => {
  menu.close();
  guide.close();
});
all("a.local").forEach(
  (a) =>
    (a.onclick = (e) => {
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault();
      guide.querySelector("code").textContent = a.href;
      guide.querySelector("a.solid").href = a.href;
      guide.showModal();
    }),
);
guide.onclick = (e) => {
  if (e.target === guide) guide.close();
};
const reduce = matchMedia("(prefers-reduced-motion: reduce)");
const pause = one("#pause");
if (pause) {
  const setPause = (paused) => {
    pause.setAttribute("aria-pressed", paused);
    pause.setAttribute(
      "aria-label",
      (paused ? "Play" : "Pause") + " technology strip",
    );
    pause.textContent = paused ? "▷" : "Ⅱ";
    one(".ticker").classList.toggle("paused", paused);
  };
  setPause(reduce.matches);
  reduce.addEventListener("change", () => setPause(reduce.matches));
  pause.onclick = () => setPause(pause.getAttribute("aria-pressed") !== "true");
}
if ("IntersectionObserver" in window) {
  const show = new IntersectionObserver(
    (items) =>
      items.forEach((item) => {
        if (item.isIntersecting) {
          if (!reduce.matches) item.target.classList.add("seen");
          show.unobserve(item.target);
        }
      }),
    { rootMargin: "0px 0px 40px" },
  );
  all(".reveal").forEach((el) => show.observe(el));
}
const big = one(".bigword");
big.onpointermove = (e) => {
  if (reduce.matches || e.pointerType !== "mouse") return;
  const box = big.getBoundingClientRect();
  const x = (e.clientX - box.left) / box.width;
  Array.from(big.children, (letter, i) => {
    letter.style.transform = `translateY(${-Math.max(0, 1 - Math.abs((i + 0.5) / 9 - x) * 5) * 0.09}em)`;
  });
};
big.onpointerleave = () =>
  Array.from(big.children, (l) => l.style.removeProperty("transform"));
const slider = one(".scroller");
if (slider) {
  const sync = () =>
    all("[data-slide]").forEach(
      (b) =>
        (b.disabled =
          b.dataset.slide === "1"
            ? slider.scrollLeft + slider.clientWidth >= slider.scrollWidth - 1
            : slider.scrollLeft <= 1),
    );
  slider.addEventListener("scroll", sync, { passive: true });
  window.addEventListener("resize", sync);
  sync();
  all("[data-slide]").forEach(
    (b) =>
      (b.onclick = () =>
        slider.scrollBy({
          left:
            b.dataset.slide *
            (slider.children[1].offsetLeft - slider.children[0].offsetLeft),
          behavior: reduce.matches ? "instant" : "smooth",
        })),
  );
}
const search = one("#feature-search");
if (search) {
  search.oninput = () => {
    let n = 0;
    all(".listing").forEach((row) => {
      row.hidden = !row.textContent
        .toLowerCase()
        .includes(search.value.trim().toLowerCase());
      if (!row.hidden) n++;
    });
    one("#count").textContent =
      n === 0 ? "No tools found. Try “browser” or “audit”." : n + " tools";
  };
  search.oninput();
}
const query = one("#doc-search");
if (query) {
  let index;
  const results = one("#matches");
  query.oninput = async () => {
    try {
      index ??= fetch("/search.json").then((r) => r.json());
      const docs = await index;
      const q = query.value.toLowerCase().trim();
      results.replaceChildren();
      if (!q) return;
      const found = docs.filter((d) =>
        q
          .split(/\s+/)
          .every((term) =>
            (d.title + " " + d.text).toLowerCase().includes(term),
          ),
      );
      for (const d of found) {
        const a = document.createElement("a");
        a.href = d.url;
        a.textContent = d.title;
        results.append(a);
      }
      if (!found.length)
        results.textContent = "No matches. Try a shorter search.";
    } catch {
      results.textContent = "Search unavailable. Browse the guides below.";
      index = null;
    }
  };
  query.onkeydown = (e) => {
    if (e.key === "Enter") results.querySelector("a")?.click();
    if (e.key === "Escape") {
      query.value = "";
      results.replaceChildren();
    }
  };
}
all("[data-copy]").forEach((b) => {
  const text = b.textContent;
  b.onclick = async () => {
    const el = b.parentElement.querySelector("code");
    try {
      await navigator.clipboard.writeText(el.textContent.trim());
      b.textContent = "Copied";
    } catch {
      getSelection().selectAllChildren(el);
      b.textContent = "Selected · copy manually";
    }
    setTimeout(() => (b.textContent = text), 2000);
  };
});
function select(items, target) {
  items.forEach((el) => el.setAttribute("aria-pressed", el === target));
}
const choices = all("[data-mode]");
choices.forEach(
  (b) =>
    (b.onclick = () => {
      select(choices, b);
      all("[data-results]").forEach(
        (p) => (p.hidden = p.dataset.results !== b.dataset.mode),
      );
    }),
);
choices[0]?.click();
const destinations = all("[data-destination]");
destinations.forEach(
  (b) =>
    (b.onclick = () => {
      select(destinations, b);
      const figure = b.closest("section").querySelector("figure");
      const path = "/media/" + b.dataset.destination + ".png";
      const img = figure.querySelector("img");
      img.srcset =
        "/media/thumb/" +
        b.dataset.destination.split("/").at(-1) +
        ".webp 760w, " +
        path +
        " 1366w";
      img.src = path;
      img.alt = b.textContent;
      const link = figure.querySelector("a");
      link.href = path;
      link.setAttribute("aria-label", "Enlarge " + b.textContent);
    }),
);
const lab = one("#experiment");
if (lab) {
  const boot = () =>
    import("/demo.js")
      .then((m) => m.start())
      .catch(() => {
        one("#feedback").textContent =
          "Interactive sample unavailable. Watch the recording instead.";
      });
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(
      (rows) => {
        if (rows.some((r) => r.isIntersecting)) {
          observer.disconnect();
          boot();
        }
      },
      { rootMargin: "650px" },
    );
    observer.observe(lab);
  } else boot();
}
const legacy = {
  zoom: "/product/",
  shot: "/product/",
  tour: "/product/",
  workflow: "/how-it-works/",
  privacy: "/privacy/",
  faq: "/faq/",
  install: "/download/",
  transcript: "/demo/#transcript",
};
if (location.pathname === "/" && Object.hasOwn(legacy, location.hash.slice(1)))
  location.replace(legacy[location.hash.slice(1)]);

const header = one("header");
const border = () => header.classList.toggle("scrolled", scrollY > 10);
addEventListener("scroll", border, { passive: true });
border();

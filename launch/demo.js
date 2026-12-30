import { bind, evidence } from "./fixtures.js";
export function start() {
  const get = (s) => document.querySelector(s),
    fixture = get("#fixture"),
    feedback = get("#feedback"),
    phase = get("#phase"),
    info = get("#explain"),
    next = get("#next"),
    prev = get("#prev");
  const cases = [...document.querySelectorAll("[data-case]")];
  let current = "note",
    step = 0,
    done = false,
    original = [];
  const record = (v) =>
    `<div class="trace"><small>Recorded SCOUT / ${v === "fixed" ? "Corrected" : "Original"}</small>${evidence[current][v].map((s) => `<div><code>${s.action}</code> <span class="${s.status}">${s.status}</span> <code>${s.duration_ms} ms</code></div>`).join("")}</div>`;
  function show(focus = false) {
    const note = current === "note",
      fixed = step === 4;
    const stages = [
      [
        "Reproduce the failure",
        note
          ? "Click Add note once. The count should change from zero to one."
          : "Save the sample name, then reload the miniature app. Does the saved name survive?",
      ],
      ["Capture evidence", record("broken")],
      [
        "Investigate the cause",
        note
          ? "The click reached the button. In the original fixture the handler leaves the counter unchanged, so the text assertion times out."
          : "The submit handler displays a confirmation but skips the storage write. After a reload, the app has no saved name to display.",
      ],
      [
        "Review the correction",
        `<p>${note ? "Update the counter when the button is clicked." : "Store the name before confirming the save."}</p><pre class="diff"><del>− ${note ? "// Count left unchanged" : "// No storage write"}</del>\n<ins>+ ${note ? 'count.textContent = "1 note"' : 'localStorage.setItem(\\n    "demo-name", name.value\\n  )'.replaceAll("\\n", "\n")}</ins></pre><small>Illustrative excerpt · Supplied correction</small>`,
      ],
      [
        "Verify the correction",
        note
          ? "Click the corrected button once and check for “1 note”."
          : "Save the same name, then reload to test persistence.",
      ],
    ];
    phase.textContent = `0${step + 1} — ${stages[step][0]}`;
    info.innerHTML = stages[step][1];
    feedback.textContent = "";
    get("#variant").textContent = fixed ? "Corrected" : "Original";
    get(".paper").classList.toggle("corrected", fixed);
    cases.forEach((b) =>
      b.setAttribute("aria-pressed", b.dataset.case === current),
    );
    prev.hidden = !step;
    next.hidden = fixed;
    next.disabled = false;
    next.textContent = [
      "Inspect evidence →",
      "Investigate →",
      "Review correction →",
      "Try correction →",
      "",
    ][step];
    if (step === 0 || fixed) {
      done = false;
      const store = new Map();
      function complete() {
        const observed = fixture.querySelector(
          note ? "#count" : "#saved",
        ).textContent;
        const pass = observed === (note ? "1 note" : "Demo Robin");
        feedback.textContent = (pass ? "Passed" : "Failed") + " · " + observed;
        if (!fixed) original = [...fixture.childNodes];
        done = true;
        next.disabled = false;
        if (
          innerWidth < 800 &&
          next.getBoundingClientRect().bottom > innerHeight
        )
          feedback.scrollIntoView({ block: "center" });
        if (fixed) {
          info.innerHTML = `<div class="comparison"><div>Before<strong>${note ? "0 notes" : "No saved profile"}</strong></div><div>After<strong>${observed}</strong></div></div>${record("fixed")}<p>${pass ? "This assertion passed in the sample." : "The observed result did not match the supplied control."} No generated repair was run.</p>`;
          next.hidden = false;
          next.textContent = "Replay ↺";
        }
      }
      function mount(reload = false) {
        fixture.innerHTML = `<h3>Field notes<span>.</span></h3>${note ? '<div class="action-row"><button id="add">Add note <span>+</span></button><output id="count">0 notes</output></div>' : '<form><label>Display name<input id="name" readonly value="Demo Robin"></label><button>Save profile</button><p id="status" role="status"></p></form><output id="saved"></output><button id="refresh" hidden>Reload sample ↻</button>'}`;
        bind(
          fixture,
          { getItem: (k) => store.get(k), setItem: (k, v) => store.set(k, v) },
          fixed,
          current,
        );
        if (note) {
          const add = get("#add");
          add.addEventListener("click", () => {
            add.disabled = true;
            complete();
          });
        } else {
          const form = fixture.querySelector("form"),
            button = form.querySelector("button"),
            refresh = get("#refresh");
          button.disabled = reload;
          form.addEventListener("submit", () => {
            button.disabled = true;
            refresh.hidden = false;
            refresh.focus();
          });
          refresh.onclick = () => {
            mount(true);
            complete();
            phase.focus({ preventScroll: true });
          };
        }
      }
      mount();
      next.disabled = true;
    } else {
      fixture.replaceChildren(...original);
      fixture.querySelectorAll("button").forEach((b) => (b.disabled = true));
      feedback.textContent = note
        ? "Failed · Expected “1 note”, found “0 notes”."
        : "Failed · Profile missing after reload.";
    }
    if (focus) {
      const target =
        step === 0 || fixed ? fixture.querySelector("button") : phase;
      target.focus({ preventScroll: true });
      const rect = target.getBoundingClientRect();
      if (rect.top < 100 || rect.bottom > innerHeight - 125)
        target.scrollIntoView({ block: "center" });
    }
  }
  function reset(name) {
    current = name;
    step = 0;
    show();
  }
  cases.forEach((b) => (b.onclick = () => reset(b.dataset.case)));
  get("#replay").onclick = () => reset(current);
  next.onclick = () => {
    if (!done && step === 0) return;
    step = (step + 1) % 5;
    show(true);
  };
  prev.onclick = () => {
    step--;
    show(true);
  };
  show();
}

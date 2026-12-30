const steps = [
  [
    "audit",
    "Audit Centre showing module choices and the execution preview",
    "Choose a local target and review engines, missing inputs and permissions before starting.",
  ],
  [
    "failure",
    "Field notes with a passed click and a failed count assertion",
    "Read the step evidence. The button was clickable, but the expected count never appeared.",
  ],
  [
    "verified",
    "Original and corrected fixture results side by side",
    "Compare the identical assertion on the supplied correction. Only this single-click behavior is verified.",
  ],
  [
    "pipeline",
    "ORBIT analysis of a synthetic TypeScript compiler log",
    "Trace a separate CI failure to the compiler diagnostic. Review the suggested action and verification steps.",
  ],
];
const buttons = document.querySelectorAll("[data-step]");
buttons.forEach((button, index) =>
  button.addEventListener("click", () => {
    const [file, alt, caption] = steps[index];
    document.querySelector("#shot").src = document.querySelector("#zoom").href =
      "media/" + file + ".png";
    document.querySelector("#shot").alt = alt;
    document.querySelector("figcaption").textContent = caption;
    buttons.forEach((b) =>
      b.setAttribute("aria-pressed", String(b === button)),
    );
  }),
);

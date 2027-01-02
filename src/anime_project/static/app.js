// Progressive enhancements. Search, navigation, edits and confirmation also work without JS.
const tracker = document.querySelector("[data-track]");
if (tracker) {
  const {state, seen} = tracker.elements;
  const total = Number(seen.dataset.total);
  const controls = tracker.querySelectorAll("[data-step]");

  const updateControls = () => {
    for (const button of controls) {
      button.hidden = false;
      button.disabled = button.dataset.step === "-1"
        ? seen.valueAsNumber <= 0
        : seen.valueAsNumber >= Number(seen.max);
    }
  };
  // Paused and dropped are decisions of the viewer: a count does not undo them unless it reaches the end.
  const reflectCount = () => {
    if (seen.validity.valid) {
      if (total && seen.valueAsNumber === total) state.value = "completed";
      else if (total && state.value === "completed") state.value = "watching";
      else if (state.value === "planned" && seen.valueAsNumber > 0) state.value = "watching";
    }
    updateControls();
  };
  for (const button of controls) {
    button.addEventListener("click", () => {
      if (button.dataset.step === "1") seen.stepUp();
      else seen.stepDown();
      reflectCount();
    });
  }
  seen.addEventListener("input", reflectCount);
  state.addEventListener("change", () => {
    if (state.value === "planned") seen.value = "0";
    if (state.value === "completed" && total) seen.value = String(total);
    updateControls();
  });
  updateControls();
}

const openSource = () => {
  const source = document.getElementById("source");
  if (source && location.hash === "#source") {
    source.open = true;
    source.scrollIntoView();
  }
};
window.addEventListener("hashchange", openSource);
openSource();

const notice = document.querySelector(".notice");
if (notice) {
  const target = document.getElementById(location.hash.slice(1));
  const row = target?.matches(".result") ? target : null;
  if (row) row.prepend(notice);
  const dismiss = notice.querySelector("[data-dismiss]");
  dismiss.hidden = false;
  dismiss.addEventListener("click", () => {
    notice.remove();
    (row?.querySelector("h2 a") || document.querySelector("main")).focus({preventScroll: true});
  });
}

// A second press of the same button must not count two episodes.
const waiting = new Map();
for (const form of document.querySelectorAll('form[method="post"]')) {
  form.addEventListener("submit", (event) => {
    if (form.hasAttribute("aria-busy")) {
      event.preventDefault();
      return;
    }
    form.setAttribute("aria-busy", "true");
    const button = event.submitter;
    if (button?.dataset.busy) {
      waiting.set(button, [...button.childNodes]);
      // The name and value of the button travel with this submission: change only what it says.
      button.replaceChildren(button.dataset.busy);
    }
  });
}
window.addEventListener("pageshow", (event) => {
  for (const form of document.querySelectorAll("form[aria-busy]")) form.removeAttribute("aria-busy");
  for (const [button, content] of waiting) button.replaceChildren(...content);
  waiting.clear();
  // A page from the back-forward cache might contain stale episode counts and write tokens.
  if (event.persisted) location.reload();
});

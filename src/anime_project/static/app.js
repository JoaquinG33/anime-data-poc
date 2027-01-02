// Progressive enhancements. Search, navigation, edits and confirmation also work without JS.
const tracker = document.querySelector("[data-track]");
if (tracker && tracker.elements.seen.type === "number") {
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
  const dismiss = notice.querySelector("[data-dismiss]");
  dismiss.hidden = false;
  dismiss.addEventListener("click", () => {
    const near = notice.closest("li")?.querySelector("a") || document.querySelector("main");
    notice.remove();
    near.focus({preventScroll: true});
  });
}

// An action leaves the viewer where they were. If the page grew above, it moves so that the button that was pressed
// is still under the finger, ready for the next episode.
const place = "place";
const samePage = (from) => from && new URL(from).pathname === location.pathname;
const stay = () => {
  const kept = JSON.parse(sessionStorage.getItem(place) || "null");
  sessionStorage.removeItem(place);
  if (kept?.path === location.pathname && document.body.matches(".changed")) {
    scrollTo({top: kept.y, behavior: "instant"});
    const form = [...document.forms].find((f) => f.getAttribute("aria-label") === kept.form && f.getClientRects().length);
    if (form) scrollBy({top: form.getBoundingClientRect().top - kept.top, behavior: "instant"});
  }
};
stay();

// The landscape is set once in each visit, not every time the viewer comes home.
if (document.querySelector(".opening")) {
  if (sessionStorage.getItem("opened")) document.body.classList.add("settled");
  sessionStorage.setItem("opened", "yes");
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
    sessionStorage.setItem(place, JSON.stringify({
      path: location.pathname, y: scrollY, form: form.getAttribute("aria-label"), top: form.getBoundingClientRect().top,
    }));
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

// The card that was pressed becomes the scene of its entry, and goes back to its place on the way out.
const entryOf = (url) => url && new URL(url).pathname.match(/^\/anime\/(ani_[a-f0-9]{12})$/)?.[1];
const cardOf = (id) => {
  const links = document.querySelectorAll(`main a[href*="/anime/${id}"]`);
  const cards = [...links].map((a) => a.closest("li")?.querySelector(".cel")).filter(Boolean);
  return cards.find((card) => {
    const box = card.getBoundingClientRect();
    return box.bottom > 0 && box.top < innerHeight && box.width > 0;
  });
};
const join = (transition, element) => {
  if (!element) return;
  element.style.viewTransitionName = "work";
  transition.finished.finally(() => { element.style.viewTransitionName = ""; });
};
window.addEventListener("pageswap", (event) => {
  const next = entryOf(event.activation?.entry?.url);
  const here = entryOf(location.href);
  if (!event.viewTransition || next === here) return;
  join(event.viewTransition, next ? cardOf(next) : here && document.querySelector(".work"));
});
window.addEventListener("pagereveal", (event) => {
  const from = window.navigation?.activation?.from?.url;
  // After an action only what changed moves.
  if (samePage(from) && document.body.matches(".changed")) event.viewTransition?.skipTransition();
  const last = entryOf(from);
  const here = entryOf(location.href);
  if (!event.viewTransition || last === here) return;
  join(event.viewTransition, here ? document.querySelector(".work") : last && cardOf(last));
});

// Authenticated Home. The optional goal lives only in the current planning session.
window.LockInHome = (() => {
  const byId = id => document.getElementById(id);
  const welcome = byId("account-welcome");
  const letters = byId("welcome-letters");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let welcomeTimer;

  function personalize(user, mode) {
    const first = (user.first_name || "").trim().replace(/\p{L}+/gu, word => {
      const [initial, ...rest] = Array.from(word);
      return initial.toLocaleUpperCase() + (word === word.toLocaleUpperCase()
        ? rest.join("").toLocaleLowerCase() : rest.join(""));
    });
    byId("welcome-name").textContent = first ? ", " + first : "";
    byId("lumi-name").textContent = first ? ", " + first : "";
    if (!mode) return;
    byId("welcome-kind").textContent = mode === "register" ? "WELCOME" : "WELCOME BACK";
    byId("welcome-line").textContent = mode === "register"
      ? "Your stronger self starts here." : "Another day. Another opportunity.";
    const name = first || user.username;
    const chars = typeof Intl.Segmenter === "function"
      ? Array.from(new Intl.Segmenter().segment(name), part => part.segment) : Array.from(name);
    letters.setAttribute("aria-label",name);
    letters.replaceChildren(...chars.map((char,index) => {
      const part = document.createElement("span");
      part.textContent = char;
      part.setAttribute("aria-hidden","true");
      part.style.setProperty("--letter-delay", (100 + index * Math.min(55,420/chars.length)) + "ms");
      return part;
    }));
    letters.style.setProperty("--name-size",Math.min(11,135/chars.length)+"vw");
    welcome.showModal();
    welcomeTimer = setTimeout(() => welcome.close(),2850);
  }

  welcome.addEventListener("close", () => {
    clearTimeout(welcomeTimer);
    if (!byId("page-home").hidden && !byId("app-content").hidden) {
      byId("home-title").focus({preventScroll:true});
    }
  });

  const lumi = byId("lumi");
  const banner = lumi.closest(".home-banner");
  let visible = false;
  function syncLumi() {
    banner.classList.toggle("lumi-live", visible && !document.hidden && !welcome.open);
  }
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    syncLumi();
  }).observe(banner);
  document.addEventListener("visibilitychange", syncLumi);
  welcome.addEventListener("close", syncLumi);
  lumi.addEventListener("pointermove", event => {
    if (event.pointerType !== "mouse" || reduced.matches) return;
    const rect = lumi.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width;
    const y = (event.clientY - rect.top) / rect.height;
    lumi.style.setProperty("--lean", (x-.5)*6+"deg");
    lumi.style.setProperty("--look", (x-.5)*9+"px");
    lumi.style.setProperty("--nod", (y-.5)*6+"px");
    lumi.style.setProperty("--lx", 30+x*40+"%");
    lumi.style.setProperty("--ly", 30+y*40+"%");
  });
  lumi.addEventListener("pointerleave", () => {
    for (const key of ["lean","look","nod","lx","ly"]) lumi.style.removeProperty("--"+key);
  });

  const card = byId("movement-card");
  const range = byId("movement-range");
  const output = byId("movement-value");
  const planner = byId("planner-kcal");
  const marks = byId("movement-marks");
  const presets = [0,100,200,300,400,500];
  const buttons = presets.map(value => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("aria-label", value ? value + " kcal" : "No calorie goal");
    button.innerHTML = value
      ? '<svg viewBox="0 0 48 60" aria-hidden="true"><use href="#flame-shape"/></svg>' + value
      : '<span aria-hidden="true">−</span>Off';
    button.addEventListener("click", () => setGoal(value));
    marks.append(button);
    return button;
  });

  function setGoal(value) {
    range.value = value;
    range.setAttribute("aria-valuetext",value ? value + " kcal" : "Off");
    card.style.setProperty("--heat",value / 500);
    card.classList.toggle("has-goal",value > 0);
    byId("movement-clear").hidden = !value;
    byId("movement-unit").hidden = !value;
    output.value = value || "Off";
    if (!reduced.matches && output.animate && !card.closest("[hidden]")) {
      output.getAnimations().forEach(effect => effect.cancel());
      output.animate([{transform:"translateY(2px)",opacity:.78},{transform:"none",opacity:1}],{duration:145});
    }
    buttons.forEach((button,i) => {
      const preset = presets[i];
      button.classList.toggle("lit",preset > 0 && preset <= value);
      button.setAttribute("aria-pressed", String(preset === value));
    });
    byId("planner-movement").hidden = !value;
    planner.value = value || "";
  }

  range.addEventListener("input", () => setGoal(range.valueAsNumber));
  byId("movement-clear").onclick = () => { setGoal(0); range.focus(); };
  planner.addEventListener("change", () => {
    if (planner.validity.valid) setGoal(planner.valueAsNumber || 0);
  });
  byId("planner-clear").onclick = () => { setGoal(0); byId("goal-trigger").focus(); };
  setGoal(0);

  function refresh(active, saved) {
    byId("home-date").textContent = new Date().toLocaleDateString(undefined,
      {weekday:"long", month:"long", day:"numeric", year:"numeric"});
    byId("home-resume").hidden = !(active || saved);
  }

  return {personalize,refresh,clearGoal: () => setGoal(0)};
})();

// One articulated SVG travels between the two dialogs and its Home slot.
(() => {
  const get = id => document.getElementById(id);
  const home = get("lumi");
  const rig = home.querySelector("svg");
  const access = get("access-dialog");
  const auth = get("auth-lumi");
  const welcome = get("account-welcome");
  const banner = home.closest(".home-banner");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const layer = document.createElement("div");
  layer.id = "lumi-flight";
  layer.setAttribute("aria-hidden","true");
  const motions = new Set();
  let frame, arriving = false;

  function stop() {
    cancelAnimationFrame(frame);
    motions.forEach(animation => animation.cancel());
    motions.clear();
    layer.remove();
  }
  function place(slot) {
    stop();
    slot.append(rig);
  }
  function play(part, frames, duration, delay = 0) {
    if (reduced.matches) return;
    const animation = rig.querySelector(".l-"+part).animate(frames,
      {duration, delay, easing:"ease-in-out"});
    motions.add(animation);
    animation.onfinish = () => motions.delete(animation);
  }
  function turn(part, angles, duration) {
    play(part, angles.map(a => ({transform:"rotate("+a+"deg)"})), duration);
  }
  function wave() {
    turn("wave",[0,53,19,59,21,58,0],1260);
    turn("hop",[0,5,3,0],1260);
  }
  function cheer() {
    turn("wave",[0,62,48,0],620);
    play("hop",[{translate:"0 0"},{translate:"0 -13px",filter:"brightness(1.18)"},{translate:"0 0"}],620);
    play("dust",[{scale:".65",opacity:0},{scale:"1",opacity:1},{scale:"1.25",opacity:0}],620);
    play("bolt",[{filter:"none"},{filter:"brightness(1.7) drop-shadow(0 0 7px white)"},{filter:"none"}],620);
  }
  // Home becomes visible while the SVG is still flying in from the welcome dialog.
  const arm = rig.querySelector(".l-arm");
  const tip = get("lumi-tip");
  const phrases = ["Ready to lock in?", "One rep at a time!", "Every drop counts!", "We've got this!"];
  let curlTimer, curl, homeSince, tipTimer, phraseIndex = 0;

  function encourage() {
    if (!banner.classList.contains("lumi-live") || document.querySelector("dialog[open]") ||
        document.body.classList.contains("workout-sheet-open")) return;
    clearTimeout(tipTimer);
    tip.textContent = phrases[phraseIndex++ % phrases.length];
    tip.hidden = false;
    tipTimer = setTimeout(() => { tip.hidden = true; }, 2700);
  }

  function syncCurls() {
    if (!banner.classList.contains("lumi-live") || reduced.matches) {
      homeSince = undefined;
    } else {
      homeSince ??= performance.now();
      if (rig.parentNode === home) {
        if (curlTimer === undefined) {
          const elapsed = performance.now() - homeSince;
          curlTimer = setTimeout(curlSet, Math.max(0, 2400 - elapsed));
        }
        return;
      }
    }
    clearTimeout(tipTimer);
    tip.hidden = true;
    clearTimeout(curlTimer);
    curlTimer = undefined;
    curl?.cancel();
  }

  function curlSet() {
    // Rotate the hand and weight together around the shoulder. Each hold is 300 ms.
    const raised = "translate(14px, -6px) rotate(-101deg)";
    curl = arm.animate([
      {transform:"rotate(0deg)", easing:"ease-in-out"},
      {transform:raised, offset:.375},
      {transform:raised, offset:.5625, easing:"ease-in-out"},
      {transform:"rotate(0deg)"}
    ], {duration:1600, iterations:3});
    if (performance.now() - homeSince > 15000) encourage();
    curlTimer = setTimeout(curlSet, 20000 + Math.random()*20000);
  }
  function flyIn() {
    arriving = false;
    if (reduced.matches || document.hidden || !home.offsetWidth) return place(home);
    place(layer);
    document.body.append(layer);
    play("hat",[{translate:"0 -13px"},{translate:"0 -6px"},{translate:"0 4px"},{translate:"0 0"}],1540);
    play("body",[{scale:"1 1"},{scale:".96 1.08"},{scale:"1.06 .94"},{scale:"1 1"}],1500);
    play("dust",[{translate:"0 -100px"},{translate:"0 -60px"},{translate:"0 0"}],1500);
    turn("arm",[0,-46,0],1300);
    turn("wave",[0,32,0],1300);
    const start = performance.now();
    function descend(now) {
      const box = home.getBoundingClientRect();
      if (!box.width || document.hidden || reduced.matches || box.bottom < 0) return place(home);
      const t = Math.min(1, Math.max(0,(now-start)/1500));
      const remaining = Math.max(0,1-t/.8);
      const bounce = t > .8 ? 8*Math.sin((t-.8)*10*Math.PI)*(1-t)*5 : 0;
      const y = box.top - (box.top+box.height)*remaining**2 + bounce;
      Object.assign(layer.style,{width:box.width+"px",height:box.height+"px",
        transform:"translate3d("+box.left+"px,"+y+"px,0)"});
      if (t < 1) frame = requestAnimationFrame(descend);
      else { place(home); wave(); }
    }
    descend(start);
  }
  function peek() {
    if (!access.open || rig.parentNode !== auth || auth.matches(".private")) return;
    stop();
    play("hop", [
      {translate:"0 -62px",opacity:0},
      {translate:"0 10px",opacity:1,offset:.46},
      {translate:"0 -5px",offset:.76},
      {translate:"0 0"}
    ], 1120);
    play("grip", [
      {opacity:0,transform:"translate(14px,-36px)"},
      {opacity:0,offset:.46},
      {opacity:1,transform:"translate(6px,-24px)",offset:.68},
      {opacity:1,transform:"translate(0,3px)",offset:.9},
      {opacity:1,transform:"none"}
    ], 960);
    play("hat", [{rotate:"0deg"},{rotate:"-9deg"},{rotate:"4deg"},{rotate:"0deg"}],740,990);
    play("arm", [{rotate:"0deg"},{rotate:"-18deg"},{rotate:"0deg"}],680,1070);
  }
  function syncSlot() {
    if (welcome.open) {
      if (!arriving) {
        arriving = true;
        place(get("welcome-lumi"));
        cheer();
        if (welcome.dataset.mode === "register") turn("arm",[0,-73,-55,-73,0],920);
      }
    } else if (access.open) {
      place(auth);
      pose();
      peek();
    } else if (arriving) flyIn();
    else if (rig.parentNode === auth) place(home);
  }
  const dialogs = new MutationObserver(syncSlot);
  new MutationObserver(peek).observe(get("signup-name-fields"),{attributes:true,attributeFilter:["hidden"]});
  for (const dialog of [access,welcome]) dialogs.observe(dialog,{attributes:true,attributeFilter:["open"]});
  function pose() {
    const field = document.activeElement;
    const password = get("auth-password");
    const privacy = field === password || (field === get("password-visibility") && password.type === "text");
    if (privacy !== auth.classList.contains("private")) {
      auth.classList.toggle("checking", !privacy);
      if (privacy && rig.parentNode === auth) stop();
    }
    auth.classList.toggle("private",privacy);
    const looking = !privacy && field.matches("#auth-first-name,#auth-last-name,#auth-username,#auth-form input[type=email]");
    auth.classList.toggle("curious",looking);
    if (looking) {
      const a = auth.getBoundingClientRect(), b = field.getBoundingClientRect();
      const progress = Math.min(1,(field.selectionStart ?? field.value.length) / 22);
      const target = b.left + b.width * (.12 + progress * .76);
      auth.style.setProperty("--nod", "3px");
      auth.style.setProperty("--look", Math.max(-9,Math.min(9,(target-a.left-a.width/2)/12))+"px");
    } else {
      auth.style.removeProperty("--look");
      auth.style.removeProperty("--nod");
    }
  }
  access.addEventListener("focusin",pose);
  access.addEventListener("input",pose);
  access.addEventListener("click",pose);
  access.addEventListener("focusout",()=>queueMicrotask(pose));
  new MutationObserver(pose).observe(get("auth-password"),{attributes:true,attributeFilter:["type"]});
  const dashboard = new MutationObserver(syncCurls);
  dashboard.observe(banner,{attributes:true,attributeFilter:["class"]});
  dashboard.observe(home,{childList:true});
  reduced.addEventListener("change",()=>{
    if (reduced.matches) { if (rig.parentNode===layer) place(home); else stop(); }
    syncCurls();
  });
  home.addEventListener("click",()=>{
    if (rig.parentNode!==home) place(home);
    else stop();
    encourage();
    cheer();
  });
  get("home-build").addEventListener("click",()=>{
    if (reduced.matches || !home.offsetWidth) return;
    const box = home.getBoundingClientRect();
    place(layer);
    Object.assign(layer.style,{width:box.width+"px",height:box.height+"px",
      transform:"translate("+box.left+"px,"+box.top+"px)"});
    document.body.append(layer);
    cheer();
    const exit = layer.animate([{opacity:1},{opacity:1},{opacity:0}],520);
    motions.add(exit);
    exit.onfinish = () => place(home);
  },true);
})();

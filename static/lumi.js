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
  let frame, timer, next = 0, arriving = false;

  function stop() {
    clearTimeout(timer);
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
  function exercise() {
    switch (next++ % 3) {
      case 0:
        turn("wave",[0,73,73,73,0],2700);
        turn("arm",[0,-91,-91,-91,0],2700);
        turn("hop",[0,9,-9,0],2700);
        turn("hat",[0,6,-6,0],2700);
        break;
      case 1:
        turn("arm",[0,-81,-8,-81,0],2800);
        break;
      case 2:
        turn("wave",[0,33,33,0],2000);
        turn("hat",[0,-11,-11,0],2000);
        play("face",[{translate:"0 0"},{translate:"-8px 3px"},{translate:"-8px 3px"},{translate:"0 0"}],2000);
        play("pulse",[{filter:"none"},{filter:"drop-shadow(0 0 5px cyan)"},{filter:"none"}],2000);
    }
    schedule();
  }
  function schedule() {
    clearTimeout(timer);
    if (rig.parentNode === home && banner.classList.contains("lumi-live") && !reduced.matches)
      timer = setTimeout(exercise, 11000 + Math.random()*9000);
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
      else { place(home); wave(); schedule(); }
    }
    descend(start);
  }
  function syncSlot() {
    if (welcome.open) {
      if (!arriving) { arriving = true; place(get("welcome-lumi")); cheer(); }
    } else if (access.open) {
      place(auth);
      if (!auth.matches(".private")) wave();
    } else if (arriving) flyIn();
    else if (rig.parentNode === auth) place(home);
  }
  const dialogs = new MutationObserver(syncSlot);
  for (const dialog of [access,welcome]) dialogs.observe(dialog,{attributes:true,attributeFilter:["open"]});
  function pose() {
    const field = document.activeElement;
    const password = get("auth-password");
    const privacy = field === password || password.type === "text";
    auth.classList.toggle("private",privacy);
    if (privacy && rig.parentNode === auth) stop();
    const looking = !privacy && field.matches("#auth-first-name,#auth-last-name,#auth-username");
    auth.classList.toggle("curious",looking);
    if (looking) {
      const a = auth.getBoundingClientRect(), b = field.getBoundingClientRect();
      auth.style.setProperty("--nod", b.top > a.top ? "6px" : "-5px");
      auth.style.setProperty("--look", b.left+b.width/2 > a.left+a.width/2 ? "7px" : "-7px");
    }
  }
  access.addEventListener("focusin",pose);
  access.addEventListener("focusout",()=>queueMicrotask(pose));
  new MutationObserver(pose).observe(get("auth-password"),{attributes:true,attributeFilter:["type"]});
  new MutationObserver(schedule).observe(banner,{attributes:true,attributeFilter:["class"]});
  reduced.addEventListener("change",()=>{
    if (reduced.matches) { if (rig.parentNode===layer) place(home); else stop(); }
    schedule();
  });
  home.addEventListener("click",()=>{
    if (rig.parentNode!==home) place(home);
    else stop();
    cheer();
    schedule();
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

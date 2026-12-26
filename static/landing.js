/* The previews use small illustrative fixtures. No account data or audio is requested. */
window.LockInLanding = (() => {
  const root = document.documentElement;
  const landing = document.getElementById("landing");
  const get = selector => landing.querySelector(selector);
  const all = selector => [...landing.querySelectorAll(selector)];
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const mouse = matchMedia("(hover: hover) and (pointer: fine)");
  const skip = get("#skip-intro");
  const sky = get(".sky");
  const light = document.querySelector("#public-experience .pointer-light");
  const links = [...document.querySelectorAll(".site-nav a")];
  const sections = links.map(link => get(link.hash));
  const cards = all(".lens");
  const replay = get("#replay-intro");
  const canvas = get(".metal");
  get(".motto-message").textContent = get("#motto").textContent;
  let observer, events, pointerFrame, scrollFrame, introFrame, timer, playing=false;
  let targetX, targetY, prevTime;
  const trail = Array.from({length:17},()=>({x:0,y:0}));
  const samples = [];
  const strokes = trail.slice(1).map((_,i)=>{
    const path = document.createElementNS("http://www.w3.org/2000/svg","path");
    path.setAttribute("stroke","hsl("+(268-i*2.9)+" 100% "+(79-i*1.5)+"%)");
    path.setAttribute("stroke-width",4.5-i*.24);
    path.setAttribute("stroke-opacity",1-i/16);
    light.querySelector("svg").prepend(path);
    return path;
  });
  for (const element of all(".drop-message")) {
    const chars = [...element.textContent].map((letter,i)=>{
      const item = document.createElement("span");
      item.style.setProperty("--order",i);
      item.textContent = letter === " " ? "\u00a0" : letter;
      return item;
    });
    element.replaceChildren(...chars);
  }
  const dust = document.createDocumentFragment();
  for(let i=0;i<(innerWidth<600 || navigator.hardwareConcurrency<=4 ? 32:72);i++) {
    const star=document.createElement("i");
    star.style.cssText="left:"+(i*37.742%100)+"%;top:"+(i*16.316%113)+"%;animation-duration:"+(8+i%10)+"s;animation-delay:-"+(i*.84%12)+"s";
    dust.append(star);
  }
  get(".stardust").append(dust);

  let guideTimer, guideFrame, interacted = false;
  function interruptGuide() {
    interacted = true;
    cancelGuide();
  }
  function cancelGuide() {
    clearTimeout(guideTimer);
    cancelAnimationFrame(guideFrame);
  }

  function guide() {
    if (interacted || document.hidden || reduce.matches || scrollY>1 || document.querySelector("dialog[open]")) return;
    const navBottom=document.querySelector(".topbar").getBoundingClientRect().bottom;
    const featuresTop=get("#features .chapter").getBoundingClientRect().top;
    const gap=Math.min(16, innerHeight*.018);
    const target=scrollY+featuresTop-navBottom-gap;
    if (target<=scrollY) return;
    const start=performance.now(), origin=scrollY;
    function move(now) {
      if (interacted || reduce.matches || document.hidden || document.querySelector("dialog[open]")) return;
      const progress=Math.max(0,Math.min(1,(now-start)/1300));
      window.scrollTo({top:origin+(target-origin)*(.5-.5*Math.cos(Math.PI*progress)),behavior:"instant"});
      if (progress<1) guideFrame=requestAnimationFrame(move);
    }
    guideFrame=requestAnimationFrame(move);
  }

  function finish() {
    cancelGuide();
    get("#motto").classList.remove("settling");
    const focusReplay = document.activeElement === skip;
    root.classList.remove("opening","rolling");
    playing = false;
    clearTimeout(timer);
    cancelAnimationFrame(introFrame);
    skip.hidden = true;
    replay.hidden = reduce.matches;
    if (focusReplay && !replay.hidden) replay.focus({preventScroll:true});
  }

  function open() {
    cancelGuide();
    if (!root.classList.contains("opening") || reduce.matches || scrollY>1 || document.hidden || document.querySelector("dialog[open]")) return finish();
    playing=true;
    skip.hidden=false;
    replay.hidden=true;
    let draw;
    try { draw=window.LockInMetal?.start(canvas); } catch { /* CSS fallback */ }
    canvas.classList.toggle("unavailable",!draw);
    const start=performance.now();
    const duration=6000;
    root.classList.add("rolling");
    // Align the existing pulse with the rep caption on every replay.
    const pulse = get(".sky-pulse use").getAnimations?.()[0];
    if (pulse) pulse.startTime = start - 1400;
    // Share one clock with the canvas even when the first paint is delayed.
    for (const node of [get(".launch"),get(".hero-message"),get(".down")]) {
      for (const effect of node.getAnimations?.({subtree:true}) || []) {
        if (effect.effect.getTiming().iterations === Infinity) continue;
        effect.startTime=start;
      }
    }
    timer=setTimeout(()=>{
      finish();
      get("#motto").classList.add("settling");
      guideTimer=setTimeout(guide,100);
    },Math.max(0,start+duration-performance.now()));
    function paint(now) {
      const t=Math.max(0,now-start)/1000;
      if (t>5.8 || !playing) return;
      draw(t);
      introFrame=requestAnimationFrame(paint);
    }
    if (draw) introFrame=requestAnimationFrame(paint);
  }

  function hideLight() {
    light.classList.remove("active","hot");
    samples.length=0;
    cancelAnimationFrame(pointerFrame);
    pointerFrame=0;
    sky.style.removeProperty("--mx");
    sky.style.removeProperty("--my");
    for (const card of cards) {
      card.style.removeProperty("--px");
      card.style.removeProperty("--py");
    }
  }
  function lightFrame(now) {
    const dt=Math.max(1,Math.min(50,now-prevTime));
    prevTime=now;
    const follow=1-Math.exp(-dt/15);
    const tip=trail[0];
    tip.x+=(targetX-tip.x)*follow;
    tip.y+=(targetY-tip.y)*follow;
    light.style.transform="translate3d("+tip.x+"px,"+tip.y+"px,0)";
    // Sample the last 256 ms at uniform intervals. On a busy frame a
    // frame-count-based trail collapses to the dot or lingers too long.
    samples.unshift({time:now,x:tip.x,y:tip.y});
    while (samples.length>2 && samples.at(-2).time<now-256) samples.pop();
    let index=0;
    let moving=Math.hypot(targetX-tip.x,targetY-tip.y)>.15;
    for (let i=1;i<trail.length;i++) {
      const point=trail[i], prev=trail[i-1];
      const at=now-i*16;
      while (index+1<samples.length && samples[index+1].time>at) index++;
      const a=samples[index], b=samples[index+1] || a;
      const fraction=a===b ? 0 : (a.time-at)/(a.time-b.time);
      point.x=a.x+(b.x-a.x)*fraction;
      point.y=a.y+(b.y-a.y)*fraction;
      const visible=Math.hypot(point.x-tip.x,point.y-tip.y)>2;
      strokes[i-1].setAttribute("d", visible ?
        "M"+(prev.x-tip.x)+" "+(prev.y-tip.y)+"L"+(point.x-tip.x)+" "+(point.y-tip.y) : "");
      moving ||= visible;
    }
    sky.style.setProperty("--mx", (tip.x/innerWidth-.5)*36+"px");
    sky.style.setProperty("--my", (tip.y/innerHeight-.5)*24+"px");
    pointerFrame = moving ? requestAnimationFrame(lightFrame) : 0;
  }
  function aim(event) {
    if (!mouse.matches || reduce.matches || event.pointerType !== "mouse" || document.querySelector("dialog[open]")) return;
    const item=event.target.closest("a,button,summary,.lens");
    targetX=event.clientX;
    targetY=event.clientY;
    if (item && !item.matches(".lens")) {
      const bounds=item.getBoundingClientRect();
      targetX+=(bounds.left+bounds.width/2-targetX)*.07;
      targetY+=(bounds.top+bounds.height/2-targetY)*.07;
    }
    if (!light.classList.contains("active")) {
      for(const p of trail) { p.x=targetX; p.y=targetY; }
    }
    light.classList.add("active");
    light.classList.toggle("hot",!!item);
    if (!pointerFrame) {
      prevTime=performance.now()-16;
      samples.length=0;
      samples.push({time:prevTime,x:trail[0].x,y:trail[0].y});
      pointerFrame=requestAnimationFrame(lightFrame);
    }
    for (const card of cards) {
      if (!card.classList.contains("in-view")) continue;
      const box = card.getBoundingClientRect();
      card.style.setProperty("--px", targetX - box.left + "px");
      card.style.setProperty("--py", targetY - box.top + "px");
    }
  }
  function ripple(event) {
    if (!light.classList.contains("active") || event.pointerType!=="mouse" || !light.animate) return;
    const pulse=document.createElement("i");
    pulse.className="cursor-pulse";
    pulse.style.left=event.clientX+"px";
    pulse.style.top=event.clientY+"px";
    light.after(pulse);
    const wave=pulse.animate([{transform:"scale(.5)",opacity:1},{transform:"scale(3.4)",opacity:0}],{duration:350,easing:"ease-out"});
    wave.onfinish=()=>pulse.remove();
  }
  function position() {
    scrollFrame = 0;
    const active = sections.findLastIndex(section => section.getBoundingClientRect().top <= innerHeight * .36);
    links.forEach((link, i) => {
      if (i === active) link.setAttribute("aria-current","location");
      else link.removeAttribute("aria-current");
    });
    const depth=scrollY/innerHeight;
    sky.style.setProperty("--drift", -Math.sin(depth*.93)*innerHeight*.17 + "px");
    sky.style.setProperty("--stage", Math.min(1,depth));
  }
  function start() {
    if (events) return;
    landing.classList.toggle("motion-paused",document.hidden);
    events = new AbortController();
    const options = {signal: events.signal, passive: true};
    window.addEventListener("scroll", () => {
      if (playing && scrollY > 0) finish();
      if (!scrollFrame) scrollFrame = requestAnimationFrame(position);
    }, options);
    for (const type of ["wheel","touchstart","pointerdown","resize"]) window.addEventListener(type,interruptGuide,options);
    document.getElementById("access-dialog").addEventListener("beforetoggle",hideLight,options);
    window.addEventListener("pointermove", aim, options);
    window.addEventListener("pointerdown", ripple, options);
    document.addEventListener("pointerleave", hideLight, options);
    mouse.addEventListener("change", hideLight, options);
    reduce.addEventListener("change", hideLight, options);
    document.addEventListener("visibilitychange", () => {
      landing.classList.toggle("motion-paused",document.hidden);
      if (document.hidden) { finish(); hideLight(); }
    }, options);
    reduce.addEventListener("change", finish, options);
    const visible = [...cards, get("#journey"),...all(".showcase h2,.finish h2")];
    if ("IntersectionObserver" in window) {
      observer = new IntersectionObserver(entries => {
        for (const entry of entries) entry.target.classList.toggle("in-view", entry.isIntersecting);
      });
      visible.forEach(node => observer.observe(node));
    } else visible.forEach(node => node.classList.add("in-view"));
    position();
    open();
  }
  function stop() {
    finish();
    events?.abort();
    events = null;
    observer?.disconnect();
    hideLight();
    cancelAnimationFrame(scrollFrame);
    scrollFrame = 0;
  }
  document.addEventListener("click", () => {
    interruptGuide();
    if (root.classList.contains("opening")) finish();
  }, true);
  document.addEventListener("keydown", event => {
    if (["Escape","Tab","PageDown","PageUp","ArrowDown","ArrowUp","ArrowLeft","ArrowRight","Home","End"," "].includes(event.key)) {
      interruptGuide();
      if (root.classList.contains("opening")) finish();
    }
  });
  replay.addEventListener("click", () => {
    cancelGuide();
    interacted=false;
    window.scrollTo({top:0,behavior:"instant"});
    root.classList.add("opening");
    open();
    if (playing) skip.focus({preventScroll:true});
  });

  function select(button, action) {
    for (const name of ["pointerenter","focus","click"]) button.addEventListener(name, action);
  }
  function press(button) {
    for (const item of button.parentElement.querySelectorAll("button"))
      item.setAttribute("aria-pressed",String(item === button));
  }
  const cues = [get("#cue").textContent,"Bend your knees and bring your hips back.","Push through your feet to stand tall."];
  let cue = 0;
  get("#next-cue").onclick = event => {
    cue = (cue + 1) % cues.length;
    get("#cue").textContent = cues[cue];
    get(".rep-dial").style.setProperty("--stage", (cue+1)/cues.length*100 + "%");
    event.currentTarget.textContent = "Next cue · " + (cue + 1) + " of 3 →";
  };

  const wave = get(".waveform");
  for (let i=0; i<47; i++) {
    const bar = document.createElement("i");
    bar.style.setProperty("--amp", (13 + 87 * Math.abs(Math.sin(i*.31) * Math.cos(i*.82))) + "%");
    bar.style.setProperty("--beat", -i*.13 + "s");
    wave.append(bar);
  }
  all(".voice-choices button").forEach((button,i) => {
    button.onclick = () => {
      press(button);
      wave.style.setProperty("--volume",[1,.38,.05][i]);
    };
  });
  for (const badge of all(".badges-demo button")) {
    badge.onclick = () => {
      press(badge);
      const note = get(".badges-demo output");
      note.value = badge.dataset.note;
      note.style.setProperty("--share", badge.dataset.progress + "%");
    };
  }

  const body = get(".muscles-demo svg");
  const parts = all(".muscles-demo button");
  parts.forEach(button => {
    const region = body.querySelector('[data-region="' + button.dataset.part + '"]');
    region.style.setProperty("--tint",button.style.getPropertyValue("--tint"));
    region.style.stroke = "var(--tint)";
    const showPart = () => {
      all(".muscles-demo .lit").forEach(el => el.classList.remove("lit"));
      press(button);
      body.querySelector("text").textContent = button.querySelector("span").textContent;
      region.classList.add("lit");
      button.classList.add("lit");
    };
    select(button, showPart);
    if (button === parts[0]) showPart();
  });

  const plot = get("#sample-graph");
  const days = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"];
  const minutes = [8,16,20,10,28,21,34];
  const coords = minutes.map((value,i) => [i*60,140-value*3.1]);
  const path = LockInAnalytics.curve(coords);
  plot.innerHTML = '<svg viewBox="0 0 360 148" preserveAspectRatio="none" aria-hidden="true">' +
    '<defs><linearGradient id="sample-line"><stop stop-color="var(--rose)"/><stop offset=".5" stop-color="var(--lilac)"/><stop offset="1" stop-color="var(--ice)"/></linearGradient>' +
    '<linearGradient id="sample-area" x2="0" y2="1"><stop stop-color="#7287ff" stop-opacity=".6"/><stop offset="1" stop-color="#915cff" stop-opacity="0"/></linearGradient></defs>' +
    '<path fill="url(#sample-area)" d="' + path + 'V148H0Z"/>' +
    '<path fill="none" stroke="url(#sample-line)" stroke-width="3" pathLength="1" d="' + path + '"/></svg>';
  coords.forEach(([x,y],i) => {
    const button = document.createElement("button");
    button.textContent = days[i];
    button.dataset.time = minutes[i] + " min";
    button.style.left = x/360*100 + "%";
    button.style.setProperty("--y", y/171*100 + "%");
    const label = days[i] + " · " + button.dataset.time;
    button.setAttribute("aria-label",label);
    button.setAttribute("aria-pressed",String(i === 4));
    select(button, () => {
      get("#point-label").value = label;
      press(button);
    });
    plot.append(button);
  });
  return {start,stop};
})();

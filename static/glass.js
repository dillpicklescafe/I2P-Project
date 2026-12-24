// Only signed-in browsing surfaces receive pointer lighting.
(() => {
  const body=document.body;
  if (!body || body.querySelector(".glass-air")) return;
  const air=document.createElement("div");
  air.className="glass-air";
  air.setAttribute("aria-hidden","true");
  air.innerHTML="<i></i><i></i><b></b>";
  const trace=document.createElement("div");
  trace.className="glass-trace";
  trace.hidden=true;
  trace.setAttribute("aria-hidden","true");
  const dots=Array.from({length:6},()=>trace.appendChild(document.createElement("i")));
  body.append(air,trace);
  const fine=matchMedia("(hover:hover) and (pointer:fine) and (prefers-reduced-motion:no-preference)");
  const targets=".library-exercise-card,.equipment-chip-content,.goal-card,.home-links > *,.level-option span,.nav-link,#movement-marks button,#home-build,#recommend-button,.profile-panel button";
  let current, frame, pointer, listening=false;
  const history=[];
  function release() {
    current?.removeAttribute("data-lit");
    if(current) for(const name of ["gx","gy","rx","ry","mx","my"]) current.style.removeProperty("--"+name);
    current=null;
  }
  function reset() {
    cancelAnimationFrame(frame);
    frame=pointer=null;
    history.length=0;
    release();
    trace.hidden=true;
    air.style.translate="";
  }
  function draw(now) {
    frame=null;
    if(pointer) {
      const {x,y,target}=pointer;
      pointer=null;
      history.unshift({x,y,time:now});
      history.length=Math.min(history.length,dots.length);
      const node=target.closest(targets);
      if(node!==current) release();
      if(node) {
        current=node;
        const rect=node.getBoundingClientRect();
        const dx=(x-rect.left)/rect.width-.5,dy=(y-rect.top)/rect.height-.5;
        node.dataset.lit="";
        for(const [key,value] of Object.entries({gx:x-rect.left+"px",gy:y-rect.top+"px",
            rx:-dy*5+"deg",ry:dx*5+"deg",mx:dx*4+"px",my:dy*4+"px"}))
          node.style.setProperty("--"+key,value);
      }
      air.style.translate=(x/innerWidth-.5)*10+"px "+(y/innerHeight-.5)*8+"px";
    }
    trace.hidden=false;
    dots.forEach((dot,i)=>{
      const p=history[i];
      const fade=p ? Math.max(0,1-(now-p.time)/220)*(1-i/8) : 0;
      dot.style.opacity=fade*.72;
      if(fade) dot.style.transform="translate3d("+p.x+"px,"+p.y+"px,0) scale("+(1-i*.11)+")";
    });
    if(history.length && now-history[0].time<220) frame=requestAnimationFrame(draw);
    else {
      history.length=0;
      trace.hidden=true;
    }
  }
  function move(e) {
    if(e.pointerType!=="mouse" || e.buttons || e.target.closest("input,textarea,select,video,[contenteditable],dialog,.movement-scale input,.preview,#studio")) return reset();
    pointer=e;
    if(!frame) frame=requestAnimationFrame(draw);
  }
  function sync() {
    const active=fine.matches && !document.hidden && body.matches(".signed-in,.coach-page") &&
      !body.matches(".workout-sheet-open,.coach-practicing");
    if(active===listening) return;
    listening=active;
    const method=active?"addEventListener":"removeEventListener";
    document[method]("pointermove",move);
    for(const type of ["pointerleave","pointerdown","keydown","scroll"]) document[method](type,reset);
    if(!active) reset();
  }
  fine.addEventListener("change",sync);
  document.addEventListener("visibilitychange",sync);
  new MutationObserver(sync).observe(body,{attributes:true,attributeFilter:["class"]});
  sync();
})();

const fs=require("fs"),assert=require("node:assert/strict");
const wait=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
const prefix=process.argv[2],dir=__dirname+'/'+prefix+'/';fs.mkdirSync(dir,{recursive:true});
const page=(await(await fetch("http://127.0.0.1:"+fs.readFileSync(__dirname+'/port','utf8')+"/json/list")).json()).find(p=>p.type==='page')
const base=new URL(page.url).origin;
const ws=new WebSocket(page.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
let seq=0, pending=new Map();ws.onmessage=e=>{let m=JSON.parse(e.data);if(m.id)pending.get(m.id)(m)};
const send=(method,params={})=>new Promise((res,rej)=>{pending.set(++seq,m=>m.error?rej(Error(m.error.message)):res(m.result));ws.send(JSON.stringify({id:seq,method,params}))});
const ev=async expression=>{let m=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(m.exceptionDetails)throw Error(m.exceptionDetails.exception?.description||m.exceptionDetails.text);return m.result.value};
const until=async expr=>{for(let i=0;i<100;i++){if(await ev(expr).catch(()=>false))return;await wait(100)}throw Error(expr+" at "+await ev("location.href"))}
const go=async path=>{await send("Page.navigate",{url:base+path});await wait(700)};
const sizes=prefix=='before'?[1366,390]:[1366,390,320,768,844];
let report=[];
async function size(w){await send("Emulation.setDeviceMetricsOverride",{width:w,height:w===1366?850:w===844?390:844,deviceScaleFactor:1,mobile:false});await ev('document.documentElement.dataset.theme="'+([1366,320].includes(w)?'dark':'light')+'"')}
async function shot(w,name){
await ev('document.querySelector("#workout-sheet-panel")?.scrollTo(0,0);document.querySelector("#studio:not([hidden]),#summary:not([hidden])")?.scrollIntoView({behavior:"instant"})');
await wait(name==='complete'?550:160);
let row=await ev(`(()=>{
 const el=document.querySelector("#workout-sheet-panel,#studio:not([hidden]),#summary:not([hidden])");
 const overflow=[document.documentElement,el,...el.querySelectorAll('button,#clock-card,.controls,.session-readout')].filter(b=>b.clientWidth&&b.scrollWidth>b.clientWidth+1).map(b=>b.id||b.tagName);
 const buttons=[...el.querySelectorAll("button")].filter(b=>b.offsetWidth&&!b.disabled).map(b=>{const s=getComputedStyle(b);return [b.id,b.textContent.trim(),s.color,s.backgroundColor,s.fontSize,b.offsetHeight,Math.round(b.getBoundingClientRect().bottom)]});
 return {overflow,buttons,status:el.querySelector("#clock-phase,#status")?.textContent}
})()`);report.push({w,name,...row});if(row.overflow.length)console.log('overflow',w,name,row.overflow);
if([1366,390].includes(w)){let pic=await send('Page.captureScreenshot',{format:'jpeg',quality:82});fs.writeFileSync(dir+w+'-'+name+'.jpg',Buffer.from(pic.data,'base64'))}
}
await go('/fixture');await until('document.querySelector(".goal-card")');
await ev(`(async()=>{const p={goal:'cardio',level:'beginner',duration:15,equipment:[],structure_mode:'block',continue_mode:'manual'};
let a=(await requestJson('/api/active-workout')).active_workout;
if(!a){p.recommendation_seed=(await requestJson('/api/recommendations',{method:'POST',body:JSON.stringify(p),headers:{'Content-Type':'application/json'}})).recommendation_seed;
a=(await requestJson('/api/active-workout',{method:'POST',body:JSON.stringify(p),headers:{'Content-Type':'application/json'}})).active_workout}
renderActiveWorkout(a);openWorkoutSheet();playerAudio.configure('voice','off');})()`);
await wait(550);
for(const w of sizes){
await size(w);
for(const [name,phase,n,run,mode] of [['start','Get Ready',5,0],['ready','Get Ready',3,1,'auto'],['active','Workout',18,1,'auto'],['paused','Workout',12,0],['confirm','Workout',0,0],['rest','Rest',25,1],['next','Workout',-1,0],['complete','Workout',0,0]]){
 await ev(`freezeClock();continuation='${mode||"manual"}';currentWorkoutStepIndex=${name==='start'?0:1};completedWorkoutSteps=new Set(${name==='complete'?'workoutSteps.map(s=>s.key)':name==='start'?'[]':'[workoutSteps[0].key]'});clockState=newClock("${phase}",${phase==='Workout'?'workoutSteps[1].work_seconds':phase==='Rest'?30:5});if(${n}>=0)clockState.remaining=${n};renderCurrentWorkoutStep();deadline=${run}?Date.now()+20000:null;paintClock()`);
 if(name==='confirm')await ev('workoutSteps[1].exercise.reps=8;paintClock()');
 await shot(w,name)
}
}
await go('/coach');await until('window.probe && document.querySelector("#lesson img,#lesson video")');
await ev('document.getElementById("voice").value="Off";document.getElementById("sample").click();probe.freeze();document.getElementById("begin").click()')
for(const w of sizes){
 await size(w);
 for(const state of ['waiting','countdown','active','auto-paused','inactivity-confirmation','active','tracking-lost','subject-confirmation','manual-paused','active','resting']){
 await ev(`if(probe.phase!=="${state}")probe.setPhase("${state}");probe.render()`);
 assert.equal(await ev('probe.phase'),state);
 if(state==='resting')await ev('document.getElementById(\'rest-clock\').textContent=\'0:25\'');await shot(w,'coach-'+state);
 }
}
await ev('probe.finish(false,true)');for(const w of sizes.slice(0,2)){await size(w);await shot(w,'coach-summary')}
fs.writeFileSync(dir+'results.json',JSON.stringify(report));console.log(report.length,'states');ws.close()
})().catch(e=>{console.error(e);process.exit(1)})

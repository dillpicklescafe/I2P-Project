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

await size(390);
for(const [state,expected] of [['pause','clock-toggle'],['confirm','complete-step-button'],['complete','finish-workout']]){
 const result=await ev(`(()=>{
 freezeClock();continuation='manual';currentWorkoutStepIndex=1;
 completedWorkoutSteps=new Set(${state==='complete'?'workoutSteps.map(s=>s.key)':'[workoutSteps[0].key]'});
 workoutSteps[1].exercise.reps=8;clockState=newClock('Workout',30);clockState.remaining=${state==='pause'?15:0};renderCurrentWorkoutStep();paintClock();
 if(allSetsSettled()) return [document.activeElement.id,finishWorkoutButton.id];let hit='';document.addEventListener('click',e=>{e.preventDefault();e.stopImmediatePropagation();hit=e.target.id},{capture:true,once:true});
 document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));
 return [hit,finishWorkoutButton.id]})()`);
 assert.equal(result[0],state==='complete'?result[1]:expected,state);
}
fs.writeFileSync(__dirname+'/keys.log','PASS Enter paused, confirm reps, Save receives focus');ws.close();
})().catch(e=>fs.writeFileSync(__dirname+'/keys.log',String(e)))

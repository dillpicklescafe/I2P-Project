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

await go('/coach');await until('window.probe && document.querySelector("#lesson img,#lesson video")');
await size(390);
const key=async(key,code)=>{for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,text:type==='keyDown'&&code===13?'\r':'',key,code:key,windowsVirtualKeyCode:code})};
await ev('document.getElementById("voice").value="Off";document.getElementById("sample").click();document.getElementById("target-sets").value=1;document.getElementById("target-repetitions").value=8;document.getElementById("begin").click()');
const phase=state=>until('probe.phase==="'+state+'"');
await phase("countdown");await phase("active");
await key('Tab',9);await ev('document.getElementById("pause").focus()');
assert.equal(await ev('getComputedStyle(document.activeElement).outlineStyle'),'solid');
await key('Enter',13);await phase("manual-paused");
await ev('document.getElementById("begin").focus()');await key('Enter',13);
let resume=await ev('probe.phase');assert(['waiting','countdown','active'].includes(resume),resume);
await ev('probe.freeze();probe.setPhase("countdown");probe.setPhase("active");probe.observe([],50000,640,480,{});JSON.stringify(probe.phase)');assert.equal(await ev("probe.phase"),"tracking-lost");
assert.equal(await ev('probe.run.data.items[0].count'),0);
fs.writeFileSync(__dirname+'/focus.log','PASS keyboard focus, countdown, active, paused, resumed '+resume+', tracking loss and zero reps');ws.close();
})().catch(e=>{fs.writeFileSync(__dirname+'/focus.log',String(e));process.exit(1)})

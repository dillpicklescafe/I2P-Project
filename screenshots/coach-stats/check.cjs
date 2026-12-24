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

const out=(...a)=>fs.appendFileSync(__dirname+"/checks.log",JSON.stringify(a)+"\n");fs.writeFileSync(__dirname+"/checks.log","");
await go('/fixture');await until('accountIdentity');await ev("showPage('tracker')");await until('el("coach-panel").querySelector("details")');
const check=async src=>assert(await ev(src),src);
const click=selector=>ev('document.querySelector('+JSON.stringify(selector)+').click()');
const select=(sel,v)=>ev("(()=>{let s=document.querySelector("+JSON.stringify(sel)+");s.value="+JSON.stringify(v)+";s.dispatchEvent(new Event('change'))})()");
await until("el('stats-chart').children.length>0");
const original=await ev("el('stats-chart').innerHTML");
for(const mode of ["learn","train"]){
 await click('#coach-'+mode);await check('el("coach-range").value==="all"');
 for(const [range,learn,train] of [["7",[42,15],[2,1]],["30",[56,18],[2,2]],["3m",[70,30-6],[2,3]],["1y",[84,27],[2,4]],["all",[98,33],[3,4]]]){
  await select("#coach-range",range);
  const totals=await ev('[...el("coach-panel").querySelectorAll(".stat-card strong")].map(n=>Number(n.textContent))');
  assert.deepEqual(totals,mode==='learn'?learn:train);
  await check('el("coach-panel").querySelectorAll(".stats-chart").length===1');
 }
 if(mode==="learn")await check('el("coach-panel").innerText.includes("4 min 5 s held")');
 await check('el("coach-panel").querySelectorAll("details").length===5');
 await click(".coach-history button[aria-expanded]");await check('el("coach-panel").querySelectorAll("details").length===7');
 await click(".coach-history summary");await check('el("coach-panel").querySelector("details[open]").innerText.includes("Row 0 <test>")');
 await click(".coach-history button[aria-expanded]");
 for(const w of [320,390,768,1366]){
 await size(w);await select("#coach-range","all");await ev('el("coach-stats").scrollIntoView({behavior:"instant"})');await wait(230);
 await check('el("coach-stats").scrollWidth <= el("coach-stats").clientWidth && document.documentElement.scrollWidth<=innerWidth');await check('[...document.querySelectorAll("#coach-panel .coach-stack")].every(n=>Math.abs(n.getBoundingClientRect().bottom-document.querySelector("#coach-panel .coach-stack").getBoundingClientRect().bottom)<1)');out(mode,w,await ev('[document.documentElement.scrollWidth,innerWidth,el("coach-stats").scrollWidth,el("coach-stats").clientWidth]'));
 const image=await send('Page.captureScreenshot',{format:'jpeg',quality:80});fs.writeFileSync(dir+mode+w+'.jpg',Buffer.from(image.data,"base64"));
 }
}
assert.equal(original,await ev("el('stats-chart').innerHTML"));
await select('#stats-period','month');await until('el("stats-chart").children.length===12');
out('PASS ranges, history, charts, independent Exercise Stats')
await go('/coach');
await check('!document.querySelector("#session-records,#history,#progress,#recent") && document.querySelector("#drafts button")');
await click('a[href="/#coach-stats"]');await until('document.querySelector("#coach-panel details")');
await select('#coach-range','7');
await ev("el('coach-learn').focus()");
await send("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowRight",code:"ArrowRight",windowsVirtualKeyCode:39});
await check('document.activeElement.id==="coach-train" && el("coach-range").value==="all"');
await click('#coach-learn');await check('el("coach-range").value==="7"');out('PASS account reload, drafts, keyboard tabs & independent ranges')
ws.close();})().catch(e=>{fs.appendFileSync(__dirname+"/checks.log",e.stack);process.exit(1)})
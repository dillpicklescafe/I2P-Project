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

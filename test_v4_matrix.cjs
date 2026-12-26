
(async () => {
 const [port, label] = process.argv.slice(2);
 const pages = await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
 const page = pages.find(t => t.type === 'page' && t.url.includes('127.0.0.1'));
 const ws = new WebSocket(page.webSocketDebuggerUrl);
 let id=0; const pending=new Map();
 ws.onmessage = event => { const result=JSON.parse(event.data); const p=pending.get(result.id); if(p){pending.delete(result.id);result.error?p.reject(Error(result.error.message)):p.resolve(result.result);} };
 await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
 function send(method,params={}){return new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));});}
 const original=await send('Runtime.evaluate',{expression:'document.documentElement.dataset.theme',returnByValue:true});
 const issues=[];
 for(const theme of ['dark','light']) for(const width of [320,390,768,1024,1440,1920]) {
  await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:false});
  await new Promise(resolve => setTimeout(resolve, 120));
  const expr = `(() => { document.documentElement.dataset.theme='${theme}'; const dialog=document.querySelector('dialog[open]'); const root=dialog || document.documentElement; const overflow=dialog?.id==='access-dialog' && getComputedStyle(dialog).overflowX==='visible' ? Math.max(document.documentElement.scrollWidth-innerWidth,dialog.getBoundingClientRect().left+dialog.scrollWidth-innerWidth) : dialog ? root.scrollWidth-root.clientWidth : root.scrollWidth-innerWidth; const rect=dialog?.getBoundingClientRect(); return {overflow,wide:rect && (rect.left < -1 || rect.right > innerWidth+1), focus:!!document.querySelector(':focus-visible'), w:innerWidth, rect:rect && {left:rect.left,right:rect.right,width:rect.width}, offenders:[...document.querySelectorAll("body *")].filter(e=>(e.getBoundingClientRect().right>innerWidth+1 || e.getBoundingClientRect().left< -1)).slice(0,8).map(e=>e.tagName+"#"+e.id+"."+e.className+" in "+e.parentElement?.id+"."+e.parentElement?.className)}; })()`;
  const value=(await send('Runtime.evaluate',{expression:expr,returnByValue:true})).result.value;
  if(value.overflow>1 || value.wide) issues.push({theme,width,...value});
  if (process.env.LOCKIN_MATRIX_CAPTURE === "1" &&
      ["plan", "library", "player", "recap", "rest", "ready", "advanced-plan"].includes(label) &&
      ((width === 390 && theme === "light") || (width === 1440 && theme === "dark"))) {
    const fs = require("node:fs/promises");
    await fs.mkdir("screenshots", {recursive:true});
    const shot = await send("Page.captureScreenshot", {format:"png"});
    await fs.writeFile(`screenshots/v51-${label}-${theme}-${width}.png`, Buffer.from(shot.data,"base64"));
  }
 }
 await send('Runtime.evaluate',{expression:`document.documentElement.dataset.theme=${JSON.stringify(original.result.value)}`});
 await send('Emulation.clearDeviceMetricsOverride');
 if(['landing','dashboard','tracker'].includes(label)) {
  await send('Runtime.evaluate',{expression:"window.scrollTo(0,0)"});
  await new Promise(resolve=>setTimeout(resolve,150));
  await send('Input.dispatchMouseEvent',{type:'mouseWheel',x:180,y:200,deltaY:450,deltaX:0});
  await new Promise(resolve=>setTimeout(resolve,800));
  const scrolled=(await send('Runtime.evaluate',{expression:"window.scrollY",returnByValue:true})).result.value;
  if(scrolled<10) issues.push({wheel:label,scrollY:scrolled});
 }

 if(['after-audio','after-settings','focus'].includes(label)) {
  await send('Emulation.setDeviceMetricsOverride',{width:390,height:420,deviceScaleFactor:1,mobile:false});
  await send('Runtime.evaluate',{expression:"document.querySelector('#workout-sheet-panel').scrollTop=0"});
  await send('Input.dispatchMouseEvent',{type:'mouseWheel',x:220,y:260,deltaY:350,deltaX:0});
  await new Promise(resolve=>setTimeout(resolve,400));
  const value=(await send('Runtime.evaluate',{expression:"document.querySelector('#workout-sheet-panel').scrollTop",returnByValue:true})).result.value;
  if(value < 5) issues.push({wheel:label,scrollTop:value});
  await send('Emulation.clearDeviceMetricsOverride');
 }
 if(['player-settings','audio'].includes(label)) {
  const panel = label === 'audio' ? '#audio-panel' : '#player-panel';
  const trigger = label === 'audio' ? '#workout-sheet [data-audio]' : '#player-settings';
  await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  await new Promise(resolve=>setTimeout(resolve,100));
  const result=(await send('Runtime.evaluate',{expression:`({open:document.querySelector('${panel}').open,focus:document.activeElement===document.querySelector('${trigger}')})`,returnByValue:true})).result.value;
  if(result.open || !result.focus) issues.push({escape:label,...result});
  await send('Runtime.evaluate',{expression:`document.querySelector('${trigger}').click()`});
 }
 if(label === 'login') {
  await send('Runtime.evaluate',{expression:"document.querySelector('#auth-username').focus()"});
  await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
  await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
  const focused=(await send('Runtime.evaluate',{expression:"document.activeElement.id",returnByValue:true})).result.value;
  if(focused !== 'auth-password') issues.push({keyboard:'Tab from username to password',actual:focused});
 }
 ws.close();
 if(issues.length) {console.error(label,JSON.stringify(issues));process.exitCode=1;}
 else console.log(label+' PASS 12 viewport/theme combinations');
})().catch(err=>{console.error(err);process.exitCode=1});

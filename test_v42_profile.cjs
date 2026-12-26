// Chrome DevTools checks and screenshots for the actual Profile page.
(async () => {
  const fs = require('fs');
  const [port] = process.argv.slice(2);
  const pages = await (await fetch('http://127.0.0.1:' + port + '/json/list')).json();
  const page = pages.find(item => item.type === 'page' && item.url.includes('127.0.0.1'));
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0; const pending = new Map();
  ws.onmessage = event => { const message = JSON.parse(event.data), p = pending.get(message.id); if (p) { pending.delete(message.id); message.error ? p.reject(Error(message.error.message)) : p.resolve(message.result); } };
  await new Promise(resolve => ws.onopen = resolve);
  const send = (method, params = {}) => new Promise((resolve,reject) => { const n = ++id; pending.set(n,{resolve,reject}); ws.send(JSON.stringify({id:n,method,params})); });
  const evaluate = async expression => (await send('Runtime.evaluate',{expression,returnByValue:true})).result.value;
  await send('Page.enable');
  const original = await evaluate('document.documentElement.dataset.theme');
  for (const [theme,width] of ['light','dark'].flatMap(theme => [320,390,768,1024,1440,1920].map(width => [theme,width]))) {
    const name = width === 1440 ? theme : width === 390 && theme === 'dark' ? 'mobile' : null;
    await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:false});
    await evaluate(`document.documentElement.dataset.theme=${JSON.stringify(theme)};updateThemeButton();window.scrollTo(0,0)`);
    for (const target of ['build','library','tracker','profile']) {
      const pos = await evaluate(`(()=>{let r=document.querySelector('[data-page-target="${target}"]').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()`);
      await send('Input.dispatchMouseEvent',{type:'mouseMoved',x:pos.x,y:pos.y});
      await new Promise(resolve=>setTimeout(resolve,250));
      const hover = await evaluate(`(()=>{let e=document.querySelector('[data-page-target="${target}"]'),s=getComputedStyle(e),v=getComputedStyle(e.querySelector('span'));return {opacity:v.opacity,visibility:v.visibility,color:v.color,background:s.backgroundColor}})()`);
      if (hover.opacity === '0' || hover.visibility !== 'visible' || hover.color === hover.background) throw Error('Hidden navigation hover: '+target+' '+JSON.stringify(hover));
    }
    const rect = await evaluate(`(()=>{let e=document.querySelector('[data-page-target="profile"]');let r=e.getBoundingClientRect(),i=e.querySelector('[data-account-avatar]').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2,inside:i.width>0&&i.left>=r.left&&i.right<=r.right,visible:getComputedStyle(e).visibility==='visible',overflow:document.documentElement.scrollWidth>innerWidth,active:e.classList.contains('is-active')}})()`);
    if (!rect.inside || !rect.visible || rect.overflow || !rect.active) throw Error('Profile navigation geometry: '+JSON.stringify(rect));
    await send('Input.dispatchMouseEvent',{type:'mouseMoved',x:rect.x,y:rect.y});
    await new Promise(resolve=>setTimeout(resolve,250));
    const text = await evaluate(`(()=>{const contrast=(a,b)=>{const lum=c=>c.match(/[\\d.]+/g).slice(0,3).map(Number).map(n=>{n/=255;return n<=.04045?n/12.92:((n+.055)/1.055)**2.4}).reduce((v,n,i)=>v+n*[.2126,.7152,.0722][i],0);const x=lum(a),y=lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};let e=document.querySelector('[data-page-target="profile"]'),s=getComputedStyle(e.querySelector('span')),b=getComputedStyle(e);let chip=document.querySelector('#profile-equipment input:checked + .equipment-chip-content'),c=getComputedStyle(chip),icon=getComputedStyle(chip.querySelector('svg'));return {text:e.textContent.trim(),opacity:s.opacity,visibility:s.visibility,nav:contrast(s.color,b.backgroundColor),equipment:contrast(icon.stroke,c.backgroundColor),colors:[s.color,b.backgroundColor,icon.stroke,c.backgroundColor]}})()`);
    if (!text.text || text.opacity === '0' || text.visibility !== 'visible' || text.nav < 4.5 || text.equipment < 3) throw Error('Profile contrast/visibility: '+JSON.stringify(text));
    const equipment = await evaluate(`(()=>{const lum=c=>c.match(/[\\d.]+/g).slice(0,3).map(Number).map(n=>{n/=255;return n<=.04045?n/12.92:((n+.055)/1.055)**2.4}).reduce((v,n,i)=>v+n*[.2126,.7152,.0722][i],0);const issues=[];for(const input of document.querySelectorAll('#profile-equipment input')){const prior=input.checked,chip=input.nextElementSibling,oldTransition=chip.style.transition;chip.style.transition='none';for(const checked of [false,true]){input.checked=checked;const svg=chip.querySelector('svg'),a=lum(getComputedStyle(svg).stroke),b=lum(getComputedStyle(chip).backgroundColor),ratio=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);if(ratio<3)issues.push({value:input.value,checked,ratio});}input.checked=prior;chip.style.transition=oldTransition}return issues})()`);
    if (equipment.length) throw Error('Equipment icon contrast: '+JSON.stringify(equipment));
    await send('Runtime.evaluate',{expression:'new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))',awaitPromise:true});
    await new Promise(resolve=>setTimeout(resolve,600));
    if (name) {
      const screenshot = await send('Page.captureScreenshot',{format:'png'});
      fs.writeFileSync('screenshots/v42-profile-'+name+'.png',Buffer.from(screenshot.data,'base64'));
    }
  }
  await send('Emulation.setDeviceMetricsOverride',{width:390,height:900,deviceScaleFactor:1,mobile:false});
  await evaluate(`document.documentElement.dataset.theme='dark';updateThemeButton();document.querySelector('[data-page-target="build"]').click();window.scrollTo(0,0)`);
  await new Promise(resolve=>setTimeout(resolve,800));
  const dashboard = await send('Page.captureScreenshot',{format:'png'});
  fs.writeFileSync('screenshots/v42-liquid-mobile-dashboard.png',Buffer.from(dashboard.data,'base64'));
  await evaluate(`document.querySelector('[data-page-target="profile"]').click()`);
  await evaluate(`document.documentElement.dataset.theme=${JSON.stringify(original)};updateThemeButton()`);
  await send('Emulation.clearDeviceMetricsOverride');
  ws.close();
  console.log('PASS Profile six widths and both themes, active/hover visibility and equipment contrast');
})().catch(error => { console.error(error); process.exit(1); });

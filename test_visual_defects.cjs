// Targeted real-Chrome verification for library filters and Profile equipment.
(async () => {
  const fs = require('fs');
  const [port, pageName] = process.argv.slice(2);
  const stage = process.env.LOCKIN_VISUAL_STAGE || 'after';
  const strict = process.env.LOCKIN_VISUAL_STRICT === '1';
  const targets = await (await fetch('http://127.0.0.1:' + port + '/json/list')).json();
  const page = targets.find(item => item.type === 'page' && item.url.includes('127.0.0.1'));
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0; const pending = new Map();
  ws.onmessage = event => { const m = JSON.parse(event.data), p = pending.get(m.id); if (p) { pending.delete(m.id); m.error ? p.reject(Error(m.error.message)) : p.resolve(m.result); } };
  await new Promise(resolve => ws.onopen = resolve);
  const send = (method, params = {}) => new Promise((resolve,reject) => { const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params})); });
  const evaluate = async expression => (await send('Runtime.evaluate',{expression,returnByValue:true})).result.value;
  await send('Page.enable');
  const originalTheme = await evaluate('document.documentElement.dataset.theme');
  const measurements = [];
  for (const [theme,width] of ['dark','light'].flatMap(theme => [1440,768,390,320].map(width => [theme,width]))) {
    await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:false});
    await evaluate(`document.documentElement.dataset.theme=${JSON.stringify(theme)};updateThemeButton();document.querySelector(${JSON.stringify(pageName === 'library' ? '.library-controls' : '#profile-equipment')}).scrollIntoView({block:'center',behavior:'instant'})`);
    await new Promise(resolve=>setTimeout(resolve,250));
    const info = await evaluate(`(()=>{
      const parse=c=>c.match(/[\\d.]+/g).slice(0,3).map(Number);
      const lum=c=>parse(c).map(n=>{n/=255;return n<=.04045?n/12.92:((n+.055)/1.055)**2.4}).reduce((v,n,i)=>v+n*[.2126,.7152,.0722][i],0);
      const ratio=(a,b)=>{const x=lum(a),y=lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};
      const results=[];
      if(${JSON.stringify(pageName)}==='library'){
        for(const el of document.querySelectorAll('.library-filter-chip')){
          const old=el.classList.contains('is-selected');
          for(const selected of [false,true]){
            el.classList.toggle('is-selected',selected);
            const s=getComputedStyle(el);
            results.push({label:el.textContent,selected,fg:s.color,bg:s.backgroundColor,ratio:ratio(s.color,s.backgroundColor)});
          }
          el.classList.toggle('is-selected',old);
        }
      } else {
        for(const el of document.querySelectorAll('#profile-equipment .equipment-chip')){
          const input=el.querySelector('input'),card=el.querySelector('.equipment-chip-content'),old=input.checked;
          for(const selected of [false,true]){
            input.checked=selected;const r=card.getBoundingClientRect(),s=getComputedStyle(card),icon=getComputedStyle(card.querySelector('svg'));
            results.push({label:el.querySelector('.equipment-name').textContent,selected,width:r.width,height:r.height,fg:s.color,bg:s.backgroundColor,ratio:ratio(s.color,s.backgroundColor),icon:ratio(icon.stroke,s.backgroundColor),indicator:getComputedStyle(card.querySelector('.equipment-selection-indicator')).display});
          }
          input.checked=old;
        }
      }
      const controls = ${JSON.stringify(pageName)}==='profile' ? [...document.querySelectorAll('#page-profile select,#page-profile button')].map(el=>{const s=getComputedStyle(el);return {label:el.id||el.textContent.trim(),disabled:el.disabled,fg:s.color,bg:s.backgroundColor,opacity:s.opacity,ratio:ratio(s.color,s.backgroundColor)}}) : [];
      const button=document.querySelector('#profile-form .button-primary');let save=null;
      if(button){let s=getComputedStyle(button);save={fg:s.color,bg:s.backgroundColor,border:s.border,outline:s.outlineStyle,ratio:ratio(s.color,s.backgroundColor)}}
      return {results,controls,save,overflow:document.documentElement.scrollWidth>innerWidth,focus:getComputedStyle(document.activeElement).outlineStyle};
    })()`);
    measurements.push({theme,width,...info});
    if (strict) {
      if(info.overflow) throw Error(pageName+' horizontal overflow '+theme+' '+width);
      const failures=info.results.filter(item=>item.ratio<4.5 || (item.icon != null && item.icon<3));
      if(failures.length) throw Error(pageName+' low contrast '+theme+' '+width+': '+JSON.stringify(failures));
      if(pageName==='profile' && (Math.max(...info.results.map(item=>item.width))-Math.min(...info.results.map(item=>item.width))>1 || Math.max(...info.results.map(item=>item.height))-Math.min(...info.results.map(item=>item.height))>1)) throw Error('Unequal equipment card sizes '+theme+' '+width);
      if(pageName==='profile' && info.results.some(item=>(item.indicator!=='none')!==item.selected)) throw Error('Equipment selection indicator missing '+theme+' '+width);
      if(pageName==='profile' && info.save.ratio<4.5) throw Error('Save button contrast '+theme);
      if(pageName==='profile' && !info.save.border.startsWith('0px')) throw Error('Save button retains a border '+theme+': '+info.save.border);
      const badControls=info.controls.filter(item=>!item.disabled && !item.bg.endsWith(', 0)') && item.ratio<4.5);
      if(badControls.length) throw Error('Profile control contrast '+theme+': '+JSON.stringify(badControls));
    }
    if (pageName==='library') {
      // Exercise real filtering and capture selected plus unselected chips.
      const outcome = await evaluate(`(()=>{const buttons=[...document.querySelectorAll('#library-equipment-filters button')],target=document.querySelector('#library-target-filters button'),b=buttons[0],n=buttons[1];b.click();n.click();target.click();const expected=libraryExercises.filter(e=>(e.equipment.length===0||e.equipment.every(x=>selectedLibraryEquipment.has(x)))&&[...selectedLibraryTargets].some(t=>t==='cardio'?e.type==='cardio':e.body_area.includes(t))).map(e=>String(e.id));const actual=[...document.querySelectorAll('#library-exercise-grid .library-exercise-card')].map(e=>e.dataset.exerciseId);return {both:b.getAttribute('aria-pressed')==='true'&&n.getAttribute('aria-pressed')==='true',target:target.getAttribute('aria-pressed')==='true',expected:expected.length,total:libraryExercises.length,actual:actual.length,correct:expected.length===actual.length&&actual.every(id=>expected.includes(id))}})()`);
      if(strict && (!outcome.both || !outcome.target || !outcome.correct || !outcome.expected || outcome.expected>=outcome.total)) throw Error('Multi-select filtering failed: '+JSON.stringify(outcome));
    }
    await send('Runtime.evaluate',{expression:'new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))',awaitPromise:true});
    await new Promise(resolve=>setTimeout(resolve,750));
    if([1440,768,390].includes(width)) {
      const screenshot=await send('Page.captureScreenshot',{format:'png'});
      fs.writeFileSync(`screenshots/v42-${stage}-${pageName}-${theme}-${width}.png`,Buffer.from(screenshot.data,'base64'));
    }
    if(width===1440) {
      const selector = pageName==='library' ? '.library-filter-chip' : '#profile-equipment .equipment-chip';
      const count = await evaluate(`document.querySelectorAll(${JSON.stringify(selector)}).length`);
      for(let i=0;i<count;i++) {
        const pos=await evaluate(`(()=>{const e=document.querySelectorAll(${JSON.stringify(selector)})[${i}],r=e.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()`);
        await send('Input.dispatchMouseEvent',{type:'mouseMoved',x:pos.x,y:pos.y});
        const hover=await evaluate(`(()=>{const e=document.querySelectorAll(${JSON.stringify(selector)})[${i}],target=${pageName==='library'?'e':'e.querySelector(".equipment-chip-content")'},input=e.querySelector('input'),old=${pageName==='library'?'e.classList.contains("is-selected")':'input.checked'},parse=c=>c.match(/[\\d.]+/g).slice(0,3).map(Number),lum=c=>parse(c).map(n=>{n/=255;return n<=.04045?n/12.92:((n+.055)/1.055)**2.4}).reduce((v,n,i)=>v+n*[.2126,.7152,.0722][i],0),ratios=[];for(const selected of [false,true]){${pageName==='library'?'e.classList.toggle("is-selected",selected)':'input.checked=selected'};const s=getComputedStyle(target),a=lum(s.color),b=lum(s.backgroundColor);ratios.push((Math.max(a,b)+.05)/(Math.min(a,b)+.05))};${pageName==='library'?'e.classList.toggle("is-selected",old)':'input.checked=old'};return {label:e.textContent.trim(),ratios}})()`);
        if(strict && hover.ratios.some(ratio=>ratio<4.5)) throw Error('Hover contrast '+theme+' '+JSON.stringify(hover));
      }
      const hoverScreenshot=await send('Page.captureScreenshot',{format:'png'});
      fs.writeFileSync(`screenshots/v42-${stage}-${pageName}-${theme}-hover.png`,Buffer.from(hoverScreenshot.data,'base64'));
      await evaluate(`document.querySelector(${JSON.stringify(pageName==='library' ? '.library-filter-chip' : '#profile-equipment input')}).focus()`);
      await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
      await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
      const focus=await evaluate(`(()=>{const e=document.activeElement,t=${pageName==='library'?'e':'e.nextElementSibling'},s=getComputedStyle(t);return {visible:e.matches(':focus-visible'),outline:s.outlineStyle,width:parseFloat(s.outlineWidth),label:e.getAttribute('aria-label')||e.value||e.textContent}})()`);
      if(strict && (!focus.visible || focus.outline==='none' || focus.width<2)) throw Error('Keyboard focus missing '+theme+' '+JSON.stringify(focus));
      const focusScreenshot=await send('Page.captureScreenshot',{format:'png'});
      fs.writeFileSync(`screenshots/v42-${stage}-${pageName}-${theme}-focus.png`,Buffer.from(focusScreenshot.data,'base64'));
      measurements[measurements.length-1].keyboardFocus=focus;
      if(pageName==='profile') {
        const savePos=await evaluate(`(()=>{const r=document.querySelector('#profile-form .button-primary').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()`);
        await send('Input.dispatchMouseEvent',{type:'mouseMoved',x:savePos.x,y:savePos.y});
        const hover=await evaluate(`(()=>{const s=getComputedStyle(document.querySelector('#profile-form .button-primary')),lum=c=>c.match(/[\\d.]+/g).slice(0,3).map(Number).map(n=>{n/=255;return n<=.04045?n/12.92:((n+.055)/1.055)**2.4}).reduce((v,n,i)=>v+n*[.2126,.7152,.0722][i],0),a=lum(s.color),b=lum(s.backgroundColor);return {fg:s.color,bg:s.backgroundColor,ratio:(Math.max(a,b)+.05)/(Math.min(a,b)+.05)}})()`);
        if(strict && hover.ratio<4.5) throw Error('Save hover contrast '+theme+': '+JSON.stringify(hover));
        // Focus the final equipment checkbox, then use a real Tab event to reach Save.
        await evaluate(`(()=>{const inputs=document.querySelectorAll('#profile-equipment input');inputs[inputs.length-1].focus()})()`);
        await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
        await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
        const saveFocus=await evaluate(`(()=>{const e=document.activeElement,s=getComputedStyle(e);return {isSave:e.matches('#profile-form .button-primary'),visible:e.matches(':focus-visible'),outline:s.outlineStyle,width:parseFloat(s.outlineWidth)}})()`);
        if(strict && (!saveFocus.isSave || !saveFocus.visible || saveFocus.outline==='none' || saveFocus.width<2)) throw Error('Save keyboard focus missing '+theme+': '+JSON.stringify(saveFocus));
        const capture=await send('Page.captureScreenshot',{format:'png'});
        fs.writeFileSync(`screenshots/v42-${stage}-save-${theme}-focus.png`,Buffer.from(capture.data,'base64'));
        measurements[measurements.length-1].saveHover=hover;measurements[measurements.length-1].saveFocus=saveFocus;
      }
    }
    if (pageName==='library') await evaluate(`(()=>{for(const b of [...document.querySelectorAll('#library-equipment-filters button')].slice(0,2))if(b.getAttribute('aria-pressed')==='true')b.click();const t=document.querySelector('#library-target-filters button');if(t.getAttribute('aria-pressed')==='true')t.click()})()`);
  }
  const path=`screenshots/v42-${stage}-${pageName}-measurements.json`;
  fs.writeFileSync(path,JSON.stringify(measurements,null,2));
  await evaluate(`document.documentElement.dataset.theme=${JSON.stringify(originalTheme)};updateThemeButton()`);
  await send('Emulation.clearDeviceMetricsOverride');ws.close();
  console.log('VISUAL',pageName,stage,JSON.stringify(measurements.map(({theme,width,results,save})=>({theme,width,minContrast:Math.min(...results.map(x=>x.ratio)),widths:pageName==='profile'?[...new Set(results.map(x=>Math.round(x.width)))]:undefined,save}))));
})().catch(error=>{console.error(error);process.exitCode=1});

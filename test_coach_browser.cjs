const assert = require("node:assert/strict"),
  fs = require("node:fs/promises");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const port = process.argv[2];
  let page;
  for (let i = 0; i < 150 && !page; i++) {
    const pages = await (
      await fetch("http://127.0.0.1:" + port + "/json/list")
    ).json();
    page = pages.find((p) => p.type === "page" && p.url.includes("/coach"));
    await wait(100);
  }
  console.log("Connected to Coach test page");
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve) => (ws.onopen = resolve));
  let seq = 0;
  const pending = new Map(),
    privacy = [];
  ws.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.method === "Network.requestWillBeSent") {
      const r = m.params.request;
      if (
        r.url.startsWith("http") &&
        !r.url.startsWith(new URL(page.url).origin + "/")
      )
        privacy.push("external");
      if (r.postData) {
        try {
          const body = JSON.parse(r.postData);
          for (const item of body.data?.items ?? []) {
            for (const key of ["cameraFrames", "usableFrames"]) {
              if (!(key in item)) continue;
              if (!Number.isSafeInteger(item[key]) || item[key] < 0)
                privacy.push("non-numeric tracking total");
              delete item[key];
            }
            if (
              Object.values(item).some((value) => !Number.isSafeInteger(value))
            )
              privacy.push("non-numeric session item");
          }
          if (
            /landmarks|base64|cameraFrame|data:image|data:video|"points"|coordinates/i.test(
              JSON.stringify(body),
            )
          )
            privacy.push("payload");
        } catch {
          privacy.push("unrecognized upload");
        }
      }
    }
    if (m.id) {
      const cb = pending.get(m.id);
      pending.delete(m.id);
      cb(m);
    }
  };
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const id = ++seq;
      pending.set(id, (m) =>
        m.error ? reject(Error(m.error.message)) : resolve(m.result),
      );
      ws.send(JSON.stringify({ id, method, params }));
    });
  const ev = async (expression) => {
    const r = await send("Runtime.evaluate", {
      expression,
      awaitPromise: true,
      returnByValue: true,
    });
    if (r.exceptionDetails)
      throw Error(
        r.exceptionDetails.exception?.description ?? r.exceptionDetails.text,
      );
    return r.result.value;
  };
  const until = async (expression, n = 100) => {
    for (let i = 0; i < n; i++) {
      if (await ev(expression)) return;
      await wait(160);
    }
    throw Error(
      "Timed out: " +
        expression +
        "; " +
        (await ev('document.querySelector("#status")?.textContent')),
    );
  };
  const click = (id) =>
    ev("document.getElementById(" + JSON.stringify(id) + ").click()");
  const saved = `(async()=>{const headers={"X-LockIn-Coach":document.querySelector('meta[name="coach-context"]').content};
    return (await(await fetch("/api/coach",{headers})).json()).records.filter(r=>r.kind==="session")})()`;
  const savedCheck = condition => `(async()=>{const rows=await ${saved};return ${condition}})()`;
  await send("Network.enable");
  await until('document.querySelector("#lesson img,#lesson video")!==null');
  assert(await ev('!document.querySelector("#video").srcObject'));
  assert(await ev('document.querySelector("#begin").hidden && document.querySelector("#begin").disabled'));
  await click("begin");
  assert(await ev('document.querySelector("#studio").dataset.phase==="setup"'));
  const voiceReport = await ev(`(async()=>{
    await Promise.resolve();
    const {resolveCoachVoice}=await import("/static/coach/feedback.mjs");
    const voices=speechSynthesis?.getVoices?.() ?? [];
    const alex=resolveCoachVoice("Alex");
    const luna=resolveCoachVoice("Luna");
    const blaze=resolveCoachVoice("Blaze");
    return {
      voices:voices.map(v=>({name:v.name,voiceURI:v.voiceURI,lang:v.lang})),
      alex:{identifier:alex.identifier,verified:alex.verified},
      luna:{identifier:luna.identifier,verified:luna.verified},
      blaze:{identifier:blaze.identifier,verified:blaze.verified}
    };
  })()`);
  console.log("Coach voice report:", JSON.stringify(voiceReport));
  assert.equal(voiceReport.alex.identifier, "Microsoft David - English (United States)");
  if (voiceReport.luna.verified && voiceReport.blaze.verified) {
    assert.notEqual(voiceReport.luna.identifier, voiceReport.blaze.identifier);
  } else {
    assert.equal(voiceReport.luna.verified, false);
  }
  const previewReport = await ev(`(async()=>{
    const persona=document.querySelector("#persona");
    const mode=document.querySelector("#voice");
    const preview=document.querySelector("#preview-voice");
    mode.value="Guided";
    const OriginalUtterance=SpeechSynthesisUtterance;
    const originalSpeak=speechSynthesis.speak.bind(speechSynthesis);
    const originalCancel=speechSynthesis.cancel.bind(speechSynthesis);
    window.__lockinPreviewUtterances=[];
    SpeechSynthesisUtterance=class extends OriginalUtterance {
      constructor(text){ super(text); window.__lockinPreviewUtterances.push(this); }
    };
    speechSynthesis.speak=(utterance)=>window.__lockinPreviewUtterances.push(utterance);
    speechSynthesis.cancel=()=>{};
    const result={};
    for (const name of ["Alex","Luna","Blaze"]) {
      persona.value=name;
      persona.dispatchEvent(new Event("change"));
      preview.click();
      await new Promise(r=>setTimeout(r,80));
      const utterance=window.__lockinPreviewUtterances.at(-1);
      result[name]={text:utterance?.text??null,voiceURI:utterance?.voice?.voiceURI??null};
    }
    const {Feedback}=await import("/static/coach/feedback.mjs");
    const feedbackDisplay={textContent:"",append(){},};
    const learnFeedback=new Feedback(feedbackDisplay);
    learnFeedback.event("lesson-4","Blaze","Guided",{preview:true});
    await new Promise(r=>setTimeout(r,80));
    const learnUtterance=window.__lockinPreviewUtterances.at(-1);
    result.learn={text:learnUtterance?.text??null,voiceURI:learnUtterance?.voice?.voiceURI??null};
    const trainFeedback=new Feedback(feedbackDisplay);
    trainFeedback.event("movement","Blaze","Guided",{preview:true});
    await new Promise(r=>setTimeout(r,80));
    const trainUtterance=window.__lockinPreviewUtterances.at(-1);
    result.train={text:trainUtterance?.text??null,voiceURI:trainUtterance?.voice?.voiceURI??null};
    SpeechSynthesisUtterance=OriginalUtterance;
    speechSynthesis.speak=originalSpeak;
    speechSynthesis.cancel=originalCancel;
    return result;
  })()`);
  console.log("Coach preview report:", JSON.stringify(previewReport));
  const previewSentence =
    "Welcome to LockIn Coach. Keep your movements steady and focus on good form.";
  for (const name of ["Alex", "Luna", "Blaze"]) {
    assert.equal(previewReport?.[name]?.text, previewSentence);
  }
  assert.equal(await ev('!document.querySelector("#random")'), true);
  assert.equal(await ev('!document.querySelector("#gallery")'), true);
  assert.equal(await ev('!document.querySelector("#advanced-settings")'), true);
  assert.equal(await ev('!document.querySelector("#adjust")'), true);
  await ev('document.querySelector("#open-settings").click()');
  await until('document.querySelector("#coach-settings").open');
  const volumeLayout = await ev(`(()=>{
    const label=document.querySelector("#volume-label").getBoundingClientRect();
    const row=document.querySelector(".coach-volume-row").getBoundingClientRect();
    const slider=document.querySelector("#volume").getBoundingClientRect();
    const previewElement=document.querySelector("#preview-voice");
    const preview=previewElement.getBoundingClientRect();
    const panel=document.querySelector("#coach-settings").getBoundingClientRect();
    return {
      labelBottom:Math.round(label.bottom),
      rowTop:Math.round(row.top),
      rowGap:Math.round(preview.left-slider.right),
      sliderWidth:Math.round(slider.width),
      previewHeight:Math.round(preview.height),
      centered:Math.abs((slider.top+slider.height/2)-(preview.top+preview.height/2))<1,
      noOverflow:panel.left>=0&&panel.right<=innerWidth&&row.right<=panel.right,
      labelOwnLine:row.top>=label.bottom,
      nowrap:getComputedStyle(previewElement.querySelector("span")).whiteSpace==="nowrap",
    };
  })()`);
  assert(volumeLayout.labelOwnLine);
  assert(volumeLayout.centered);
  assert(volumeLayout.rowGap>=12 && volumeLayout.rowGap<=16);
  assert(volumeLayout.previewHeight>=42 && volumeLayout.previewHeight<=46);
  assert(volumeLayout.noOverflow);
  assert(volumeLayout.nowrap);
  const audioLayout = await ev(`(()=>{
    const music=document.querySelector("#music").getBoundingClientRect();
    const shuffle=document.querySelector("#shuffle").getBoundingClientRect();
    const favorite=document.querySelector("#favorite").getBoundingClientRect();
    const status=document.querySelector("#favorite-status").getBoundingClientRect();
    return {
      equalWidth:Math.abs(music.width-shuffle.width)<1,
      equalHeight:Math.abs(music.height-shuffle.height)<1,
      horizontalGap:Math.round(shuffle.left-music.right),
      saveFullWidth:Math.abs(favorite.width-document.querySelector("#coach-settings .coach-save-controls").getBoundingClientRect().width)<1,
      verticalGap:Math.round(favorite.top-status.top),
    };
  })()`);
  assert(audioLayout.equalWidth);
  assert(audioLayout.equalHeight);
  assert.equal(audioLayout.horizontalGap, 12);
  assert(audioLayout.saveFullWidth);
  await ev(`(()=>{
    document.querySelector("#persona").value="Luna";
    document.querySelector("#persona").dispatchEvent(new Event("change"));
    document.querySelector("#favorite").click();
  })()`);
  await until('document.querySelector("#favorite-label").textContent==="Preferences saved"');
  assert.equal(await ev('document.querySelector("#favorite-status").textContent'), "Your coach settings are up to date.");
  await ev(`(()=>{
    document.querySelector("#persona").value="Blaze";
    document.querySelector("#persona").dispatchEvent(new Event("change"));
  })()`);
  await until('document.querySelector("#favorite-label").textContent==="Save coach preferences"');
  await ev(`(async()=>{
    window.__originalCoachFetch=fetch;
    window.fetch=(url,options)=>{
      if(String(url)==="/api/coach" && options?.method==="POST"){
        let body={};try{body=JSON.parse(options.body)}catch{}
        if(body.kind==="preferences"){
          return Promise.resolve(new Response(JSON.stringify({error:"Test save failure"}),{status:503,headers:{"Content-Type":"application/json"}}));
        }
      }
      return window.__originalCoachFetch(url,options);
    };
  })()`);
  await ev(`(()=>{
    document.querySelector("#persona").value="Luna";
    document.querySelector("#persona").dispatchEvent(new Event("change"));
    document.querySelector("#favorite").click();
  })()`);
  await until('document.querySelector("#favorite-status").textContent.includes("Couldn")');
  assert.equal(await ev('document.querySelector("#favorite").disabled'), false);
  await ev('window.fetch=window.__originalCoachFetch');
  await ev('document.querySelector("#favorite").click()');
  await until('document.querySelector("#favorite-label").textContent==="Preferences saved"');
  await send("Page.reload");
  await until('document.querySelector("#persona")?.value==="Luna"');
  if (voiceReport?.luna?.verified && voiceReport?.blaze?.verified) {
    assert.notEqual(voiceReport.luna.identifier, voiceReport.blaze.identifier);
    assert.equal(voiceReport.blaze.identifier, "Microsoft Mark - English (United States)");
    assert.notEqual(voiceReport.alex.identifier, voiceReport.blaze.identifier);
    assert.equal(previewReport?.Blaze?.voiceURI, voiceReport.blaze.identifier);
    assert.equal(previewReport?.learn?.voiceURI, voiceReport.blaze.identifier);
    assert.equal(previewReport?.train?.voiceURI, voiceReport.blaze.identifier);
  }
  await ev('document.querySelector("#persona").value="Luna";document.querySelector("#voice").value="Guided";document.querySelector("#persona").dispatchEvent(new Event("change"));document.querySelector("#favorite").click()');
  await send("Page.reload");
  await until('document.querySelector("#persona")?.value==="Luna"');
  if (process.env.COACH_TEST_CLIPS === "1") {
    assert(await ev('!document.querySelector("#listen-lesson").hidden'));
    await ev(`window.fixtureEnded=false;
      const original=HTMLMediaElement.prototype.play;
      HTMLMediaElement.prototype.play=function(){
        if(this.src.endsWith('/fixture-lesson.wav'))this.addEventListener('ended',()=>window.fixtureEnded=true,{once:true});
        return original.call(this);
      };`);
    await click("listen-lesson");
    await until("window.fixtureEnded");
    assert.equal(
      await ev('document.querySelector("#feedback").textContent'),
      "Browser playback fixture",
    );
    console.log(
      "Real browser decoded and finished the local WAV fallback after video failure.",
    );
  }
  if (!process.env.COACH_CAMERA_ONLY) {
    const mediaProbe = await ev(`(async()=>{
    const {Feedback}=await import("/static/coach/feedback.mjs");
    const canvas=document.createElement("canvas");canvas.width=320;canvas.height=240;document.body.prepend(canvas);
    const ctx=canvas.getContext("2d"); const stream=canvas.captureStream(15);
    const ac=new AudioContext();await ac.resume();const destination=ac.createMediaStreamDestination();
    const osc=ac.createOscillator(),gain=ac.createGain();gain.gain.value=0;osc.connect(gain).connect(destination);osc.start();
    stream.addTrack(destination.stream.getAudioTracks()[0]);
    const chunks=[];const recorder=new MediaRecorder(stream);recorder.ondataavailable=e=>chunks.push(e.data);
    const stopped=new Promise(resolve=>recorder.onstop=resolve);
    const sleep=ms=>new Promise(r=>setTimeout(r,ms));
    recorder.start();for(let i=0;i<12;i++){ctx.fillStyle=i%2?"#432":"#234";ctx.fillRect(0,0,320,240);await sleep(100);}recorder.stop();await stopped;
    for(const track of stream.getTracks())track.stop();osc.stop();await ac.close();canvas.remove();
    const url=URL.createObjectURL(new Blob(chunks,{type:recorder.mimeType}));
    const panel=document.createElement("div");document.body.append(panel);
    let song;
    const host={Audio:function(){song=new Audio();return song;},performance,clearTimeout:window.clearTimeout.bind(window),requestAnimationFrame:window.requestAnimationFrame.bind(window),cancelAnimationFrame:window.cancelAnimationFrame.bind(window)};
    const music=createWorkoutAudio(workoutTracks,host,false);music.start();await sleep(1150);
    const before=song.volume;
    const f=new Feedback(panel,{Alex:{ready:{audio:"/fixture-lesson.wav",video:url},movement:{audio:"/fixture-lesson.wav"}}});
    f.duck=value=>music.setExternalSpeech(value);
    const minimal=f.event("movement","Alex","Minimal");const off=f.event("ready","Alex","Off",{preview:true});
    f.event("ready","Alex","Guided");const clip=f.media;const ended=new Promise((resolve,reject)=>{clip.addEventListener("ended",resolve,{once:true});clip.addEventListener("error",()=>reject(Error([clip.tagName,clip.error?.message,recorder.mimeType,chunks.map(x=>x.size)])),{once:true});});
    await sleep(700);const during=song.volume;await ended;await sleep(1200);
    const after=song.volume;const result={before,during,after,video:clip.tagName,ended:!f.media,off,minimal};
    music.pause();URL.revokeObjectURL(url);panel.remove();return result;
  })()`);
    assert.equal(mediaProbe.video, "VIDEO");
    assert(mediaProbe.ended);
    assert(
      mediaProbe.during < mediaProbe.before * 0.6 &&
        Math.abs(mediaProbe.before - mediaProbe.after) < 0.02,
      JSON.stringify(mediaProbe),
    );
    assert.equal(mediaProbe.minimal, "Text per voice setting");
    assert.equal(mediaProbe.off, "Text per voice setting");
    console.log(
      "Synthetic talking-clip transport, voice modes and music duck/restore:",
      JSON.stringify(mediaProbe),
    );
  }
  await ev(
    'navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException("denied","NotAllowedError")}',
  );
  await click("camera");
  await until(
    'document.querySelector("#status").textContent.includes("declined")',
  );
  assert(await ev('document.querySelector("#begin").hidden && document.querySelector("#begin").disabled'));
  const installCameraFixture = () => ev(`navigator.mediaDevices.getUserMedia=async constraints=>{
   if(constraints.audio!==false || constraints.video.facingMode?.ideal!=="environment")throw Error("Unexpected camera constraints");
   window.cameraRequests=(window.cameraRequests??0)+1;
   const c=document.createElement("canvas");c.width=640;c.height=480;
   const ctx=c.getContext("2d");const still=document.createElement("canvas");still.width=still.height=480;const bytes=await (await fetch("/static/exercises/004-regular-push-up.gif")).arrayBuffer();
   // Frame 6 shows extended arms. The GIF poster can show the bottom of a push-up.
   const decoder=new ImageDecoder({type:"image/gif",data:bytes});
   const {image}=await decoder.decode({frameIndex:6});
   still.getContext("2d").drawImage(image,0,0,480,480);image.close();decoder.close();
   let x=0;const draw=()=>{ctx.fillStyle="#222";ctx.fillRect(0,0,640,480);ctx.fillStyle="#ddd";ctx.fillRect((++x)%500,100,30,30);if(!window.fixtureBlank)ctx.drawImage(window.fixtureMotion || still,80,0,480,480);};draw();
   clearInterval(window.fixtureTimer);const stream=c.captureStream(0);const track=stream.getVideoTracks()[0];window.fixtureTimer=setInterval(()=>{if(!window.fixtureFreeze){draw();track.requestFrame();}},50);return stream;
 }`);
  await installCameraFixture();
  if (process.env.COACH_MAIN_THREAD) await ev("window.Worker=undefined");
  if (process.env.COACH_CAMERA_ONLY && !process.env.COACH_MAIN_THREAD)
    await ev(`{
    const post=Worker.prototype.postMessage;
    Worker.prototype.postMessage=function(data,...rest){
      if(data.frame && window.fixtureHangWorker){data.frame.close();return;}
      return post.call(this,data,...rest);
    };
  }`);

  await ev('document.querySelector("#device").value="rear"');
  await click("camera");
  await ev(
    'document.querySelector("#inspector").open=true;document.querySelector("#technical-data").open=true',
  );
  await until(
    'JSON.parse(document.querySelector("#metrics").textContent).processed>=4',
    250,
  );
  console.log(
    "Synthetic camera, actual model:",
    await ev(
      'JSON.stringify(JSON.parse(document.querySelector("#metrics").textContent),["backend","initMs","latencyMs","fps","processed","dropped","tracking","degrees","positionReady","trackingReady","sessionState"])',
    ),
  );
  await until(
    'JSON.parse(document.querySelector("#metrics").textContent).positionReady === true',
  );
  const entries = await ev(
    'JSON.parse(document.querySelector("#metrics").textContent).events',
  );
  assert(
    entries.some(
      (entry) => entry.event === "ready" && typeof entry.playback === "string",
    ),
  );

  await until(
    'JSON.parse(document.querySelector("#metrics").textContent).adaptiveReviews >= 1',
    150,
  );
  if (process.env.COACH_CAMERA_ONLY) {
    await ev(
      'document.querySelector("#camera-trace").open=true;window.originalStream=document.querySelector("#video").srcObject',
    );
    const acquired = await ev("window.cameraRequests");
    await ev(
      'document.querySelector("#camera").click();document.querySelector("#camera").click()',
    );
    assert.equal(
      await ev("window.cameraRequests"),
      acquired,
      "Healthy duplicate starts should not acquire a new stream",
    );
    await ev(
      'window.oldEnded=originalStream.getVideoTracks()[0].onended;Object.defineProperty(originalStream,"active",{configurable:true,value:false});originalStream.getVideoTracks()[0].dispatchEvent(new Event("ended"))',
    );
    await until(
      'document.querySelector("#camera-trace-data").textContent.includes("CAM_STREAM_INACTIVE_TRACK_LIVE")',
    );
    assert(
      await ev(
        'document.querySelector("#camera-trace-data").textContent.includes("CAM_ENDED_EVENT_TRACK_LIVE")',
      ),
    );
    assert(
      await ev('document.querySelector("#video").srcObject===originalStream'),
    );
    await ev("delete originalStream.active");
    await ev(
      'window.originalVideo = document.querySelector("#video"); window.originalTrack = originalStream.getVideoTracks()[0]',
    );
    const sameStream =
      'document.querySelector("#video")===originalVideo && originalVideo.srcObject===originalStream && originalStream.getVideoTracks()[0]===originalTrack && originalTrack.readyState==="live"';
    const ready =
      'document.querySelector("#studio").dataset.trackingReady==="true"';
    const countIsZero =
      'document.querySelector("#live-value").textContent==="0"';
    await click("begin");
    await until('document.querySelector("#studio").dataset.phase==="countdown"');
    assert(await ev('document.querySelector("#smart-countdown-value").textContent==="3"'));
    const countdownAt = await ev("performance.now()");
    await until('document.querySelector("#studio").dataset.phase==="active"');
    const activeReady =
      'document.querySelector("#studio").dataset.phase==="active" && document.querySelector("#studio").dataset.trackingReady==="true"';
    await until(activeReady);
    assert((await ev("performance.now()")) - countdownAt >= 2900, "countdown lasts three seconds");
    await ev('document.querySelector("#inspector").open=false');
    const screenshot = async (name) => {
      await fs.mkdir("screenshots", { recursive: true });
      const shot = await send("Page.captureScreenshot", { format: "png" });
      await fs.writeFile(
        "screenshots/v5.1-" + name + ".png",
        Buffer.from(shot.data, "base64"),
      );
    };
    const viewports = [
      [1440, 900],
      [390, 844],
      [844, 390],
      [320, 568],
      [390, 844],
    ];
    for (const [width, height] of viewports) {
      await send("Emulation.setDeviceMetricsOverride", {
        width,
        height,
        deviceScaleFactor: 1,
        mobile: width < 600,
      });
      await ev("window.scrollTo(0, 0)");
      await until(activeReady);
      assert(await ev(sameStream));
      assert(await ev("document.documentElement.scrollWidth <= innerWidth"));
      assert.deepEqual(
        await ev(
          '[...document.querySelectorAll(".controls button:not([hidden])")].map(b=>b.id)',
        ),
        ["pause", "set", "end"],
      );
      if (
        !process.env.COACH_MAIN_THREAD &&
        (width === 1440 || (width === 390 && height === 844))
      ) {
        for (const theme of ["light", "dark"]) {
          await ev(
            "document.documentElement.dataset.theme=" + JSON.stringify(theme),
          );
          await screenshot(theme + "-" + width);
        }
      }
    }
    await click("open-settings");
    assert(await ev('document.querySelector("#coach-settings").open'));
    assert(await ev(sameStream));
    assert(await ev(activeReady));
    const sheet = await ev(`(() => {
      const dialog = document.querySelector("#coach-settings");
      const box = dialog.getBoundingClientRect();
      const video = originalVideo.getBoundingClientRect();
      return {
        viewportShare: box.height / innerHeight,
        previewCovered: Math.max(0, video.bottom - box.top) / video.height,
        overflow: dialog.scrollWidth > dialog.clientWidth,
        canScroll: dialog.scrollHeight > dialog.clientHeight,
      };
    })()`);
    assert(
      sheet.viewportShare <= 0.5 && sheet.previewCovered < 0.2,
      JSON.stringify(sheet),
    );
    assert(!sheet.overflow && sheet.canScroll);
    if (!process.env.COACH_MAIN_THREAD) {
      await screenshot("dark-mobile-settings");
      await ev('document.documentElement.dataset.theme="light"');
      await screenshot("light-mobile-settings");
      await ev('document.documentElement.dataset.theme="dark"');
    }
    await ev('document.querySelector("#coach-settings").scrollTop=400');
    assert(await ev('document.querySelector("#coach-settings").scrollTop>0'));
    assert(await ev(sameStream));
    await click("close-settings");
    assert(await ev('!document.querySelector("#coach-settings").open'));
    await ev(
      'document.querySelector("#inspector").querySelector("summary").click(); window.scrollTo(0, 0)',
    );
    await send("Input.dispatchMouseEvent", {
      type: "mouseWheel",
      x: 30,
      y: 280,
      deltaX: 0,
      deltaY: 430,
    });
    await until("scrollY > 0");
    assert(await ev(sameStream));
    assert(await ev(activeReady));
    assert(await ev(countIsZero));
    await ev(
      'document.querySelector("#inspector").querySelector("summary").click(); window.scrollTo(0, 0)',
    );
    assert(await ev('!document.querySelector("#inspector").open'));
    await ev(
      'document.querySelector("#inspector").open=true; document.querySelector("#video").pause()',
    );
    await until(activeReady);
    await until(
      'document.querySelector("#camera-trace-data").textContent.includes("Live preview playback paused by browser")',
    );
    assert(await ev(sameStream));
    await ev("window.fixtureBlank=true");
    await until(
      'document.querySelector("#vision-state").textContent.includes("Move into view")',
      160,
    );
    assert(await ev(countIsZero));
    assert(await ev('document.querySelector("#camera").hidden'));
    await ev("window.fixtureBlank=false");
    await until(activeReady);
    // The same track survives even when the video signal is interrupted.
    await ev(
      'originalStream.getVideoTracks()[0].dispatchEvent(new Event("mute"))',
    );
    await wait(5800);
    assert(await ev(sameStream));
    assert(await ev(countIsZero));
    await until(
      'document.querySelector("#camera-trace-data").textContent.includes("Track muted")',
    );
    await ev(
      'window.fixtureBlank=false;originalStream.getVideoTracks()[0].dispatchEvent(new Event("unmute"))',
    );
    await until(activeReady);
    for (let i = 0; i < 3; i++) {
      await click("pause");
      await until(ready);
      assert(await ev(sameStream));
      await ev("window.fixtureBlank=true");
      await until(
        'document.querySelector("#vision-state").textContent.includes("Move into view")',
      );
      await ev("window.fixtureBlank=false");
      await until(ready);
      assert(
        await ev('document.querySelector("#studio").dataset.phase==="manual-paused"'),
      );
      await click("begin");
      await until(activeReady);
    }
    await click("pause");
    await until(ready);
    await click("begin");
    await until(activeReady);
    await ev("window.fixtureFreeze=true");
    await until(
      'document.querySelector("#status").textContent.includes("Waiting for video")',
      130,
    );
    assert(await ev(sameStream));
    assert(await ev(countIsZero));
    assert(await ev('document.querySelector("#camera").hidden'));
    await ev("window.fixtureFreeze=false");
    await until(activeReady);
    if (!process.env.COACH_MAIN_THREAD) {
      await ev("window.fixtureHangWorker=true");
      await until(
        'document.querySelector("#vision-backend").textContent==="Main thread"',
        160,
      );
      assert(await ev(sameStream));
      await until(
        'document.querySelector("#camera-trace-data").textContent.includes("Inference result timed out")',
      );
      await ev("window.fixtureHangWorker=false");
      await until(activeReady);
    }
    await ev(
      process.env.COACH_MAIN_THREAD
        ? "originalStream.getVideoTracks()[0].stop()"
        : 'originalStream.getVideoTracks()[0].stop();originalStream.getVideoTracks()[0].dispatchEvent(new Event("ended"))',
    );
    const code = process.env.COACH_MAIN_THREAD
      ? "CAM_TRACK_ENDED_POLL"
      : "CAM_TRACK_ENDED_EVENT";
    await until(
      'document.querySelector("#camera-trace-data").textContent.includes(' +
        JSON.stringify(code) +
        ")",
    );
    await until(
      'document.querySelector("#camera").textContent==="Restart camera" && !document.querySelector("#camera").disabled && !document.querySelector("#video").srcObject',
    );
    assert(await ev('document.querySelector("#begin").hidden && document.querySelector("#begin").disabled'));
    await click("begin");
    assert(await ev('document.querySelector("#studio").dataset.phase!=="active"'));
    await ev('document.querySelector("#device").value="rear"');
    await ev(
      'document.querySelector("#camera").click();document.querySelector("#camera").click()',
    );
    await until('document.querySelector("#video").srcObject && document.querySelector("#video").srcObject!==originalStream');
    await until(ready, 160);
    assert.equal(
      await ev("window.cameraRequests"),
      acquired + 1,
      "Duplicate restart should have one capture request",
    );
    await ev("oldEnded()");
    assert(
      await ev(
        'document.querySelector("#video").srcObject.getVideoTracks()[0].readyState==="live"',
      ),
    );

    assert(
      await ev(
        'document.querySelector("#video").srcObject!==originalStream && originalStream.getVideoTracks()[0].readyState==="ended"',
      ),
    );
    await until(activeReady, 250);
    assert(await ev(countIsZero));
    // Use the GIF’s two held poses. Interpolated artwork can introduce extra
    // angle reversals. Pixels still pass through capture, inference and the UI.
    await click("pause");
    await ev(`(async()=>{
      const bytes = await (await fetch("/static/exercises/004-regular-push-up.gif")).arrayBuffer();
      const decoder = new ImageDecoder({type:"image/gif",data:bytes});
      await decoder.tracks.ready;
      window.motionFrames=[];
      for(const i of [6,0]){
        const {image}=await decoder.decode({frameIndex:i});
        motionFrames.push(await createImageBitmap(image));image.close();
      }
      decoder.close();
      window.fixtureMotion=motionFrames[0];
      document.querySelector("#movement-trace").open=true;
    })()`);
    await wait(1300);
    await until(ready);
    await click("begin");
    await until('!document.querySelector("#pause").disabled');
    await wait(1100);
    for (let cycle = 0; cycle < 2; cycle++) {
      await ev(`(async()=>{for(let i=1;i<=motionFrames.length;i++){
        const index=i%motionFrames.length;
        window.fixtureMotion=motionFrames[index];
        await new Promise(r=>setTimeout(r,1300));
      }})()`);
    }
    await click("export");
    const motionReport = await ev(
      'JSON.parse(document.querySelector("#safe").textContent)',
    );
    console.log(
      "Animated capture:",
      motionReport.backend,
      motionReport.movement.observedCount,
      "observed cycles",
    );
    assert.equal(
      motionReport.movement.observedCount,
      2,
      JSON.stringify(motionReport.movementEvents),
    );
    assert.equal(
      motionReport.movementEvents.filter((e) => e.accepted).length,
      2,
    );
    assert(
      !/landmarks|deviceId|data:image|"points"|coach_context|coordinates/i.test(
        JSON.stringify(motionReport),
      ),
    );
    if (!process.env.COACH_MAIN_THREAD) {
      await ev(`{
        const original = window.createImageBitmap;
        window.createImageBitmap = (...args) => {
          if (args[0] !== document.querySelector("#video")) return original(...args);
          window.createImageBitmap = original;
          return new Promise((_, reject) => { window.rejectRetiredBitmap = reject; });
        };
      }`);
      await until(
        'document.querySelector("#vision-backend").textContent==="Main thread"',
        120,
      );
      const before = await ev(
        'JSON.parse(document.querySelector("#metrics").textContent).processed',
      );
      await ev('window.rejectRetiredBitmap(Error("Retired bitmap"))');
      await until(
        'JSON.parse(document.querySelector("#metrics").textContent).processed > ' +
          (before + 2),
      );
      assert(
        await ev(
          'document.querySelector("#video").srcObject.getVideoTracks()[0].readyState==="live"',
        ),
      );
    }
    const displayed = await ev(
      'JSON.parse(document.querySelector("#movement-data").textContent)',
    );
    assert.equal(displayed.observedCount, 2);
    assert.equal(displayed.manualAdjustment, 0);
    assert.equal(displayed.adjustedCount, 2);
    await ev('window.restarted=document.querySelector("#video").srcObject');
    await click("stop");
    assert(
      await ev(
        '!document.querySelector("#video").srcObject && restarted.getVideoTracks()[0].readyState==="ended"',
      ),
    );
    // Exercise the user-visible fallback on browsers that deny clipboard writes.
    await ev(
      'Object.defineProperty(navigator, "clipboard", {configurable:true,value:{writeText: async()=>{throw Error("denied")}}})',
    );
    await click("copy-diagnostic");
    const copied = await ev("JSON.parse(getSelection().toString())");
    assert.equal(copied.lastRelease.reason, "Explicit Stop Camera");
    assert.equal(copied.lastRelease.track, "live");
    assert.equal(copied.movement.manualAdjustment, 0);
    assert(
      !/landmarks|deviceId|data:image|"points"|coach_context|coordinates/i.test(
        JSON.stringify(copied),
      ),
    );
    await ev(
      "window.fixtureMotion=null; motionFrames.forEach(frame=>frame.close());clearInterval(fixtureTimer)",
    );
    await until(`(async()=>{const headers={"X-LockIn-Coach":document.querySelector('meta[name="coach-context"]').content};
      return (await (await fetch("/api/coach",{headers})).json()).records.some(r=>r.kind==="draft" && r.data.setOpen && r.data.items[0].count===2 && r.data.items[0].adjust===0)})()`);
    await send("Page.reload");
    await until('document.querySelector("#drafts button")!==null');
    await ev('document.querySelector("#drafts button").click()');
    assert(await ev('document.querySelector("#live-value").textContent==="2"'));
    assert(await ev('document.querySelector("#studio").dataset.phase==="manual-paused" && document.querySelector("#set").disabled'));
    assert(await ev('document.querySelector("#begin").hidden && document.querySelector("#begin").disabled'));
    await installCameraFixture();
    if (process.env.COACH_MAIN_THREAD) await ev("window.Worker=undefined");
    await ev('document.querySelector("#device").value="rear"');
    await click("camera");
    await until('document.querySelector("#studio").dataset.positionReady==="true" && !document.querySelector("#begin").disabled', 250);
    await click("begin");
    await until('document.querySelector("#studio").dataset.phase==="active"');
    assert(
      await ev('!document.querySelector("#set").disabled'),
      "An interrupted open set can be ended after camera restart",
    );
    await click("set");
    await click("set");
    await click("end");
    assert(
      await ev(
        'document.querySelector("#summary-text").textContent.includes("2 reps detected, 1 set finished")',
      ),
    );
    await click("save");
    await until(
      savedCheck("rows.some(r=>r.data.items.some(item=>item.count===2 && item.adjust===0 && item.sets===1))"),
    );
    await send("Page.reload");
    await until(
      savedCheck("rows.some(r=>r.data.items.some(item=>item.count===2 && item.adjust===0 && item.sets===1))"),
    );
    // Backgrounding still releases the camera and requires an explicit restart.
    await ev(`navigator.mediaDevices.getUserMedia = async () => {
      const canvas = document.createElement("canvas");
      canvas.width=320; canvas.height=240;
      const ctx=canvas.getContext("2d");
      ctx.fillRect(0,0,320,240);
      const stream=canvas.captureStream(10);
      window.backgroundTrack=stream.getVideoTracks()[0];
      return stream;
    };`);
    await click("camera");
    await until('document.querySelector("#video").srcObject!==null');
    await ev(`Object.defineProperty(document,"hidden",{configurable:true,value:true});
      document.dispatchEvent(new Event("visibilitychange"));
      delete document.hidden;`);
    assert(
      await ev(
        'backgroundTrack.readyState==="ended" && !document.querySelector("#video").srcObject',
      ),
    );
    assert(
      await ev(
        'document.querySelector("#camera").textContent==="Restart camera"',
      ),
    );
    assert.deepEqual(privacy, []);
    await send("Page.navigate", {
      url: new URL("/static/coach/camera-probe.html", page.url).href,
    });
    await until(
      'document.title==="Local camera probe" && document.querySelector("#start").onclick!==null',
    );
    await ev(`navigator.mediaDevices.getUserMedia=async ({video,audio})=>{
      if(audio!==false)throw Error("Probe requested audio");
      const canvas=document.createElement("canvas");canvas.width=320;canvas.height=240;
      const ctx=canvas.getContext("2d");let x=0;
      clearInterval(window.timer);window.timer=setInterval(()=>{ctx.fillStyle=x++%2?"#246":"#649";ctx.fillRect(0,0,320,240);},60);
      return (window.probeStream=canvas.captureStream(15));
    }`);
    for (const layer of ["native", "managed"]) {
      await ev(
        'document.querySelector("#layer").value=' + JSON.stringify(layer),
      );
      await click("start");
      await until('document.querySelector("#preview").currentTime>.4');
      await click("stop");
      assert(
        await ev(
          '!document.querySelector("#preview").srcObject && probeStream.getVideoTracks()[0].readyState==="ended"',
        ),
      );
    }
    await ev("clearInterval(window.timer)");
    ws.close();
    console.log(
      "PASS retained video/stream during scrolling, settings, Inspector and resizing, automatic recovery, manual pause, restart and persistence",
    );
    return;
  }
  await click("export");
  const diagnostics = await ev(
    'JSON.parse(document.querySelector("#safe").textContent)',
  );
  assert(diagnostics.processed > 0);
  assert(
    !("points" in diagnostics) &&
      !("degrees" in diagnostics) &&
      !("deviceId" in diagnostics),
  );
  await ev(
    'document.querySelector("#technical-data").open=false;document.querySelector(".workspace").scrollIntoView()',
  );
  await fs.mkdir("screenshots", { recursive: true });
  const liveShot = await send("Page.captureScreenshot", { format: "png" });
  await fs.writeFile(
    "screenshots/v5-coach-inspector.png",
    Buffer.from(liveShot.data, "base64"),
  );
  await ev(
    'window.testTrack=document.querySelector("#video").srcObject.getVideoTracks()[0]',
  );
  await ev('testTrack.stop();testTrack.dispatchEvent(new Event("ended"))');
  await until(
    'document.querySelector("#status").textContent.includes("disconnected")',
  );
  await ev("clearInterval(fixtureTimer)");
  assert.equal(await ev("testTrack.readyState"), "ended");
  await ev('document.querySelector("#device").value="rear"');
  await click("camera");
  await until(
    'document.querySelector("#vision-angle").textContent.includes("°")',
    250,
  );
  await click("stop");
  await ev("clearInterval(fixtureTimer)");
  assert.equal(await ev("testTrack.readyState"), "ended");
  await click("sample");
  await click("sample-pause");
  assert(await ev('document.querySelector("#begin").disabled'));
  await click("sample-rewind");
  await click("sample-pause");
  await until('document.querySelector("#studio").dataset.positionReady==="true"');
  await ev('document.querySelector("#target-sets").value="1";document.querySelector("#target-repetitions").value="1";document.querySelector("#target-rest").value="0"');
  await click("begin");
  await until('document.querySelector("#studio").dataset.phase==="summary"', 300);
  assert(await ev('document.querySelector("#summary-title").textContent==="Sample practice" && document.querySelector("#summary-text").textContent.includes("Sample data only")'));
  assert(await ev('document.querySelector("#save").disabled'));
  await click("discard");
  await until('document.querySelector("#studio").dataset.phase==="setup"');
  await ev(
    'const mode=document.querySelector("#mode");mode.value="Exercise";mode.dispatchEvent(new Event("change"))',
  );
  await ev(
    'document.querySelector("#sequence-type").value="mixed";document.querySelector("#sequence-type").onchange()',
  );
  await click("add");
  await ev(
    'const m=document.querySelector("#move");m.value="11";m.dispatchEvent(new Event("change"))',
  );
  await click("add");
  await ev(
    'document.querySelector("#sequence li:last-child button").click();document.querySelector("#preset-name").value="Test mix"',
  );
  await click("save-preset");
  await until(
    'document.querySelector("#presets").textContent.includes("Test mix")',
  );
  await ev('document.querySelector("#presets button").click()');
  assert(
    await ev(
      'document.querySelector("#sequence li").textContent.includes("Squat")',
    ),
  );
  assert(await ev('document.querySelector("#begin").hidden && document.querySelector("#begin").disabled'));
  const seedLegacy = (kind, movement) => ev(`(async()=>{
    const headers={"X-LockIn-Coach":document.querySelector('meta[name="coach-context"]').content,"Content-Type":"application/json"};
    const data={sequence:[${movement}],mode:"Exercise",persona:"Alex",index:0,notes:"",
      items:[{count:0,adjust:0,sets:1,ms:1500,observed:0,losses:0,cameraFrames:0,usableFrames:0,setCount:0,setObserved:0}],
      autoProgression:false,targets:{sets:3,repetitions:8,holdSeconds:30,restSeconds:0}};
    if("${kind}"==="draft"){data.resumeAt="paused";data.setOpen=true;}
    return (await fetch("/api/coach",{method:"POST",headers,body:JSON.stringify({op:"put",kind:"${kind}",id:crypto.randomUUID(),revision:0,data})})).status;
  })()`);
  assert.equal(await seedLegacy("draft", 11), 200);
  await send("Page.reload");
  await until('document.querySelector("#drafts button")!==null');
  await ev('document.querySelector("#drafts button").click()');
  assert(await ev('!document.querySelector("#video").srcObject && document.querySelector("#begin").hidden && document.querySelector("#begin").disabled'));
  await click("begin");
  assert(await ev('document.querySelector("#studio").dataset.phase==="manual-paused"'));
  await click("end");
  await ev(
    'document.querySelector("#notes").value="Review after refresh";document.querySelector("#notes").dispatchEvent(new Event("change"))',
  );
  await until(
    `(async()=>{const headers={"X-LockIn-Coach":document.querySelector('meta[name="coach-context"]').content};return (await(await fetch("/api/coach",{headers})).json()).records.some(r=>r.kind==="draft" && r.data.resumeAt==="summary" && r.data.notes==="Review after refresh");})()`,
  );
  await send("Page.reload");
  await until('document.querySelector("#drafts button")!==null');
  await ev('document.querySelector("#drafts button").click()');
  await until('!document.querySelector("#summary").hidden');
  assert.equal(
    await ev('document.querySelector("#notes").value'),
    "Review after refresh",
  );
  assert(await ev('!document.querySelector("#video").srcObject'));
  await click("save");
  await until(savedCheck("rows.some(r=>r.data.items.some(item=>item.sets===1 && item.adjust===0 && item.cameraFrames===0))"));
  assert(await ev('!document.querySelector("#history,#progress,#session-records")'));
  await ev(
    'document.querySelector("#inspector").open=false;window.scrollTo(0,0)',
  );
  for (const width of [320, 390, 768, 1024, 1440, 1920]) {
    await send("Emulation.setDeviceMetricsOverride", {
      width,
      height: 800,
      deviceScaleFactor: 1,
      mobile: false,
    });
    for (const theme of ["light", "dark"]) {
      await ev(
        "document.documentElement.dataset.theme=" + JSON.stringify(theme),
      );
      assert(
        await ev("document.documentElement.scrollWidth<=innerWidth"),
        String(width),
      );
      if (
        (width === 390 && theme === "light") ||
        (width === 1440 && theme === "dark")
      ) {
        const shot = await send("Page.captureScreenshot", { format: "png" });
        await fs.mkdir("screenshots", { recursive: true });
        await fs.writeFile(
          "screenshots/v5-coach-" + width + ".png",
          Buffer.from(shot.data, "base64"),
        );
      }
    }
  }
  const select = async (id, value) =>
    ev(
      "(()=>{const n=document.getElementById(" +
        JSON.stringify(id) +
        ");n.value=" +
        JSON.stringify(value) +
        ';n.dispatchEvent(new Event("change"));})()',
    );
  await select("mode", "Exercise");
  await select("move", "17");
  await ev('document.querySelector("#automatic-progression").checked=false;document.querySelector("#automatic-progression").dispatchEvent(new Event("change"))');
  assert.equal(
    await ev('document.querySelector("#sequence").children.length'),
    0,
  );
  assert(await ev('document.querySelector("#begin").hidden && document.querySelector("#begin").disabled'));
  await click("sample");
  await until('document.querySelector("#studio").dataset.positionReady==="true"');
  await click("begin");
  await until('document.querySelector("#studio").dataset.phase==="active"');
  assert.equal(await ev('document.querySelector("#live-unit").textContent'), "Valid hold time in this set");
  await until('Number(document.querySelector("#live-value").textContent.split(":")[1])>=2');
  await click("set");
  assert(await ev('document.querySelector("#studio").dataset.phase==="resting"'),"Open-ended set completion does not close the whole workout at a target");
  await click("end");
  assert(await ev('document.querySelector("#save").hidden && document.querySelector("#save").disabled'));
  await click("discard");
  await until('document.querySelector("#studio").dataset.phase==="setup"');
  assert.equal(await seedLegacy("session", 17), 200);
  await until(savedCheck("rows.length===2"));
  await ev(`document.querySelector('a[href="/#coach-stats"]').click()`);
  await until('document.querySelector("#coach-panel .stat-card")');
  await click("coach-train");
  await until('document.querySelectorAll("#coach-panel details").length===2');
  assert(await ev('document.querySelector("#coach-panel").textContent.includes("No camera frames assessed")'));
  for (const period of ["1","7","30"]) {
    await ev(`(()=>{const period=document.querySelector(".coach-filters select:last-of-type");period.value="${period}";period.dispatchEvent(new Event("change"))})()`);
  }
  await ev('window.confirm=()=>true;document.querySelector("#coach-panel details button").click()');
  await until('document.querySelectorAll("#coach-panel details").length===1');
  await ev('document.querySelector(".coach-clear").click()');
  await until('document.querySelector("#coach-panel").textContent.includes("Your Train sessions will appear here")');
  await send("Page.navigate", {url:page.url});
  await until('document.querySelector("#presets button")');
  assert(
    await ev(
      'document.querySelector("#presets").textContent.includes("Test mix")',
    ),
  );
  assert.deepEqual(privacy, []);
  ws.close();
  console.log(
    "PASS sample, save, cleanup, privacy and 12 viewport/theme checks",
  );
})().catch((e) => {
  console.error(e);
  process.exit(1);
});

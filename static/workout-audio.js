/* Original local instrumentals. Each entry is [display name, file]. */
const workoutTracks = [
  ["Morning Steps", "/static/music/morning-steps.wav"],
  ["Easy Current", "/static/music/easy-current.wav"],
  ["Night Walk", "/static/music/night-walk.wav"],
];

function createWorkoutAudio(tracks, host = window, deviceStorage = true) {
  const media = new host.Audio();
  const synth = host.speechSynthesis;
  let preferences = {voice:"guided", effects:false, music:true, volume:0.65, shuffle:false, loop:false};
  if (deviceStorage) try { Object.assign(preferences, JSON.parse(host.localStorage.getItem("lockin-audio") || "{}")); } catch {}
  let index = 0, running = false, active = null, sentences = [], watchdog, fade, context;
  let transportPaused = false;
  const voiceSupported = Boolean(synth && host.SpeechSynthesisUtterance);
  let message = "", onChange = () => {}, onSpeech = () => {}, loadGeneration = 0;
  const failed = new Set();
  const idleListeners = new Set();
  media.preload = "none";
  media.volume = 0;
  function notify() { onChange(); }
  function persist() {
    if (deviceStorage) try { host.localStorage.setItem("lockin-audio", JSON.stringify(preferences)); } catch {}
  }
  let externalSpeech = false;
  function volume() {
    host.cancelAnimationFrame(fade);
    const from = media.volume;
    const to = preferences.music ? preferences.volume * (active || externalSpeech ? 0.35 : 1) : 0;
    if (!preferences.music || preferences.volume === 0) { media.volume = 0; return; }
    const start = host.performance.now();
    const duration = to < from ? 300 : 1000;
    function tick(now) {
      const t = Math.min(1, Math.max(0, (now - start) / duration));
      media.volume = from + (to - from) * t;
      if (t < 1) fade = host.requestAnimationFrame(tick);
    }
    fade = host.requestAnimationFrame(tick);
  }
  function resumeMusic() {
    if (!running || transportPaused || !preferences.music || !tracks.length || failed.size === tracks.length) return;
    if (failed.has(index)) { changeTrack(1, preferences.shuffle); return; }
    if (!media.getAttribute("src")) media.src = tracks[index][1];
    if (!media.paused) return;
    const generation = loadGeneration;
    media.play().catch(error => {
      if (generation !== loadGeneration || error.name === "AbortError" || !running) return;
      message = "Music unavailable. Check the track or toggle Music to retry."; notify();
    });
  }
  function changeTrack(direction = 1, random = false) {
    const pool = tracks.map((_, i) => i).filter(i => !failed.has(i));
    if (!pool.length) { media.pause(); message = "No music tracks available."; notify(); return; }
    const alternatives = pool.filter(i => i !== index);
    if (random && alternatives.length) index = alternatives[Math.floor(Math.random() * alternatives.length)];
    else {
      let next = index;
      do { next = (next + direction + tracks.length) % tracks.length; } while (failed.has(next));
      index = next;
    }
    loadGeneration++;
    media.src = tracks[index][1];
    message = ""; resumeMusic(); notify();
  }
  media.onended = () => {
    if (!running || transportPaused || !preferences.music) return;
    if (preferences.loop) { media.currentTime = 0; resumeMusic(); }
    else changeTrack(1, preferences.shuffle);
  };
  media.onerror = () => { failed.add(index); changeTrack(1, preferences.shuffle); };
  function idle() {
    const listeners = [...idleListeners];
    idleListeners.clear();
    for (const fn of listeners) fn();
  }
  function speakNext() {
    if (!sentences.length || !synth || preferences.voice === "off") {
      active = null; volume(); idle(); return;
    }
    const entry = sentences.shift();
    const utterance = new host.SpeechSynthesisUtterance(typeof entry === "string" ? entry : entry.text);
    utterance.instruction = typeof entry === "string" ? null : entry;
    utterance.started = false;
    utterance.onstart = () => {
      if (active !== utterance) return;
      utterance.started = true;
      onSpeech("start", utterance.instruction);
    };
    active = utterance;
    volume();
    function finish(outcome) {
      if (active !== utterance) return;
      host.clearTimeout(watchdog);
      if (utterance.started) onSpeech(outcome, utterance.instruction);
      active = null;
      speakNext();
    }
    utterance.onend = () => finish("end");
    utterance.onerror = () => { if (active === utterance) sentences = []; finish("error"); };
    // A missing browser event must not hold a transition forever.
    watchdog = host.setTimeout(() => {
      if (active !== utterance) return;
      utterance.onend = utterance.onerror = null;
      sentences = [];
      synth.cancel(); finish("error");
    }, Math.min(45000, 6000 + utterance.text.length * 160));
    try { synth.speak(utterance); } catch { utterance.onerror(); }
  }
  function cancel() {
    sentences = [];
    if (active?.started) onSpeech("cancel", active.instruction);
    active = null; host.clearTimeout(watchdog);
    try { synth?.cancel(); } catch {}
    volume(); idle();
  }
  function say(lines) {
    if (!voiceSupported || preferences.voice === "off") return;
    sentences = lines.filter(Boolean);
    if (!active) speakNext();
  }
  function configure(key, value) {
    preferences[key] = value;
    if (key === "voice" && value === "off") cancel();
    if (key === "volume" || key === "music") volume();
    if (key === "music") {
      if (value) { message = ""; if (failed.size === tracks.length && tracks.length) { failed.clear(); media.removeAttribute("src"); } resumeMusic(); }
      else { loadGeneration++; media.pause(); }
    }
    persist(); notify();
  }
  function start() { running = true; volume(); resumeMusic(); }
  function pause() { running = false; loadGeneration++; media.pause(); cancel(); }
  function cue() {
    if (!preferences.effects || !host.AudioContext) return;
    try {
      context ||= new host.AudioContext();
      if (context.state !== "running") { context.resume().catch(() => {}); }
      const tone = context.createOscillator(), gain = context.createGain();
      gain.gain.value = .035; tone.connect(gain).connect(context.destination);
      tone.start(); tone.stop(context.currentTime + .1);
    } catch {}
  }
  return {setExternalSpeech(value) { externalSpeech = Boolean(value); volume(); }, preferences, voiceSupported, configure, changeTrack, start, pause, cue, say, cancel,
    selectTrack(value) { if (!Number.isInteger(value) || value < 0 || value >= tracks.length || value === index) return; index = value; loadGeneration++; media.src = tracks[index][1]; message = ""; resumeMusic(); notify(); },
    get trackIndex() { return index; },
    toggleMusic() { transportPaused = !transportPaused; if (transportPaused) media.pause(); else resumeMusic(); notify(); },
    get musicPaused() { return transportPaused; },
    get musicPlaying() { return !media.paused; },
    endSentence() { sentences = []; },
    afterSentence(fn) { if (active) idleListeners.add(fn); else fn(); },
    get speaking() { return Boolean(active); },
    get currentInstruction() { return active?.started ? active.instruction : null; },
    get title() { return tracks[index]?.[0] || "No tracks"; },
    get status() { return message; }, set onChange(fn) { onChange = fn; }, set onSpeech(fn) { onSpeech = fn; }};
}

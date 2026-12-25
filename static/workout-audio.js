/* Original local instrumentals. Each entry is [display name, file]. */
const workoutTracks = [
  ["Morning Steps", "/static/music/morning-steps.wav"],
  ["Easy Current", "/static/music/easy-current.wav"],
  ["Night Walk", "/static/music/night-walk.wav"],
  ["Cat Walk", "/static/music/mixkit-cat-walk.mp3"],
  ["Can't Get You Off My Mind", "/static/music/mixkit-cant-get-you-off-my-mind.mp3"],
  ["Rising Forest", "/static/music/mixkit-rising-forest.mp3"],
  ["Karma", "/static/music/mixkit-karma.mp3"],
  ["Techno Fest Vibes", "/static/music/mixkit-techno-fest-vibes.mp3"],
  ["Let's Move", "/static/music/mixkit-lets-move.mp3"],
  ["House Fest", "/static/music/mixkit-house-fest.mp3"],
  ["Talent in the Air", "/static/music/mixkit-talent-in-the-air.mp3"],
  ["Golden Storm", "/static/music/mixkit-golden-storm.mp3"],
  ["House Vibez", "/static/music/mixkit-house-vibez.mp3"],
  ["Take This Higher", "/static/music/mixkit-take-this-higher.mp3"],
  ["Infected Mushroom Vibes", "/static/music/mixkit-infected-mushroom-vibes.mp3"],
  ["Dance Zero", "/static/music/mixkit-dance-zero.mp3"],
  ["Positive Energy", "/static/music/mixkit-positive-energy.mp3"],
  ["Beating Break", "/static/music/mixkit-beating-break.mp3"],
  ["Gear", "/static/music/mixkit-gear.mp3"],
  ["Expressive Courage", "/static/music/mixkit-expressive-courage.mp3"],
  ["Winter Breeze", "/static/music/mixkit-winter-breeze.mp3"],
  ["Hiding Under", "/static/music/mixkit-hiding-under.mp3"],
  ["Friday Routine", "/static/music/mixkit-friday-routine.mp3"],
  ["Summer Dream", "/static/music/mixkit-summer-dream.mp3"],
  ["Swish Swed", "/static/music/mixkit-swish-swed.mp3"],
  ["Loner", "/static/music/mixkit-loner.mp3"],
  ["Super Strong", "/static/music/mixkit-super-strong.mp3"],
  ["Techno Fest Feel", "/static/music/mixkit-techno-fest-feel.mp3"],
  ["Minimal Techno 02", "/static/music/mixkit-minimal-techno-02.mp3"],
  ["Savana", "/static/music/mixkit-savana.mp3"],
  ["Techno Fights", "/static/music/mixkit-techno-fights.mp3"],
  ["The Clique", "/static/music/mixkit-the-clique.mp3"],
  ["A Game", "/static/music/mixkit-a-game.mp3"],
];

function createWorkoutAudio(tracks, host = window, deviceStorage = true) {
  const media = new host.Audio();
  const synth = host.speechSynthesis;
  let preferences = {voice:"guided", effects:false, music:true, volume:0.65, shuffle:false, loop:false};
  if (deviceStorage) try { Object.assign(preferences, JSON.parse(host.localStorage.getItem("lockin-audio") || "{}")); } catch {}
  let index = 0, running = false, active = null, sentences = [], watchdog, fade, context;
  let transportPaused = false;
  let shufflePlaylist = [];
  let shufflePosition = 0;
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
    if (random && shufflePlaylist.length) {
      const nextPosition = (shufflePosition + (direction >= 0 ? 1 : -1) + shufflePlaylist.length) % shufflePlaylist.length;
      shufflePosition = nextPosition;
      const nextIndex = shufflePlaylist[nextPosition];
      if (pool.includes(nextIndex)) index = nextIndex;
      else {
        const alternatives = pool.filter(i => i !== index);
        if (alternatives.length) index = alternatives[0];
      }
    } else {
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
    setShufflePlaylist(trackIndices) {
      shufflePlaylist = Array.isArray(trackIndices)
        ? trackIndices.filter(index => Number.isInteger(index) && index >= 0 && index < tracks.length)
        : [];
      shufflePosition = shufflePlaylist.includes(index) ? shufflePlaylist.indexOf(index) : 0;
    },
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

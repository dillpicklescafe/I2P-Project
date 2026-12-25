export const characters = {
  Alex: [
    "The Classic Coach",
    "Tracking is ready.",
    "Rest for a moment.",
  ],
  Blaze: [
    "The Strict Coach",
    "Camera ready. Your call.",
    "Time to rest.",
  ],
  Luna: [
    "The Patient Coach",
    "Tracking is ready. Take your time.",
    "Rest for a moment.",
  ],
  Ziggy: [
    "The Chaotic Coach",
    "Plot twist: tracking is ready.",
    "Intermission! Take a break.",
  ],
  Nova: [
    "The Scientist",
    "The tracking signal is stable.",
    "Rest timer started.",
  ],
  Mochi: [
    "The Sleepy Coach",
    "Camera ready. No rush.",
    "A break sounds good. Take your time.",
  ],
};
export const textCoaches = ["Alex", "Blaze", "Luna"];
export const coachVoiceNames = {
  Alex: "Browser default voice",
  Luna: "Distinct English female voice",
  Blaze: "Distinct English male voice",
};

function synthesisVoices() {
  if (!globalThis.speechSynthesis?.getVoices) return [];
  try {
    return globalThis.speechSynthesis.getVoices().filter((voice) =>
      String(voice.lang || "").toLowerCase().startsWith("en"),
    );
  } catch {
    return [];
  }
}

function femaleVoiceName(name) {
  return /\b(zira|jenny|aria|samantha|victoria|susan|linda|hedda|sabina|google uk english female|female|woman)\b/i.test(name);
}

function maleVoiceName(name) {
  return /\b(david|mark|guy|george|ryan|daniel|christopher|google uk english male|male|man)\b/i.test(name);
}

export function resolveCoachVoice(persona) {
  const voices = synthesisVoices();
  const alexDefault = voices.find((item) => item.default) ?? null;
  if (persona === "Alex") {
    return {
      voice: alexDefault,
      identifier: alexDefault?.voiceURI || alexDefault?.name || "Browser default",
      verified: true,
    };
  }
  if (persona === "Luna") {
    const voice = voices.find((item) =>
      femaleVoiceName(item.name),
    );
    if (voice) {
      return {
        voice,
        identifier: voice.voiceURI || voice.name,
        verified: true,
      };
    }
  }
  if (persona === "Blaze") {
    const alexIdentifier = alexDefault?.voiceURI || alexDefault?.name;
    const candidates = voices.filter((item) =>
      maleVoiceName(item.name) &&
      (item.voiceURI || item.name) !== alexIdentifier &&
      item !== alexDefault
    );
    const preferred = candidates.sort((left, right) => {
      const rank = (item) =>
        /\bmark\b/i.test(item.name) ? 0 :
        /\b(guy|george|ryan|daniel|christopher)\b/i.test(item.name) ? 1 :
        /\bdavid\b/i.test(item.name) ? 2 : 3;
      return rank(left) - rank(right);
    })[0];
    const voice = preferred;
    if (voice) {
      return {
        voice,
        identifier: voice.voiceURI || voice.name,
        verified: true,
      };
    }
  }
  return { voice: null, identifier: null, verified: false };
}
export function recordedCoaches(assets) {
  return Object.keys(characters).filter((name) => {
    const clip = assets[name]?.ready;
    return (clip?.variants ?? [clip]).some((variant) =>
      Boolean(variant?.audio),
    );
  });
}
export const catalog = {
  welcome: "Welcome to LockIn Coach.",
  selection: "Movement selected.",
  learn: "Review the demonstration.",
  setup: "Set up your camera.",
  ready: "Tracking is ready.",
  armed: "Get into position when you’re ready.",
  countdown: "Get ready. Starting now.",
  start: "Starting now.",
  denied: "Camera unavailable.",
  frame: "Move into view.",
  visibility: "Adjust the framing.",
  ambiguous: "Multiple people in view.",
  lost: "Tracking paused.",
  recovered: "Tracking recovered.",
  calibrate: "Recheck camera framing.",
  calibrated: "Calibration complete.",
  movement: "Rep counted.",
  autoPause: "Practice paused. Return to the exercise to resume.",
  autoResume: "Practice resumed.",
  inactivity: "Are you finished? Return to the exercise to resume or end practice.",
  uncertain: "Unable to evaluate this movement.",
  set: "Set complete.",
  pause: "Practice paused.",
  rest: "Take a break.",
  restEnding: "Rest ends soon.",
  restDone: "Rest is over. Get into position.",
  resume: "Practice resumed.",
  transition: "Movement changed.",
  end: "Practice ended.",
  complete: "Workout complete. Excellent work.",
  saved: "Practice saved.",
};
export class Feedback {
  constructor(display, assets = {}) {
    this.display = display;
    this.assets = assets;
    this.recent = new Map();
    this.nextVariant = new Map();
    this.generation = 0;
    this.volume = 0.8;
    this.duck = () => {};
    this.speech = null;
    this.voiceGeneration = 0;
    if (globalThis.speechSynthesis?.addEventListener) {
      globalThis.speechSynthesis.addEventListener("voiceschanged", () => {
        this.voiceGeneration++;
      });
    } else if (globalThis.speechSynthesis) {
      globalThis.speechSynthesis.onvoiceschanged = () => {
        this.voiceGeneration++;
      };
    }
  }
  cancel() {
    this.duck(false);
    this.generation++;
    if (this.speech && globalThis.speechSynthesis) {
      try { globalThis.speechSynthesis.cancel(); } catch {}
    }
    this.speech = null;
    if (this.media) {
      this.media.pause();
      this.media.removeAttribute("src");
      this.media.load();
      this.media.remove();
      this.media = null;
    }
    this.priority = 0;
  }
  speakFallback(line, priority, generation) {
    if (!globalThis.speechSynthesis || !globalThis.SpeechSynthesisUtterance)
      return false;
    try {
      const utterance = new globalThis.SpeechSynthesisUtterance(line);
      const persona = this.pendingPersona;
      if (persona && persona !== "Alex") {
        const resolved = resolveCoachVoice(persona);
        if (!resolved.verified) {
          this.priority = 0;
          return false;
        }
        utterance.voice = resolved.voice;
        this.voiceIdentifier = resolved.identifier;
      } else if (persona === "Alex") {
        this.voiceIdentifier = "Browser default";
      }
      utterance.rate = 1;
      this.speech = utterance;
      this.priority = priority;
      const startedAt = performance.now();
      const release = () => {
        if (generation !== this.generation || this.speech !== utterance) return;
        this.duck(false);
        this.speech = null;
        this.priority = 0;
      };
      utterance.onstart = () => {
        if (generation !== this.generation || this.speech !== utterance) return;
        if (performance.now() - startedAt > 5000) return this.cancel();
        this.duck(true);
      };
      utterance.onend = release;
      utterance.onerror = release;
      globalThis.speechSynthesis.speak(utterance);
      return true;
    } catch {
      this.speech = null;
      this.priority = 0;
      return false;
    }
  }
  event(id, persona, mode, { preview = false, audioOnly = false } = {}) {
    this.pendingPersona = persona;
    const entry = this.assets[persona]?.[id];
    const key = persona + "/" + id;
    const variants = entry?.variants?.length ? entry.variants : [entry];
    const index = (this.nextVariant.get(key) ?? 0) % variants.length;
    let asset = variants[index];
    let line =
      asset?.caption ||
      (id === "ready" && characters[persona]?.[1]) ||
      (id === "rest" && characters[persona]?.[2]) ||
      catalog[id];
    if (preview && id === "ready") {
      line = "Welcome to LockIn Coach. Keep your movements steady and focus on good form.";
      asset = null;
    }
    if (!line) return "Unknown event";
    const now = performance.now(),
      priority = ["lost", "ambiguous", "end", "complete", "pause", "rest", "autoPause", "inactivity", "set"].includes(id)
        ? 3
        : id === "movement"
          ? 1
          : 2;
    if (!preview && now - (this.recent.get(id) ?? -Infinity) < 2000)
      return "Repeat suppressed";
    if (!preview) this.recent.set(id, now);
    if ((this.media || this.speech) && this.priority > priority)
      return "Higher priority clip playing";
    this.cancel();
    this.nextVariant.set(key, index + 1);
    this.display.textContent = line;
    const gen = this.generation;
    if (mode === "Off" || (mode === "Minimal" && priority === 1))
      return "Text per voice setting";
    if (!asset) {
      return this.speakFallback(line, priority, gen)
        ? "Speech fallback requested"
        : "Text only: clip unavailable";
    }
    this.priority = priority;
    const play = (video) => {
      if (gen !== this.generation) return;
      const media = document.createElement(video ? "video" : "audio");
      this.media = media;
      media.volume = this.volume;
      media.playsInline = true;
      media.onplaying = () => {
        if (gen !== this.generation) return;
        if (performance.now() - now > 5000) {
          this.cancel();
          return;
        }
        this.duck(true);
      };
      media.onended = () => {
        if (gen === this.generation && this.media === media) this.cancel();
      };
      const failed = () => {
        if (gen !== this.generation || this.media !== media) return;
        this.duck(false);
        media.onerror = null;
        media.pause();
        media.remove();
        this.media = null;
        if (video && asset.audio) play(false);
        else if (!this.speakFallback(line, priority, gen)) this.priority = 0;
      };
      media.onerror = failed;
      if (video) this.display.append(media);
      media.src = video ? asset.video : asset.audio;
      media.play().catch(failed);
    };
    if (!asset.audio && !asset.video) return "Text only";
    play(
      Boolean(
        asset.video &&
          !audioOnly &&
          !matchMedia("(prefers-reduced-motion: reduce)").matches,
      ),
    );
    return "Playback requested";
  }
}

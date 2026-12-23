export const characters = {
  Alex: [
    "The Classic Coach",
    "Tracking is ready.",
    "You can resume when ready.",
  ],
  Blaze: [
    "The Strict Coach",
    "Camera ready. Your call.",
    "Break time. Resume on your terms.",
  ],
  Luna: [
    "The Patient Coach",
    "Your landmarks are visible. Take your time.",
    "Rest as long as you like.",
  ],
  Ziggy: [
    "The Chaotic Coach",
    "Plot twist: tracking is ready.",
    "Intermission! Resume when you like.",
  ],
  Nova: [
    "The Scientist",
    "The tracking signal is stable.",
    "Observation paused. Resume when ready.",
  ],
  Mochi: [
    "The Sleepy Coach",
    "Camera ready. No rush.",
    "A break sounds good. Take your time.",
  ],
};
export const textCoaches = ["Alex", "Blaze", "Luna"];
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
  armed: "Practice is armed. Move into position when you are ready.",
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
  movement: "Movement detected.",
  autoPause: "Practice paused after exercise activity stopped. Move when you are ready.",
  autoResume: "Movement detected. Practice resumed.",
  inactivity: "Continue your practice, or end the session.",
  uncertain: "Unable to evaluate this movement.",
  set: "Set ended.",
  pause: "Practice paused.",
  rest: "Rest as long as you like.",
  restEnding: "Rest ends in five seconds.",
  restDone: "Rest is complete. Get ready for your next set.",
  resume: "Practice resumed.",
  transition: "Movement changed.",
  end: "Session ended.",
  complete: "Workout complete. Excellent work.",
  saved: "Session saved.",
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
    const entry = this.assets[persona]?.[id];
    const key = persona + "/" + id;
    const variants = entry?.variants?.length ? entry.variants : [entry];
    const index = (this.nextVariant.get(key) ?? 0) % variants.length;
    const asset = variants[index];
    const line =
      asset?.caption ||
      (id === "ready" && characters[persona]?.[1]) ||
      (id === "rest" && characters[persona]?.[2]) ||
      catalog[id];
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

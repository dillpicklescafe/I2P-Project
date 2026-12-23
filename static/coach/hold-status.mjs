import { COACH_CONFIG } from "./coach-config.mjs";

/** Presentation debounce only. It never changes valid hold-time accounting. */
export class DebouncedHoldStatus {
  constructor(delayMs = COACH_CONFIG.plankStatusDebounceMs) {
    this.delayMs = delayMs;
    this.reset();
  }

  reset() {
    this.displayed = false;
    this.candidate = null;
    this.candidateSince = null;
  }

  update(valid, now) {
    if (typeof valid !== "boolean" || !Number.isFinite(now)) return this.displayed;
    if (valid === this.displayed) {
      this.candidate = null;
      this.candidateSince = null;
      return this.displayed;
    }
    if (this.candidate !== valid) {
      this.candidate = valid;
      this.candidateSince = now;
      return this.displayed;
    }
    if (now - this.candidateSince >= this.delayMs) {
      this.displayed = valid;
      this.candidate = null;
      this.candidateSince = null;
    }
    return this.displayed;
  }
}

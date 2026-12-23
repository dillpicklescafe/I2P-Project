import { COACH_CONFIG } from "./coach-config.mjs";

/** Tracks exercise-specific activity only; camera and pose quality are inputs. */
export class ActivityMonitor {
  constructor(config = COACH_CONFIG) {
    this.config = config;
    this.reset();
  }

  reset() {
    this.lastMeaningfulAt = null;
    this.paused = false;
    this.confirmed = false;
    this.lastTimestamp = null;
  }

  start(now) {
    if (!Number.isFinite(now)) return false;
    this.lastMeaningfulAt = now;
    this.paused = false;
    this.confirmed = false;
    this.lastTimestamp = now;
    return true;
  }

  observe(now, observation = {}) {
    if (!Number.isFinite(now) || (this.lastTimestamp !== null && now < this.lastTimestamp))
      return { type: "ignored", reason: "INVALID_OR_STALE_TIME" };
    this.lastTimestamp = now;
    if (observation.eligible === false || observation.manualPaused || observation.resting)
      return { type: "ignored", reason: "SESSION_NOT_MONITORING" };
    if (observation.trackingValid === false)
      return { type: "tracking-lost", reason: "TRACKING_UNAVAILABLE" };

    const meaningful = observation.kind === "hold"
      ? observation.holdValid === true
      : observation.meaningfulMovement === true;
    if (meaningful) {
      this.lastMeaningfulAt = now;
      const resumed = this.paused;
      this.paused = false;
      this.confirmed = false;
      return { type: resumed ? "auto-resume" : "activity", reason: observation.kind === "hold" ? "VALID_HOLD" : "EXERCISE_PROGRESS" };
    }
    if (this.lastMeaningfulAt === null) this.start(now);
    const idle = Math.max(0, now - this.lastMeaningfulAt);
    if (idle >= this.config.longInactivityMs && !this.confirmed) {
      this.confirmed = true;
      this.paused = true;
      return { type: "inactivity-confirmation", elapsedMs: idle, reason: "LONG_EXERCISE_INACTIVITY" };
    }
    if (idle >= this.config.dynamicInactivityMs && !this.paused) {
      this.paused = true;
      return { type: "auto-pause", elapsedMs: idle, reason: "NO_MEANINGFUL_EXERCISE_ACTIVITY" };
    }
    return { type: "waiting", elapsedMs: idle };
  }
}

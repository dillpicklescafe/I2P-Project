const allowed = {
  setup: ["waiting", "countdown", "active", "manual-paused", "summary"],
  waiting: ["countdown", "tracking-lost", "subject-confirmation", "manual-paused", "resting", "summary"],
  countdown: ["waiting", "active", "tracking-lost", "subject-confirmation", "manual-paused", "summary"],
  active: ["waiting", "auto-paused", "tracking-lost", "subject-confirmation", "manual-paused", "resting", "summary"],
  "auto-paused": ["active", "tracking-lost", "subject-confirmation", "manual-paused", "resting", "inactivity-confirmation", "summary"],
  "tracking-lost": ["waiting", "countdown", "active", "auto-paused", "subject-confirmation", "manual-paused", "summary"],
  "subject-confirmation": ["waiting", "manual-paused", "summary"],
  "manual-paused": ["waiting", "active", "resting", "summary"],
  resting: ["waiting", "active", "manual-paused", "summary"],
  "inactivity-confirmation": ["waiting", "active", "manual-paused", "summary"],
  paused: ["active", "resting", "summary"], // Legacy draft state.
  summary: [],
};
export function canTransition(current, next) {
  return allowed[current]?.includes(next) ?? false;
}

/** Small deterministic lifecycle guard shared by the UI and state tests. */
export class SessionMachine {
  constructor() {
    this.reset();
  }

  reset() {
    this.state = "setup";
    this.revision = 0;
    this.reason = "INITIALIZED";
    this.countdownUntil = null;
  }

  transition(next, reason = "USER_ACTION") {
    if (!canTransition(this.state, next))
      return { accepted: false, state: this.state, reason: "INVALID_TRANSITION" };
    const previous = this.state;
    this.state = next;
    this.reason = reason;
    this.revision++;
    if (next !== "countdown") this.countdownUntil = null;
    return { accepted: true, previous, state: next, reason, revision: this.revision };
  }

  begin() {
    return this.transition("waiting", "PRACTICE_ARMED");
  }

  startCountdown(now, durationMs = 3000) {
    if (this.state !== "countdown" || !Number.isFinite(now) || !Number.isFinite(durationMs) || durationMs <= 0)
      return { accepted: false, reason: "COUNTDOWN_NOT_ARMED" };
    this.countdownUntil = now + durationMs;
    return { accepted: true, deadline: this.countdownUntil };
  }

  countdownStatus(now, { positionReady = false, manual = false } = {}) {
    if (this.state !== "countdown" || this.countdownUntil === null || !Number.isFinite(now))
      return { type: "inactive" };
    if (!positionReady && !manual) {
      this.countdownUntil = null;
      return { type: "cancelled", reason: "START_POSITION_LOST" };
    }
    const remaining = this.countdownUntil - now;
    if (remaining <= 0) {
      this.countdownUntil = null;
      return { type: "complete" };
    }
    return { type: "countdown", remainingMs: remaining };
  }

  end() {
    return this.transition("summary", "PRACTICE_ENDED");
  }
}
export function reorder(values, from, to) {
  if (
    !Number.isInteger(from) ||
    !Number.isInteger(to) ||
    from < 0 ||
    from >= values.length ||
    to < 0 ||
    to >= values.length
  )
    return values;
  const copy = [...values];
  copy.splice(to, 0, ...copy.splice(from, 1));
  return copy;
}

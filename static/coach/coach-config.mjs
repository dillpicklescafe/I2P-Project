// Engineering defaults from the V5.2 brief. These values are not claims of
// medical validity or real-user calibration.
export const COACH_CONFIG = Object.freeze({
  minimumVisibility: 0.65,
  trackingStableMs: 550,
  startingPositionStableMs: 1000,
  countdownMs: 3000,
  dynamicInactivityMs: 5000,
  longInactivityMs: 60000,
  trackingContinuityMs: 650,
  plankStatusDebounceMs: 1000,
  minimumCycleMs: 300,
  maximumObservedFrameMs: 150,
  movementSmoothingMs: 120,
});

export const STATUS = Object.freeze({
  setup: "CAMERA PREPARATION",
  waiting: "FIND YOUR POSITION",
  countdown: "GET READY",
  active: "LIVE",
  "auto-paused": "AUTO PAUSED",
  "tracking-lost": "TRACKING LOST",
  "subject-confirmation": "CONFIRM SUBJECT",
  "manual-paused": "MANUALLY PAUSED",
  resting: "RESTING",
  "inactivity-confirmation": "CONTINUE PRACTICE?",
  summary: "SESSION SUMMARY",
});

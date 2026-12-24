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
  setup: "Camera setup",
  waiting: "Waiting for position",
  countdown: "Get ready",
  active: "Live",
  "auto-paused": "Auto pause",
  "tracking-lost": "Tracking paused",
  "subject-confirmation": "Check camera view",
  "manual-paused": "Paused",
  resting: "Rest",
  "inactivity-confirmation": "Practice paused",
  summary: "Practice summary",
});

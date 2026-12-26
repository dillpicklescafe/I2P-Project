
// Timing is in milliseconds. Geometry limits are tuned against deterministic
// projected poses and can be adjusted after physical camera validation.
export const COACH_CONFIG = Object.freeze({
  minimumVisibility: 0.53,
  trackingStableMs: 350,
  startingPositionStableMs: 650,
  secondaryVisibility: 0.80,
  primaryContinuity: 0.32,
  duplicateSeparation: 0.15,
  interferenceSeparation: 0.60,
  secondarySizeRatio: 0.55,
  secondaryConfirmMs: 750,
  secondaryReleaseMs: 350,
  countdownMs: 3000,
  dynamicInactivityMs: 5000,
  longInactivityMs: 60000,
  trackingContinuityMs: 650,
  trackingGapMs: 450,
  plankStatusDebounceMs: 350,
  holdConfirmMs: 650,
  holdRecheckGraceMs: 450,
  // Camera adaptive cadence is up to 350 ms, plus delivery/frame jitter.
  // Never credit an interval longer than the tracking continuity gap.
  maximumHoldFrameMs: 450,
  formFeedbackMs: 350,
  minimumCycleMs: 300,
  maximumObservedFrameMs: 250,
  movementSmoothingMs: 85,
});

// Movement distances are fractions of projected body length. Angles are degrees.
export const FORM = Object.freeze({
  squat: Object.freeze({ topKnee: 151, topHip: 120, descentAngle: 10, descentTravel: 0.022,
    depthAngle: 25, depthTravel: 0.052, returnAngle: 15, returnTravel: 0.04 }),
  pushup: Object.freeze({ topElbow: 150, topLine: 138, descentAngle: 11, descentTravel: 0.022,
    depthAngle: 30, depthTravel: 0.05, bottomLine: 117, returnAngle: 16, returnTravel: 0.04 }),
  plank: Object.freeze({ highArm: 148, minSpan: 0.63, maxInclination: 0.44, minChest: 0.085,
    minSupport: 0.073, minKnee: 0.022, minKneeAngle: 146, hipTolerance: 0.048,
    minHip: 0.05, minAlignment: 149, maxStack: 0.18, minForearmAngle: 60, maxForearmSlope: 0.065 }),
});

export const STATUS = Object.freeze({
  setup: "Camera setup",
  waiting: "Waiting for position",
  countdown: "Get ready",
  active: "Live",
  "auto-paused": "Auto pause",
  "tracking-lost": "Recovering tracking",
  "subject-confirmation": "Check camera view",
  "manual-paused": "Paused",
  resting: "Rest",
  "inactivity-confirmation": "Practice paused",
  summary: "Practice summary",
});

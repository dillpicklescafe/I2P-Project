import { visible } from "./geometry.mjs";
import { COACH_CONFIG } from "./coach-config.mjs";
import pushup from "./movements/pushup.mjs";
import squat from "./movements/squat.mjs";
import plank from "./movements/plank.mjs";

export const movements = Object.freeze({ 4: pushup, 11: squat, 17: plank });

function confidence(pose, ids, minimum) {
  return Math.min(...ids.map((id) => visible(pose[id], minimum) ? pose[id].visibility : 0));
}

function smoothMetrics(previous, current, dt, tau) {
  if (!previous) return { ...current };
  const alpha = 1 - Math.exp(-Math.max(0, dt) / tau);
  return Object.fromEntries(Object.entries(current).map(([key, value]) => [
    key,
    Number.isFinite(value) && Number.isFinite(previous[key])
      ? previous[key] + alpha * (value - previous[key])
      : value,
  ]));
}

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

export class Analyzer {
  constructor(id, config = COACH_CONFIG) {
    if (!movements[id]) throw new RangeError("Unsupported Coach movement");
    this.configValues = config;
    this.movementConfig = movements[id];
    this.reset();
  }

  get config() { return this.movementConfig; }

  reset() {
    this.lastFrame = null;
    this.lastGoodAt = null;
    this.trackingSince = null;
    this.positionSince = null;
    this.lastSubject = null;
    this.missingSince = null;
    this.side = null;
    this.metrics = null;
    this.baseline = null;
    this.calibrationAnchor = null;
    this.cycleStage = "top";
    this.cycleStartedAt = null;
    this.bottomReached = false;
    this.lastProgress = null;
    this.lastHoldValid = false;
    this.lastHoldAt = null;
    this.phase = "Calibrating";
  }

  resetCycle() {
    this.baseline = null;
    this.cycleStage = "top";
    this.cycleStartedAt = null;
    this.bottomReached = false;
    this.lastProgress = null;
    this.lastHoldValid = false;
    this.lastHoldAt = null;
  }

  beginActive() {
    // Preview motion is not credited. Preserve the stable starting baseline.
    if (this.metrics && this.positionSince !== null) {
      this.baseline = { ...this.metrics };
      this.calibrationAnchor = { ...this.metrics };
      this.cycleStage = "top";
      this.cycleStartedAt = null;
      this.bottomReached = false;
      this.lastProgress = null;
    } else {
      this.resetCycle();
    }
  }

  frame(poses, time, w, h, active = true) {
    const previousState = this.phase;
    const report = {
      previousState, ready: false, trackingValid: false, positionReady: false,
      startPosition: false, holdValid: false, meaningfulActivity: false,
      angle: null, event: false, observedMs: 0, measurementAvailable: false,
      confidenceGate: "not evaluated", side: null,
      poseCount: Array.isArray(poses) ? poses.length : null,
    };
    if (!Number.isFinite(time) || (this.lastFrame !== null && time <= this.lastFrame))
      return { ...report, state: previousState, reason: "STALE_FRAME", stale: true };
    this.lastFrame = time;

    const reject = (state, reason, confirmSubject = false) => {
      this.trackingSince = null;
      this.positionSince = null;
      this.lastGoodAt = null;
      this.metrics = null;
      this.resetCycle();
      this.phase = state;
      return { ...report, state, reason, confirmSubject };
    };
    if (!Array.isArray(poses) || poses.length === 0) {
      this.missingSince ??= this.lastSubject?.time ?? time;
      const lostLongEnough = Boolean(this.lastSubject && time - this.missingSince > this.config.trackingContinuityMs);
      return reject("Move into view", "NO_POSE", lostLongEnough);
    }
    if (poses.length > 1) return reject("Multiple people in view", "AMBIGUOUS_SUBJECT", true);
    if (!Array.isArray(poses[0])) return reject("Measurement unavailable", "INVALID_POSE");

    const pose = poses[0];
    const sides = ["left", "right"];
    const sideConfidence = Object.fromEntries(sides.map((side) => [
      side, confidence(pose, this.config.required(side, pose), this.configValues.minimumVisibility),
    ]));
    let side = this.side && sideConfidence[this.side] >= this.configValues.minimumVisibility
      ? this.side
      : sideConfidence.left >= sideConfidence.right ? "left" : "right";
    const conf = sideConfidence[side];
    report.side = side;
    report.confidence = conf;
    report.confidenceGate = conf >= this.configValues.minimumVisibility ? "passed" : "failed";
    if (report.confidenceGate === "failed") {
      const ids = this.config.required(side, pose);
      const missing = ids.some((id) => !pose[id] || ![pose[id].x, pose[id].y, pose[id].visibility].every(Number.isFinite));
      const outside = ids.some((id) => pose[id] && [pose[id].x, pose[id].y].some((v) => v < 0 || v > 1));
      return reject("Adjust framing", missing ? "JOINT_UNAVAILABLE" : outside ? "JOINT_OUT_OF_FRAME" : "LOW_JOINT_CONFIDENCE");
    }

    if (this.side && side !== this.side) {
      this.side = side;
      this.lastSubject = null;
      this.missingSince = null;
      return reject("Recheck camera framing", "SIDE_CHANGED_RECALIBRATION");
    }
    this.side = side;
    const raw = this.config.measure(pose, w, h, side);
    report.measurementAvailable = raw !== null;
    if (!raw || Object.values(raw).some((value) => !Number.isFinite(value)))
      return reject("Measurement unavailable", "INVALID_GEOMETRY");

    const bodyPoint = pose[this.config.id === 11 ? (side === "left" ? 23 : 24) : (side === "left" ? 23 : 24)];
    const priorSubject = this.lastSubject;
    const jumped = priorSubject && Math.hypot(bodyPoint.x - priorSubject.x, bodyPoint.y - priorSubject.y) > 0.28;
    const longAbsence = this.missingSince !== null && priorSubject && time - this.missingSince > this.configValues.trackingContinuityMs;
    this.lastSubject = { x: bodyPoint.x, y: bodyPoint.y, side, time };
    this.missingSince = null;
    if (jumped || longAbsence)
      return reject("Recheck camera framing", jumped ? "SUBJECT_POSITION_JUMP" : "SUBJECT_REACQUIRED", true);

    const dt = this.lastGoodAt === null ? 0 : time - this.lastGoodAt;
    const priorMetrics = this.metrics;
    this.metrics = smoothMetrics(priorMetrics, raw, dt, this.configValues.movementSmoothingMs);
    this.lastGoodAt = time;
    this.trackingSince ??= time;
    const ready = time - this.trackingSince >= this.configValues.trackingStableMs;
    const startPosition = this.config.startPosition(this.metrics);
    if (startPosition) this.positionSince ??= time;
    else this.positionSince = null;
    const positionReady = ready && startPosition && this.positionSince !== null
      && time - this.positionSince >= this.configValues.startingPositionStableMs;
    if (positionReady && !this.baseline) {
      this.baseline = { ...this.metrics };
      this.calibrationAnchor = { ...this.metrics };
    }

    let event = false;
    let cycleComplete = false;
    let meaningfulActivity = false;
    let state = ready ? "Get into your starting position" : "Calibrating tracking";
    // Hold time is stricter than the smoothed display state: every credited
    // interval must have a currently valid alignment observation.
    const holdValid = !this.config.cycles && ready && this.config.holdValid(raw);
    if (this.config.cycles && this.baseline && ready) {
      const progress = this.config.progress(this.baseline, this.metrics);
      if (this.cycleStage === "top") {
        const nearBaseline = Math.abs(this.metrics.primary - this.baseline.primary) <= 10
          && Math.abs(this.metrics.position - this.baseline.position) <= 0.025;
        if (this.config.startPosition(this.metrics) && nearBaseline) {
          const anchor = this.calibrationAnchor ?? this.baseline;
          this.baseline = {
            primary: clamp(this.baseline.primary + (this.metrics.primary - this.baseline.primary) * 0.02, anchor.primary - 8, anchor.primary + 8),
            secondary: clamp(this.baseline.secondary + (this.metrics.secondary - this.baseline.secondary) * 0.02, anchor.secondary - 12, anchor.secondary + 12),
            position: clamp(this.baseline.position + (this.metrics.position - this.baseline.position) * 0.02, anchor.position - 0.025, anchor.position + 0.025),
            scale: clamp(this.baseline.scale + (this.metrics.scale - this.baseline.scale) * 0.02, anchor.scale * 0.85, anchor.scale * 1.15),
          };
          state = "Starting position stable";
        } else if (this.config.startsDescent(this.baseline, this.metrics)) {
          this.cycleStage = "descending";
          this.cycleStartedAt = time;
          this.lastProgress = progress;
          this.bottomReached = false;
          meaningfulActivity = true;
          state = "Descending";
        }
      } else if (this.cycleStage === "descending") {
        state = "Descending";
        const delta = Math.abs(progress.angle - this.lastProgress.angle);
        const movement = Math.abs(progress.displacement - this.lastProgress.displacement);
        if (delta >= 6 || movement >= 0.02) {
          meaningfulActivity = true;
          this.lastProgress = progress;
        }
        if (this.config.reachesBottom(this.baseline, this.metrics)) {
          this.cycleStage = "bottom";
          this.bottomReached = true;
          this.lastProgress = progress;
          meaningfulActivity = true;
          state = "Bottom reached";
        } else if (this.config.returnsTop(this.baseline, this.metrics)) {
          this.cycleStage = "top";
          this.cycleStartedAt = null;
          this.lastProgress = null;
          state = "Starting position stable";
        }
      } else if (this.cycleStage === "bottom") {
        state = "Bottom reached";
        if (this.lastProgress.angle - progress.angle >= 8) {
          this.cycleStage = "ascending";
          this.lastProgress = progress;
          meaningfulActivity = true;
          state = "Ascending";
        }
      } else if (this.cycleStage === "ascending") {
        state = "Ascending";
        if (Math.abs(progress.angle - this.lastProgress.angle) >= 6) {
          this.lastProgress = progress;
          meaningfulActivity = true;
        }
        if (this.config.returnsTop(this.baseline, this.metrics)) {
          cycleComplete = time - this.cycleStartedAt >= this.configValues.minimumCycleMs;
          event = active && cycleComplete;
          this.cycleStage = "top";
          this.cycleStartedAt = null;
          this.lastProgress = null;
          if (event && this.calibrationAnchor) {
            this.baseline = {
              primary: clamp(this.metrics.primary, this.calibrationAnchor.primary - 8, this.calibrationAnchor.primary + 8),
              secondary: clamp(this.metrics.secondary, this.calibrationAnchor.secondary - 12, this.calibrationAnchor.secondary + 12),
              position: clamp(this.metrics.position, this.calibrationAnchor.position - 0.025, this.calibrationAnchor.position + 0.025),
              scale: clamp(this.metrics.scale, this.calibrationAnchor.scale * 0.85, this.calibrationAnchor.scale * 1.15),
            };
          }
          meaningfulActivity = true;
          state = event ? "Valid cycle observed" : "Starting position stable";
        }
      }
    } else if (holdValid) {
      state = "Valid hold position";
    } else if (ready && this.config.cycles && this.cycleStage === "top") {
      state = "Starting position stable";
    } else if (ready && !this.config.cycles) {
      state = "Adjust plank position";
    }

    const timeValid = this.config.cycles ? ready : holdValid;
    const observedMs = active && timeValid && dt > 0
      ? clamp(dt, 0, this.configValues.maximumObservedFrameMs)
      : 0;
    this.lastHoldValid = holdValid;
    this.lastHoldAt = holdValid ? time : null;
    this.phase = state;
    return {
      ...report,
      ready,
      trackingValid: true,
      positionReady,
      startPosition,
      holdValid,
      meaningfulActivity,
      state,
      reason: holdValid ? "VALID_HOLD_POSITION" : event ? "VALID_MOVEMENT_CYCLE" : meaningfulActivity ? "EXERCISE_PHASE_PROGRESS" : "NO_VALID_EXERCISE_PROGRESS",
      angle: this.metrics.primary,
      metrics: { ...this.metrics },
      event,
      cycleComplete,
      observedMs,
    };
  }
}

function point(x, y, w, h) {
  return { x: x / w, y: y / h, visibility: 0.96 };
}

/** Local synthetic observation used only by Sample mode and deterministic tests. */
export function sample(id, t, w = 640, h = 480) {
  if (!movements[id]) return [];
  if (id === 17 && t % 10000 > 8700) return [];
  const pose = [];
  // Sample mode gives the same preparation + countdown window as a real
  // session, so its first synthetic cycle cannot race the starting prompt.
  const cycleTime = Math.max(0, t - 4500);
  const cycle = ((cycleTime % 3200) / 3200) * Math.PI * 2;
  const depth = id === 17 || t < 4500 ? 0 : (1 - Math.cos(cycle)) / 2;
  if (id === 11) {
    for (const side of ["left", "right"]) {
      const isLeft = side === "left", shift = isLeft ? -8 : 8;
      const ids = isLeft ? [11, 23, 25, 27] : [12, 24, 26, 28];
      const [s, hp, kn, an] = ids;
      const sy = h * (0.26 + depth * 0.015), hy = h * (0.47 + depth * 0.055), ky = h * 0.68;
      const bend = depth * 0.9, len = h * 0.17;
      pose[s] = point(w * 0.5 + shift - depth * 12, sy, w, h);
      pose[hp] = point(w * 0.5 + shift, hy, w, h);
      pose[kn] = point(w * 0.5 + shift + depth * 14, ky, w, h);
      pose[an] = point(w * 0.5 + shift + Math.sin(bend) * len, ky + Math.cos(bend) * len, w, h);
    }
  } else if (id === 4) {
    const shoulderY = h * (0.48 + depth * 0.14), elbowY = h * (0.48 + depth * 0.01), wristY = h * 0.48;
    for (const side of ["left", "right"]) {
      const d = side === "left" ? -1 : 1;
      const [s, e, wr, hp, kn, an] = side === "left" ? [11, 13, 15, 23, 25, 27] : [12, 14, 16, 24, 26, 28];
      pose[s] = point(w * 0.31, shoulderY, w, h);
      pose[e] = point(w * 0.39, elbowY, w, h);
      pose[wr] = point(w * 0.47, wristY, w, h);
      pose[hp] = point(w * 0.62, h * (0.49 + depth * 0.025), w, h);
      pose[kn] = point(w * 0.78, h * 0.5, w, h);
      pose[an] = point(w * 0.9, h * 0.5, w, h);
      pose[s].x += d * 0.002;
    }
  } else {
    const ids = [[11, 13, 15, 23, 27], [12, 14, 16, 24, 28]];
    for (const [s, e, wr, hp, an] of ids) {
      pose[s] = point(w * 0.3, h * 0.48, w, h);
      pose[e] = point(w * 0.34, h * 0.5, w, h);
      pose[wr] = point(w * 0.38, h * 0.52, w, h);
      pose[hp] = point(w * 0.58, h * 0.49, w, h);
      pose[an] = point(w * 0.88, h * 0.5, w, h);
    }
  }
  return [pose];
}

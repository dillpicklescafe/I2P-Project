import { PersonTracker } from "./tracking.mjs";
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
    this.tracker = new PersonTracker(this.configValues);
    this.sidePositionOffset = null;
    this.referenceSide = null;
    this.previousFrameRejected = false;
    this.holdSince = null;
    this.holdConfirmed = false;
    this.holdInvalidSince = null;
    this.side = null;
    this.metrics = null;
    this.baseline = null;
    this.calibrationAnchor = null;
    this.cycleStage = "top";
    this.cycleStartedAt = null;
    this.lastProgress = null;
    this.lastHoldValid = false;
    this.phase = "Calibrating";
  }

  resetCycle() {
    this.baseline = null;
    this.cycleStage = "top";
    this.cycleStartedAt = null;
    this.lastProgress = null;
    this.lastHoldValid = false;
  }

  beginActive() {
    this.lastHoldValid = false;
    // Preview motion is not credited. Preserve the stable starting baseline.
    if (this.metrics && this.positionSince !== null) {
      this.baseline = { ...this.metrics };
      this.calibrationAnchor = { ...this.metrics };
      this.cycleStage = "top";
      this.cycleStartedAt = null;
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

    const config = this.configValues;
    const gap = this.lastGoodAt === null ? Infinity : time - this.lastGoodAt;
    const interrupted = gap > config.trackingGapMs;
    const clearHold = () => {
      this.holdSince = null;
      this.holdConfirmed = false;
      this.holdInvalidSince = null;
      this.lastHoldValid = false;
    };
    const interruptHold = () => {
      this.lastHoldValid = false;
      this.holdInvalidSince ??= time;
      if (!this.holdConfirmed || time - this.holdInvalidSince >= config.holdRecheckGraceMs) clearHold();
    };
    const clearContinuity = () => {
      clearHold();
      this.trackingSince = null;
      this.positionSince = null;
      this.lastGoodAt = null;
      this.metrics = null;
      this.side = null;
      this.sidePositionOffset = null;
      this.referenceSide = null;
      this.resetCycle();
    };
    const reject = (state, reason, confirmSubject = false) => {
      this.previousFrameRejected = true;
      interruptHold();
      if (interrupted || confirmSubject) clearContinuity();
      this.phase = state;
      return { ...report, state, reason, confirmSubject,
        transientLoss: !interrupted && !confirmSubject && this.trackingSince !== null };
    };

    const sideScores = pose => ["left", "right"].map(side => ({
      side, score: confidence(pose, this.config.required(side, pose), config.minimumVisibility),
    }));
    const tracked = this.tracker.update(poses, time, w, h,
      pose => sideScores(pose).some(({ score }) => score >= config.minimumVisibility));
    report.primaryConfidence = tracked.primaryConfidence;
    report.secondaryConfidence = tracked.secondaryConfidence;
    if (tracked.interference) return reject("Multiple people in view", "AMBIGUOUS_SUBJECT", true);
    const pose = tracked.pose;
    if (!pose) {
      report.confidenceGate = poses?.length ? "failed" : "not evaluated";
      return reject(poses?.length ? "Adjust framing" : "Move into view",
        poses?.length ? "JOINT_UNAVAILABLE" : "NO_POSE");
    }
    if (interrupted || tracked.reacquired) {
      clearContinuity();
    }

    const measured = sideScores(pose).map(({ side, score }) => ({
      side, score, raw: score >= config.minimumVisibility ? this.config.measure(pose, w, h, side) : null,
    })).filter(({ raw }) => raw && Object.values(raw).every(Number.isFinite));
    const selected = measured.find(({ side }) => side === this.side) ??
      measured.sort((a, b) => b.score - a.score)[0];
    if (!selected) {
      report.confidenceGate = "failed";
      return reject("Adjust framing", "JOINT_UNAVAILABLE");
    }
    const { side, score } = selected;
    const switched = this.side !== null && side !== this.side;
    const dt = this.lastGoodAt === null ? 0 : time - this.lastGoodAt;
    const skippedFrame = this.previousFrameRejected;
    this.previousFrameRejected = false;
    const raw = { ...selected.raw };
    // Keep both sides in the same position coordinate when they overlap.
    // Without an overlap, use the fresh metrics and skip phase advancement
    // on the switch frame so a viewpoint jump cannot finish a rep.
    if (this.config.cycles) {
      const left = measured.find(candidate => candidate.side === "left");
      const right = measured.find(candidate => candidate.side === "right");
      if (left && right) this.sidePositionOffset = right.raw.position - left.raw.position;
      this.referenceSide ??= side;
      if (this.sidePositionOffset !== null && side !== this.referenceSide)
        raw.position += side === "left" ? this.sidePositionOffset : -this.sidePositionOffset;
    }
    this.side = side;
    Object.assign(report, { pose, side, confidence: score, confidenceGate: "passed", measurementAvailable: true });
    this.metrics = smoothMetrics(switched || skippedFrame ? null : this.metrics, raw, dt, config.movementSmoothingMs);
    this.lastGoodAt = time;
    this.trackingSince ??= time;
    const ready = time - this.trackingSince >= this.configValues.trackingStableMs;
    const startPosition = this.config.startPosition(this.config.cycles ? this.metrics : raw);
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
    const correction = this.config.correction?.(this.config.cycles ? this.metrics : raw) ?? null;
    // A brief bad observation must not restart a confirmed hold, but no
    // rejected frame or interval adjoining it is ever credited.
    let holdValid = false;
    if (!this.config.cycles) {
      if (this.holdInvalidSince !== null && time - this.holdInvalidSince >= config.holdRecheckGraceMs)
        clearHold();
      const holdPosition = startPosition ||
        (this.holdConfirmed && this.config.holdValid(raw, { continuing: true }));
      if (holdPosition) {
        this.holdInvalidSince = null;
        this.holdSince ??= time;
        this.holdConfirmed ||= ready && time - this.holdSince >= config.holdConfirmMs;
        holdValid = ready && this.holdConfirmed;
      } else {
        interruptHold();
      }
    }
    if (this.config.cycles && this.baseline && ready && !switched && !skippedFrame) {
      const progress = this.config.progress(this.baseline, this.metrics);
      if (this.cycleStage === "top") {
        const nearBaseline = Math.abs(progress.angle) <= 10 && Math.abs(progress.displacement) <= 0.035;
        if (this.config.startPosition(this.metrics) && nearBaseline) {
          const anchor = this.calibrationAnchor ?? this.baseline;
          this.baseline = {
            primary: clamp(this.baseline.primary + (this.metrics.primary - this.baseline.primary) * 0.02, anchor.primary - 8, anchor.primary + 8),
            secondary: clamp(this.baseline.secondary + (this.metrics.secondary - this.baseline.secondary) * 0.02, anchor.secondary - 12, anchor.secondary + 12),
            position: clamp(this.baseline.position + (this.metrics.position - this.baseline.position) * 0.02, anchor.position - anchor.scale * 0.035, anchor.position + anchor.scale * 0.035),
            scale: clamp(this.baseline.scale + (this.metrics.scale - this.baseline.scale) * 0.02, anchor.scale * 0.85, anchor.scale * 1.15),
          };
          state = "Starting position stable";
        } else if (this.config.startsDescent(this.baseline, this.metrics)) {
          this.cycleStage = "descending";
          this.cycleStartedAt = time;
          this.lastProgress = progress;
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
        if (this.config.reachesBottom(this.baseline, this.metrics) && this.config.reachesBottom(this.baseline, raw)) {
          this.cycleStage = "bottom";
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
        if (this.config.returnsTop(this.baseline, this.metrics) && this.config.returnsTop(this.baseline, raw)) {
          cycleComplete = time - this.cycleStartedAt >= this.configValues.minimumCycleMs;
          event = active && cycleComplete;
          this.cycleStage = "top";
          this.cycleStartedAt = null;
          this.lastProgress = null;
          if (event && this.calibrationAnchor) {
            this.baseline = {
              primary: clamp(this.metrics.primary, this.calibrationAnchor.primary - 8, this.calibrationAnchor.primary + 8),
              secondary: clamp(this.metrics.secondary, this.calibrationAnchor.secondary - 12, this.calibrationAnchor.secondary + 12),
              position: clamp(this.metrics.position, this.calibrationAnchor.position - this.calibrationAnchor.scale * 0.035, this.calibrationAnchor.position + this.calibrationAnchor.scale * 0.035),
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

    const timeValid = this.config.cycles ? ready : holdValid && this.lastHoldValid;
    const observedMs = active && timeValid && !skippedFrame && !switched &&
      dt <= (this.config.cycles ? config.maximumObservedFrameMs
        : Math.min(config.maximumHoldFrameMs, config.trackingGapMs)) ? dt : 0;
    this.lastHoldValid = holdValid;
    this.phase = state;
    return {
      ...report,
      ready,
      trackingValid: true,
      positionReady,
      startPosition,
      correction,
      holdValid,
      rawHoldValid: this.config.cycles ? null : startPosition,
      holdConfirmed: this.holdConfirmed,
      frameGapMs: dt,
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
    const ids = [[11, 13, 15, 23, 25, 27], [12, 14, 16, 24, 26, 28]];
    for (const [s, e, wr, hp, kn, an] of ids) {
      pose[s] = point(w * 0.28, h * 0.48, w, h);
      pose[e] = point(w * 0.28, h * 0.63, w, h);
      pose[wr] = point(w * 0.18, h * 0.63, w, h);
      pose[hp] = point(w * 0.55, h * 0.53, w, h);
      pose[kn] = point(w * 0.70, h * 0.56, w, h);
      pose[an] = point(w * 0.86, h * 0.59, w, h);
    }
  }
  return [pose];
}

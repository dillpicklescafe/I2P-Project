import { angle, visible } from "./geometry.mjs";
import pushup from "./movements/pushup.mjs";
import squat from "./movements/squat.mjs";
import plank from "./movements/plank.mjs";
export const movements = { 4: pushup, 11: squat, 17: plank };
const continuityMs = 650;
const calibrationMs = 550;
const excursionDegrees = 18;

export class Analyzer {
  constructor(id) {
    this.config = movements[id];
    this.reset();
  }
  reset() {
    this.lastFrame = null;
    this.lastSubject = null;
    this.missingSince = null;
    this.resetCycle();
  }
  resetCycle() {
    this.last = null;
    this.side = null;
    this.smooth = this.stableSince = this.minimum = this.maximum = null;
    this.outbound = 0;
    this.phase = "Calibrating";
  }
  beginActive() {
    if (this.phase !== "Ready") {
      this.reset();
      return;
    }
    // Keep the established subject and readiness. The first active frame
    // supplies a fresh baseline; preview movement and time are never counted.
    this.smooth = this.minimum = this.maximum = null;
    this.outbound = 0;
  }
  frame(poses, time, w, h, active = true) {
    const previousState = this.phase;
    const report = {
      previousState,
      ready: false,
      angle: null,
      event: false,
      observedMs: 0,
      measurementAvailable: false,
      confidenceGate: "not evaluated",
      side: null,
      poseCount: Array.isArray(poses) ? poses.length : null,
    };
    const reject = (state, reason, confirmSubject = false) => {
      this.resetCycle();
      return { ...report, state, reason, confirmSubject };
    };
    if (
      !Number.isFinite(time) ||
      (this.lastFrame !== null && time <= this.lastFrame)
    )
      return {
        ...report,
        state: previousState,
        reason: "STALE_FRAME",
        stale: true,
      };
    this.lastFrame = time;
    if (!poses?.length) {
      this.missingSince ??= this.lastSubject?.time ?? time;
      return reject(
        "Move into view",
        "NO_POSE",
        Boolean(this.lastSubject && time - this.missingSince > continuityMs),
      );
    }
    if (poses.length > 1)
      return reject("Multiple people in view", "AMBIGUOUS_SUBJECT", true);
    if (!Array.isArray(poses[0]))
      return reject("Measurement unavailable", "INVALID_POSE");
    const pose = poses[0];
    const conf = (ids) =>
      Math.min(...ids.map((i) => (visible(pose[i]) ? pose[i].visibility : 0)));
    const { left, right } = this.config;
    const side =
      this.side && conf(this.side) >= 0.65
        ? this.side
        : conf(left) >= conf(right)
          ? left
          : right;
    const pts = side.map((i) => pose[i]);
    const raw = angle(...pts, w, h);
    report.side = side === left ? "left" : "right";
    report.measurementAvailable = raw !== null;
    report.confidence = conf(side);
    report.confidenceGate = report.confidence < 0.65 ? "failed" : "passed";
    if (report.confidenceGate === "failed") {
      const missing = pts.some(
        (p) => !p || ![p.x, p.y, p.visibility].every(Number.isFinite),
      );
      const outside = pts.some(
        (p) => p && [p.x, p.y].some((v) => v < 0 || v > 1),
      );
      return reject(
        "Adjust framing",
        missing
          ? "JOINT_UNAVAILABLE"
          : outside
            ? "JOINT_OUT_OF_FRAME"
            : "LOW_JOINT_CONFIDENCE",
      );
    }
    if (raw === null)
      return reject("Measurement unavailable", "INVALID_GEOMETRY");
    const center = pts[1];
    const subject = this.lastSubject;
    const changedSubject =
      subject?.side === side &&
      Math.hypot(center.x - subject.x, center.y - subject.y) > 0.22;
    const longAbsence =
      this.missingSince !== null &&
      subject &&
      time - this.missingSince > continuityMs;
    this.lastSubject = { x: center.x, y: center.y, side, time };
    this.missingSince = null;
    if (changedSubject || longAbsence)
      return reject(
        "Recheck camera framing",
        changedSubject ? "SUBJECT_POSITION_JUMP" : "SUBJECT_REACQUIRED",
        true,
      );
    let calibrationReason = "CALIBRATING";
    if (this.last !== null && time - this.last > continuityMs) {
      this.resetCycle();
      calibrationReason = "FRAME_GAP_RECALIBRATION";
    } else if (this.side && side !== this.side) {
      this.resetCycle();
      calibrationReason = "SIDE_CHANGED_RECALIBRATION";
    }
    const dt = this.smooth === null ? 0 : time - this.last;
    const previous = this.smooth;
    this.side = side;
    this.last = time;
    this.smooth =
      previous === null
        ? raw
        : previous + (1 - Math.exp(-dt / 110)) * (raw - previous);
    this.stableSince ??= time;
    const ready = time - this.stableSince >= calibrationMs;
    let event = false;
    let reason = calibrationReason;
    if (!ready || !active) {
      this.phase = ready ? "Ready" : "Calibrating";
      if (ready) reason = "PRACTICE_INACTIVE";
      this.maximum = this.minimum = this.smooth;
    } else if (!this.config.cycles) {
      this.phase = "Observing hold";
      reason = "HOLD_TIME_ONLY";
    } else if (this.phase !== "Returning") {
      this.phase = "Observing";
      this.maximum = Math.max(this.maximum ?? this.smooth, this.smooth);
      reason = "AWAITING_EXCURSION";
      this.minimum = Math.min(this.minimum ?? this.smooth, this.smooth);
      // The first observed leg may be flexion or extension. Keep that
      // direction for subsequent cycles to avoid counting each half twice.
      if (!this.outbound) {
        if (this.maximum - this.smooth >= excursionDegrees) this.outbound = -1;
        else if (this.smooth - this.minimum >= excursionDegrees)
          this.outbound = 1;
      }
      const excursion =
        this.outbound < 0
          ? this.maximum - this.smooth
          : this.smooth - this.minimum;
      if (this.outbound && excursion >= excursionDegrees) {
        this.phase = "Returning";
        this.minimum = this.maximum = this.smooth;
        reason = "EXCURSION_DETECTED";
      }
    } else {
      this.minimum = Math.min(this.minimum, this.smooth);
      this.maximum = Math.max(this.maximum, this.smooth);
      reason = "AWAITING_RETURN";
      const reversal =
        this.outbound < 0
          ? this.smooth - this.minimum
          : this.maximum - this.smooth;
      if (reversal >= excursionDegrees) {
        this.phase = "Observing";
        this.maximum = this.minimum = this.smooth;
        event = true;
        reason = "CYCLE_OBSERVED";
      }
    }
    return {
      ...report,
      ready,
      state: this.phase,
      reason,
      angle: this.smooth,
      points: pts,
      change: previous === null ? null : Math.abs(this.smooth - previous),
      event,
      observedMs: ready && active && previousState !== "Calibrating" ? dt : 0,
    };
  }
}
export function sample(id, t) {
  if (t % 10000 > 8700) return [];
  const pose = [],
    indices = movements[id].left;
  const wave = id == 17 ? 0 : (1 - Math.cos(t / 520)) * 0.56;
  const points = [
    { x: 0.32, y: 0.32 },
    { x: 0.5, y: 0.5 },
    {
      x: 0.5 + 0.23 * Math.cos(0.65 - wave),
      y: 0.5 + 0.23 * Math.sin(0.65 - wave),
    },
    { x: 0.35, y: 0.7 },
  ];
  indices.forEach((i, k) => (pose[i] = { ...points[k], visibility: 0.96 }));
  return [pose];
}

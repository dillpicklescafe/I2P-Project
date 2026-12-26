
import { angle, distance, visible } from "../geometry.mjs";
import { FORM } from "../coach-config.mjs";

const joints = { left: [11, 13, 15, 23, 25, 27, 31], right: [12, 14, 16, 24, 26, 28, 32] };

export default {
  name: "Plank",
  id: 17,
  left: [11, 23, 27],
  right: [12, 24, 28],
  required: side => joints[side].slice(0, 6),
  measure(pose, w, h, side) {
    const [sh, el, wr, hp, kn, an, toe] = joints[side].map(id => pose[id]);
    const length = distance(sh, an, w, h);
    const line = angle(sh, hp, an, w, h);
    const arm = angle(sh, el, wr, w, h);
    if (!length || line === null || arm === null) return null;
    const forearm = arm < FORM.plank.highArm;
    const support = forearm ? el : wr;
    const foot = visible(toe, 0.55) && toe.y >= an.y && distance(toe, an, w, h) < length * 0.18 ? toe : an;
    const span = (foot.x - support.x) * w;
    const vertical = (a, b) => (a.y - b.y) * h / length;
    const height = p => Math.abs(span) < length * 0.25 ? 0 :
      vertical(support, p) + vertical(foot, support) * (p.x - support.x) * w / span;
    return {
      primary: line, secondary: arm, position: vertical(an, sh),
      scale: length / Math.min(w, h),
      sideView: Math.abs(span) / length, chestHeight: height(sh),
      hipHeight: height(hp), kneeHeight: height(kn),
      hipDeviation: vertical(sh, hp) + vertical(an, sh) * (hp.x - sh.x) * w /
        (Math.sign(an.x - sh.x || 1) * Math.max(Math.abs((an.x - sh.x) * w), length * 0.25)),
      forearmLevel: Math.abs(vertical(wr, el)),
      stack: Math.abs(sh.x - support.x) * w / length,
      supportDrop: vertical(support, sh),
      kneeAngle: angle(hp, kn, an, w, h) ?? 0,
    };
  },
  startPosition(m) { return this.holdValid(m); },
  holdValid(m, options) { return this.correction(m, options) === null; },
  correction(m, { continuing = false } = {}) {
    const p = FORM.plank;
    if (m.sideView < p.minSpan || Math.abs(m.position) > p.maxInclination)
      return "Move your camera to a side view.";
    if (m.chestHeight < p.minChest || m.supportDrop < p.minSupport)
      return "Lift your chest off the floor.";
    if (m.kneeHeight < p.minKnee || m.kneeAngle < p.minKneeAngle)
      return "Keep your knees off the floor.";
    // Hysteresis for modest natural movement AFTER a strict valid start.
    // The floor, chest, knee and view checks above are never relaxed.
    const hipTolerance = p.hipTolerance + (continuing ? 0.010 : 0);
    const alignment = p.minAlignment - (continuing ? 4 : 0);
    if (m.hipDeviation > hipTolerance) return "Lower your hips.";
    if (m.hipDeviation < -hipTolerance || m.hipHeight < p.minHip || m.primary < alignment)
      return "Lift your hips slightly.";
    if (m.stack > p.maxStack || (m.secondary < p.highArm &&
      (m.secondary < p.minForearmAngle || m.forearmLevel > p.maxForearmSlope)))
      return "Place your elbows or wrists beneath your shoulders.";
    return null;
  },
  measureLabel: "Body alignment and support",
  cycles: false,
};

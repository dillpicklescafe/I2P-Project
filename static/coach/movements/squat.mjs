import { angle, distance } from "../geometry.mjs";
import { FORM } from "../coach-config.mjs";

const limits = FORM.squat;
const shoulder = { left: 11, right: 12 };
const hip = { left: 23, right: 24 };
const knee = { left: 25, right: 26 };
const ankle = { left: 27, right: 28 };

export default {
  name: "Squat",
  id: 11,
  left: [23, 25, 27],
  right: [24, 26, 28],
  required: (side) => [shoulder[side], hip[side], knee[side], ankle[side]],
  measure(pose, w, h, side) {
    const s = pose[shoulder[side]], hp = pose[hip[side]],
      kn = pose[knee[side]], an = pose[ankle[side]];
    const scalePixels = distance(s, an, w, h);
    const scale = scalePixels ? scalePixels / Math.min(w, h) : null;
    const kneeAngle = angle(hp, kn, an, w, h);
    const hipAngle = angle(s, hp, kn, w, h);
    if (!scale || scale < 0.16 || kneeAngle === null || hipAngle === null) return null;

    return { primary: kneeAngle, secondary: hipAngle, position: hp.y * h / Math.min(w, h), scale,
      torsoLean: Math.abs(s.x - hp.x) * w / Math.max(Math.abs(s.y - hp.y) * h, 1) };
  },
  startPosition: m => m.primary >= limits.topKnee && m.secondary >= limits.topHip,
  reachesBottom(base, m) {
    const { angle, displacement } = this.progress(base, m);
    return displacement >= limits.depthTravel && (angle >= limits.depthAngle ||
      (angle >= 16 && base.secondary - m.secondary >= 32 && displacement >= 0.10));
  },
  returnsTop(base, m) {
    return m.primary >= Math.max(limits.topKnee - 4, base.primary - limits.returnAngle)
      && Math.abs(this.progress(base, m).displacement) <= limits.returnTravel;
  },
  correction: m => m.torsoLean > 1.05 ? "Keep your chest up." : null,
  startsDescent(base, m) {
    const { angle, displacement } = this.progress(base, m);
    return angle >= limits.descentAngle && displacement >= limits.descentTravel;
  },
  progress(base, m) {
    return { angle: base.primary - m.primary, displacement: (m.position - base.position) / base.scale };
  },
  measureLabel: "Knee and hip angles",
  cycles: true,
};

import { angle, distance } from "../geometry.mjs";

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
    return { primary: kneeAngle, secondary: hipAngle,
      // Normalized image displacement is paired with knee flexion. Dividing
      // by a changing torso/limb scale hid squat depth in side-view poses.
      position: hp.y, scale };
  },
  startPosition: (m) => m.primary >= 155 && m.secondary >= 125,
  startsDescent(base, m) {
    return base.primary - m.primary >= 12 && m.position - base.position >= 0.015;
  },
  reachesBottom(base, m) {
    const kneeExcursion = Math.min(46, Math.max(25, base.primary * 0.15));
    return base.primary - m.primary >= kneeExcursion && m.position - base.position >= 0.04;
  },
  returnsTop(base, m) {
    return m.primary >= Math.max(160, base.primary - 10)
      && Math.abs(m.position - base.position) <= 0.01;
  },
  progress(base, m) {
    return { angle: base.primary - m.primary, displacement: m.position - base.position };
  },
  measureLabel: "Knee and hip angles",
  cycles: true,
};

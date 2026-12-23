import { angle, distance, visible } from "../geometry.mjs";

const shoulder = { left: 11, right: 12 };
const elbow = { left: 13, right: 14 };
const wrist = { left: 15, right: 16 };
const hip = { left: 23, right: 24 };
const knee = { left: 25, right: 26 };
const ankle = { left: 27, right: 28 };

export default {
  name: "Push-up",
  id: 4,
  left: [11, 13, 15],
  right: [12, 14, 16],
  required(side, pose) {
    const distal = visible(pose[ankle[side]]) ? ankle[side] : knee[side];
    return [shoulder[side], elbow[side], wrist[side], hip[side], distal];
  },
  measure(pose, w, h, side) {
    const sh = pose[shoulder[side]], el = pose[elbow[side]],
      wr = pose[wrist[side]], hp = pose[hip[side]];
    const distal = visible(pose[ankle[side]]) ? pose[ankle[side]] : pose[knee[side]];
    const arm = angle(sh, el, wr, w, h);
    const line = angle(sh, hp, distal, w, h);
    const scalePixels = distance(sh, distal, w, h);
    const scale = scalePixels ? scalePixels / Math.min(w, h) : null;
    if (arm === null || line === null || !scale || scale < 0.16) return null;
    return { primary: arm, secondary: line, position: sh.y, scale };
  },
  startPosition: (m) => m.primary >= 145 && m.secondary >= 145,
  startsDescent(base, m) {
    return base.primary - m.primary >= 12 && m.position - base.position >= 0.015;
  },
  reachesBottom(base, m) {
    const elbowExcursion = Math.min(48, Math.max(30, base.primary * 0.2));
    return base.primary - m.primary >= elbowExcursion && m.position - base.position >= 0.035
      && m.secondary >= 135;
  },
  returnsTop(base, m) {
    return m.primary >= Math.max(150, base.primary - 12)
      && Math.abs(m.position - base.position) <= 0.01
      && m.secondary >= 140;
  },
  progress(base, m) {
    return { angle: base.primary - m.primary, displacement: m.position - base.position };
  },
  measureLabel: "Elbow and body-line angles",
  cycles: true,
};

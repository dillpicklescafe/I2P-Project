import { angle, distance, visible } from "../geometry.mjs";

const shoulder = { left: 11, right: 12 };
const elbow = { left: 13, right: 14 };
const wrist = { left: 15, right: 16 };
const hip = { left: 23, right: 24 };
const knee = { left: 25, right: 26 };
const ankle = { left: 27, right: 28 };

export default {
  name: "Plank",
  id: 17,
  left: [11, 23, 27],
  right: [12, 24, 28],
  required(side, pose) {
    const distal = visible(pose[ankle[side]]) ? ankle[side] : knee[side];
    const support = visible(pose[wrist[side]]) ? wrist[side] : elbow[side];
    return [shoulder[side], hip[side], distal, elbow[side], support];
  },
  measure(pose, w, h, side) {
    const sh = pose[shoulder[side]], hp = pose[hip[side]];
    const distal = visible(pose[ankle[side]]) ? pose[ankle[side]] : pose[knee[side]];
    const armAngle = visible(pose[wrist[side]])
      ? angle(sh, pose[elbow[side]], pose[wrist[side]], w, h)
      : null;
    const line = angle(sh, hp, distal, w, h);
    const scalePixels = distance(sh, distal, w, h);
    const scale = scalePixels ? scalePixels / Math.min(w, h) : null;
    if (line === null || !scale || scale < 0.16) return null;
    return { primary: line, secondary: armAngle ?? 90,
      position: Math.abs(sh.y - distal.y) * h / scalePixels, scale };
  },
  startPosition(m) { return this.holdValid(m); },
  holdValid(m) {
    return m.primary >= 148 && m.position <= 0.42 && m.secondary >= 35 && m.secondary <= 180;
  },
  startsDescent: () => false,
  reachesBottom: () => false,
  returnsTop: () => false,
  progress: () => ({ angle: 0, displacement: 0 }),
  measureLabel: "Shoulder–hip–ankle alignment",
  cycles: false,
};

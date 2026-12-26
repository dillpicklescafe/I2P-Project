import { angle, distance, visible } from "../geometry.mjs";
import { FORM } from "../coach-config.mjs";

const limits = FORM.pushup;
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

    return { primary: arm, secondary: line, position: (sh.y - wr.y) * h / Math.min(w, h), scale,
      inclination: Math.abs(sh.y - distal.y) * h / scalePixels };
  },
  startPosition: m => m.primary >= limits.topElbow && m.secondary >= limits.topLine && m.inclination < 0.55,
  reachesBottom(base, m) {
    const { angle, displacement } = this.progress(base, m);
    return angle >= limits.depthAngle && displacement >= limits.depthTravel
      && m.primary <= 137 && m.secondary >= limits.bottomLine;
  },
  returnsTop(base, m) {
    return m.primary >= Math.max(145, base.primary - limits.returnAngle)
      && Math.abs(this.progress(base, m).displacement) <= limits.returnTravel
      && m.secondary >= limits.bottomLine;
  },
  correction: m => m.secondary < 151 ? "Keep your shoulders, hips, and legs in line." : null,
  startsDescent(base, m) {
    const { angle, displacement } = this.progress(base, m);
    return angle >= limits.descentAngle && displacement >= limits.descentTravel;
  },
  progress(base, m) {
    return { angle: base.primary - m.primary, displacement: (m.position - base.position) / base.scale };
  },
  measureLabel: "Elbow and body-line angles",
  cycles: true,
};

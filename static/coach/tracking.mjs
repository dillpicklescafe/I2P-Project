
import { distance, visible } from "./geometry.mjs";

const sides = [[11, 13, 15, 23, 25, 27], [12, 14, 16, 24, 26, 28]];

function describe(pose, w, h, minimum) {
  if (!Array.isArray(pose)) return null;
  const points = sides.flat().map(id => pose[id]).filter(p => visible(p, minimum));
  let consistentLimbs = 0;
  const chains = sides.filter(([s, e, r, hip, k, a]) => {
    if (!visible(pose[s], minimum) || !visible(pose[hip], minimum)) return false;
    const torso = distance(pose[s], pose[hip], w, h);
    if (!(torso > Math.min(w, h) * 0.035)) return false;
    const plausible = (first, second) => {
      if (![first, second].every(id => visible(pose[id], minimum))) return false;
      const length = distance(pose[first], pose[second], w, h);
      return length > torso * 0.10 && length < torso * 2;
    };
    const arm = plausible(s, e) && plausible(e, r);
    const leg = plausible(hip, k) && plausible(k, a);
    consistentLimbs += Number(arm) + Number(leg);
    return arm || leg;
  });
  if (!chains.length) return null;
  const anchors = chains.flatMap(([s,,,hip]) => [pose[s], pose[hip]]);
  const x = anchors.reduce((sum, p) => sum + p.x, 0) * w / anchors.length;
  const y = anchors.reduce((sum, p) => sum + p.y, 0) * h / anchors.length;
  const width = (Math.max(...points.map(p => p.x)) - Math.min(...points.map(p => p.x))) * w;
  const height = (Math.max(...points.map(p => p.y)) - Math.min(...points.map(p => p.y))) * h;
  const scale = Math.hypot(width, height);
  return { pose, x, y, scale, consistentLimbs, confidence: points.reduce((sum, p) => sum + p.visibility, 0) / points.length };
}

const separation = (a, b) => Math.hypot(a.x - b.x, a.y - b.y) / Math.max(a.scale, b.scale);
const sizeRatio = (a, b) => Math.min(a.scale, b.scale) / Math.max(a.scale, b.scale);

export class PersonTracker {
  constructor(config) {
    this.config = config;
    this.primary = null;
    this.secondary = null;
    this.secondarySeen = null;
  }

  update(poses, time, w, h, usable) {
    const c = this.config;
    if (!Array.isArray(poses)) poses = [];
    const candidates = poses.map(pose => describe(pose, w, h, c.minimumVisibility)).filter(Boolean);
    const prior = this.primary;
    const locked = prior && time - prior.time <= c.trackingContinuityMs;
    const ranked = candidates.map(candidate => ({
      ...candidate,
      score: candidate.confidence + Math.min(1, candidate.scale / Math.min(w, h)) * 0.3
        + (usable(candidate.pose) ? 0.35 : 0),
    }));
    if (locked) {
      ranked.sort((a, b) => separation(a, prior) - separation(b, prior) || b.score - a.score);
    } else {
      ranked.sort((a, b) => b.score - a.score);
    }
    const primary = ranked.find(candidate => !locked ||
      (separation(candidate, prior) <= c.primaryContinuity && sizeRatio(candidate, prior) >= 0.43));
    if (primary) this.primary = { ...primary, time };
    const anchor = primary ?? prior;
    const competitor = anchor && ranked.find(candidate =>
      candidate !== primary && candidate.consistentLimbs >= 2 && candidate.confidence >= c.secondaryVisibility &&
      sizeRatio(candidate, anchor) >= c.secondarySizeRatio &&
      separation(candidate, anchor) >= c.duplicateSeparation &&
      separation(candidate, anchor) <= c.interferenceSeparation);
    if (competitor) {
      if (!this.secondary || separation(competitor, this.secondary) > c.primaryContinuity ||
        time - this.secondarySeen > c.secondaryReleaseMs) {
        this.secondary = { ...competitor, since: time };
      }
      this.secondarySeen = time;
    } else if (this.secondary && time - this.secondarySeen > c.secondaryReleaseMs) {
      this.secondary = null;
    }
    return {
      pose: primary?.pose,
      primaryConfidence: primary?.confidence ?? 0,
      secondaryConfidence: competitor?.confidence ?? 0,
      interference: Boolean(this.secondary && this.secondarySeen - this.secondary.since >= c.secondaryConfirmMs),
      reacquired: Boolean(primary && prior && !locked),
    };
  }
}

import assert from "node:assert/strict";
import { Analyzer, movements, sample } from "./static/coach/analysis.mjs";
import { angle } from "./static/coach/geometry.mjs";
const p = (x, y) => ({ x, y });
assert.equal(angle(p(0, 0), p(1, 0), p(1, 1), 16, 9), 90);
assert.equal(angle(p(0, 0), p(0, 0), p(1, 1), 16, 9), null);
assert.equal(angle(null, p(1, 1), p(2, 2), 16, 9), null);
assert.equal(angle(p(Infinity, 0), p(1, 1), p(2, 2), 16, 9), null);
assert.equal(angle(p(0, 0), p(0.5, 0.5), p(1, 1), 1, 1) > 179.99, true);
for (const id of [4, 11, 17]) {
  const a = new Analyzer(id);
  let count = 0,
    available = 0;
  for (let t = 0; t < 8500; t += 100) {
    const r = a.frame(sample(id, t), t, 640, 480);
    count += Number(r.event);
    available += r.observedMs;
  }
  assert(available > 5000, `sample id ${id} should accumulate valid observations; got ${available}`);
  if (id === 17) assert.equal(count, 0);
  else assert(count >= 1 && count <= 3);
  const pose = sample(id, 500)[0];
  const duplicate = a.frame([pose, pose], 8500, 640, 480);
  assert.equal(duplicate.ready, true, "duplicate boxes retain primary tracking");
  assert.equal(duplicate.secondaryConfidence, 0);
  assert.equal(a.frame([pose], 8600, 640, 480).ready, true);
  assert.equal(a.frame([], 8700, 640, 480).event, false);
  for (let t = 9000; t < 15000; t += 100)
    assert.equal(a.frame([pose], t, 640, 480, false).event, false);
}
// Preview can calibrate while leaving the first active frame as the baseline.
const calibrated = new Analyzer(11);
for (let t = 0; t <= 800; t += 100)
  calibrated.frame(sample(11, 0), t, 480, 480, false);
calibrated.beginActive();
const initialActive = calibrated.frame(sample(11, 1200), 900, 480, 480, false);
assert.equal(initialActive.ready, true);
assert.equal(initialActive.event, false);
assert.equal(initialActive.observedMs, 0);
console.log(
  "Geometry, sample modes, calibration, duplicate poses and pause passed.",
);
const { canTransition, reorder, SessionMachine } = await import("./static/coach/session.mjs");
const { ActivityMonitor } = await import("./static/coach/activity-monitor.mjs");
const { DebouncedHoldStatus } = await import("./static/coach/hold-status.mjs");

const pointAt = (x, y, w = 640, h = 480) => ({ x: x / w, y: y / h, visibility: 0.96 });
function poseFor(id, depth, w = 640, h = 480) {
  const pose = [];
  if (id === 11) {
    pose[11] = pointAt(w * 0.47, h * 0.25 + depth * h * 0.02, w, h);
    pose[23] = pointAt(w * 0.5, h * 0.45 + depth * h * 0.08, w, h);
    pose[25] = pointAt(w * 0.5 + depth * w * 0.04, h * 0.65, w, h);
    pose[27] = pointAt(w * (0.5 + depth * 0.4), h * 0.85, w, h);
  } else if (id === 4) {
    pose[11] = pointAt(w * 0.31, h * (0.42 + depth * 0.16), w, h);
    pose[13] = pointAt(w * 0.39, h * (0.42 + depth * 0.01), w, h);
    pose[15] = pointAt(w * 0.47, h * 0.42, w, h);
    pose[23] = pointAt(w * 0.62, h * (0.42 + depth * 0.025), w, h);
    pose[25] = pointAt(w * 0.78, h * 0.42, w, h);
    pose[27] = pointAt(w * 0.9, h * 0.42, w, h);
  } else {
    pose[11] = pointAt(w * 0.28, h * 0.48, w, h);
    pose[13] = pointAt(w * 0.28, h * 0.63, w, h);
    pose[15] = pointAt(w * 0.18, h * 0.63, w, h);
    pose[23] = pointAt(w * 0.55, h * (0.53 + depth * 0.2), w, h);
    pose[25] = pointAt(w * 0.70, h * 0.56, w, h);
    pose[27] = pointAt(w * 0.86, h * 0.59, w, h);
  }
  return [pose];
}
function runDynamic(id, depthValues, active = true, w = 640, h = 480) {
  const analyzer = new Analyzer(id);
  let t = 0, count = 0, cycleCompletions = 0, last;
  for (let i = 0; i <= 12; i++) {
    last = analyzer.frame(poseFor(id, 0, w, h), t, w, h, false);
    t += 100;
  }
  assert.equal(last.positionReady, true, "stable exercise start position required");
  analyzer.beginActive();
  for (const depth of depthValues) {
    last = analyzer.frame(poseFor(id, depth, w, h), t, w, h, active);
    count += Number(last.event);
    cycleCompletions += Number(last.cycleComplete);
    t += 100;
  }
  return { count, cycleCompletions, last, analyzer, t };
}
function cycleDepths(reps, framesPerCycle = 30) {
  return Array.from({ length: reps * framesPerCycle }, (_, i) =>
    (1 - Math.cos((2 * Math.PI * ((i % framesPerCycle) + 1)) / framesPerCycle)) / 2,
  );
}
for (const id of [11, 4]) {
  const ten = runDynamic(id, cycleDepths(10));
  assert.equal(ten.count, 10, movements[id].name + " complete cycles count exactly once");
  assert.equal(runDynamic(id, cycleDepths(10), true, 1280, 960).count, 10, "normalized scale is resolution independent");
  const partial = runDynamic(id, [...Array.from({length:10},(_,i)=>i*0.04), ...Array.from({length:10},(_,i)=>0.4-i*0.04)]);
  assert.equal(partial.count, 0, "partial cycles do not count");
  const jitter = runDynamic(id, Array.from({length:80},(_,i)=>0.012*Math.sin(i*1.7)));
  assert.equal(jitter.count, 0, "small landmark jitter does not count");
  const slow = runDynamic(id, Array.from({length:102},(_,i)=>(1-Math.cos(2*Math.PI*(i+1)/102))/2));
  assert.equal(slow.count, 1, "slow valid exercise movement has no arbitrary maximum duration");
  const inactive = runDynamic(id, cycleDepths(10), false);
  assert.equal(inactive.count, 0, "calibration and countdown observations do not emit repetitions");
  assert(inactive.cycleCompletions > 0, "valid paused cycles remain distinguishable for a hands-free resume frame");
  const fast = runDynamic(id, cycleDepths(10, 15));
  assert.equal(fast.count, 10, "fast complete cycles count once each");
}
for (const id of [11, 4]) {
  const a = new Analyzer(id);
  let t = 0;
  for (let i = 0; i <= 12; i++, t += 100) a.frame(poseFor(id, 0), t, 640, 480, false);
  a.beginActive();
  for (let i = 0; i < 10; i++, t += 100) a.frame(poseFor(id, i * 0.07), t, 640, 480, true);
  const lost = a.frame([], t, 640, 480, true);
  assert.equal(lost.event, false, "tracking loss cannot complete an incomplete cycle");
  t += 100;
  assert.equal(a.frame(poseFor(id, 0), t, 640, 480, true).event, false, "returning to frame cannot create a repetition");
}

const rightSide = new Map([[11, 12], [13, 14], [15, 16], [23, 24], [25, 26], [27, 28]]);
function twoSides(left) {
  const pose = [...left];
  for (const [from, to] of rightSide) if (left[from]) {
    pose[to] = { ...left[from], x: left[from].x + 0.018, y: left[from].y + 0.018, visibility: 0.90 };
  }
  return pose;
}

for (const id of [4, 11]) {
  const analyzer = new Analyzer(id);
  let time = -100;
  const frame = (poses, active = true) => analyzer.frame(poses, time += 100, 640, 480, active);
  const top = twoSides(poseFor(id, 0)[0]);
  for (let i = 0; i < 7; i++) assert.equal(frame([top], false).positionReady, false);
  assert.equal(frame([top], false).positionReady, true, "readiness confirms in 700 ms");
  analyzer.beginActive();
  let reps = 0;
  for (const [i, depth] of cycleDepths(1).entries()) {
    const pose = twoSides(poseFor(id, depth)[0]);
    if (i >= 15) for (const joint of rightSide.keys()) {
      if (pose[joint]) pose[joint].visibility = 0.1;
    }
    const result = frame(i === 12 ? [] : [pose]);
    if (i === 12) {
      assert.equal(result.transientLoss, true);
      assert.equal(result.observedMs, 0);
      assert.equal(result.event, false);
    }
    if (i === 13) assert.equal(result.observedMs, 0, "the recovery frame does not bridge the gap");
    if (i === 15) {
      assert.equal(result.side, "right");
      assert.equal(result.ready, true);
      assert.equal(result.event, false, "the side switch itself cannot emit a rep");
    }
    reps += Number(result.event);
  }
  assert.equal(reps, 1, "dropout and side switch preserve a complete rep");
}

const person = twoSides(poseFor(11, 0)[0]);
const offset = (pose, shift, visibility, scale = 1) => pose.map(p => p && ({
  x: 0.5 + (p.x - 0.5) * scale + shift, y: 0.5 + (p.y - 0.5) * scale, visibility,
}));
const chair = person.map(p => ({ ...p, x: 0.68, y: 0.47 }));
const weak = offset(person, 0.15, 0.62);
const duplicate = offset(person, 0.02, 0.95);
const background = offset(person, 0.16, 0.96, 0.42);
const nearby = offset(person, 0.16, 0.96);
const tracked = new Analyzer(11);
for (let t = 0; t <= 1200; t += 100) {
  const result = tracked.frame([t % 200 ? weak : chair, person], t, 640, 480, false);
  assert.equal(result.pose, person);
  assert.equal(result.confirmSubject, undefined);
}
for (let t = 1300; t <= 2200; t += 100) {
  const result = tracked.frame([duplicate, background, person], t, 640, 480, false);
  assert.equal(result.pose, person, "pose ordering does not change the primary");
  assert.equal(result.positionReady, true, "duplicate and distant pose cannot block readiness");
}
for (let t = 2300; t <= 3000; t += 100) {
  const result = tracked.frame([nearby, person], t, 640, 480, false);
  assert.equal(result.pose, person);
  assert.equal(result.confirmSubject, undefined, "secondary evidence must persist");
}
assert.equal(tracked.frame([nearby, person], 3100, 640, 480).reason, "AMBIGUOUS_SUBJECT");
assert.equal(tracked.frame([person], 3200, 640, 480).confirmSubject, true, "one clean frame does not clear interference");
for (let t = 3300; t <= 4400; t += 100) tracked.frame([person], t, 640, 480, false);
assert.equal(tracked.frame([person], 4500, 640, 480).positionReady, true);

const armWave = new Analyzer(4);
let waveTime = 0;
for (let i = 0; i <= 12; i++, waveTime += 100) armWave.frame(poseFor(4, 0), waveTime, 640, 480, false);
armWave.beginActive();
let waveCount = 0;
for (let i = 0; i < 120; i++, waveTime += 100) {
  const pose = poseFor(4, 0)[0];
  pose[13] = pointAt(640 * 0.39, 480 * (0.42 + Math.sin(i * 0.2) * 0.1));
  waveCount += Number(armWave.frame([pose], waveTime, 640, 480, true).event);
}
assert.equal(waveCount, 0, "unrelated arm motion without shoulder displacement is not credited");
const plank = new Analyzer(17);
let plankTime = 0, holdMs = 0;
for (let i = 0; i < 30; i++) {
  const result = plank.frame(poseFor(17, 0), plankTime, 640, 480, true);
  holdMs += result.observedMs;
  plankTime += 100;
}
assert(holdMs >= 1700 && holdMs <= 2500, "only valid plank frames accumulate hold time");
const invalidPlank = poseFor(17, 0.8);
for (let i = 0; i < 10; i++) {
  const result = plank.frame(invalidPlank, plankTime, 640, 480, true);
  assert.equal(result.holdValid, false);
  assert.equal(result.observedMs, 0);
  plankTime += 100;
}

function supportPose(kind) {
  const pose = poseFor(17, 0)[0];
  if (kind === "high") {
    pose[11] = pointAt(179, 196);
    pose[13] = pointAt(179, 244);
    pose[15] = pointAt(179, 302);
    pose[23] = pointAt(352, 237);
    pose[25] = pointAt(448, 261);
  }
  if (kind === "flat") {
    for (const i of [11, 13, 15, 23, 25, 27]) pose[i].y = 0.60;
    pose[13].x = 0.23;
  }
  if (kind === "knees down") pose[25] = pointAt(448, 289);
  if (kind === "hips high") pose[23] = pointAt(352, 230);
  if (kind === "hips sagging") pose[23] = pointAt(352, 282);
  if (kind === "front view") {
    for (const i of [11, 13, 15, 23, 25, 27]) pose[i].x = 0.5 + (pose[i].x - 0.5) * 0.10;
  }
  return [pose];
}

for (const kind of ["forearm", "high"]) {
  const hold = new Analyzer(17);
  let credited = 0;
  for (let t = 0; t <= 1500; t += 100) {
    const result = hold.frame(supportPose(kind), t, 640, 480);
    if (t <= 700) assert.equal(result.observedMs, 0, "no retroactive hold credit");
    credited += result.observedMs;
  }
  assert.equal(credited, 800, kind + " plank confirms and accumulates");
}
for (const [kind, cue] of [
  ["flat", "Lift your chest off the floor."],
  ["knees down", "Keep your knees off the floor."],
  ["hips high", "Lower your hips."],
  ["hips sagging", "Lift your hips slightly."],
  ["front view", "Move your camera to a side view."],
]) {
  const hold = new Analyzer(17);
  for (let t = 0; t <= 1200; t += 100) {
    const result = hold.frame(supportPose(kind), t, 640, 480);
    assert.equal(result.observedMs, 0, kind);
    assert.equal(result.holdValid, false, kind);
    assert.equal(result.correction, cue, kind);
  }
}
const interruptedHold = new Analyzer(17);
for (let t = 0; t <= 2400; t += 100) {
  const result = interruptedHold.frame(supportPose(t >= 1000 && t < 1500 ? "flat" : "forearm"), t, 640, 480);
  assert.equal(result.observedMs, t === 800 || t === 900 || t >= 2300 ? 100 : 0,
    "invalid pose and renewed confirmation grant zero hold time at " + t);
}

// The adaptive camera can sample at 350 ms: these are real, fresh observations,
// not missing frames. A stationary, confirmed plank must progress at this cadence.
for (const cadence of [100, 280, 350]) {
  const a = new Analyzer(17);
  const warmup = Math.ceil(1000 / cadence) * cadence;
  for (let t = 0; t <= warmup; t += cadence)
    a.frame(supportPose("forearm"), t, 640, 480, false);
  a.beginActive();
  let total = 0;
  const first = warmup + cadence;
  for (let t = first; t <= first + 30000; t += cadence) {
    const r = a.frame(supportPose("forearm"), t, 640, 480);
    assert.equal(r.holdValid, true);
    total += r.observedMs;
  }
  assert(total >= 30000 - cadence && total <= 30000,
    `30s plank at ${cadence}ms cadence: ${total}ms credited`);
}
// Reproduce the reported symptom: the clock already reads one second,
// then the device slows down. Mixed fresh intervals must cross two seconds
// without awarding any time for a stale interval or a flat pose.
const irregularHold = new Analyzer(17);
for (let t = 0; t <= 1000; t += 100)
  irregularHold.frame(supportPose("forearm"), t, 640, 480, false);
irregularHold.beginActive();
let irregularTime = 1100;
irregularHold.frame(supportPose("forearm"), irregularTime, 640, 480);
let irregularTotal = 0;
for (const dt of [200, 200, 200, 200, 200, 350, 280, 420, 110, 350]) {
  irregularTime += dt;
  const frame = irregularHold.frame(supportPose("forearm"), irregularTime, 640, 480);
  assert.equal(frame.observedMs, dt, "fresh irregular frame intervals must count");
  irregularTotal += frame.observedMs;
  if (irregularTime === 2100) assert.equal(Math.floor(irregularTotal / 1000), 1);
}
assert(irregularTotal >= 2000, "verified plank must advance past the one-second freeze");
irregularTime += 800;
assert.equal(irregularHold.frame(supportPose("forearm"), irregularTime, 640, 480).observedMs, 0);
irregularTime += 350;
assert.equal(irregularHold.frame(supportPose("flat"), irregularTime, 640, 480).observedMs, 0);
const flickerHold = new Analyzer(17);
for (let t = 0; t <= 1000; t += 100) flickerHold.frame(supportPose("forearm"), t, 640, 480, false);
flickerHold.beginActive();
let flickerTotal = 0;
for (let t = 1100; t <= 5100; t += 100) {
  const invalid = t === 2100 || t === 3100;
  const r = flickerHold.frame(supportPose(invalid ? "flat" : "forearm"), t, 640, 480);
  if (invalid || t === 2200 || t === 3200) assert.equal(r.observedMs, 0, "no credit across invalid frames");
  else if (t > 1100) assert.equal(r.observedMs, 100, "brief noise must not restart confirmation");
  flickerTotal += r.observedMs;
}
assert.equal(flickerTotal, 3600);
// Find a measured hip-only deviation just outside strict entry criteria but
// inside the narrow continuation tolerance. It must not start a new hold.
const plankMovement = movements[17];
let borderlinePose;
for (let y = 230; y <= 282; y += 0.25) {
  const pose = supportPose("forearm");
  pose[0][23] = pointAt(352, y);
  const metrics = plankMovement.measure(pose[0], 640, 480, "left");
  if (!plankMovement.holdValid(metrics) && plankMovement.holdValid(metrics, { continuing: true })) {
    borderlinePose = pose;
    break;
  }
}
assert(borderlinePose, "fixture crosses a minor form boundary");
const stableHold = new Analyzer(17);
for (let t = 0; t <= 1000; t += 100)
  assert.equal(stableHold.frame(borderlinePose, t, 640, 480).observedMs, 0);
for (let t = 1100; t <= 2100; t += 100)
  stableHold.frame(supportPose("forearm"), t, 640, 480, false);
stableHold.beginActive();
stableHold.frame(supportPose("forearm"), 2200, 640, 480);
const minor = stableHold.frame(borderlinePose, 2300, 640, 480);
assert.equal(minor.rawHoldValid, false);
assert.equal(minor.holdValid, true);
assert.equal(minor.observedMs, 100, "minor form noise does not interrupt a verified hold");
for (const kind of ["flat", "knees down", "front view"]) {
  const metrics = plankMovement.measure(supportPose(kind)[0], 640, 480, "left");
  assert.equal(plankMovement.holdValid(metrics, { continuing: true }), false, kind + " remains invalid");
}
const lowFpsHold = new Analyzer(17);
for (let t = 0; t <= 1050; t += 350) lowFpsHold.frame(supportPose("forearm"), t, 640, 480, false);
lowFpsHold.beginActive();
assert.equal(lowFpsHold.frame(supportPose("forearm"), 1400, 640, 480).observedMs, 0);
assert.equal(lowFpsHold.frame(supportPose("flat"), 1750, 640, 480).observedMs, 0);
assert.equal(lowFpsHold.frame(supportPose("forearm"), 2100, 640, 480).observedMs, 0);
assert.equal(lowFpsHold.frame(supportPose("forearm"), 2450, 640, 480).observedMs, 350);
assert.equal(lowFpsHold.frame(supportPose("forearm"), 3200, 640, 480).observedMs, 0, "stale gap never credited");
const dropoutHold = new Analyzer(17);
for (let t = 0; t <= 1000; t += 100) dropoutHold.frame(supportPose("forearm"), t, 640, 480, false);
dropoutHold.beginActive();
assert.equal(dropoutHold.frame(supportPose("forearm"), 1100, 640, 480).observedMs, 0);
assert.equal(dropoutHold.frame([], 1200, 640, 480).observedMs, 0);
assert.equal(dropoutHold.frame(supportPose("forearm"), 1300, 640, 480).observedMs, 0);
assert.equal(dropoutHold.frame(supportPose("forearm"), 1400, 640, 480).observedMs, 100);
console.log("Plank slow-camera, 30-second holds, brief invalid frames and dropped observations passed.");

for (const id of [11, 4]) {
  const a = new Analyzer(id);
  const frame = poseFor(id, 0);
  a.frame(frame, 0, 640, 480);
  assert.equal(a.frame(frame, 0, 640, 480).reason, "STALE_FRAME");
  const partial = poseFor(id, 0.7);
  const stale = a.frame([partial[0], partial[0]], 100, 640, 480);
  assert.equal(stale.confirmSubject, undefined, "duplicate poses do not suspend analysis");
  const broken = poseFor(id, 0.4);
  broken[0][a.config.left[1]].visibility = 0.1;
  assert.equal(a.frame(broken, 200, 640, 480).confidenceGate, "failed");
  assert.equal(a.frame([], 300, 640, 480).event, false);
}
console.log("Primary tracking, dropout and side switching, ten-rep sequences, and plank support passed.");
assert(canTransition("paused", "active"));
assert(!canTransition("summary", "active"));
const machine = new SessionMachine();
assert.equal(machine.begin().state, "waiting");
assert.equal(machine.transition("countdown").accepted, true);
assert.equal(machine.transition("waiting").accepted, true);
assert.equal(machine.transition("active").accepted, false);
assert.equal(machine.transition("countdown").accepted, true);
assert.equal(machine.transition("active").accepted, true);
assert.equal(machine.transition("manual-paused").accepted, true);
assert.equal(machine.transition("active").accepted, true, "manual resume is an explicit transition");
assert.equal(machine.end().state, "summary");
assert.equal(machine.transition("active").accepted, false, "summary is terminal");
const manualNext = new SessionMachine();
manualNext.begin();
manualNext.transition("countdown");
manualNext.transition("active");
assert.equal(manualNext.transition("waiting", "USER_FINISHED_MOVEMENT").accepted, true);
const timed = new SessionMachine();
timed.begin();
timed.transition("countdown");
assert.deepEqual(timed.startCountdown(5000, 3000), {accepted:true,deadline:8000});
assert.equal(timed.countdownStatus(7999, {positionReady:true}).remainingMs, 1);
assert.equal(timed.countdownStatus(8000, {positionReady:true}).type, "complete");
const cancelled = new SessionMachine();
cancelled.begin();
cancelled.transition("countdown");
cancelled.startCountdown(100, 3000);
assert.deepEqual(cancelled.countdownStatus(500, {positionReady:false}), {type:"cancelled",reason:"START_POSITION_LOST"});
const activity = new ActivityMonitor();
activity.start(0);
const suspendedActivity = new ActivityMonitor();
suspendedActivity.start(0);
assert.equal(suspendedActivity.observe(100000, { resting: true }).type, "ignored", "scheduled rest does not become inactivity");
assert.equal(suspendedActivity.observe(100001, { manualPaused: true }).type, "ignored", "manual pause is not overridden");
assert.equal(activity.observe(4999, { meaningfulMovement: false }).type, "waiting");
assert.equal(activity.observe(5000, { meaningfulMovement: false }).type, "auto-pause");
assert.equal(activity.observe(6100, { meaningfulMovement: true }).type, "auto-resume");
assert.equal(activity.observe(66100, { meaningfulMovement: false }).type, "inactivity-confirmation");
assert.equal(activity.observe(66101, { manualPaused: true }).type, "ignored");
const plankActivity = new ActivityMonitor();
plankActivity.start(0);
assert.equal(plankActivity.observe(120000, { kind: "hold", holdValid: true }).type, "activity");
assert.equal(plankActivity.observe(180000, { kind: "hold", holdValid: true }).type, "activity");
assert.equal(plankActivity.observe(181000, { trackingValid: false }).type, "tracking-lost");
const holdStatus = new DebouncedHoldStatus(1000);
assert.equal(holdStatus.update(true, 0), false);
assert.equal(holdStatus.update(true, 999), false);
assert.equal(holdStatus.update(true, 1000), true);
assert.equal(holdStatus.update(false, 1500), true, "status alone debounces brief invalid frames");
assert.equal(holdStatus.update(false, 2500), false);
assert.equal(holdStatus.update(true, 2600), false);
assert.equal(holdStatus.update(true, 3100), false, "invalid time is never bridged in the display debounce");
assert.deepEqual(reorder([4, 11, 17], 2, 0), [17, 4, 11]);
const { normalizeTargets, targetReached, recordObservation, completeSet, advanceAfterRest } = await import("./static/coach/progression.mjs");
assert.deepEqual(normalizeTargets({sets:99,repetitions:0,holdSeconds:Infinity,restSeconds:-4}), {
  sets:12,repetitions:1,holdSeconds:30,restSeconds:0,
});
const planned = {
  phase:"active", setOpen:true,
  data:{sequence:[11,17],index:0,targets:normalizeTargets({sets:2,repetitions:2,holdSeconds:1,restSeconds:0}),items:[
    {count:2,setCount:2,setObserved:0,sets:0,adjust:0,ms:2000,observed:0,losses:0},
    {count:0,setCount:0,setObserved:1000,sets:1,adjust:0,ms:1000,observed:1000,losses:0},
  ]},
};
assert.equal(targetReached(11, planned.data.items[0], planned.data.targets), true);
const resumeProgress = {setOpen:true,data:{autoProgression:true,targets:planned.data.targets,index:0,items:[{count:0,setCount:0,setObserved:0,sets:0,observed:0}]}};
const validResumeCycle = {ready:true,event:false,cycleComplete:true,observedMs:0};
assert.equal(recordObservation(resumeProgress,11,validResumeCycle,{active:false,resumed:true}).accepted,false,"paused progress stays frozen");
assert.equal(recordObservation(resumeProgress,11,validResumeCycle,{active:true,resumed:true}).repetition,true,"the completed cycle on an automatic resume frame is preserved");
assert.equal(resumeProgress.data.items[0].setCount,1);
const openEndedProgress = {setOpen:true,data:{autoProgression:false,sequence:[11],targets:normalizeTargets({sets:1,repetitions:1}),index:0,items:[{count:0,setCount:0,setObserved:0,sets:0,observed:0}]}};
recordObservation(openEndedProgress,11,{ready:true,event:true,observedMs:0},{active:true});
assert.equal(recordObservation(openEndedProgress,11,{ready:true,event:true,observedMs:0},{active:true}).targetReached,false,"open-ended practice is not auto-completed at configured target values");
openEndedProgress.data.items[0].setCount = 1;
assert.equal(completeSet(openEndedProgress).kind,"rest","open-ended practice can finish a set without ending at the set target");
assert.equal(advanceAfterRest(openEndedProgress).index,0,"open-ended progression stays on the current exercise");
assert.deepEqual(completeSet(planned), {accepted:true,kind:"rest",manual:false,next:"set",restSeconds:0});
assert.deepEqual(Object.keys(planned.data.items[0]).sort(),["adjust","count","losses","ms","observed","setCount","setObserved","sets"],"set completion keeps the server-supported persistence shape");
assert.equal(completeSet(planned).accepted, false, "duplicate completion is rejected");
assert.equal(advanceAfterRest(planned).index, 0);
planned.data.items[0].setCount = 2;
assert.equal(completeSet(planned).next, "exercise");
assert.equal(advanceAfterRest(planned).movement, 17);
assert.equal(targetReached(17, planned.data.items[1], planned.data.targets), true);
assert.equal(completeSet(planned).kind, "complete", "final set ends without an unnecessary rest");
assert.equal(advanceAfterRest(planned).accepted, false);
const { Feedback, resolveCoachVoice } = await import("./static/coach/feedback.mjs");
const display = {};
const voice = new Feedback(display);
assert.match(voice.event("rest", "Luna", "Guided"), /unavailable/);
assert.match(display.textContent, /Rest/);
assert.match(voice.event("rest", "Alex", "Off"), /suppressed/);

const speechQueue = [];
globalThis.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
globalThis.speechSynthesis = {
  getVoices() {
    return [
      { name: "Microsoft David - English (United States)", voiceURI: "Microsoft-David", lang: "en-US", default: true },
      { name: "Microsoft Zira - English (United States)", voiceURI: "Microsoft-Zira", lang: "en-US" },
      { name: "Microsoft Guy - English (United States)", voiceURI: "Microsoft-Guy", lang: "en-US" },
      { name: "Microsoft Mark - English (United States)", voiceURI: "Microsoft-Mark", lang: "en-US" },
    ];
  },
  speak(utterance) { speechQueue.push(utterance); },
  cancel() {},
};
const fallback = new Feedback(display);
const fallbackDuck = [];
fallback.duck = (value) => fallbackDuck.push(value);
assert.match(fallback.event("start", "Luna", "Guided"), /Speech fallback/);
assert.equal(speechQueue.at(-1).voice.voiceURI, "Microsoft-Zira");
assert.equal(resolveCoachVoice("Alex").identifier, "Microsoft-David");
assert.equal(resolveCoachVoice("Blaze").identifier, "Microsoft-Mark");
assert.notEqual(resolveCoachVoice("Alex").identifier, resolveCoachVoice("Blaze").identifier);
assert.match(fallback.event("ready", "Blaze", "Guided", { preview: true }), /Speech fallback/);
assert.equal(speechQueue.at(-1).voice.voiceURI, "Microsoft-Mark");
speechQueue.at(-1).onstart();
assert.equal(fallbackDuck.at(-1), true);
speechQueue.at(-1).onend();
assert.equal(fallbackDuck.at(-1), false);
delete globalThis.speechSynthesis;
delete globalThis.SpeechSynthesisUtterance;

globalThis.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
globalThis.speechSynthesis = {
  getVoices() {
    return [
      { name: "Microsoft David - English (United States)", voiceURI: "Microsoft-David", lang: "en-US" },
      { name: "Microsoft Zira - English (United States)", voiceURI: "Microsoft-Zira", lang: "en-US" },
      { name: "Microsoft Guy - English (United States)", voiceURI: "Microsoft-Guy", lang: "en-US" },
    ];
  },
  speak(utterance) { speechQueue.push(utterance); },
  cancel() {},
};
const preview = new Feedback(display);
assert.match(preview.event("ready", "Luna", "Guided", { preview: true }), /Speech fallback/);
assert.equal(
  speechQueue.at(-1)?.text,
  "Welcome to LockIn Coach. Keep your movements steady and focus on good form.",
);
delete globalThis.speechSynthesis;
delete globalThis.SpeechSynthesisUtterance;

// Simulated media elements exercise playback arbitration without claiming recorded assets.
const played = [];
globalThis.matchMedia = () => ({ matches: false });
globalThis.document = {
  createElement(type) {
    const media = {
      type,
      play() {
        played.push(this);
        this.onplaying?.();
        return Promise.resolve();
      },
      pause() {},
      load() {},
      remove() {},
      removeAttribute() {},
    };
    return media;
  },
};
const panel = { append() {} };
const track = new Feedback(panel, {
  Alex: { ready: { video: "test.mp4", audio: "test.mp3" } },
});
const duck = [];
track.duck = (value) => duck.push(value);
track.event("ready", "Alex", "Guided");
assert.equal(played.at(-1).type, "video");
played.at(-1).onerror();
assert.equal(played.at(-1).type, "audio");
assert.equal(duck.at(-1), true);
const old = played.at(-1);
track.cancel();
old.onended();
assert.equal(duck.at(-1), false);
assert.equal(track.media, null);
const { Camera } = await import("./static/coach/camera.mjs");
globalThis.cancelAnimationFrame = () => {};
Object.defineProperty(globalThis, "isSecureContext", { value: true });
let resolveCamera,
  stopped = 0;
Object.defineProperty(globalThis, "navigator", {
  configurable: true,
  value: {
    mediaDevices: {
      getUserMedia: () => new Promise((r) => (resolveCamera = r)),
    },
  },
});
const camera = new Camera(
  { srcObject: null },
  () => {},
  () => {},
  () => {},
);
const pending = camera.start("");
camera.stop();
resolveCamera({
  getTracks: () => [
    {
      stop() {
        stopped++;
      },
    },
  ],
});
await pending;
assert.equal(stopped, 1);
assert.equal(camera.stream, null);
console.log(
  "Voice interruption/fallback, ducking and late camera permission cleanup passed.",
);

const lessonPlayback = new Feedback(panel, {
  Alex: {
    "lesson-11": {
      caption: "Fixture transcript",
      audio: "fixture.wav",
      video: "fixture.mp4",
    },
  },
});
lessonPlayback.event("lesson-11", "Alex", "Guided", {
  preview: true,
  audioOnly: true,
});
assert.equal(panel.textContent, "Fixture transcript");
assert.equal(played.at(-1).type, "audio");
lessonPlayback.cancel();
const failedClipSpeech = [];
globalThis.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
globalThis.speechSynthesis = { speak(utterance) { failedClipSpeech.push(utterance); }, cancel() {} };
const failedAudioFallback = new Feedback(panel, { Alex: { ready: { audio: "broken.wav" } } });
failedAudioFallback.event("ready", "Alex", "Guided");
played.at(-1).onerror();
assert.equal(failedClipSpeech.at(-1).text, "Tracking is ready.", "a failed recorded clip falls back to speech when available");
failedAudioFallback.cancel();
delete globalThis.speechSynthesis;
delete globalThis.SpeechSynthesisUtterance;
assert.equal(
  lessonPlayback.event("lesson-11", "Alex", "Off"),
  "Text per voice setting",
);

const { trackingLabel } = await import("./static/coach/progress.mjs");
assert.match(trackingLabel([{}]), /not recorded/);
assert.match(
  trackingLabel([{ cameraFrames: 0, usableFrames: 0 }]),
  /No camera frames/,
);
assert.match(
  trackingLabel([
    { cameraFrames: 2, usableFrames: 1 },
    { cameraFrames: 8, usableFrames: 7 },
  ]),
  /80%/,
);

const { periodDates } = await import("./static/coach/progress.mjs");
assert.deepEqual(periodDates(1, "2024-02-29"), ["2024-02-29"]);
assert.equal(periodDates(7, "2023-01-01")[0], "2022-12-26");
assert.equal(periodDates(30, "2024-02-01").length, 29);
assert.equal(periodDates(30, "2025-02-28").length, 28);
const { recordedCoaches } = await import("./static/coach/feedback.mjs");
assert.deepEqual(
  recordedCoaches({
    Nova: { ready: { variants: [{ audio: "fixture.wav" }] } },
    Mochi: { portrait: {} },
    Unknown: { ready: { audio: "fixture.wav" } },
  }),
  ["Nova"],
);

let requests = 0,
  finishPermission;
navigator.mediaDevices.getUserMedia = () => {
  requests++;
  if (requests === 1)
    return new Promise((resolve) => {
      finishPermission = resolve;
    });
  return Promise.reject(new DOMException("fixture denied", "NotAllowedError"));
};
const serialized = new Camera(
  { srcObject: null },
  () => {},
  () => {},
  () => {},
);
const firstOpen = serialized.start("front");
assert.equal(serialized.start("front"), firstOpen);
serialized.stop("Test cancellation");
const secondOpen = serialized.start("rear");
assert.equal(requests, 1);
let retired = 0;
finishPermission({
  getTracks: () => [
    {
      stop() {
        retired++;
      },
    },
  ],
});
await Promise.all([firstOpen, secondOpen]);
assert.equal(requests, 2);
assert.equal(retired, 1);
assert.equal(serialized.stream, null);
console.log(
  "Duplicate capture, pending permission serialization and retired track cleanup passed.",
);

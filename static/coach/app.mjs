import "../glass.js";
import { canTransition, reorder, SessionMachine } from "./session.mjs";
import { skeleton } from "./skeleton.mjs";
import { evaluateRule } from "./rules.mjs";
import { Camera } from "./camera.mjs";
import { Analyzer, movements, sample } from "./analysis.mjs";
import { ActivityMonitor } from "./activity-monitor.mjs";
import { DebouncedHoldStatus } from "./hold-status.mjs";
import { COACH_CONFIG, STATUS } from "./coach-config.mjs";
import {
  advanceAfterRest,
  completeSet,
  normalizeTargets,
  recordObservation,
} from "./progression.mjs";
import {
  Feedback,
} from "./feedback.mjs";
const el = (id) => document.getElementById(id);
const button = (label, fn) => {
  const b = document.createElement("button");
  b.textContent = label;
  b.onclick = fn;
  return b;
};
const say = (t) => {
  if (el("status").textContent !== t) el("status").textContent = t;
};
const notice = (t) => (el("notice").textContent = t);
let movement = Number(new URLSearchParams(location.search).get("movement"));
if (!movements[movement]) movement = 4;
el("move").value = movement;
let library = [],
  records = [],
  sequence = [],
  preset = null,
  run = null,
  phase = "setup",
  source = "off",
  demoTimer = null,
  samplePaused = false,
  analyzer = new Analyzer(movement),
  last = null,
  stats = {},
  trace = [],
  decision = "",
  ready = false,
  wasReady = false;
const lifecycle = new SessionMachine();
const activityMonitor = new ActivityMonitor();
const holdStatus = new DebouncedHoldStatus();
let restDeadline = null,
  restPurpose = null,
  lastCountdownTone = null,
  restReminderSent = false,
  phaseMessage = "Start the camera and keep your whole body in view.",
  demoElapsed = 0,
  audioContext = null,
  lastObservationAt = 0,
  lastInspectorRender = 0,
  lastCountRender = 0;
let lastCoachPhase = null,
  acceptFramesAfter = 0,
  frameSize = null,
  availableFrames = 0,
  analyzedFrames = 0;
const eventCounts = new Map();
let trackingInterrupted = false;
let trackingReturn = "waiting";
let correction = null;
let correctionSince = 0;
let writeQueue = Promise.resolve(),
  lastSave = 0,
  clock = null,
  safeExport = null;
function traceEvent(entry) {
  trace.push(entry);
  if (trace.length > 18) trace.shift();
}
const feedback = new Feedback(el("feedback"));
function event(id) {
  if (
    ["lost", "ambiguous", "frame", "visibility", "calibrate"].includes(id) &&
    wasReady
  )
    trackingInterrupted = true;
  eventCounts.set(id, (eventCounts.get(id) ?? 0) + 1);
  decision = feedback.event(id, el("persona").value, el("voice").value, {
    audioOnly: source === "live" && stats.interval > 160,
  });
  traceEvent({ event: id, coach: el("persona").value, playback: decision });
}
const music = createWorkoutAudio(workoutTracks, window, false);
feedback.duck = (value) => music.setExternalSpeech(value);
let musicOn = false;
function stopMusic() {
  musicOn = false;
  music.pause();
  el("music").setAttribute("aria-pressed", "false");
}
el("music").onclick = () => {
  if (el("favorite").dataset.state === "success" || el("favorite").dataset.state === "error") resetFavoriteState();
  if (musicOn) stopMusic();
  else {
    musicOn = true;
    music.start();
    el("music").setAttribute("aria-pressed", "true");
  }
};
el("shuffle").onclick = async () => {
  if (el("favorite").dataset.state === "success" || el("favorite").dataset.state === "error") resetFavoriteState();
  try {
    const seed = crypto.getRandomValues(new Uint32Array(1))[0];
    const response = await fetch("/api/music/playlist", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({
        track_ids: workoutTracks.map((_, index) => index),
        shuffle: true,
        seed,
        cycles: 1,
      }),
    });
    if (response.ok) {
      const data = await response.json();
      music.setShufflePlaylist(data.playlist);
    }
  } catch {}
  music.changeTrack(1, true);
};
el("volume").oninput = () => {
  if (el("favorite").dataset.state === "success" || el("favorite").dataset.state === "error") resetFavoriteState();
  feedback.volume = Number(el("volume").value);
  if (feedback.media) feedback.media.volume = feedback.volume;
};
function refreshCharacter() {
  const name = el("persona").value;
  const profile = feedback.assets[name];
  el("coach-name").textContent = name;
  const image = el("coach-portrait");
  if (profile?.portrait?.src) {
    image.src = profile.portrait.src;
    image.hidden = false;
    image.onerror = () => {
      image.hidden = true;
    };
  } else {
    image.hidden = true;
    image.removeAttribute("src");
  }
  el("listen-lesson").hidden = !profile?.["lesson-" + movement];
  el("listen-lesson").disabled = phase === "active";
}
el("listen-lesson").onclick = () => {
  feedback.cancel();
  feedback.event("lesson-" + movement, el("persona").value, "Guided", {
    preview: true,
  });
};
function previewButtons() {
  refreshCharacter();
  el("preview-voice").disabled =
    phase === "active" ||
    !globalThis.speechSynthesis ||
    !globalThis.SpeechSynthesisUtterance ||
    el("voice").value === "Off";
}
el("preview-voice").onclick = () => {
  feedback.cancel();
  feedback.event("ready", el("persona").value, "Guided", { preview: true });
};
let restartNeeded = false;
let recovering = false;
let movementDecision = null;
const movementTrace = [];
function frameDecision(result, reason, accepted = false) {
  const entry = {
    analyzer: analyzer.config.name,
    exerciseId: movement,
    session: phase,
    previousState: result?.previousState ?? null,
    state: result?.state ?? null,
    side: result?.side ?? null,
    poseCount: result?.poseCount ?? null,
    measurementAvailable: result?.measurementAvailable ?? null,
    confidenceGate: result?.confidenceGate ?? "not evaluated",
    primaryConfidence: result?.primaryConfidence ?? null,
    secondaryConfidence: result?.secondaryConfidence ?? null,
    measurements: result?.metrics ?? null,
    correction: result?.correction ?? null,
    rawHoldValid: result?.rawHoldValid ?? null,
    holdValid: result?.holdValid ?? null,
    holdConfirmed: result?.holdConfirmed ?? null,
    frameGapMs: result?.frameGapMs ?? null,
    creditedMs: result?.observedMs ?? 0,
    accumulatedHoldMs: movement === 17 && run ? item().setObserved ?? 0 : null,
    transition: result ? result.previousState + " -> " + result.state : null,
    emitted: result?.event ?? false,
    accepted,
    reason,
  };
  if (
    reason !== movementDecision?.reason ||
    accepted ||
    movementDecision?.session !== phase
  ) {
    movementTrace.push({
      ms: Math.round(performance.now()),
      session: phase,
      exerciseId: movement,
      state: entry.state,
      reason,
      accepted,
    });
    if (movementTrace.length > 24) movementTrace.shift();
  }
  movementDecision = entry;
}
function movementReport() {
  const current = run && item();
  return {
    analyzer: analyzer.config.name,
    session: phase,
    source,
    observedCount: current?.count ?? 0,
    manualAdjustment: current?.adjust ?? 0,
    adjustedCount: current ? Math.max(0, current.count + current.adjust) : 0,
    setsEnded: current?.sets ?? 0,
    recovering,
    latestFrame: movementDecision,
  };
}
const camera = new Camera(
  el("video"),
  observe,
  cameraStatus,
  (message, reason, ended) => {
    if (ended) {
      source = "off";
      el("source").textContent = "Camera unavailable";
      restartNeeded = true;
      el("stop").disabled = true;
      el("stop").textContent = "Stop camera";
      suspendPractice(reason);
    } else {
      recoverTracking(reason);
    }
    cameraStatus(reason === "NotAllowedError" ? "Camera permission declined. Allow access in site settings, then select Restart camera." : message);
    render();
    inspect();
    event(reason === "NotAllowedError" ? "denied" : "lost");
  },
);
function cameraStatus(message) {
  say(message);
  const banner = el("preview-note");
  banner.textContent = message;
  banner.hidden = false;
  el("play-preview").hidden = !(camera.stream && camera.video.paused);
  el("retry-tracking").hidden = camera.inference !== "Unavailable";
}
function clearOverlay() {
  const c = el("overlay");
  c.getContext("2d").clearRect(0, 0, c.width, c.height);
}
function clearTrackingReadiness() {
  ready = wasReady = false;
  el("studio").dataset.trackingReady = "false";
  el("studio").dataset.positionReady = "false";
}
function resetPreview() {
  trackingInterrupted = false;
  frameSize = null;
  lastCoachPhase = null;
  clearTrackingReadiness();
  last = null;
  stats = {};
  analyzer.reset();
  clearOverlay();
}
function stop(reason) {
  recovering = false;
  camera.stop(reason);
  resetPreview();
  restartNeeded = false;
  el("preview-note").hidden =
    el("play-preview").hidden =
    el("retry-tracking").hidden =
      true;
  el("sample-pause").hidden = el("sample-rewind").hidden = true;
  clearInterval(demoTimer);
  demoTimer = null;
  source = "off";
  el("source").textContent = "Camera off";
  el("stop").textContent = "Stop camera";
  el("stop").disabled = true;
  feedback.cancel();
  el("metrics").textContent = "Waiting for observations.";
  render();
  inspect();
}
function recoverTracking(reason) {
  const interrupted = ["active", "countdown", "auto-paused"].includes(phase);
  if (interrupted && !recovering) {
    recovering = true;
    if (run) item().losses++;
    camera.record("Tracking suspended: " + reason);
    setPhase("tracking-lost", reason);
    if (run) saveDraft();
  }
  feedback.cancel();
  analyzer.reset();
  clearTrackingReadiness();
  acceptFramesAfter = performance.now();
  clearOverlay();
}
function suspendPractice(reason) {
  feedback.cancel();
  analyzer.reset();
  clearTrackingReadiness();
  acceptFramesAfter = performance.now();
  if (run && !["summary", "setup", "manual-paused"].includes(phase)) {
    if (phase !== "tracking-lost") item().losses++;
    if (phase !== "tracking-lost") setPhase("tracking-lost", reason);
    saveDraft();
  }
}
function interrupt(message, reason) {
  const needsRestart = source === "live";
  stop(reason);
  if (run && !["summary", "setup", "manual-paused"].includes(phase)) {
    setPhase("manual-paused", reason);
    saveDraft();
  }
  if (needsRestart) {
    restartNeeded = true;
    el("stop").textContent = "Stop camera";
    el("stop").disabled = true;
  }
  say(message);
  render();
}
function setPhase(next, reason = "Practice control") {
  if (next === "paused") next = "manual-paused"; // Older draft/UI action.
  if (!canTransition(phase, next)) return;
  tickClock();
  const previous = phase;
  const transition = lifecycle.transition(next, reason);
  if (!transition.accepted) return;
  camera.record("Session " + phase + " -> " + next + " " + reason);
  phase = next;
  correction = null;
  if (next === "tracking-lost")
    trackingReturn = ["active", "auto-paused"].includes(previous) ? previous : "waiting";
  // A previous cue can otherwise keep telling the user to move during rest.
  feedback.cancel();
  el("feedback").textContent = "";
  recovering = false;
  acceptFramesAfter = performance.now();
  if (next !== "resting") restDeadline = null;
  clock = next === "active" ? performance.now() : null;
  if (next === "active") {
    if (!["auto-paused", "inactivity-confirmation", "tracking-lost"].includes(previous)) analyzer.beginActive();
    if (previous !== "auto-paused" && run)
      activityMonitor.start(performance.now());
  } else if (["waiting", "manual-paused", "resting", "summary", "setup"].includes(next)) {
    analyzer.reset();
    clearTrackingReadiness();
  }
  if (["waiting", "manual-paused", "resting", "summary", "setup"].includes(next)) {
    activityMonitor.reset();
    holdStatus.reset();
  }
  phaseMessage = {
    waiting: "Get into position.",
    countdown: "Hold your starting position.",
    active: "Keep going.",
    "auto-paused": analyzer.config.cycles ? "Start moving again to resume." : "Return to your plank to resume.",
    "tracking-lost": "Step back into view.",
    "subject-confirmation": reason === "AMBIGUOUS_SUBJECT" ? "Give the camera a clear view of you." : "Check that only you are in view.",
    "manual-paused": "Practice paused.",
    resting: restPurpose === "manual" ? "Take a break." : "Set complete. Take a break.",
    "inactivity-confirmation": "Are you finished? Move to resume or end practice.",
    summary: "Review your practice.",
    setup: "Start the camera to begin practice.",
  }[next] ?? reason;
  render();
  say(phaseMessage);
  inspect();
  return true;
}
function tickClock() {
  if (run && clock !== null) {
    const now = performance.now();
    const elapsed = now - clock;
    if (!document.hidden && elapsed >= 0 && elapsed <= 5000)
      item().ms += Math.round(Math.min(elapsed, 1500));
    clock = now;
  }
}

function beginCountdown() {
  if (phase !== "waiting") return false;
  feedback.cancel();
  if (!setPhase("countdown", "STABLE_START_POSITION")) return false;
  const started = lifecycle.startCountdown(performance.now(), COACH_CONFIG.countdownMs);
  if (!started.accepted) {
    feedback.cancel();
    setPhase("waiting", "COUNTDOWN_START_REJECTED");
    return false;
  }
  lastCountdownTone = null;
  el("smart-countdown").hidden = false;
  el("smart-countdown-value").textContent = "3";
  return true;
}

function playCountdownTone(final = false) {
  try {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context) return;
    audioContext ??= new Context();
    if (audioContext.state === "suspended") audioContext.resume().catch(() => {});
    const oscillator = audioContext.createOscillator();
    const gain = audioContext.createGain();
    oscillator.type = "sine";
    oscillator.frequency.value = final ? 880 : 560;
    gain.gain.setValueAtTime(0.0001, audioContext.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.055, audioContext.currentTime + 0.012);
    gain.gain.exponentialRampToValueAtTime(0.0001, audioContext.currentTime + 0.16);
    oscillator.connect(gain);
    gain.connect(audioContext.destination);
    oscillator.start();
    oscillator.stop(audioContext.currentTime + 0.17);
  } catch {}
}

function completeCurrentSet(manual = false) {
  if (!run || phase !== "active") return false;
  const result = completeSet(run, { manual });
  if (!result.accepted) return false;
  tickClock();
  clock = null;
  if (result.kind === "complete") {
    finish(false, true);
    return true;
  }
  restPurpose = result.next;
  restReminderSent = false;
  restDeadline = performance.now() + result.restSeconds * 1000;
  setPhase("resting", manual ? "MANUAL_SET_FINISHED" : "TARGET_REACHED");
  event("set");
  saveDraft();
  render();
  return true;
}

function finishRest() {
  if (phase !== "resting" || !run) return false;
  const purpose = restPurpose;
  restDeadline = null;
  restPurpose = null;
  if (purpose !== "manual") {
    const result = advanceAfterRest(run);
    if (!result.accepted) return false;
    if (result.movement !== movement) lesson(result.movement);
  }
  feedback.cancel();
  setPhase("waiting", "REST_COMPLETE");
  event("restDone");
  saveDraft();
  return true;
}

function confirmContinue() {
  if (phase === "subject-confirmation") {
    feedback.cancel();
    setPhase("waiting", "USER_CONFIRMED_SINGLE_SUBJECT_FRAMING");
    return true;
  }
  if (phase === "inactivity-confirmation" || phase === "manual-paused") {
    feedback.cancel();
    if (!practiceSourceAvailable()) {
      say("Restart the camera before resuming practice.");
      return false;
    }
    setPhase("waiting", "USER_CONFIRMED_CONTINUE");
    return true;
  }
  return false;
}

function updateTimers() {
  const now = performance.now();
  if (
    source === "live" && lastObservationAt > 0 &&
    ["active", "countdown", "auto-paused"].includes(phase) &&
    now - lastObservationAt > Math.max(1800, Number(stats.interval || 0) * 3)
  ) {
    if (run) item().losses++;
    camera.record("Tracking suspended: pose observations stale");
    setPhase("tracking-lost", "POSE_OBSERVATIONS_STALE");
    if (run) saveDraft();
  }
  if (phase === "countdown") {
    const waitingForFrame = last?.transientLoss && now - lastObservationAt <= COACH_CONFIG.trackingGapMs
      && now < lifecycle.countdownUntil;
    const countdown = lifecycle.countdownStatus(now, {
      positionReady: waitingForFrame || (Boolean(last?.positionReady) && now - lastObservationAt <= COACH_CONFIG.trackingContinuityMs),
    });
    const remaining = countdown.remainingMs;
    if (countdown.type === "cancelled") {
      el("smart-countdown").hidden = true;
      feedback.cancel();
      setPhase("waiting", "START_POSITION_LOST_DURING_COUNTDOWN");
    } else if (countdown.type === "complete") {
      el("smart-countdown-value").textContent = "Go";
      playCountdownTone(true);
      el("smart-countdown").hidden = true;
      if (last?.positionReady) {
        setPhase("active", "COUNTDOWN_COMPLETE");
        event("start");
        saveDraft();
      } else {
        feedback.cancel();
        setPhase("waiting", "START_POSITION_LOST_DURING_COUNTDOWN");
      }
    } else if (countdown.type === "countdown") {
      const count = Math.max(1, Math.ceil(remaining / 1000));
      el("smart-countdown-value").textContent = String(count);
      if (lastCountdownTone !== count) {
        lastCountdownTone = count;
        playCountdownTone(false);
      }
      // The visible timer announces each second once.
    }
  }
  if (phase === "resting" && restDeadline !== null) {
    const seconds = Math.max(0, Math.ceil((restDeadline - now) / 1000));
    el("rest-clock").textContent = formatClock(seconds * 1000);
    if (seconds > 0 && seconds <= 5 && !restReminderSent) {
      restReminderSent = true;
      event("restEnding");
    }
    if (seconds <= 0) finishRest();
  }
  if (phase === "active") {
    tickClock();
    renderCounts();
    if (performance.now() - lastSave > 10000) saveDraft();
  }
}

function framingInstruction(state) {
  if (state === "Move into view")
    return "Step into view so your whole body is visible.";
  if (state === "Adjust framing") {
    const landmarks = movement === 11
      ? "shoulders, hips, knees, and ankles"
      : movement === 4
        ? "shoulders, elbows, wrists, hips, and legs"
        : "shoulders, hips, support arms, and ankles";
    return "Move to a side view and keep your " + landmarks + " in frame.";
  }
  if (state === "Multiple people in view")
    return "Give the camera a clear view of you, then continue.";
  if (state === "Recheck camera framing")
    return "Return to one steady position and check the camera framing.";
  if (state === "Measurement unavailable") return "Turn sideways so your joints are visible.";
  if (state === "Calibrating tracking") return "Stay still for a moment.";
  return movement === 11 ? "Stand tall with your feet in view."
    : movement === 4 ? "Get into the top push-up position." : "Get into a plank position.";
}

const item = () => run.data.items[run.data.index];
function draw(points, w, h, pose) {
  const c = el("overlay");
  if (c.width !== w || c.height !== h) {
    c.width = w;
    c.height = h;
  }
  const ctx = c.getContext("2d");
  ctx.clearRect(0, 0, w, h);
  if (el("skeleton").checked && pose) skeleton(ctx, pose, w, h);
  if (!points) return;
  if (el("measurement").checked && last?.angle != null) {
    ctx.fillStyle = "white";
    ctx.font = "20px sans-serif";
    const p = points[1];
    ctx.save();
    ctx.translate(p.x * w, p.y * h);
    if (el("mirror").checked) ctx.scale(-1, 1);
    ctx.fillText(Math.round(last.angle) + " deg", 10, -8);
    ctx.restore();
  }
}
function observe(poses, time, w, h, metrics) {
  if (source === "live" && time < acceptFramesAfter) {
    frameDecision(null, "FRAME_BEFORE_SESSION_CHANGE");
    return;
  }
  if (frameSize && (w !== frameSize[0] || h !== frameSize[1])) {
    analyzer.reset();
    if (["active", "countdown", "auto-paused"].includes(phase))
      setPhase("tracking-lost", "FRAME_DIMENSIONS_CHANGED");
  }
  frameSize = [w, h];
  lastObservationAt = performance.now();
  stats = metrics;
  const observingSession = [
    "waiting", "countdown", "active", "auto-paused", "tracking-lost",
    "subject-confirmation", "inactivity-confirmation",
  ].includes(phase);
  const evaluating = phase === "active";
  last = analyzer.frame(poses, time, w, h, evaluating && !recovering);
  if (last.stale) {
    frameDecision(last, last.reason);
    return;
  }
  if (
    evaluating &&
    source === "live" &&
    Number.isInteger(item().cameraFrames)
  ) {
    item().cameraFrames++;
    if (last.ready) item().usableFrames++;
  }
  const mustConfirm = last.confirmSubject && last.reason === "AMBIGUOUS_SUBJECT";
  if (observingSession && mustConfirm && phase !== "subject-confirmation") {
    if (run && phase === "active") item().losses++;
    feedback.cancel();
    setPhase("subject-confirmation", last.reason);
    if (run) saveDraft();
  } else if (
    ["active", "countdown", "auto-paused"].includes(phase) &&
    !last.transientLoss && (!last.trackingValid || !last.ready)
  ) {
    if (run) item().losses++;
    feedback.cancel();
    setPhase("tracking-lost", last.reason || "TRACKING_UNAVAILABLE");
    if (run) saveDraft();
  }
  ready = last.ready;
  el("studio").dataset.trackingReady = String(last.ready);
  el("studio").dataset.positionReady = String(last.positionReady);
  if (source === "live") {
    el("preview-note").hidden = true;
    el("play-preview").hidden = true;
    el("retry-tracking").hidden = true;
  }
  analyzedFrames++;
  if (ready) availableFrames++;
  if (
    !["Ready", "Calibrating"].includes(last.state) &&
    last.state !== lastCoachPhase
  ) {
    traceEvent({ tracking: last.state });
  }
  lastCoachPhase = last.state;
  if (!last.transientLoss) {
    if (observingSession && wasReady && !ready) event(mustConfirm ? "ambiguous" : "lost");
    if (mustConfirm && !wasReady && phase === "subject-confirmation" &&
      !eventCounts.has("ambiguous")) event("ambiguous");
    if ((observingSession || phase === "setup") && !wasReady && ready) {
      if (trackingInterrupted) event("recovered");
      else event(phase !== "setup" && !eventCounts.has("ready") ? "calibrated" : "ready");
      trackingInterrupted = false;
    }
    wasReady = ready;
  }
  if (phase === "waiting" && last.positionReady) {
    beginCountdown();
  } else if (phase === "tracking-lost" && last.ready) {
    if (trackingReturn !== "waiting") {
      setPhase(trackingReturn, "TRACKING_RECOVERED");
      camera.record("Tracking returned; continuing practice");
    } else if (last.positionReady) {
      setPhase("waiting", "TRACKING_RECOVERED");
      camera.record("Tracking returned before practice started");
    }
  }

  let resumedThisObservation = false;
  if (phase === "inactivity-confirmation" && (
    analyzer.config.cycles ? last.meaningfulActivity : last.holdValid
  )) {
    setPhase("active", "VALID_EXERCISE_ACTIVITY_RESUMED");
    resumedThisObservation = true;
    event("autoResume");
    saveDraft();
  }

  if (run && ["active", "auto-paused"].includes(phase)) {
    const result = activityMonitor.observe(performance.now(), {
      kind: analyzer.config.cycles ? "dynamic" : "hold",
      meaningfulMovement: last.meaningfulActivity,
      holdValid: last.holdValid,
      trackingValid: last.trackingValid && last.ready,
    });
    if (result.type === "auto-pause" && phase === "active") {
      setPhase("auto-paused", result.reason);
      event("autoPause");
      saveDraft();
    } else if (result.type === "auto-resume" && phase === "auto-paused") {
      setPhase("active", result.reason);
      resumedThisObservation = true;
      event("autoResume");
      saveDraft();
    } else if (result.type === "inactivity-confirmation" && phase === "auto-paused") {
      setPhase("inactivity-confirmation", result.reason);
      event("inactivity");
      saveDraft();
    }
  }

  const credit = recordObservation(run, movement, last, {
    active: phase === "active",
    resumed: resumedThisObservation,
  });
  const accepted = Boolean(credit.repetition);
  if (credit.repetition) event("movement");
  if (credit.targetReached) {
    frameDecision(last, "TARGET_REACHED", accepted);
    completeCurrentSet(false);
    return;
  }

  if (["waiting", "tracking-lost"].includes(phase)) {
    if (!last.positionReady) say(last.correction || framingInstruction(last.state));
  } else if (phase === "setup" && source === "live" && ready) {
    say("Tracking ready. Select Begin Practice when ready.");
  } else if (phase === "active" && last.transientLoss && !analyzer.config.cycles) {
    say("Checking tracking. Hold your position.");
  } else if (phase === "active" && !last.transientLoss) {
    if (last.correction !== correction) {
      correction = last.correction;
      correctionSince = performance.now();
    }
    const showCorrection = correction && performance.now() - correctionSince >= COACH_CONFIG.formFeedbackMs;
    const validHoldDisplay = holdStatus.update(last.holdValid, performance.now());
    if (showCorrection) {
      say(correction);
    } else if (analyzer.config.cycles) {
      const left = run.data.targets.repetitions - item().setCount;
      say(run.data.autoProgression ? left + (left === 1 ? " rep left." : " reps left.") : "Counting reps.");
    } else {
      say(last.holdValid ? (validHoldDisplay ? "Keep holding." : "Hold steady.") : validHoldDisplay ? "Checking form." : "Return to your plank.");
    }
  } else if (["auto-paused", "subject-confirmation", "inactivity-confirmation"].includes(phase)) {
    say(phaseMessage);
  } else if (phase === "manual-paused" && !restartNeeded) {
    say(phaseMessage);
  }

  frameDecision(
    last,
    last.reason,
    accepted,
  );
  const sidePoints = last.pose && analyzer.config[last.side]?.map(id => last.pose[id]);
  draw(sidePoints?.every(Boolean) ? sidePoints : null, w, h, last.pose);
  const uiNow = performance.now();
  if (el("inspector").open && uiNow - lastInspectorRender >= 250) {
    lastInspectorRender = uiNow;
    inspect();
  }
  if (accepted || (last.observedMs > 0 && uiNow - lastCountRender >= 750)) {
    lastCountRender = uiNow;
    renderCounts();
  }
}
function diagnostic() {
  return {
    version: 5,
    source,
    model: source === "live" ? "MediaPipe Pose Lite v1" : null,
    backend: stats.backend ?? null,
    initMs: stats.initMs ?? null,
    fps: stats.fps ?? null,
    latencyMs: stats.latency ?? null,
    dropped: stats.dropped ?? null,
    intervalMs: stats.interval ?? null,
    adaptiveReviews: stats.reviews ?? null,
    processed: stats.processed ?? null,
    meanLatencyMs: stats.meanLatency ?? null,
    latencyDeviationMs: stats.latencyDeviation ?? null,
    trackingAvailability: analyzedFrames
      ? availableFrames / analyzedFrames
      : null,
    trackingReady: Boolean(last?.ready),
    positionReady: Boolean(last?.positionReady),
    sessionState: phase,
    feedbackCounts: Object.fromEntries(eventCounts),
    ruleVersion: 1,
    techniqueRulesEnabled: 0,
    movement: movementReport(),
    movementEvents: movementTrace,
    camera: camera.snapshot(),
    lastRelease: camera.lastRelease ?? null,
    cameraEvents: camera.trace.map(
      ({ ms, code, reason, track, generation }) => ({
        ms,
        code,
        reason,
        track,
        generation,
      }),
    ),
  };
}
function inspect() {
  if (!el("inspector").open) return;
  if (el("movement-trace").open)
    el("movement-data").textContent = JSON.stringify(movementReport(), null, 2);
  el("vision-state").textContent =
    (!ready && last?.ready ? "Rechecking tracking" : last?.state) ??
    (source === "live" ? "Preparing camera" : "Waiting for observations");
  el("vision-angle").textContent =
    last?.angle == null
      ? "Unavailable"
      : analyzer.config.measureLabel + ": " + last.angle.toFixed(1) + "°";
  el("vision-confidence").textContent =
    last?.confidence == null
      ? "Unavailable"
      : last.confidence.toFixed(2) + " landmark visibility";
  el("vision-backend").textContent = stats.backend ?? "Unavailable";
  el("vision-speed").textContent =
    stats.latency == null
      ? "Unavailable"
      : Math.round(stats.latency) +
        " ms" +
        (stats.fps == null ? "" : " · " + stats.fps.toFixed(1) + " fps");
  if (el("technical-data").open)
    el("metrics").textContent = JSON.stringify(
      {
        ...diagnostic(),
        initialization: camera.state,
        facingMode:
          camera.stream?.getVideoTracks()[0]?.getSettings().facingMode ?? null,
        resolution:
          source === "live"
            ? [el("video").videoWidth, el("video").videoHeight]
            : null,
        tracking: last?.state ?? "Unavailable",
        measurement: analyzer.config.measureLabel,
        degrees: last?.angle ?? null,
        confidence: last?.confidence ?? null,
        points: last?.points ?? null,
        frameChangeDegrees: last?.change ?? null,
        events: trace,
        rule: evaluateRule(movement, last),
        voice: decision,
      },
      null,
      2,
    );
}
function refreshCameraTrace() {
  if (!camera.traceEnabled) return;
  el("camera-trace-data").textContent = JSON.stringify(
    {
      session: phase,
      current: camera.snapshot(),
      events: camera.trace,
    },
    null,
    2,
  );
}
el("camera-trace").ontoggle = () => {
  camera.traceEnabled = el("camera-trace").open;
  if (camera.traceEnabled) camera.record("Camera trace enabled");
  else {
    camera.trace.length = 0;
    el("camera-trace-data").textContent = "";
  }
  refreshCameraTrace();
};
setInterval(refreshCameraTrace, 500);
el("inspector").ontoggle = inspect;
el("technical-data").ontoggle = inspect;
el("movement-trace").ontoggle = inspect;
el("copy-diagnostic").onclick = async () => {
  const snapshot = JSON.stringify(diagnostic(), null, 2);
  try {
    await navigator.clipboard.writeText(snapshot);
    notice("Diagnostic report copied.");
  } catch {
    el("safe").textContent = snapshot;
    const range = document.createRange();
    range.selectNodeContents(el("safe"));
    const selection = getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    notice("Diagnostic text selected. Use your device’s Copy command.");
  }
};
el("export").onclick = () => {
  safeExport = JSON.stringify(diagnostic(), null, 2);
  el("safe").textContent = safeExport;
  el("download").hidden = false;
};
el("download").onclick = () => {
  const url = URL.createObjectURL(
    new Blob([safeExport], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "lockin-diagnostics.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
let cameraStarting = false;
async function startCamera(switchDevice = false) {
  if (
    run?.demo ||
    cameraStarting ||
    (camera.stream && !restartNeeded && !switchDevice)
  )
    return;
  const device = el("device").value;
  cameraStarting = true;
  el("camera").disabled = true;
  if (source === "sample") stop("Switch from sample to camera");
  else
    suspendPractice(
      switchDevice ? "Camera device switch" : "Camera start or restart",
    );
  eventCounts.clear();
  analyzedFrames = availableFrames = 0;
  event("setup");
  restartNeeded = false;
  source = "live";
  render();
  el("source").textContent = "Live camera";
  el("stop").textContent = "Stop camera";
  el("stop").disabled = false;
  cameraStatus("Starting camera...");
  const starting = camera.start(device);
  const requestedGeneration = camera.gen;
  try {
    await starting;
  } finally {
    cameraStarting = false;
    render();
  }
  if (camera.gen !== requestedGeneration || !camera.stream) return;
  try {
    const generation = camera.gen;
    const list = await navigator.mediaDevices.enumerateDevices();
    if (camera.gen !== generation || !camera.stream) return;
    const selected = camera.stream.getVideoTracks()[0].getSettings().deviceId;
    el("device").replaceChildren(
      new Option("Front or default camera", "front"),
      new Option("Rear camera if available", "rear"),
      ...list
        .filter((d) => d.kind === "videoinput")
        .map((d, i) => new Option(d.label || "Camera " + (i + 1), d.deviceId)),
    );
    el("device").value =
      selected && list.some((d) => d.deviceId === selected)
        ? selected
        : camera.stream.getVideoTracks()[0].getSettings().facingMode ===
            "environment"
          ? "rear"
          : "front";
  } catch {}
}
el("camera").onclick = () => startCamera();
el("launch-camera").onclick = () => {
  el("camera").click();
  el("studio").scrollIntoView({block:"start"});
};
el("play-preview").onclick = () => camera.resumeVideo();
el("retry-tracking").onclick = () => {
  el("retry-tracking").hidden = true;
  camera.retryInference?.();
};
el("device").onchange = () => {
  if (source === "live") startCamera(true);
};
el("stop").onclick = () => {
  interrupt(
    run ? "Camera off. Restart the camera to resume, or end practice to save your progress." : "Camera off. Start the camera to begin practice.",
    "Explicit Stop Camera",
  );
  el("stop").textContent = "Stop camera";
  el("stop").disabled = true;
  render();
};
el("sample").onclick = () => {
  if (run) return;
  stop("Sample demo selected");
  eventCounts.clear();
  analyzedFrames = availableFrames = 0;
  source = "sample";
  el("stop").textContent = "Stop sample";
  el("source").textContent = "Demo Data · Sample playback";
  el("stop").disabled = false;
  render();
  demoElapsed = 0;
  samplePaused = false;
  const pauseDemo = el("sample-pause"),
    rewind = el("sample-rewind");
  pauseDemo.hidden = rewind.hidden = false;
  pauseDemo.textContent = "Pause sample";
  pauseDemo.onclick = () => {
    samplePaused = !samplePaused;
    pauseDemo.textContent = samplePaused ? "Play sample" : "Pause sample";
    if (samplePaused && phase === "active") setPhase("paused");
    analyzer.reset();
    ready = false;
    render();
  };
  rewind.onclick = () => {
    if (phase === "active") setPhase("manual-paused", "SAMPLE_REWIND");
    analyzer.reset();
    ready = false;
    demoElapsed = 0;
  };
  demoTimer = setInterval(() => {
    if (samplePaused) return;
    demoElapsed += 100;
    observe(sample(movement, demoElapsed), demoElapsed, 640, 480, { backend: "Synthetic fixture" });
  }, 100);
};
el("mirror").onchange = () =>
  el("video").parentElement.classList.toggle("mirrored", el("mirror").checked);
function leave(reason) {
  stopMusic();
  interrupt("Practice paused. Restart the camera when ready.", reason);
}
document.addEventListener("visibilitychange", () => {
  if (document.hidden) leave("Page hidden");
});
window.addEventListener("pagehide", () => leave("Page left"));
screen.orientation?.addEventListener("change", () => {
  if (source === "live") {
    recoverTracking("Orientation changed");
    say("Orientation changed. Checking your framing.");
  }
});
function lesson(id) {
  acceptFramesAfter = performance.now();
  movementDecision = null;
  movement = Number(id);
  el("move").value = id;
  updateMetrics();
  refreshCharacter();
  feedback.cancel();
  last = null;
  analyzer = new Analyzer(id);
  ready = false;
  wasReady = false;
  clearOverlay();
  renderLesson();
}
function renderLesson() {
  const ex = library.find((x) => x.id === movement);
  if (!ex) return;
  const box = el("lesson");
  box.replaceChildren();
  if (ex.media_url) {
    const media = document.createElement(
      ex.media_type === "mp4" ? "video" : "img",
    );
    media.src = ex.media_url;
    media.alt = ex.name + " demonstration";
    if (media.tagName === "VIDEO") media.controls = true;
    box.append(media);
  }
  const ol = document.createElement("ol");
  for (const line of Array.isArray(ex.instructions)
    ? ex.instructions
    : [ex.instructions]) {
    const li = document.createElement("li");
    li.textContent = line;
    ol.append(li);
  }
  box.append(ol);
}
el("move").onchange = () => {
  lesson(el("move").value);
  event("selection");
};
el("mode").onchange = () => {
  updateMetrics();
  el("planner").hidden = el("mode").value !== "Exercise";
  if (el("mode").value === "Learn") event("learn");
};
el("automatic-progression").onchange = () => render();
for (const id of ["target-sets", "target-repetitions", "target-hold"]) el(id).oninput = renderCounts;
el("movement-lesson").ontoggle = () => {
  if (el("movement-lesson").open && library.length && !run) event("learn");
};
function plannedSequence() {
  if (el("mode").value === "Exercise" && el("sequence-type").value === "mixed")
    return [...sequence];
  return [movement];
}
el("sequence-type").onchange = () => {
  el("mix-editor").hidden = el("sequence-type").value !== "mixed";
  updateMetrics();
};
function updateMetrics() {
  const plan = run?.data.sequence || plannedSequence();
  const ids = plan.length ? plan : [movement];
  el("target-hold").closest(".target-metric").hidden = !ids.some(id => !movements[id].cycles);
  el("target-repetitions").closest(".target-metric").hidden = !ids.some(id => movements[id].cycles);
}
for (const input of document.querySelectorAll(".coach-targets input[type=number]")) {
  const label = input.closest("label");
  const name = label.textContent.trim();
  label.htmlFor = input.id;
  const metric = document.createElement("div");
  metric.className = "target-metric";
  label.before(metric);
  metric.append(label);
  const step = direction => {
    const control = button(direction > 0 ? "+" : "−", () => {
      if (direction > 0) input.stepUp();
      else input.stepDown();
      input.dispatchEvent(new Event("input",{bubbles:true}));
      input.dispatchEvent(new Event("change",{bubbles:true}));
    });
    control.type = "button";
    control.setAttribute("aria-label",(direction > 0 ? "Increase " : "Decrease ") + name);
    control.disabled = input.disabled;
    new MutationObserver(()=>control.disabled=input.disabled).observe(input,{attributes:true,attributeFilter:["disabled"]});
    return control;
  };
  metric.append(step(-1),step(1));
}
updateMetrics();
function listSequence() {
  updateMetrics();
  el("sequence").replaceChildren(
    ...sequence.map((id, i) => {
      const li = document.createElement("li");
      li.textContent = movements[id].name + " ";
      li.draggable = true;
      li.ondragstart = (e) => e.dataTransfer.setData("text/plain", String(i));
      li.ondragover = (e) => e.preventDefault();
      li.ondrop = (e) => {
        e.preventDefault();
        const value = e.dataTransfer.getData("text/plain");
        if (/^\d+$/.test(value)) {
          sequence = reorder(sequence, Number(value), i);
          listSequence();
        }
      };
      for (const [name, step] of [
        ["Move up", -1],
        ["Move down", 1],
      ]) {
        const j = i + step,
          b = button(name, () => {
            [sequence[i], sequence[j]] = [sequence[j], sequence[i]];
            listSequence();
          });
        b.disabled = j < 0 || j >= sequence.length;
        li.append(b);
      }
      li.append(
        button("Remove", () => {
          sequence.splice(i, 1);
          listSequence();
        }),
      );
      return li;
    }),
  );
}
el("add").onclick = () => {
  if (sequence.length < 24) sequence.push(movement);
  listSequence();
};
function formatClock(ms) {
  const seconds = Math.floor(ms / 1000);
  return Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");
}
function renderCounts() {
  const current = run && item();
  const timed = !analyzer.config.cycles;
  const total = run?.data.items.reduce((sum, entry) => sum + entry.ms, 0) ?? 0;
  el("live-exercise").textContent = analyzer.config.name;
  const value = String(
    timed ? formatClock(current?.setObserved ?? current?.observed ?? 0) : (current?.setCount ?? current?.count ?? 0),
  );
  el("live-value").textContent = value;
  el("live-value").dataset.length = value.length > 2 ? "long" : "short";
  el("live-unit").textContent = timed
    ? "Valid hold time in this set"
    : "Reps detected";
  const targets = run?.data.targets ?? normalizeTargets({
    repetitions: el("target-repetitions").value, sets: el("target-sets").value,
    holdSeconds: el("target-hold").value,
  });
  const autoProgression = run?.data.autoProgression ?? el("automatic-progression").checked;
  el("target-progress").textContent = autoProgression
    ? timed
      ? "Target: " + targets.holdSeconds + " seconds"
      : "Target: " + targets.repetitions + " reps"
    : "Open-ended practice";
  el("live-total").textContent = timed
    ? "Total hold · " + formatClock(current?.observed ?? 0)
    : "Total reps · " + (current?.count ?? 0);
  const setNumber = (current?.sets ?? 0) + (run && !run.setOpen ? 0 : 1);
  el("live-set").textContent = autoProgression ? setNumber + " of " + targets.sets : setNumber;
  el("live-total").hidden = !current?.sets;
  el("live-time").textContent = formatClock(total);
  el("live-adjustment").hidden = !current?.adjust;
  if (current?.adjust)
    el("live-adjustment").textContent = "Manual adjustment " + current.adjust;
}
// Sample data remains a clearly labeled, non-saving demonstration.
function practiceSourceAvailable() {
  return !restartNeeded && (source === "sample" ||
    (source === "live" && !cameraStarting &&
      camera.stream?.getVideoTracks().some(track => track.readyState === "live")));
}
function render() {
  previewButtons();
  const practicing = Boolean(run && phase !== "summary");
  el("studio").dataset.phase = phase;
  el("state-label").textContent = STATUS[phase];
  el("state-label").hidden = ["setup", "manual-paused", "inactivity-confirmation"].includes(phase);
  el("rest-clock").textContent = formatClock(Math.max(0, Math.ceil((restDeadline - performance.now()) / 1000)) * 1000);
  el("status").setAttribute("data-state", phase);
  el("smart-countdown").hidden = phase !== "countdown";
  el("confirm-subject").hidden = phase !== "subject-confirmation";
  el("confirm-continue").hidden = phase !== "inactivity-confirmation";
  el("confirm-continue").textContent = "Continue Practice";
  document.body.classList.toggle("coach-practicing", practicing);
  el("camera").hidden =
    phase === "summary" ||
    Boolean(run?.demo) ||
    (cameraStarting && source === "live") ||
    Boolean(camera.stream);
  el("camera").disabled = cameraStarting;
  el("launch-camera").hidden = el("camera").hidden || source !== "off";
  el("launch-camera").textContent = restartNeeded ? "Restart camera" : "Start camera";
  el("camera-guide").hidden = source !== "off";
  el("camera-guide").textContent = restartNeeded ? "Check camera permissions, then select Restart camera." : "Position your device so your whole body fits in the frame.";
  el("camera").textContent = restartNeeded ? "Restart camera" : "Start camera";
  el("pause").hidden = phase !== "active";
  el("begin").hidden = !["setup", "manual-paused"].includes(phase) || !practiceSourceAvailable();
  el("setup-controls").hidden = el("camera").hidden && el("begin").hidden;
  el("end").hidden = !practicing;
  el("set").hidden = phase !== "active";
  el("camera").classList.toggle("primary-action", restartNeeded);
  el("set").textContent = !run?.data.autoProgression ? "Finish Set" : "Finish Set Early";
  el("between-sets").hidden = phase !== "resting";
  el("studio").hidden = phase === "summary";
  el("device").disabled = cameraStarting;
  const running = Boolean(run);
  for (const id of ["mode", "move", "add", "sample", "save-preset", "target-sets", "target-repetitions", "target-hold", "target-rest", "automatic-progression"])
    el(id).disabled = running;
  el("target-repetitions").disabled = running || !el("automatic-progression").checked;
  el("target-hold").disabled = running || !el("automatic-progression").checked;
  el("open-ended-help").hidden = el("automatic-progression").checked;
  el("discard").disabled = false;
  el("planner").hidden = running || el("mode").value !== "Exercise";
  el("begin").disabled = !practiceSourceAvailable() || (source === "sample" && samplePaused);
  el("begin").textContent = phase === "setup" ? (source === "sample" ? "Play Demo Data" : "Begin Practice") : "Resume Practice";
  for (const id of ["pause"]) el(id).disabled = phase !== "active";
  el("set").disabled = !run?.setOpen || phase !== "active";
  el("next").disabled = !running || phase === "summary";
  el("end").disabled = !running || phase === "summary";
  el("persona").disabled = ["active", "summary", "countdown"].includes(phase);
  el("skip-rest").hidden = phase !== "resting";
  el("extend-rest").hidden = phase !== "resting";
  if (phase === "resting") {
    const nextIndex = run.data.index + Number(restPurpose === "exercise");
    const nextName = movements[run.data.sequence[nextIndex]].name;
    const nextSet = run.data.items[nextIndex].sets + 1;
    el("rest-message").textContent = (restPurpose === "manual" ? "Return to " : "Up next · ")
      + nextName + " · Set " + nextSet + ". Get into position after rest.";
  }
  el("rest-clock").hidden = phase !== "resting";
  el("next").hidden = phase !== "resting" || restPurpose === "exercise" || run.data.index + 1 >= run.data.sequence.length;
  el("summary").hidden = phase !== "summary";
  renderCounts();
}
const settings = el("coach-settings");
el("open-settings").onclick = () => settings.showModal();
el("close-settings").onclick = () => settings.close();
el("sample").addEventListener("click", () => settings.close());
el("stop").addEventListener("click", () => settings.close());
settings.addEventListener("click", (event) => {
  if (event.target === settings) {
    const rect = settings.getBoundingClientRect();
    if (
      event.clientX < rect.left ||
      event.clientX > rect.right ||
      event.clientY < rect.top ||
      event.clientY > rect.bottom
    )
      settings.close();
  }
});
el("begin").onclick = () => {
  if (!practiceSourceAvailable() || (source === "sample" && samplePaused)) {
    say("Start or restart the camera before beginning practice.");
    return;
  }
  if (run) {
    confirmContinue();
    return;
  }
  trace = [];
  feedback.recent.clear();
  const seq = plannedSequence();
  if (!seq.length) {
    say("Add a movement to your mixed session first.");
    return;
  }
  const targets = normalizeTargets({
    sets: el("target-sets").value,
    repetitions: el("target-repetitions").value,
    holdSeconds: el("target-hold").value,
    restSeconds: el("target-rest").value,
  });
  el("target-sets").value = targets.sets;
  el("target-repetitions").value = targets.repetitions;
  el("target-hold").value = targets.holdSeconds;
  el("target-rest").value = targets.restSeconds;
  run = {
    id: crypto.randomUUID(),
    revision: 0,
    demo: source === "sample",
    setOpen: true,
    data: {
      mode: el("mode").value,
      startedAt: new Date().toISOString(),
      autoProgression: el("automatic-progression").checked,
      sequence: seq,
      targets,
      items: seq.map(() => ({
        count: 0,
        setCount: 0,
        adjust: 0,
        sets: 0,
        ms: 0,
        observed: 0,
        setObserved: 0,
        losses: 0,
        cameraFrames: 0,
        usableFrames: 0,
      })),
      index: 0,
      persona: el("persona").value,
      notes: "",
    },
  };
  if (movement !== seq[0]) lesson(seq[0]);
  movementTrace.length = 0;
  movementDecision = null;
  if (source === "sample") {
    demoElapsed = 0;
    analyzer.reset();
  }
  run.setOpen = true;
  setPhase("waiting", "PRACTICE_ARMED");
  event("armed");
  say(phaseMessage);
  saveDraft();
};
el("pause").onclick = () => {
  setPhase("manual-paused", "USER_PAUSED");
  event("pause");
  saveDraft();
};
el("set").onclick = () => {
  completeCurrentSet(true);
};
el("skip-rest").onclick = () => finishRest();
el("extend-rest").onclick = () => {
  if (phase !== "resting") return;
  restDeadline = (restDeadline ?? performance.now()) + 15000;
  say("15 seconds added to your rest.");
};
el("confirm-continue").onclick = () => confirmContinue();
el("confirm-subject").onclick = () => confirmContinue();
el("next").onclick = () => {
  if (run.data.index + 1 >= run.data.sequence.length) {
    finish();
    return;
  }
  run.setOpen = false;
  const nextIndex = run.data.index + 1;
  run.data.index = nextIndex;
  run.setOpen = true;
  lesson(run.data.sequence[nextIndex]);
  setPhase("waiting", "USER_FINISHED_MOVEMENT");
  event("transition");
  render();
  saveDraft();
};
function finish(restoring = false, completed = false) {
  settings.close();
  stopMusic();
  stop("Session ended");
  el("inspector").open = false;
  setPhase("summary");
  const allSetsDone = run.data.autoProgression && run.data.items.every(entry => entry.sets >= run.data.targets.sets);
  completed = allSetsDone && (restoring ? run.data.completed ?? true : completed);
  run.data.completed = Boolean(completed);
  el("summary-title").textContent = run.demo ? "Sample practice" : completed ? "Workout complete!" : "Review your practice";
  phaseMessage = completed
    ? "Workout complete. Review and save your session."
    : "Practice ended before all targets were complete. Review the partial session or discard it.";
  say(phaseMessage);
  if (!restoring) event(completed ? "complete" : "end");
  el("notes").value = run.data.notes;
  el("notes").onchange = () => {
    run.data.notes = el("notes").value;
    saveDraft();
  };
  el("summary-text").textContent =
    (run.demo ? "Sample data only. This practice won’t be saved. " : completed ? "" : "Practice ended early. ") +
    run.data.items.map((entry, index) => {
      const exercise = movements[run.data.sequence[index]];
      const result = exercise.cycles
        ? entry.count + (entry.count === 1 ? " rep detected" : " reps detected")
        : formatClock(entry.observed) + " held";
      const adjustment = entry.adjust
        ? ", manual adjustment " + (entry.adjust > 0 ? "+" : "") + entry.adjust
        : "";
      return exercise.name + ": " + result + adjustment + ", " +
        entry.sets + (entry.sets === 1 ? " set" : " sets") + " finished. " +
        formatClock(entry.ms) + " active.";
    }).join(" ");
  el("notes").closest("label").hidden = run.demo;
  el("save").hidden = run.demo;
  el("discard").classList.toggle("close-sample", run.demo);
  el("save").disabled = run.demo;
  el("summary-title").focus();
  el("discard").textContent = run.demo ? "Close Sample" : "Discard Practice";
  if (!restoring) saveDraft();
}
el("end").onclick = () => finish();
async function api(body) {
  const headers = {
    "X-LockIn-Coach": document.querySelector('meta[name="coach-context"]')
      .content,
  };
  const res = await fetch(
    "/api/coach",
    body
      ? {
          method: "POST",
          headers: { ...headers, "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : { cache: "no-store", headers },
  );
  if ([401, 403].includes(res.status)) {
    stopMusic();
    stop("Account authorization changed");
    location.replace("/");
    throw Error("Sign in again.");
  }
  if (!res.ok)
    throw Error(
      res.status === 409
        ? "This record changed in another tab. Reload to recover the latest version."
        : "Unable to access Coach records. Check your connection and login.",
    );
  return res.json();
}
// Keep at most one request in flight and one latest snapshot. Save/discard
// await the same drain promise so a slower draft cannot overwrite completion.
let pendingDraft = null;
let draining = false;
function saveDraft() {
  if (!run || run.demo) return;
  pendingDraft = {
    session: run,
    data: {
      ...structuredClone(run.data),
      resumeAt: phase === "summary" ? "summary" : "paused",
      setOpen: Boolean(run.setOpen),
    },
  };
  lastSave = performance.now();
  if (draining) return;
  draining = true;
  writeQueue = (async () => {
    try {
      while (pendingDraft) {
        const { session, data } = pendingDraft;
        pendingDraft = null;
        if (run !== session) continue;
        const result = await api({
          op: "put",
          kind: "draft",
          id: session.id,
          revision: session.revision,
          data,
        });
        session.revision = result.revision;
      }
    } catch (error) {
      pendingDraft = null;
      notice(error.message);
    } finally {
      draining = false;
    }
  })();
}
setInterval(updateTimers, 100);
function done() {
  el("save").disabled = false;
  trace = [];
  decision = "";
  feedback.recent.clear();
  stop("Practice review closed");
  run = null;
  clock = null;
  lifecycle.reset();
  say("Start the camera to begin practice.");
  el("feedback").textContent = "";
  phase = lifecycle.state;
  lifecycle.countdownUntil = null;
  restDeadline = null;
  restPurpose = null;
  activityMonitor.reset();
  render();
  reload();
}
el("save").onclick = async () => {
  if (!run || run.demo) return;
  el("save").disabled = true;
  el("discard").disabled = true;
  try {
    await writeQueue;
    run.data.notes = el("notes").value;
    await api({
      op: "put",
      id: run.id,
      revision: run.revision,
      kind: "session",
      data: run.data,
    });
    done();
    event("saved");
  } catch (e) {
    notice(e.message);
    el("save").disabled = false;
    el("discard").disabled = false;
  }
};
el("discard").onclick = async () => {
  if (!run.demo && !confirm("Discard this practice and its saved progress?")) return;
  el("save").disabled = true;
  el("discard").disabled = true;
  try {
    await writeQueue;
    if (run.revision)
      await api({
        op: "delete",
        id: run.id,
        revision: run.revision,
        kind: "draft",
      });
    done();
  } catch (e) {
    notice(e.message);
    el("save").disabled = run.demo;
    el("discard").disabled = false;
  }
};
async function act(body) {
  try {
    await api(body);
    await reload();
    return true;
  } catch (e) {
    notice(e.message);
    return false;
  }
}
el("save-preset").onclick = async () => {
  const name = el("preset-name").value.trim();
  if (!name) return notice("Enter a configuration name.");
  const configured = plannedSequence();
  if (!configured.length) return notice("Add a movement before saving.");
  el("save-preset").disabled = true;
  const saved = await act({
    op: "put",
    kind: "preset",
    id: preset?.id ?? crypto.randomUUID(),
    revision: preset?.revision ?? 0,
    data: { name, sequence: configured },
  });
  if (saved) {
    preset = null;
    el("preset-name").value = "";
    notice("Configuration saved.");
  }
  el("save-preset").disabled = Boolean(run);
};
let favoriteResetTimer = null;
function resetFavoriteState() {
  if (favoriteResetTimer) {
    clearTimeout(favoriteResetTimer);
    favoriteResetTimer = null;
  }
  el("favorite").disabled = false;
  el("favorite").dataset.state = "default";
  el("favorite-label").textContent = "Save coach preferences";
  el("favorite").querySelector(".coach-save-spinner").hidden = true;
  el("favorite").querySelector(".coach-save-check").hidden = true;
  const status = el("favorite-status");
  status.textContent = "";
  status.dataset.state = "";
}
el("favorite").onclick = async () => {
  if (el("favorite").disabled) return;
  if (favoriteResetTimer) clearTimeout(favoriteResetTimer);
  el("favorite").disabled = true;
  el("favorite").dataset.state = "saving";
  el("favorite-label").textContent = "Saving...";
  el("favorite").querySelector(".coach-save-spinner").hidden = false;
  el("favorite").querySelector(".coach-save-check").hidden = true;
  el("favorite-status").textContent = "";
  el("favorite-status").dataset.state = "";
  try {
    const result = await api({
      op: "put",
      kind: "preferences",
      id: "preferences",
      revision: records.find((r) => r.kind === "preferences")?.revision ?? 0,
      data: {
        persona: el("persona").value,
        voice: el("voice").value,
        volume: Number(el("volume").value),
      },
    });
    records = records.filter((record) => record.kind !== "preferences");
    records.push({ kind: "preferences", revision: result.revision, data: {
      persona: el("persona").value,
      voice: el("voice").value,
      volume: Number(el("volume").value),
    } });
    await reload();
    el("favorite").disabled = false;
    el("favorite").dataset.state = "success";
    el("favorite-label").textContent = "Preferences saved";
    el("favorite").querySelector(".coach-save-spinner").hidden = true;
    el("favorite").querySelector(".coach-save-check").hidden = false;
    const status = el("favorite-status");
    status.textContent = "Your coach settings are up to date.";
    status.dataset.state = "success";
    favoriteResetTimer = setTimeout(() => {
      resetFavoriteState();
    }, 3000);
  } catch (error) {
    el("favorite").disabled = false;
    el("favorite").dataset.state = "error";
    el("favorite-label").textContent = "Save coach preferences";
    el("favorite").querySelector(".coach-save-spinner").hidden = true;
    el("favorite").querySelector(".coach-save-check").hidden = true;
    el("favorite-status").textContent = "Couldn't save preferences. Please try again.";
    el("favorite-status").dataset.state = "error";
  }
};
el("persona").onchange = () => {
  if (el("favorite").dataset.state === "success" || el("favorite").dataset.state === "error") resetFavoriteState();
  previewButtons();
  feedback.cancel();
  if (run) {
    run.data.persona = el("persona").value;
    saveDraft();
  }
};
el("voice").onchange = () => {
  if (el("favorite").dataset.state === "success" || el("favorite").dataset.state === "error") resetFavoriteState();
  feedback.cancel();
  previewButtons();
};
function editedTime(raw) {
  if (!raw) return "";
  const iso = raw.replace(" ","T");
  const date = new Date(/Z$|[+-]\d\d:\d\d$/.test(iso) ? iso : iso+"Z");
  if (!Number.isFinite(date.getTime())) return "";
  const today = new Date();
  const yesterday = new Date();
  yesterday.setDate(today.getDate()-1);
  const day = date.toDateString() === today.toDateString() ? "today"
    : date.toDateString() === yesterday.toDateString() ? "yesterday"
    : date.toLocaleDateString(undefined,{dateStyle:"medium"});
  return "Last edited "+day+" at "+date.toLocaleTimeString(undefined,{timeStyle:"short"});
}
function showRecords() {
  el("drafts").replaceChildren();
  el("presets").replaceChildren();
  for (const r of records) {
    if (!["preset", "draft"].includes(r.kind)) continue;
    const d = r.data,
      div = document.createElement("div");
    const del = button("Delete", () => {
      if (confirm("Delete this Coach record?"))
        act({ op: "delete", id: r.id, kind: r.kind, revision: r.revision });
    });
    if (r.kind === "preset") {
      div.textContent = d.name + " ";
      div.append(
        button("Use / edit", () => {
          sequence = [...d.sequence];
          preset = r;
          el("sequence-type").value = sequence.length > 1 ? "mixed" : "single";
          el("sequence-type").onchange();
          el("preset-name").value = d.name;
          lesson(sequence[0]);
          listSequence();
        }),
        del,
      );
      el("presets").append(div);
    }
    if (r.kind === "draft" && r.id !== run?.id) {
      const info = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = "Unfinished session";
      const when = document.createElement("small");
      when.textContent = editedTime(r.updated);
      info.append(title,d.sequence.map(id => movements[id].name).join(" + ")+" · "+(d.mode === "Exercise" ? "Train" : "Learn")+" mode",when);
      del.setAttribute("aria-label","Delete unfinished session");
      del.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></svg>';
      div.append(
        info, button("Resume", () => {
          if (run) return;
          stop("Draft selected");
          run = {
            id: r.id,
            revision: r.revision,
            data: structuredClone(d),
            demo: false,
            setOpen: d.setOpen ?? false,
          };
          delete run.data.setOpen;
          run.data.autoProgression = typeof run.data.autoProgression === "boolean"
            ? run.data.autoProgression
            : Boolean(run.data.targets);
          run.data.targets = normalizeTargets(run.data.targets);
          for (const savedItem of run.data.items) {
            savedItem.setCount = Number.isInteger(savedItem.setCount) ? savedItem.setCount : 0;
            savedItem.setObserved = Number.isInteger(savedItem.setObserved) ? savedItem.setObserved : 0;
          }
          if (!run.setOpen) {
            if (run.data.items[run.data.index].sets >= run.data.targets.sets && run.data.index + 1 < run.data.sequence.length)
              run.data.index++;
            run.setOpen = true;
          }
          el("target-sets").value = run.data.targets.sets;
          el("target-repetitions").value = run.data.targets.repetitions;
          el("target-hold").value = run.data.targets.holdSeconds;
          el("target-rest").value = run.data.targets.restSeconds;
          el("automatic-progression").checked = run.data.autoProgression;
          el("mode").value = d.mode;
          if (
            Array.from(el("persona").options).some((o) => o.value === d.persona)
          )
            el("persona").value = d.persona;
          else {
            el("persona").value = "Alex";
            run.data.persona = "Alex";
            notice("Saved coach unavailable. Resuming with Alex.");
          }
          lesson(d.sequence[d.index]);
          const review = d.resumeAt === "summary";
          delete run.data.resumeAt;
          setPhase("manual-paused", "DRAFT_RESTORED_SAFELY");
          if (!review) {
            restartNeeded = true;
            say("Restart the camera to resume, or end practice to save your progress.");
            render();
          }
          if (review) finish(true);
          showRecords();
        }),
        del,
      );
      el("drafts").append(div);
    }
  }
}
async function reload() {
  try {
    records = (await api()).records;
    previewButtons();
    showRecords();
  } catch (e) {
    notice(e.message);
  }
}
async function init() {
  render();
  try {
    feedback.assets = await (await fetch("/static/coach/assets.json")).json();
  } catch {
    notice("Character clips unavailable. Text coaching is ready.");
  }
  previewButtons();
  await reload();
  const prefs = records.find((r) => r.kind === "preferences");
  if (prefs) {
    if (
      Array.from(el("persona").options).some(
        (o) => o.value === prefs.data.persona,
      )
    )
      el("persona").value = prefs.data.persona;
    el("voice").value = prefs.data.voice;
    el("volume").value = prefs.data.volume ?? 0.8;
    feedback.volume = Number(el("volume").value);
    previewButtons();
  }
  feedback.event("welcome", el("persona").value, "Off");
  try {
    const res = await fetch("/api/library");
    if (!res.ok) throw Error();
    library = (await res.json()).exercises;
    if (!run && source === "off") lesson(movement);
    else renderLesson();
  } catch {
    notice("Could not load movement demonstrations.");
  }
}
if (window.BroadcastChannel) {
  const auth = new BroadcastChannel("lockin-auth");
  auth.onmessage = (e) => {
    if (e.data === "logout") {
      stopMusic();
      stop("Account logged out in another tab");
      location.replace("/");
    }
  };
}
window.addEventListener("pageshow", (e) => {
  if (e.persisted) location.reload();
});
init().then(() => {
  if (location.hash === "#sample" && !run) {
    el("sample").click();
    el("studio").scrollIntoView({block:"start"});
  }
});

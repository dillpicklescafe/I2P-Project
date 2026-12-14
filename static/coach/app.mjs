import { canTransition, reorder } from "./session.mjs";
import { skeleton } from "./skeleton.mjs";
import { evaluateRule } from "./rules.mjs";
import { drawProgress, trackingLabel } from "./progress.mjs";
import { Camera } from "./camera.mjs";
import { Analyzer, movements, sample } from "./analysis.mjs";
import {
  Feedback,
  characters,
  recordedCoaches,
  textCoaches,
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
let lastCoachPhase = null,
  acceptFramesAfter = 0,
  frameSize = null,
  availableFrames = 0,
  analyzedFrames = 0;
const eventCounts = new Map();
let trackingInterrupted = false;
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
  if (musicOn) stopMusic();
  else {
    musicOn = true;
    music.start();
    el("music").setAttribute("aria-pressed", "true");
  }
};
el("shuffle").onclick = () => music.changeTrack(1, true);
el("volume").oninput = () => {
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
  const favorite = records.find((record) => record.kind === "preferences")?.data
    .persona;
  for (const card of el("characters").children) {
    const preview = card.querySelector("[data-preview]");
    if (preview) preview.disabled = ["active", "summary"].includes(phase);
    const select = card.querySelector("[data-select]");
    if (!select) continue;
    select.disabled = ["active", "summary"].includes(phase);
    select.setAttribute(
      "aria-pressed",
      String(card.dataset.persona === el("persona").value),
    );
    const title = card.querySelector("h3");
    title.textContent =
      card.dataset.persona +
      (card.dataset.persona === favorite ? " · Favorite" : "");
  }
  el("preview-voice").disabled =
    phase === "active" || !feedback.assets[el("persona").value]?.ready;
  el("random").disabled =
    ["active", "summary"].includes(phase) ||
    !recordedCoaches(feedback.assets).length;
}
el("preview-voice").onclick = () => {
  feedback.cancel();
  feedback.event("ready", el("persona").value, "Guided", { preview: true });
};
el("random").onclick = () => {
  const options = recordedCoaches(feedback.assets);
  if (options.length) {
    el("persona").value = options[Math.floor(Math.random() * options.length)];
    el("persona").onchange();
  }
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
      el("stop").disabled = false;
      el("stop").textContent = "Continue without camera";
      suspendPractice(reason);
    } else {
      recoverTracking(reason);
    }
    cameraStatus(message);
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
function resetPreview() {
  trackingInterrupted = false;
  frameSize = null;
  lastCoachPhase = null;
  ready = wasReady = false;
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
  if (phase === "active" && !recovering) {
    tickClock();
    clock = null;
    recovering = true;
    item().losses++;
    camera.record("Tracking suspended: " + reason);
    saveDraft();
  }
  feedback.cancel();
  analyzer.reset();
  ready = wasReady = false;
  acceptFramesAfter = performance.now();
  clearOverlay();
}
function suspendPractice(reason) {
  feedback.cancel();
  resetPreview();
  acceptFramesAfter = performance.now();
  if (phase === "active") {
    item().losses++;
    setPhase("paused", reason);
    saveDraft();
  }
}
function interrupt(message, reason) {
  const needsRestart = source === "live";
  stop(reason);
  if (phase === "active") {
    setPhase("paused", reason);
    saveDraft();
  }
  if (needsRestart) {
    restartNeeded = true;
    el("stop").textContent = "Continue without camera";
    el("stop").disabled = false;
  }
  say(message);
  render();
}
function setPhase(next, reason = "Practice control") {
  if (!canTransition(phase, next)) return;
  tickClock();
  camera.record("Session " + phase + " -> " + next + " " + reason);
  phase = next;
  recovering = false;
  acceptFramesAfter = performance.now();
  clock = next === "active" ? performance.now() : null;
  if (next === "active") analyzer.beginActive();
  else analyzer.reset();
  ready = false;
  wasReady = false;
  render();
  inspect();
}
function tickClock() {
  if (run && clock !== null) {
    const now = performance.now();
    item().ms += Math.round(now - clock);
    clock = now;
  }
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
  if (frameSize && (w !== frameSize[0] || h !== frameSize[1])) analyzer.reset();
  frameSize = [w, h];
  stats = metrics;
  const evaluating = phase === "active";
  // A second participant or a sudden jump breaks continuity. Only the user
  // can confirm that the remaining person is the intended participant.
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
  const mustConfirm =
    last.confirmSubject &&
    ["AMBIGUOUS_SUBJECT", "SUBJECT_POSITION_JUMP"].includes(last.reason);
  if (evaluating && mustConfirm) {
    if (!recovering) item().losses++;
    setPhase("paused", last.reason);
    saveDraft();
  } else if (
    evaluating &&
    !last.ready &&
    (wasReady || last.confirmSubject) &&
    source === "live" &&
    !recovering
  ) {
    // Preserve the analyzer's subject checks across transient landmark loss.
    tickClock();
    clock = null;
    recovering = true;
    item().losses++;
    camera.record("Tracking suspended: " + last.reason);
    saveDraft();
  }
  if (recovering && last.ready && phase === "active") {
    recovering = false;
    analyzer.beginActive();
    clock = performance.now();
    camera.record("Tracking resumed automatically");
  }
  ready = last.ready;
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
  const changed = lastCoachPhase !== last.state;
  lastCoachPhase = last.state;
  if (
    !ready &&
    [
      "Move into view",
      "Adjust framing",
      "Multiple people in view",
      "Recheck camera framing",
    ].includes(last.state) &&
    changed &&
    !wasReady
  )
    event(
      {
        "Move into view": "frame",
        "Adjust framing": "visibility",
        "Multiple people in view": "ambiguous",
        "Recheck camera framing": "calibrate",
      }[last.state],
    );
  if (changed && last.state === "Measurement unavailable") event("uncertain");
  if (wasReady !== ready) {
    const completedCalibration =
      ready && !eventCounts.has("ready") && phase !== "setup";
    const recovered = ready && trackingInterrupted;
    if (ready) trackingInterrupted = false;
    event(
      ready
        ? recovered
          ? "recovered"
          : completedCalibration
            ? "calibrated"
            : "ready"
        : poses.length > 1
          ? "ambiguous"
          : "lost",
    );
    if (!ready && phase === "active" && source === "sample") item().losses++;
  }
  wasReady = ready;
  const accepted = Boolean(phase === "active" && last.ready && last.event);
  if (phase === "active") {
    item().observed += Math.round(last.observedMs);
    if (accepted) {
      item().count++;
      event("movement");
    }
  }
  frameDecision(
    last,
    last.reason === "PRACTICE_INACTIVE"
      ? "SESSION_" + phase.toUpperCase()
      : last.reason,
    accepted,
  );
  say(
    phase === "setup" && ready && source === "live"
      ? "Camera ready. Select Begin practice."
      : phase === "paused" && ready
        ? "Tracking ready. Resume when you are ready."
        : ready && evaluating
          ? "Tracking live"
          : last.state,
  );
  draw(last.points, w, h, poses.length === 1 ? poses[0] : null);
  inspect();
  renderCounts();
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
      : analyzer.config.measure + ": " + last.angle.toFixed(1) + "°";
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
        measurement: analyzer.config.measure,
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
    "Camera off. Continue whenever you are ready.",
    "Explicit Stop Camera",
  );
  restartNeeded = false;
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
  el("source").textContent = "Sample data demo";
  el("stop").disabled = false;
  render();
  let t = 0;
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
    if (phase === "active") setPhase("paused");
    analyzer.reset();
    ready = false;
    t = 0;
  };
  demoTimer = setInterval(() => {
    if (samplePaused) return;
    t += 100;
    observe(sample(movement, t), t, 640, 480, { backend: "Synthetic fixture" });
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
  el("planner").hidden = el("mode").value !== "Exercise";
  if (el("mode").value === "Learn") event("learn");
};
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
};
function listSequence() {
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
    timed ? formatClock(current?.observed ?? 0) : (current?.count ?? 0),
  );
  el("live-value").textContent = value;
  el("live-value").dataset.length = value.length > 2 ? "long" : "short";
  el("live-unit").textContent = timed
    ? "Observed hold time"
    : "Observed cycles";
  el("live-set").textContent =
    phase === "resting" && !run?.setOpen && current?.sets
      ? current.sets + " finished"
      : (current?.sets ?? 0) + 1;
  el("live-time").textContent = formatClock(total);
  el("live-adjustment").hidden = !current?.adjust;
  if (current?.adjust)
    el("live-adjustment").textContent = "Manual adjustment " + current.adjust;
}
function render() {
  previewButtons();
  const practicing = Boolean(run && phase !== "summary");
  el("studio").dataset.phase = phase;
  document.body.classList.toggle("coach-practicing", practicing);
  el("recent").hidden = practicing;
  el("camera").hidden =
    phase === "summary" ||
    Boolean(run?.demo) ||
    (cameraStarting && source === "live") ||
    Boolean(camera.stream);
  el("camera").disabled = cameraStarting;
  el("camera").textContent = restartNeeded ? "Restart camera" : "Start camera";
  el("pause").hidden = phase !== "active";
  el("begin").hidden = phase === "active" || phase === "summary";
  el("set").hidden = el("end").hidden = !practicing;
  el("between-sets").hidden = phase !== "resting" && phase !== "paused";
  el("studio").hidden = phase === "summary";
  el("device").disabled = cameraStarting;
  const running = Boolean(run);
  for (const id of ["mode", "move", "add", "sample", "save-preset"])
    el(id).disabled = running;
  el("discard").disabled = false;
  el("planner").hidden = running || el("mode").value !== "Exercise";
  el("begin").disabled =
    phase === "active" ||
    phase === "summary" ||
    (source === "sample" && samplePaused);
  el("begin").textContent =
    phase === "resting" ? "Continue" : running ? "Resume" : "Begin practice";
  for (const id of ["pause", "rest"]) el(id).disabled = phase !== "active";
  el("set").disabled = !run?.setOpen || phase === "summary";
  el("finish-in-settings").disabled = el("next").disabled =
    !running || phase === "summary";
  el("end").disabled = el("next").disabled;
  el("persona").disabled = phase === "active" || phase === "summary";
  el("adjust").disabled = !running || phase === "summary";
  el("adjust").value = run ? item().adjust : 0;
  el("summary").hidden = phase !== "summary";
  renderCounts();
}
const settings = el("coach-settings");
el("open-settings").onclick = () => settings.showModal();
el("close-settings").onclick = () => settings.close();
el("finish-in-settings").onclick = () => {
  settings.close();
  el("next").click();
};
el("rest").addEventListener("click", () => settings.close());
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
el("begin").onclick = async () => {
  if (restartNeeded) {
    say("Select Restart camera, or choose to continue without the camera.");
    return;
  }
  if (source !== "off" && !ready) {
    say("Wait for stable tracking or stop the camera to practice without it.");
    return;
  }
  if (!run) {
    trace = [];
    feedback.recent.clear();
    const seq = plannedSequence();
    if (!seq.length) {
      say("Add a movement to your mixed session first.");
      return;
    }
    if (seq[0] !== movement && source !== "off") {
      lesson(seq[0]);
      say("Check framing for the first movement, then begin.");
      return;
    }
    run = {
      id: crypto.randomUUID(),
      revision: 0,
      demo: source === "sample",
      data: {
        mode: el("mode").value,
        sequence: seq,
        items: seq.map(() => ({
          count: 0,
          adjust: 0,
          sets: 0,
          ms: 0,
          observed: 0,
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
  }
  run.setOpen = true;
  setPhase("active");
  el("pause").focus({ preventScroll: true });
  event("resume");
  saveDraft();
};
el("pause").onclick = () => {
  setPhase("paused");
  el("begin").focus({ preventScroll: true });
  event("pause");
  saveDraft();
};
el("rest").onclick = () => {
  setPhase("resting");
  event("rest");
  saveDraft();
};
el("set").onclick = () => {
  if (!run?.setOpen || phase === "summary") return;
  run.setOpen = false;
  item().sets++;
  setPhase("resting");
  el("begin").focus({ preventScroll: true });
  event("set");
  saveDraft();
};
el("adjust").onchange = () => {
  if (!run) return;
  const n = Number(el("adjust").value);
  if (Number.isInteger(n) && Math.abs(n) <= 999) item().adjust = n;
  render();
  inspect();
  saveDraft();
};
el("next").onclick = () => {
  if (run.data.index + 1 >= run.data.sequence.length) {
    finish();
    return;
  }
  run.setOpen = false;
  setPhase("resting");
  lesson(run.data.sequence[++run.data.index]);
  event("transition");
  render();
  saveDraft();
};
function finish(restoring = false) {
  settings.close();
  stopMusic();
  stop("Session ended");
  el("inspector").open = false;
  setPhase("summary");
  if (!restoring) event("end");
  el("notes").value = run.data.notes;
  el("notes").onchange = () => {
    run.data.notes = el("notes").value;
    saveDraft();
  };
  el("summary-text").textContent =
    (run.demo ? "Sample data demo. " : "") + summary(run.data);
  el("save").disabled = run.demo;
  el("summary-title").focus();
  if (!restoring) saveDraft();
}
el("end").onclick = () => finish();
function summary(d) {
  const activeSeconds = Math.round(
    d.items.reduce((sum, item) => sum + item.ms, 0) / 1000,
  );
  return (
    d.mode +
    " practice · " +
    activeSeconds +
    " seconds active. " +
    d.items
      .map(
        (v, i) =>
          movements[d.sequence[i]].name +
          ": " +
          v.count +
          " observed cycles, manual adjustment " +
          v.adjust +
          ", " +
          v.sets +
          " ended sets, " +
          Math.round(v.observed / 1000) +
          " s tracked, " +
          Math.round(v.ms / 1000) +
          " s active, " +
          v.losses +
          " tracking interruptions. " +
          Math.round(Math.max(0, v.ms - v.observed) / 1000) +
          " seconds without an assessed movement interval. " +
          trackingLabel([v]),
      )
      .join(" | ")
  );
}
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
setInterval(() => {
  if (phase === "active") {
    tickClock();
    renderCounts();
    if (performance.now() - lastSave > 10000) saveDraft();
  }
}, 1000);
function done() {
  el("save").disabled = false;
  trace = [];
  decision = "";
  feedback.recent.clear();
  stop("Practice review closed");
  run = null;
  clock = null;
  phase = "setup";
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
  if (!confirm("Discard this practice?")) return;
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
el("favorite").onclick = () =>
  act({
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
el("persona").onchange = () => {
  previewButtons();
  feedback.cancel();
  if (run) {
    run.data.persona = el("persona").value;
    saveDraft();
  }
};
el("voice").onchange = () => feedback.cancel();
function showRecords() {
  const sessions = records.filter((r) => r.kind === "session");
  el("history").replaceChildren();
  el("drafts").replaceChildren();
  el("presets").replaceChildren();
  for (const r of records) {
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
      div.textContent = "Unfinished " + d.mode + " practice ";
      div.append(
        button("Resume draft", () => {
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
          setPhase("paused");
          if (review) finish(true);
          showRecords();
        }),
        del,
      );
      el("drafts").append(div);
    }
    if (
      r.kind === "session" &&
      (!el("date-filter").value ||
        r.updated.startsWith(el("date-filter").value)) &&
      (!el("exercise-filter").value ||
        d.sequence.includes(Number(el("exercise-filter").value))) &&
      ["All", d.mode].includes(el("filter").value)
    ) {
      const entry = document.createElement("details"),
        heading = document.createElement("summary"),
        description = document.createElement("p");
      heading.textContent =
        r.updated +
        " UTC | " +
        d.mode +
        " | " +
        d.sequence.map((id) => movements[id].name).join(", ");
      description.textContent = summary(d) + (d.notes ? " | " + d.notes : "");
      entry.append(heading, description, del);
      div.append(entry);
      el("history").append(div);
    }
  }
  if (!el("history").children.length)
    el("history").textContent = "No saved sessions for this view.";
  const recent = sessions[0];
  el("recent").textContent = recent
    ? "Last saved practice: " +
      recent.data.mode +
      " | " +
      recent.data.sequence.map((id) => movements[id].name).join(", ")
    : "Your first saved practice will appear here.";
  drawProgress(
    el("progress"),
    sessions,
    Number(el("period").value),
    el("exercise-filter").value,
    el("progress-date").value || undefined,
  );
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
el("date-filter").onchange =
  el("exercise-filter").onchange =
  el("filter").onchange =
  el("progress-date").onchange =
  el("period").onchange =
    showRecords;
el("clear").onclick = () => {
  if (confirm("Clear all saved Coach sessions?")) act({ op: "clear" });
};
function buildGallery() {
  const recorded = recordedCoaches(feedback.assets);
  for (const [name, details] of Object.entries(characters)) {
    const selectable = textCoaches.includes(name) || recorded.includes(name);
    if (
      selectable &&
      !Array.from(el("persona").options).some((o) => o.value === name)
    )
      el("persona").add(new Option(name, name));
    const card = document.createElement("article"),
      title = document.createElement("h3"),
      desc = document.createElement("p");
    card.dataset.persona = name;
    title.textContent = name;
    desc.textContent =
      details[0] +
      " | " +
      details[1] +
      (recorded.includes(name)
        ? " Recorded preview available."
        : selectable
          ? " Text coaching."
          : " Recordings pending.");
    card.append(title, desc);
    const portrait = feedback.assets[name]?.portrait?.src;
    if (portrait) {
      const img = document.createElement("img");
      img.loading = "lazy";
      img.alt = "";
      img.src = portrait;
      img.width = 64;
      img.height = 64;
      img.onerror = () => img.remove();
      card.prepend(img);
    }
    if (recorded.includes(name)) {
      const preview = button("Preview " + name, () => {
        feedback.cancel();
        feedback.event("ready", name, "Guided", { preview: true });
      });
      preview.dataset.preview = "";
      card.append(preview);
    }
    if (selectable) {
      const select = button("Choose " + name, () => {
        if (el("persona").disabled) return;
        el("persona").value = name;
        el("persona").onchange();
        notice(name + " selected.");
      });
      select.dataset.select = "";
      card.append(select);
    }
    el("characters").append(card);
  }
}
async function init() {
  el("progress-date").value = new Date().toISOString().slice(0, 10);
  render();
  try {
    feedback.assets = await (await fetch("/static/coach/assets.json")).json();
  } catch {
    notice("Character clips unavailable. Text coaching is ready.");
  }
  buildGallery();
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
init();

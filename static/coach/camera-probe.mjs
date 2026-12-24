const el = (id) => document.getElementById(id);
const video = el("preview");
const say = (text) => {
  el("status").textContent = text;
};
let stream,
  controller,
  pending = false,
  generation = 0,
  frameCallback,
  presented = 0;
let events = [];

function snapshot() {
  const track = stream?.getVideoTracks()[0];
  return {
    streamActive: stream?.active ?? false,
    attached: Boolean(stream && video.srcObject === stream),
    track: track?.readyState ?? null,
    muted: track?.muted ?? null,
    paused: video.paused,
    readyState: video.readyState,
    videoMs: Math.round(video.currentTime * 1000),
    presented,
    visibility: document.visibilityState,
    videoError: video.error?.code ?? null,
  };
}
function record(code) {
  events.push({ ms: Math.round(performance.now()), code, ...snapshot() });
  if (events.length > 48) events.shift();
}
function stop(code) {
  ++generation;
  if (frameCallback != null) video.cancelVideoFrameCallback?.(frameCallback);
  frameCallback = null;
  controller?.stop(code);
  stream?.getTracks().forEach((track) => {
    track.onended = track.onmute = track.onunmute = null;
    track.stop();
  });
  stream = null;
  video.srcObject = null;
  record(code);
  say("Stopped");
}
el("stop").onclick = () => stop("PROBE_STOP_REQUESTED");
el("start").onclick = async () => {
  if (pending || stream || controller?.stream) return;
  const id = ++generation;
  presented = 0;
  events = [];
  pending = true;
  el("start").disabled = true;
  say("Requesting camera permission");
  record("PROBE_START_REQUESTED");
  try {
    if (el("layer").value === "managed") {
      const { Camera } = await import("./camera.mjs");
      if (id !== generation) return;
      controller = new Camera(video, () => {}, say, say, { previewOnly: true });
      controller.traceEnabled = true;
      await controller.start("front");
      return;
    }
    controller = null;
    const camera =
      el("constraints").value === "coach"
        ? { facingMode: { ideal: "user" }, width: { ideal: 640 } }
        : true;
    const incoming = await navigator.mediaDevices.getUserMedia({
      video: camera,
      audio: false,
    });
    if (id !== generation) {
      incoming.getTracks().forEach((t) => t.stop());
      return;
    }
    stream = incoming;
    const track = stream.getVideoTracks()[0];
    track.onended = () => {
      record("PROBE_TRACK_ENDED_EVENT");
      say("Browser reported track ended");
    };
    track.onmute = () => {
      record("PROBE_TRACK_MUTED");
      say("Track muted");
    };
    track.onunmute = () => {
      record("PROBE_TRACK_UNMUTED");
      say("Track unmuted");
    };
    video.srcObject = stream;
    record("PROBE_STREAM_ATTACHED");
    if (typeof video.requestVideoFrameCallback === "function") {
      const frame = () => {
        if (id !== generation) return;
        presented++;
        frameCallback = video.requestVideoFrameCallback(frame);
      };
      frameCallback = video.requestVideoFrameCallback(frame);
    }
    await video.play();
    if (id === generation) say("Native camera playing");
  } catch (error) {
    if (id === generation) {
      say("Camera or playback error: " + error.name);
      record("PROBE_ERROR_" + error.name);
    }
  } finally {
    pending = false;
    el("start").disabled = false;
  }
};
document.addEventListener("visibilitychange", () => {
  if (document.hidden && (pending || stream || controller?.stream))
    stop("PROBE_HIDDEN_RELEASE");
});
window.addEventListener("pagehide", () => stop("PROBE_PAGE_LEFT"));
setInterval(() => {
  el("trace").textContent = JSON.stringify(
    controller
      ? {
          layer: "Coach preview controller",
          current: controller.snapshot(),
          events: controller.trace,
        }
      : { layer: "Native", current: snapshot(), events },
    null,
    2,
  );
}, 500);

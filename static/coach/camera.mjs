const messages = {
  NotAllowedError: "Camera permission was declined or dismissed.",
  NotFoundError: "No camera was found.",
  NotReadableError: "The camera is busy or disconnected.",
  OverconstrainedError: "This camera is no longer available.",
};
const stallMs = 5000;

export class Camera {
  constructor(video, observe, status, interrupt, { previewOnly = false } = {}) {
    Object.assign(this, { video, observe, status, interrupt, previewOnly });
    this.gen = 0;
    this.state = "Stopped";
    this.trace = [];
    this.traceEnabled = false;
  }

  snapshot() {
    const track = this.stream?.getVideoTracks()[0];
    return {
      state: this.state,
      generation: this.gen,
      backend: this.stats?.backend ?? null,
      processed: this.stats?.processed ?? 0,
      pendingFrames: this.inFlight ? 1 : 0,
      roundTripMs: this.stats?.roundTripMs ?? null,
      active: this.stream?.active ?? false,
      track: track?.readyState ?? null,
      muted: track?.muted ?? null,
      attached: Boolean(this.stream && this.video.srcObject === this.stream),
      paused: this.video.paused,
      previewVisible: this.previewVisible ?? null,
      readyState: this.video.readyState,
      videoMs: Math.round(this.video.currentTime * 1000),
      frameSource: this.frameSource ?? null,
      frameSeenMs: this.frameAt == null ? null : Math.round(this.frameAt),
      inference: this.inference ?? "Off",
      inferenceFrameMs:
        this.inferenceTime == null ? null : Math.round(this.inferenceTime),
    };
  }

  record(reason, code) {
    if (!this.traceEnabled) return;
    this.trace.push({
      ms: Math.round(performance.now()),
      reason,
      ...(code ? { code, generation: this.gen } : {}),
      ...this.snapshot(),
    });
    if (this.trace.length > 48) this.trace.shift();
  }

  stop(reason = "Camera stopped") {
    if (this.stream) {
      this.lastRelease = {
        ms: Math.round(performance.now()),
        reason,
        code: this.lossCode ?? "CAM_RELEASE_REQUESTED",
        ...this.snapshot(),
      };
    }
    this.lossCode = null;
    this.record(reason, "CAM_RELEASE_REQUESTED");
    ++this.gen;
    cancelAnimationFrame(this.raf);
    if (this.frameCallback != null)
      this.video.cancelVideoFrameCallback?.(this.frameCallback);
    this.frameCallback = null;
    this.cancelWorkerInit?.();
    this.worker?.terminate();
    this.worker = null;
    this.model?.close();
    this.model = null;
    this.stream?.getTracks().forEach((track) => {
      track.onended = track.onmute = track.onunmute = null;
      track.stop();
    });
    this.stream = null;
    this.state = "Stopped";
    this.inFlight = false;
    this.inference = "Off";
    this.frameAt = this.inferenceTime = null;
    this.frameSource = null;
    this.video.onerror = this.video.onpause = null;
    this.previewObserver?.disconnect();
    this.previewObserver = null;
    this.previewVisible = null;
    this.retryInference = null;
    this.video.srcObject = null;
    this.record("Camera released: " + reason);
  }

  async resumeVideo() {
    const track = this.stream?.getVideoTracks()[0];
    if (track?.readyState !== "live" || track.muted || !this.video.paused)
      return false;
    const generation = this.gen;
    this.record("Resume requested for paused video");
    try {
      await this.video.play();
      return generation === this.gen;
    } catch {
      if (generation === this.gen)
        this.record("Resume video playback rejected");
      return false;
    }
  }

  start(device) {
    if (this.starting?.generation === this.gen) {
      this.record("Duplicate start ignored", "CAM_DUPLICATE_START");
      return this.starting.promise;
    }
    const promise = this.open(device);
    this.starting = { generation: this.gen, promise };
    const clear = () => {
      if (this.starting?.promise === promise) this.starting = null;
    };
    promise.then(clear, clear);
    return promise;
  }

  async open(device) {
    this.stop("Start / replace camera");
    this.state = "Requesting permission";
    this.record("Camera recovery or start requested");
    const generation = this.gen;
    const current = () => this.gen === generation;
    const fail = (message, reason, code) => {
      if (!current()) return;
      this.record(reason, code);
      this.stop(reason);
      this.interrupt(message, reason, true);
    };
    if (!isSecureContext || !navigator.mediaDevices?.getUserMedia)
      return fail(
        "Camera access needs HTTPS or localhost and a supported browser.",
        "Insecure or unavailable camera API",
        "CAM_UNAVAILABLE_API",
      );

    let suspended = false,
      loading = false,
      displayedTime = -1;
    let lastAttempt = 0,
      first = null,
      lastTune = 0,
      average = null,
      jitter = 0;
    let workerAllowed = Boolean(
      globalThis.Worker && globalThis.createImageBitmap,
    );
    this.stats = {
      backend: null,
      processed: 0,
      dropped: 0,
      latency: null,
      fps: null,
      interval: 80,
      reviews: 0,
    };

    const suspendVideo = (reason) => {
      if (suspended) return;
      suspended = true;
      this.state = "Waiting for video";
      this.record(reason);
      this.interrupt("Camera feed paused. Waiting for video.", reason, false);
    };

    const loadInference = async (reason) => {
      if (!current() || loading) return;
      loading = true;
      this.inference = "Loading";
      this.record(reason);
      const started = performance.now();
      if (workerAllowed) {
        try {
          const worker = (this.worker = new Worker(
            new URL("./worker.js", import.meta.url),
          ));
          await new Promise((resolve, reject) => {
            let settled = false;
            const cancel = () => finish(Error("Camera stopped"));
            const finish = (error) => {
              if (settled) return;
              settled = true;
              clearTimeout(timer);
              if (this.cancelWorkerInit === cancel)
                this.cancelWorkerInit = null;
              if (error) reject(error);
              else resolve();
            };
            const timer = setTimeout(
              () => finish(Error("Worker init timeout")),
              15000,
            );
            this.cancelWorkerInit = cancel;
            worker.onmessage = (e) =>
              finish(e.data.ready ? null : Error("Worker init rejected"));
            worker.onerror = () => finish(Error("Worker init error"));
            try {
              worker.postMessage({ type: "init" });
            } catch (error) {
              finish(error);
            }
          });
          if (!current()) return;
          worker.onmessage = (e) => {
            if (!current() || this.worker !== worker) return;
            if (e.data.error) recoverInference("Worker inference error");
            else result(e.data.poses, e.data.latency, lastAttempt);
          };
          worker.onerror = () => {
            if (this.worker === worker)
              recoverInference("Worker runtime error");
          };
          this.stats.backend = "Worker";
        } catch {
          if (!current()) return;
          this.record("Worker initialization failed; trying main thread");
          workerAllowed = false;
          this.worker?.terminate();
          this.worker = null;
        }
      }
      if (!this.worker) {
        try {
          const model = await (await import("./model.mjs")).loadModel();
          if (!current()) {
            model.close();
            return;
          }
          this.model = model;
          this.stats.backend = "Main thread";
        } catch {
          if (!current()) return;
          this.inference = "Unavailable";
          loading = false;
          this.record("Main-thread model load failed");
          this.interrupt(
            "Preview is available. Tracking could not start. Use Retry tracking to try again.",
            "Main-thread model load failed",
            false,
          );
          return;
        }
      }
      this.stats.initMs = performance.now() - started;
      lastTune = performance.now();
      this.inference = "Ready";
      loading = false;
      this.record("Inference ready");
      if (!suspended) this.status("Camera ready. Move into view.");
    };

    const recoverInference = (reason) => {
      if (!current()) return;
      const hadWorker = Boolean(this.worker);
      this.record(reason);
      this.worker?.terminate();
      this.worker = null;
      this.model?.close();
      this.model = null;
      this.inFlight = false;
      workerAllowed = false;
      this.inference = hadWorker ? "Recovering" : "Unavailable";
      this.interrupt(
        hadWorker
          ? "Tracking paused. Trying the main-thread model. The camera stays on."
          : "Preview is available. Tracking stopped. Use Retry tracking to try again.",
        reason,
        false,
      );
      if (hadWorker) void loadInference("Worker runtime fallback requested");
    };

    const result = (poses, latency, time) => {
      if (!current()) return;
      this.inFlight = false;
      this.inference = "Ready";
      if (suspended || this.stream.getVideoTracks()[0].muted) return;
      this.stats.processed++;
      this.stats.latency = latency;
      // Includes bitmap preparation, dispatch, inference and result delivery.
      this.stats.roundTripMs = Math.round(performance.now() - time);
      if (average !== null)
        jitter = 0.8 * jitter + 0.2 * Math.abs(latency - average);
      average = average === null ? latency : average * 0.8 + latency * 0.2;
      this.stats.meanLatency = average;
      this.stats.latencyDeviation = jitter;
      if (first === null) first = time;
      else
        this.stats.fps = ((this.stats.processed - 1) * 1000) / (time - first);
      if (time - lastTune > 2000) {
        this.stats.interval = Math.min(
          350,
          Math.max(65, Math.round(average * 1.6)),
        );
        this.stats.reviews++;
        lastTune = time;
      }
      this.observe(
        poses,
        time,
        this.video.videoWidth,
        this.video.videoHeight,
        this.stats,
      );
    };

    try {
      // Do not overlap native permission requests even if the owner stopped
      // a previous generation while its permission prompt was still open.
      const previous = this.capturePending;
      if (previous) await previous.catch(() => {});
      if (!current()) return;
      const capture = navigator.mediaDevices.getUserMedia({
        video:
          device && !["front", "rear"].includes(device)
            ? { deviceId: { exact: device }, width: { ideal: 640 } }
            : {
                facingMode: {
                  ideal: device === "rear" ? "environment" : "user",
                },
                width: { ideal: 640 },
              },
        audio: false,
      });
      this.capturePending = capture;
      const stream = await capture.finally(() => {
        if (this.capturePending === capture) this.capturePending = null;
      });
      if (!current()) {
        stream.getTracks().forEach((track) => {
          if (!this.stream?.getTracks().includes(track)) track.stop();
        });
        return;
      }
      this.stream = stream;
      const track = stream.getVideoTracks()[0];
      const ownsTrack = () =>
        current() &&
        this.stream === stream &&
        stream.getVideoTracks()[0] === track;
      const disconnect = (code) => {
        if (!ownsTrack()) return false;
        if (track.readyState !== "ended") return false;
        this.lossCode = code;
        fail(
          "Camera disconnected. Select Restart camera.",
          "Selected video track reports ended",
          code,
        );
        return true;
      };
      track.onended = () => {
        if (ownsTrack() && !disconnect("CAM_TRACK_ENDED_EVENT"))
          this.record(
            "Ended event ignored because selected track is still live",
            "CAM_ENDED_EVENT_TRACK_LIVE",
          );
      };
      track.onmute = () => {
        if (current()) suspendVideo("Track muted");
      };
      track.onunmute = () => {
        if (!current()) return;
        this.record("Track unmuted; recovery pending");
        if (this.video.paused)
          void this.video.play().catch(() => {
            if (current()) suspendVideo("Video playback could not resume");
          });
      };
      this.video.onerror = () => {
        if (current()) suspendVideo("Video element reported a playback error");
      };
      const resumePreview = () => {
        if (ownsTrack() && !document.hidden && this.previewVisible !== false)
          void this.resumeVideo();
      };
      if (globalThis.IntersectionObserver) {
        this.previewObserver = new IntersectionObserver(([entry]) => {
          if (!ownsTrack()) return;
          this.previewVisible = entry.isIntersecting;
          if (entry.isIntersecting) resumePreview();
        });
        this.previewObserver.observe(this.video);
      }
      this.video.onpause = () => {
        if (!ownsTrack() || document.hidden) return;
        if (disconnect("CAM_TRACK_ENDED_POLL")) return;
        suspendVideo("Live preview playback paused by browser");
        resumePreview();
      };
      this.retryInference = () => {
        if (ownsTrack() && this.inference === "Unavailable")
          void loadInference("Retry tracking requested");
      };
      this.video.srcObject = stream;
      this.state = "Starting video";
      this.record("Stream attached");
      this.frameAt = performance.now();
      this.video.play().catch(() => {
        if (current()) suspendVideo("Video playback rejected");
      });

      let presented = 0;
      const frameCallbacks =
        typeof this.video.requestVideoFrameCallback === "function";
      this.frameSource = frameCallbacks
        ? "Presented video frames"
        : "Video clock fallback";
      if (frameCallbacks) {
        const onFrame = () => {
          if (!current()) return;
          presented++;
          this.frameCallback = this.video.requestVideoFrameCallback(onFrame);
        };
        this.frameCallback = this.video.requestVideoFrameCallback(onFrame);
      }
      let inactiveWhileLive = false;
      const tick = async (time) => {
        if (!ownsTrack()) return;
        this.raf = requestAnimationFrame(tick);
        if (disconnect("CAM_TRACK_ENDED_POLL")) return;
        if (!stream.active && !inactiveWhileLive)
          this.record(
            "Stream reports inactive but the selected track is live; observing playback",
            "CAM_STREAM_INACTIVE_TRACK_LIVE",
          );
        inactiveWhileLive = !stream.active;
        // Video liveness is independent of the inference clock.
        const currentFrame = frameCallbacks
          ? presented
          : this.video.currentTime;
        const fresh =
          !track.muted &&
          !this.video.paused &&
          this.video.readyState >= 2 &&
          this.video.videoWidth > 0 &&
          displayedTime !== currentFrame;

        if (fresh) {
          displayedTime = currentFrame;
          this.frameAt = time;
          if (suspended || this.state !== "Preview active") {
            suspended = false;
            this.state = "Preview active";
            this.record("Video frames advancing");
            if (this.inference !== "Unavailable")
              this.status(
                this.previewOnly
                  ? "Camera preview active."
                  : "Camera preview active. Checking tracking.",
              );
          }
        } else if (time - this.frameAt > stallMs) {
          suspendVideo("Video frames stopped advancing");
        }
        if (this.inFlight && time - lastAttempt > stallMs) {
          recoverInference("Inference result timed out");
          return;
        }
        if (
          loading ||
          !fresh ||
          (!this.worker && !this.model) ||
          time - lastAttempt < this.stats.interval
        )
          return;
        if (this.inFlight) {
          this.stats.dropped++;
          return;
        }
        this.inFlight = true;
        lastAttempt = this.inferenceTime = time;
        this.inference = "Running";
        try {
          if (this.worker) {
            const worker = this.worker;
            let frame;
            try {
              frame = await createImageBitmap(this.video);
            } catch (error) {
              // A retired bitmap request can reject after worker fallback.
              if (!current() || this.worker !== worker) return;
              throw error;
            }
            if (!current() || this.worker !== worker) {
              frame.close();
              return;
            }
            try {
              worker.postMessage({ frame, time }, [frame]);
            } catch (error) {
              frame.close();
              throw error;
            }
          } else {
            const started = performance.now();
            result(
              this.model.detectForVideo(this.video, time).landmarks,
              performance.now() - started,
              time,
            );
          }
        } catch {
          if (current()) recoverInference("Frame processing failed");
        }
      };
      this.raf = requestAnimationFrame(tick);
      if (!this.previewOnly)
        await loadInference("Local inference initialization requested");
    } catch (error) {
      fail(
        messages[error.name] ??
          "Camera could not start. Select Restart camera to try again.",
        error.name || "Camera start error",
        "CAM_START_FAILED",
      );
    }
  }
}

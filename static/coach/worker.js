let model;
onmessage = async ({ data }) => {
  try {
    if (data.type === "init") {
      model = await (await import("./model.mjs")).loadModel();
      postMessage({ ready: true });
    } else {
      const start = performance.now();
      const result = model.detectForVideo(data.frame, data.time);
      postMessage({
        poses: result.landmarks,
        latency: performance.now() - start,
      });
    }
  } catch {
    postMessage({ error: true });
  } finally {
    data.frame?.close();
  }
};

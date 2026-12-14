import { FilesetResolver, PoseLandmarker } from "./runtime/vision_bundle.mjs";
export async function loadModel() {
  const root = new URL("./runtime/", import.meta.url);
  const files = await FilesetResolver.forVisionTasks(
    new URL("wasm", root).href,
  );
  return PoseLandmarker.createFromOptions(files, {
    baseOptions: { modelAssetPath: new URL("pose-lite.task", root).href },
    runningMode: "VIDEO",
    numPoses: 2,
  });
}

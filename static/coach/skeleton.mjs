import { visible } from "./geometry.mjs";
const edges = [
  [11, 12],
  [11, 13],
  [13, 15],
  [12, 14],
  [14, 16],
  [11, 23],
  [12, 24],
  [23, 24],
  [23, 25],
  [25, 27],
  [24, 26],
  [26, 28],
  [27, 31],
  [28, 32],
];
export function skeleton(ctx, pose, w, h) {
  ctx.lineWidth = 4;
  ctx.strokeStyle = "#dfc5ff";
  ctx.fillStyle = "#fcf8ff";
  for (const [i, j] of edges) {
    const a = pose[i],
      b = pose[j];
    if (!visible(a) || !visible(b)) continue;
    ctx.beginPath();
    ctx.moveTo(a.x * w, a.y * h);
    ctx.lineTo(b.x * w, b.y * h);
    ctx.stroke();
  }
  for (const p of pose.slice(11)) {
    if (!visible(p)) continue;
    ctx.beginPath();
    ctx.arc(p.x * w, p.y * h, 4, 0, Math.PI * 2);
    ctx.fill();
  }
}

export function angle(a, b, c, w, h) {
  if (
    ![w, h].every((n) => Number.isFinite(n) && n > 0) ||
    ![a, b, c].every((p) => p && [p.x, p.y].every(Number.isFinite))
  )
    return null;
  const ux = (a.x - b.x) * w,
    uy = (a.y - b.y) * h,
    vx = (c.x - b.x) * w,
    vy = (c.y - b.y) * h;
  const lengths = Math.hypot(ux, uy) * Math.hypot(vx, vy);
  if (!Number.isFinite(lengths) || lengths < 1e-8) return null;
  return (
    (Math.acos(Math.max(-1, Math.min(1, (ux * vx + uy * vy) / lengths))) *
      180) /
    Math.PI
  );
}
export const visible = (p) =>
  p &&
  Number.isFinite(p.visibility) &&
  p.visibility <= 1 &&
  p.visibility >= 0.65 &&
  [p.x, p.y].every((v) => Number.isFinite(v) && v >= 0 && v <= 1);

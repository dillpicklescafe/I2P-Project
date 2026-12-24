export function trackingLabel(items) {
  const measured = items.filter((item) => Number.isInteger(item.cameraFrames));
  if (!measured.length) return "Camera availability was not recorded.";
  const frames = measured.reduce((n, item) => n + item.cameraFrames, 0);
  if (!frames) return "No camera frames assessed.";
  const usable = measured.reduce((n, item) => n + item.usableFrames, 0);
  return (
    Math.round((100 * usable) / frames) +
    "% of assessed camera frames usable (" +
    usable +
    "/" +
    frames +
    ")."
  );
}

export function periodDates(
  period,
  anchor = new Date().toISOString().slice(0, 10),
) {
  const day = new Date(anchor + "T00:00:00Z");
  if (!Number.isFinite(day.valueOf())) return [];
  let length = 1;
  if (period === 7) {
    day.setUTCDate(day.getUTCDate() - ((day.getUTCDay() + 6) % 7));
    length = 7;
  } else if (period === 30) {
    day.setUTCDate(1);
    length = new Date(
      Date.UTC(day.getUTCFullYear(), day.getUTCMonth() + 1, 0),
    ).getUTCDate();
  }
  return Array.from({ length }, (_, i) =>
    new Date(day.valueOf() + i * 86400000).toISOString().slice(0, 10),
  );
}

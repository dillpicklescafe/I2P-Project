import { movements } from "./analysis.mjs";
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

export function drawProgress(node, sessions, days, exercise, anchor) {
  node.replaceChildren();
  const bins = new Map(periodDates(days, anchor).map((date) => [date, []]));
  for (const row of sessions) {
    const date = row.updated.slice(0, 10);
    if (
      bins.has(date) &&
      (!exercise || row.data.sequence.includes(Number(exercise)))
    )
      bins.get(date).push(row);
  }
  let total = 0;
  for (const rows of bins.values()) total += rows.length;
  const title = document.createElement("p");
  title.textContent = total
    ? total + " saved sessions in this period. Select a date to review."
    : "No saved practice in this period.";
  node.append(title);
  if (!total) return;
  const calendar = document.createElement("div"),
    detail = document.createElement("p");
  calendar.className = "calendar";
  detail.setAttribute("aria-live", "polite");
  const peak = Math.max(...Array.from(bins.values(), (rows) => rows.length));
  for (const [date, rows] of bins) {
    const b = document.createElement("button");
    b.textContent = date.slice(5) + " (" + rows.length + ")";
    const bar = document.createElement("span");
    bar.className = "activity-bar";
    bar.style.width = (100 * rows.length) / peak + "%";
    bar.setAttribute("aria-hidden", "true");
    b.append(bar);
    b.disabled = !rows.length;
    b.onclick = () => {
      const items = rows.flatMap((r) =>
        r.data.items.filter(
          (_, i) => !exercise || r.data.sequence[i] === Number(exercise),
        ),
      );
      const sum = (k) => items.reduce((n, item) => n + item[k], 0);
      detail.textContent =
        date +
        " | " +
        rows.length +
        " sessions | " +
        sum("count") +
        " observed cycles | " +
        sum("adjust") +
        " manual adjustments | " +
        trackingLabel(items) +
        " | " +
        rows
          .map((r) => r.data.notes)
          .filter(Boolean)
          .join(" / ");
    };
    calendar.append(b);
  }
  const breakdown = new Map();
  for (const rows of bins.values())
    for (const row of rows) {
      row.data.items.forEach((item, i) => {
        const id = row.data.sequence[i];
        if (
          (exercise && Number(exercise) !== id) ||
          !(item.ms || item.sets || item.count || item.adjust)
        )
          return;
        breakdown.set(id, (breakdown.get(id) ?? 0) + 1);
      });
    }
  const byMovement = document.createElement("p");
  byMovement.textContent = Array.from(
    breakdown,
    ([id, n]) => movements[id].name + " (" + n + ")",
  ).join(" · ");
  if (byMovement.textContent) byMovement.prepend("Practiced session items: ");
  node.append(calendar, detail, byMovement);
}

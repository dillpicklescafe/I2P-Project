export const exercises = {11: "Squat", 4: "Push-up", 17: "Plank"};
const number = n => Number.isSafeInteger(n) && n >= 0 ? n : 0;
export const reps = item => Math.max(0, number(item.count) +
  (Number.isSafeInteger(item.adjust) ? item.adjust : 0));

function timestamp(value) {
  if (typeof value !== "string" || !/^\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:\.\d+)?Z?$/.test(value)) return null;
  const iso = value.replace(" ", "T").replace(/Z$/, "");
  const date = new Date(iso + "Z");
  return Number.isFinite(+date) && date.toISOString().slice(0,19) === iso.slice(0,19) ? +date : null;
}

// Store one snapshot per account-owned ID, even if a draft and its save arrive together.
export function sessions(records) {
  const latest = new Map();
  for (const r of records) {
    if (!r?.id || !["draft","session"].includes(r.kind)) continue;
    const prev = latest.get(r.id);
    if (!prev || number(r.revision) > number(prev.revision) ||
        (r.revision === prev.revision && r.kind === "session")) latest.set(r.id, r);
  }
  const rows = [];
  for (const r of latest.values()) {
    const data = r.data;
    if (!["Learn", "Exercise"].includes(data?.mode)) continue;
    const time = timestamp(data.startedAt) ?? timestamp(r.updated);
    const items = Array.isArray(data.sequence) ? data.sequence.map((id,i) =>
      ({...data.items?.[i], id})).filter(item => Object.hasOwn(exercises, item.id)) : [];
    const target = number(data.targets?.sets);
    // Older saves lack an outcome. Require evidence of every prescribed set.
    const completed = r.kind === "session" && data.completed !== false &&
      data.autoProgression !== false && target > 0 && items.length > 0 &&
      items.length === data.sequence.length && items.every(item => number(item.sets) >= target);
    rows.push({...r, items, time, day: time === null ? null : new Date(time).toISOString().slice(0,10),
      completed, mode: data.mode === "Learn" ? "Learn" : "Train"});
  }
  return rows.sort((a,b) => (b.time ?? -Infinity) - (a.time ?? -Infinity) || a.id.localeCompare(b.id));
}

export function rangeStart(range, now) {
  const start = new Date(now);
  start.setUTCHours(0,0,0,0);
  if (range === "7" || range === "30") start.setUTCDate(start.getUTCDate() - Number(range) + 1);
  else {
    // Subtract calendar months from tomorrow's exclusive upper bound, clamping month ends.
    start.setUTCDate(start.getUTCDate() + 1);
    const day = start.getUTCDate();
    start.setUTCMonth(start.getUTCMonth() - (range === "3m" ? 3 : 12), 1);
    const last = new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth()+1, 0));
    start.setUTCDate(Math.min(day,last.getUTCDate()));
  }
  return +start;
}

export function aggregate(records, mode, range, now = Date.now()) {
  const from = rangeStart(range, now);
  const rows = records.filter(r => r.mode === mode &&
    (range === "all" || (r.time !== null && r.time >= from && r.time <= now)));
  if (mode === "Learn") {
    const bars = [11,4,17].map(id => ({id, name:exercises[id], sets:0, reps:0, hold:0, measured:false}));
    for (const row of rows) for (const item of row.items) {
      const bar = bars.find(b => b.id === item.id);
      if (!bar) continue;
      bar.sets += number(item.sets);
      if (item.id === 17) {
        bar.measured ||= Number.isSafeInteger(item.observed) && item.observed >= 0;
        bar.hold += number(item.observed);
      } else bar.reps += reps(item);
    }
    return {rows, bars, totals: ["reps","sets"].map(key => bars.reduce((sum,b) => sum+b[key],0))};
  }
  const monthly = range === "1y" || (range === "all" && new Set(rows.map(r => r.day)).size > 14);
  const bins = new Map();
  let completed = 0;
  for (const row of rows) {
    const key = row.day?.slice(0, monthly ? 7 : 10) ?? "Undated";
    if (!bins.has(key)) bins.set(key, {name:key, completed:0, unfinished:0});
    bins.get(key)[row.completed ? "completed" : "unfinished"]++;
    if (row.completed) completed++;
  }
  return {rows, monthly, bars:[...bins.values()].sort((a,b) => a.name.localeCompare(b.name)),
    totals:[completed, rows.length - completed]};
}

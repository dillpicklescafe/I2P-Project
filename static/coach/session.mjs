const allowed = {
  setup: ["active", "paused"],
  active: ["paused", "resting", "summary"],
  paused: ["active", "resting", "summary"],
  resting: ["active", "resting", "summary"],
  summary: [],
};
export function canTransition(current, next) {
  return allowed[current]?.includes(next) ?? false;
}
export function reorder(values, from, to) {
  if (
    !Number.isInteger(from) ||
    !Number.isInteger(to) ||
    from < 0 ||
    from >= values.length ||
    to < 0 ||
    to >= values.length
  )
    return values;
  const copy = [...values];
  copy.splice(to, 0, ...copy.splice(from, 1));
  return copy;
}

const intInRange = (value, minimum, maximum, fallback) => {
  const number = Number(value);
  return Number.isFinite(number)
    ? Math.min(maximum, Math.max(minimum, Math.round(number)))
    : fallback;
};

export function normalizeTargets(value = {}) {
  return Object.freeze({
    sets: intInRange(value.sets, 1, 12, 3),
    repetitions: intInRange(value.repetitions, 1, 100, 8),
    holdSeconds: intInRange(value.holdSeconds, 1, 600, 30),
    restSeconds: intInRange(value.restSeconds, 0, 300, 30),
  });
}

export function targetReached(movement, current, targets) {
  if (!current || !targets) return false;
  return movement === 17
    ? current.setObserved >= targets.holdSeconds * 1000
    : current.setCount >= targets.repetitions;
}

/** Apply one valid analyzer observation only while the active set can accept it. */
export function recordObservation(run, movement, observation, { active = false, resumed = false } = {}) {
  if (!active || !run?.setOpen || !observation?.ready)
    return { accepted: false, repetition: false, targetReached: false };
  const current = run.data.items[run.data.index];
  const elapsed = Number.isFinite(observation.observedMs)
    ? Math.max(0, Math.round(observation.observedMs))
    : 0;
  if (elapsed > 0) {
    current.observed += elapsed;
    current.setObserved += elapsed;
  }
  const repetition = Boolean(observation.event || (resumed && observation.cycleComplete));
  if (repetition) {
    current.count++;
    current.setCount++;
  }
  return {
    accepted: true,
    repetition,
    targetReached: run.data.autoProgression !== false
      && targetReached(movement, current, normalizeTargets(run.data.targets)),
  };
}

/** Complete one open set exactly once and return its next lifecycle action. */
export function completeSet(run, { manual = false } = {}) {
  if (!run || run.setOpen !== true || run.phase === "summary")
    return { accepted: false, reason: "SET_ALREADY_CLOSED" };
  const targets = normalizeTargets(run.data.targets);
  const index = run.data.index;
  const current = run.data.items[index];
  current.sets++;
  current.setCount = 0;
  current.setObserved = 0;
  run.setOpen = false;

  const finalSet = run.data.autoProgression !== false && current.sets >= targets.sets;
  const finalExercise = finalSet && index + 1 >= run.data.sequence.length;
  if (finalExercise) return { accepted: true, kind: "complete", manual };
  return {
    accepted: true,
    kind: "rest",
    manual,
    next: finalSet ? "exercise" : "set",
    restSeconds: targets.restSeconds,
  };
}

/** Prepare the next set or exercise after scheduled or manually skipped rest. */
export function advanceAfterRest(run) {
  if (!run || run.setOpen || run.phase === "summary")
    return { accepted: false, reason: "REST_NOT_READY" };
  const targets = normalizeTargets(run.data.targets);
  const current = run.data.items[run.data.index];
  if (run.data.autoProgression !== false && current.sets >= targets.sets) {
    if (run.data.index + 1 >= run.data.sequence.length)
      return { accepted: false, reason: "WORKOUT_COMPLETE" };
    run.data.index++;
  }
  run.setOpen = true;
  return { accepted: true, index: run.data.index, movement: run.data.sequence[run.data.index] };
}

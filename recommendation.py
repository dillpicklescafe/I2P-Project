import random
from copy import deepcopy
from itertools import groupby
from math import ceil
from exercises import exercises


VALID_LEVELS = ["beginner", "intermediate", "advanced"]
SUPPORTED_EQUIPMENT = [
    "bar", "bench", "chair", "dumbbells", "resistance_band", "step", "wall"
]


def valid_metadata(e):
    if not all(e.get(k) for k in ("name", "body_area", "goals", "movement_type", "instructions", "position", "type")):
        return False
    return (e.get("level") in VALID_LEVELS
            and isinstance(e.get("equipment"), list) and set(e["equipment"]) <= set(SUPPORTED_EQUIPMENT)
            and all(type(e.get(k)) is int and e[k] > 0 for k in ("sets", "duration", "id"))
            and all(e.get(k) is None or type(e[k]) is int and e[k] > 0
                    for k in ("reps", "hold_seconds", "work_seconds"))
            and (e.get("rest_seconds") is None or type(e["rest_seconds"]) is int and e["rest_seconds"] >= 0))


# Catalog records are static during a server run. Validate once at startup.
CANDIDATES = tuple(e for e in exercises if valid_metadata(e))
GOALS = sorted({goal for e in CANDIDATES for goal in e["goals"]})


def get_available_goals():
    return GOALS.copy()


def get_available_levels(goal=None):
    return VALID_LEVELS.copy() if goal is None or goal in get_available_goals() else []


def get_available_equipment():
    """Return equipment choices supported by the planner UI."""
    return SUPPORTED_EQUIPMENT.copy()


def filter_exercises(goal, level, available_equipment):
    """Return matching exercises without changing the database."""
    if not isinstance(goal, str) or goal not in get_available_goals():
        return []
    if level not in VALID_LEVELS:
        return []
    if not isinstance(available_equipment, (list, tuple, set)):
        return []

    normalized_equipment = []
    valid_equipment = get_available_equipment()
    for item in available_equipment:
        if not isinstance(item, str):
            return []
        normalized_item = item.strip().lower().replace(" ", "_")
        if normalized_item not in valid_equipment:
            return []
        if normalized_item not in normalized_equipment:
            normalized_equipment.append(normalized_item)

    matches = []

    for exercise in CANDIDATES:
        if goal not in exercise["goals"]:
            continue
        if VALID_LEVELS.index(exercise["level"]) > VALID_LEVELS.index(level):
            continue

        has_equipment = True
        for item in exercise["equipment"]:
            if item.lower().replace(" ", "_") not in normalized_equipment:
                has_equipment = False

        if has_equipment:
            matches.append(exercise.copy())

    return matches


# Only gentle dynamic movements and static stretches can bookend a plan.
def suitable_phase(e, phase):
    if phase == "main":
        return True
    if e["level"] != "beginner":
        return False
    if phase == "warm-up":
        return e["movement_type"] in {"march", "mobility"} or e["id"] == 23
    return e["movement_type"] == "stretch"


# Some near-equivalent prescriptions lack direct variation links in the source.
# Compound movements such as squat thrusts have different work and stay distinct.
MOVEMENT_FAMILIES = {
    exercise_id: family for family, ids in {
        "horizontal push-up": (1, 2, 3, 4, 31, 32, 70, 75, 154, 167),
        "overhead press": (5, 36, 41, 42),
        "supported row": (6, 7, 46, 58),
        "horizontal press": (33, 34, 40, 44),
        "forward and reverse lunge": (14, 79, 89),
    }.items() for exercise_id in ids
}


def compatible(e, selected):
    return all(
        e["id"] != other["id"]
        and MOVEMENT_FAMILIES.get(e["id"], e["id"]) != MOVEMENT_FAMILIES.get(other["id"], other["id"])
        and e["name"] not in (other["easier_variation"], other["harder_variation"])
        and other["name"] not in (e["easier_variation"], e["harder_variation"])
        for other in selected
    )


def timing(e):
    sets = e["sets"]
    rest = e.get("rest_seconds") or 15
    work = e.get("work_seconds") or e.get("hold_seconds") or (e.get("reps") or 0) * 3
    # Preserve catalog estimates, including setup and pacing. Continuous
    # movements use the catalog time when they have no separate prescription.
    slot = max(ceil(e["duration"] * 60 / sets), work + rest + 5)
    return work or slot - rest - 5, rest, slot


def build_sequence(plan, mode="stagger"):
    """Round-robin within adjacent phase and difficulty groups."""
    if mode not in ("stagger", "block"):
        raise ValueError("Choose block or stagger workout structure.")
    steps = []
    for _, group in groupby(plan, key=lambda e: (e.get("phase", "main"), e["level"])):
        members = list(group)
        pairs = [(n, e) for e in members for n in range(1, e["sets"] + 1)]
        if mode == "stagger":
            pairs.sort(key=lambda pair: pair[0])
        for n, e in pairs:
            work, rest, slot = timing(e)
            steps.append(dict(key=f"{e['id']}:{n}", exercise_id=e["id"], set_number=n,
                              phase=e.get("phase", "main"), work_seconds=work,
                              recovery_seconds=rest, transition_seconds=5, seconds=slot))
    by_id = {e["id"]: e for e in plan}
    since_break = 0
    for index, step in enumerate(steps):
        since_break += 1
        following = steps[index + 1] if index + 1 < len(steps) else None
        current = by_id[step["exercise_id"]]
        if following:
            other = by_id[following["exercise_id"]]
            required = bool(current.get("rest_seconds") or current["level"] == "advanced"
                            or other["level"] == "advanced" or current["id"] == other["id"]
                            or set(current.get("body_area", [])) & set(other.get("body_area", [])))
            if required:
                step["recovery_kind"] = "required"
            elif since_break >= 3:
                step["recovery_kind"] = "optional"
            else:
                step["recovery_seconds"] = 0
            if step["recovery_seconds"]:
                since_break = 0
            step["transition_seconds"] = 5 if current["id"] != other["id"] else 0
        else:
            step.update(recovery_seconds=0, transition_seconds=0)
        step["seconds"] = step["work_seconds"] + step["recovery_seconds"] + step["transition_seconds"]
    return steps


def recommend_workout(goal, level, available_equipment, duration, shuffle=True,
                      random_seed=None, history=None):
    if type(duration) is not int or duration <= 0 or type(shuffle) is not bool:
        return []
    mains = filter_exercises(goal, level, available_equipment)
    if not mains:
        return []
    equipment = {item.strip().lower().replace(" ", "_") for item in available_equipment}
    pool = [e for e in CANDIDATES if set(e["equipment"]) <= equipment]
    history = history or {}
    rng = random.Random(random_seed)
    selected = []
    remaining = duration * 60

    def cost(e):
        return timing(e)[2] * e["sets"]

    def pick(candidates, phase, target, budget):
        feasible = [e for e in candidates if suitable_phase(e, phase)
                    and cost(e) <= budget and compatible(e, selected)]
        if not feasible:
            return None
        used_moves = {e["movement_type"] for e in selected if e["phase"] == phase}
        used_muscles = {m for e in selected if e["phase"] == phase for m in e["body_area"]}
        scores = []
        for e in feasible:
            score = (8 * (e["level"] == target) + 3 * (goal in e["goals"])
                     + 4 * (e["movement_type"] not in used_moves)
                     + 3 * bool(set(e["body_area"]) - used_muscles)
                     + 2 * bool(e["equipment"]) - 3 * min(5, history.get(e["id"], 0)))
            if any(e["movement_type"] == other["movement_type"]
                   and e["body_area"] == other["body_area"] for other in selected):
                score -= 3
            if phase != "main" and selected:
                score += 4 * bool(set(e["body_area"]) & set(selected[0]["body_area"]))
                score += 3 * (goal == "accessibility" and e["position"] == "seated")
            scores.append(score)
        best = max(scores)
        shortlist = [(e, score) for e, score in zip(feasible, scores) if score >= best - 5]
        if shuffle:
            chosen = rng.choices([e for e, _ in shortlist],
                                 weights=[6 + score - best for _, score in shortlist])[0]
        else:
            chosen = feasible[scores.index(best)]
        return dict(deepcopy(chosen), phase=phase)

    # Reserve a feasible main first, so supporting movements cannot crowd it out.
    warm_pool = [e for e in pool if suitable_phase(e, "warm-up")]
    cool_pool = [e for e in pool if suitable_phase(e, "cooldown")]
    if not warm_pool or not cool_pool:
        return []
    reserve = min(map(cost, warm_pool)) + min(map(cost, cool_pool))
    anchor = pick(mains, "main", level, remaining - reserve)
    if not anchor:
        return []
    selected.append(anchor)
    remaining -= cost(anchor)
    for phase, candidates, reserve in [
        ("warm-up", warm_pool, min(map(cost, cool_pool))), ("cooldown", cool_pool, 0)
    ]:
        eligible = [e for e in candidates if compatible(e, selected)]
        if not eligible:
            return []
        # Aim for up to one eighth of the available time per supporting phase,
        # while allowing the shortest suitable option on a tight budget.
        phase_budget = max(duration * 60 // 8, min(map(cost, eligible)))
        choice = pick(eligible, phase, "beginner", min(phase_budget, remaining - reserve))
        if not choice:
            return []
        selected.append(choice)
        remaining -= cost(choice)
    # Six distinct main movements bound session complexity even for long requests.
    main = [anchor]
    while len(main) < 6:
        target = "intermediate" if level == "advanced" and len(main) in (1, 3) else level
        choice = pick(mains, "main", target, remaining)
        if not choice:
            break
        main.append(choice)
        selected.append(choice)
        remaining -= cost(choice)
    main.sort(key=lambda e: VALID_LEVELS.index(e["level"]))
    if level == "advanced":
        middle = [e for e in main if e["level"] == "intermediate"]
        if len(middle) >= 2:
            main.remove(middle[-1])
            main.append(middle[-1])
    plan = [selected[1], *main, selected[2]]
    if (sum(map(cost, plan)) > duration * 60
            or any(not compatible(e, plan[:i]) for i, e in enumerate(plan))
            or any(not set(e["equipment"]) <= equipment or
                   VALID_LEVELS.index(e["level"]) > VALID_LEVELS.index(level) or
                   not suitable_phase(e, e["phase"]) for e in plan)
            or any(goal not in e["goals"] for e in main)):
        raise RuntimeError("Generated workout failed final constraint validation.")
    return plan


def diagnose_empty_workout(goal, level, available_equipment, duration):
    if not filter_exercises(goal, level, available_equipment):
        return "No goal-relevant main movement matches your equipment and difficulty ceiling."
    if not recommend_workout(goal, level, available_equipment, duration, shuffle=False):
        return "A compatible warm-up, main movement and cooldown could not fit the time budget."
    return None


def calculate_workout_duration(workout):
    return sum(step["seconds"] for step in build_sequence(workout)) / 60


def calculate_interval_seconds(exercise):
    """Return planned work and between-set rest time for timed cardio."""
    if exercise["work_seconds"] is None:
        return None

    work_time = exercise["sets"] * exercise["work_seconds"]
    rest_time = 0

    if exercise["sets"] > 1:
        rest_time = (exercise["sets"] - 1) * exercise["rest_seconds"]

    return work_time + rest_time


def display_workout(workout):

    if len(workout) == 0:
        print("No suitable exercises found.")
        return

    print("\nYour Recommended Workout")
    print("------------------------")

    for exercise in workout:
        print("Exercise:", exercise["name"])
        print("Sets:", exercise["sets"])

        if exercise["reps"] is not None:
            print("Reps:", exercise["reps"])
        elif exercise["hold_seconds"] is not None:
            print("Hold:", exercise["hold_seconds"], "seconds")
        elif exercise["work_seconds"] is not None:
            print("Work:", exercise["work_seconds"], "seconds per set")
            print("Rest:", exercise["rest_seconds"], "seconds between sets")
        else:
            print("Pace: Continuous for duration")

        print("Duration:", exercise["duration"], "minutes")
        print("------------------------")

    total_duration = calculate_workout_duration(workout)
    print("Total workout duration:", total_duration, "minutes")

if __name__ == "__main__":

    goal = "first_pushup"
    level = "beginner"
    available_equipment = []
    duration = 15

    workout = recommend_workout(
        goal,
        level,
        available_equipment,
        duration
    )

    display_workout(workout)

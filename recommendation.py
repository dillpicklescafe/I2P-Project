import random
from copy import deepcopy
from itertools import combinations, groupby
from functools import lru_cache
from math import ceil
from exercises import exercises


VALID_LEVELS = ["beginner", "intermediate", "advanced"]
EQUIPMENT_LABELS = {
    "bar": "Low Bar", "bench": "Bench", "chair": "Chair", "dumbbells": "Dumbbells",
    "resistance_band": "Resistance Band", "step": "Step", "wall": "Wall",
}
SUPPORTED_EQUIPMENT = list(EQUIPMENT_LABELS)
EQUIPMENT_ALIASES = {
    "low_bar": "bar", "dumbbell": "dumbbells", "band": "resistance_band",
    "bands": "resistance_band", "resistance_bands": "resistance_band",
    "bodyweight": None, "no_equipment": None, "none": None,
}


def normalize_equipment(items):
    if not isinstance(items, (list, tuple, set)):
        raise ValueError("Choose equipment from the available options.")
    normalized = []
    no_equipment = False
    for item in items:
        if not isinstance(item, str):
            raise ValueError("Choose equipment from the available options.")
        key = "_".join(item.strip().lower().replace("-", " ").split())
        key = EQUIPMENT_ALIASES.get(key, key)
        if key is None:
            no_equipment = True
            continue
        if key not in EQUIPMENT_LABELS:
            raise ValueError("Choose equipment from the available options.")
        if key not in normalized:
            normalized.append(key)
    if normalized and no_equipment:
        raise ValueError("Choose either no equipment or specific equipment.")
    return normalized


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
    try:
        equipment = set(normalize_equipment(available_equipment))
    except ValueError:
        return []
    matches = [
        exercise.copy() for exercise in CANDIDATES
        if goal in exercise["goals"]
        and VALID_LEVELS.index(exercise["level"]) <= VALID_LEVELS.index(level)
        and set(exercise["equipment"]) <= equipment
    ]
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


GET_READY_SECONDS = 5
ROUTINE_REST_SECONDS = 15
MOVEMENT_TYPES = {e["id"]: e["type"] for e in CANDIDATES}
RESISTANCE_EQUIPMENT = {"bar", "dumbbells", "resistance_band"}
DEMANDING_MOVEMENTS = {"strength", "cardio", "plyometric"}


def timing(e):
    sets = e["sets"]
    rest = e.get("rest_seconds") or ROUTINE_REST_SECONDS
    work = e.get("work_seconds") or e.get("hold_seconds") or (e.get("reps") or 0) * 3
    # Preserve catalog estimates, including setup and pacing. Continuous
    # movements use the catalog time when they have no separate prescription.
    slot = max(ceil(e["duration"] * 60 / sets), work + rest + 5)
    return work or slot - rest - 5, rest, slot


def recovery_required(current, following):
    """Keep explicit recovery and protect consecutive demanding work."""
    if current.get("rest_seconds", 0):
        return True
    hard_work = all(e["level"] == "advanced" and e.get("type", MOVEMENT_TYPES.get(e["id"])) in DEMANDING_MOVEMENTS
                    for e in (current, following))
    repeated = current["id"] == following["id"]
    if repeated and current.get("type", MOVEMENT_TYPES.get(current["id"])) == "strength" and RESISTANCE_EQUIPMENT.intersection(current.get("equipment", [])):
        return True
    primary = current.get("body_area", [])[:1]
    return hard_work and (repeated or bool(primary and primary == following.get("body_area", [])[:1]))


def build_sequence(plan, mode="stagger"):
    """Keep phases in order and cycle across exercises in each phase."""
    if mode not in ("stagger", "block"):
        raise ValueError("Choose block or stagger workout structure.")
    steps = []
    for _, group in groupby(plan, key=lambda e: e.get("phase", "main")):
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
    cadence = (len(steps) + 1) // 2 if 4 <= len(steps) <= 5 else 3
    for index, step in enumerate(steps):
        since_break += 1
        step.update(recovery_seconds=0, transition_seconds=0)
        remaining = len(steps) - index - 1
        if remaining:
            current = by_id[step["exercise_id"]]
            following = by_id[steps[index + 1]["exercise_id"]]
            step["transition_seconds"] = GET_READY_SECONDS
            if recovery_required(current, following):
                step["recovery_kind"] = "required"
                step["recovery_seconds"] = current.get("rest_seconds") or ROUTINE_REST_SECONDS
            elif since_break >= cadence and remaining >= 2:
                step["recovery_kind"] = "optional"
                step["recovery_seconds"] = ROUTINE_REST_SECONDS
            if step["recovery_seconds"]:
                since_break = 0
        step["seconds"] = step["work_seconds"] + step["recovery_seconds"] + step["transition_seconds"]
    return steps


EQUIPMENT_TARGET = 3
MAX_MAIN = 6


def equipment_difficulty(group, level):
    if level == "advanced":
        return (sum(e["level"] == "advanced" for e in group),
                sum(e["level"] == "intermediate" for e in group))
    return (sum(e["level"] == level for e in group),)


def plan_cost(exercise):
    work, rest, _ = timing(exercise)
    return (work + rest + 5) * exercise["sets"]


def equipment_counts(exercises, equipment):
    return {item: sum(item in exercise["equipment"] for exercise in exercises)
            for item in equipment}


@lru_cache(maxsize=512)
def coverage_targets(candidate_ids, equipment):
    candidates = [e for e in CANDIDATES if e["id"] in candidate_ids]
    targets = {}
    for item in equipment:
        matching = [e for e in candidates if item in e["equipment"]]
        targets[item] = int(bool(matching))
        for size in range(min(EQUIPMENT_TARGET, len(matching)), 1, -1):
            if any(all(compatible(e, group[:i]) for i, e in enumerate(group))
                   for group in combinations(matching, size)):
                targets[item] = size
                break
    limit = max(MAX_MAIN, sum(targets.values()))
    budget = sum(sorted(map(plan_cost, candidates), reverse=True)[:limit])
    return targets, limit, budget


@lru_cache(maxsize=512)
def equipment_prefixes(candidate_ids, equipment, budget, level):
    """Keep the strongest compatible partial selections at each depth."""
    candidate_set = set(candidate_ids)
    candidates = [e for e in CANDIDATES if e["id"] in candidate_set]
    targets, limit, _ = coverage_targets(candidate_ids, equipment)
    ceiling = tuple(sorted(targets.values()))
    costs = {e["id"]: plan_cost(e) for e in candidates}
    beam = [((), 0)]
    best = []
    best_coverage = ()
    for _ in range(limit):
        options = {}
        for chosen, used in beam:
            for e in candidates:
                total = used + costs[e["id"]]
                if total > budget or not compatible(e, chosen):
                    continue
                group = (*chosen, e)
                ids = tuple(sorted(x["id"] for x in group))
                if ids in options:
                    continue
                counts = equipment_counts(group, equipment)
                coverage = tuple(sorted(min(EQUIPMENT_TARGET, n) for n in counts.values()))
                challenge = equipment_difficulty(group, level)
                options[ids] = (coverage, challenge, -total, group)
        if not options:
            break
        ranked = sorted(options.values(), key=lambda x: x[:3], reverse=True)
        if ranked[0][0] > best_coverage:
            best_coverage = ranked[0][0]
            best = [row[3] for row in ranked[:16] if row[0] == best_coverage]
        if best_coverage == ceiling:
            break
        beam = [(row[3], -row[2]) for row in ranked[:16]]
    return best


def coverage_rank(plan, equipment):
    return tuple(sorted(min(EQUIPMENT_TARGET, n) for n in equipment_counts(plan, equipment).values()))


def order_main(main, level):
    ordered = sorted(main, key=lambda e: VALID_LEVELS.index(e["level"]))
    medium = [e for e in ordered if e["level"] == "intermediate"]
    if level == "advanced" and len(medium) >= 2:
        ordered.remove(medium[-1])
        ordered.append(medium[-1])
    return ordered


def fits_schedule(plan, budget):
    return all(sum(step["seconds"] for step in build_sequence(plan, mode)) <= budget
               for mode in ("block", "stagger"))


def repair_coverage(main, support, candidates, equipment, budget, level):
    """Try local replacements with exact schedule durations after the bounded search."""
    targets, limit, _ = coverage_targets(tuple(e["id"] for e in candidates if e["equipment"]), tuple(sorted(equipment)))
    while True:
        plan = [support[0], *main, support[1]]
        counts = equipment_counts(plan, equipment)
        missing = {item for item in equipment if counts[item] < targets[item]}
        if not missing:
            return main
        current_rank = coverage_rank(plan, equipment)
        best_rank = (current_rank, equipment_difficulty(main, level))
        best = None
        for e in candidates:
            if not missing.intersection(e["equipment"]):
                continue
            # Preserve both phase boundaries and the established complexity limit.
            alternatives = [main[:i] + main[i+1:] for i in range(len(main))]
            if len(main) < limit:
                alternatives.append(main)
            for others in alternatives:
                if not compatible(e, [*support, *others]):
                    continue
                revised = order_main([*others, dict(e, phase="main")], level)
                if level == "advanced" and sum(x["level"] == "advanced" for x in revised) < min(
                        2, sum(x["level"] == "advanced" for x in main)):
                    continue
                proposal = [support[0], *revised, support[1]]
                rank = (coverage_rank(proposal, equipment), equipment_difficulty(revised, level))
                if rank[0] > current_rank and rank > best_rank and fits_schedule(proposal, budget):
                    best, best_rank = revised, rank
        if best is None:
            return main
        main = best


def short_plan_repair(main, support, candidates, equipment, warm_pool, cool_pool, budget, level):
    """Check joint coverage with actual schedules when a short plan falls short."""
    equipped = tuple(e["id"] for e in candidates if e["equipment"])
    targets, _, _ = coverage_targets(equipped, tuple(sorted(equipment)))
    counts = equipment_counts([*main, *support], equipment)
    deficient = sorted((item for item in equipment if counts[item] < targets[item]),
                       key=lambda item: (counts[item], item))
    if not deficient:
        return main, support
    warm = sorted(warm_pool, key=plan_cost)
    cool = sorted(cool_pool, key=plan_cost)
    repaired = False
    for item in deficient:
        if counts[item] >= targets[item]:
            continue
        required = {key: min(EQUIPMENT_TARGET, count) for key, count in counts.items() if count}
        required[item] = targets[item]
        choices = {key: [e for e in candidates if key in e["equipment"]] for key in required}
        visited = set()
        def find_group(group, work):
            identity = frozenset(e["id"] for e in group)
            if identity in visited or len(visited) >= 4096 or work >= budget:
                return None
            visited.add(identity)
            have = equipment_counts(group, required)
            pending = {key: [e for e in choices[key] if compatible(e, group)]
                       for key, number in required.items() if have[key] < number}
            if any(len(eligible) < required[key] - have[key] for key, eligible in pending.items()):
                return None
            if pending:
                for e in min(pending.values(), key=len):
                    found = find_group([*group, e], work + timing(e)[0] * e["sets"])
                    if found:
                        return found
                return None
            ordered = order_main([dict(e, phase="main") for e in group], level)
            for before in warm:
                if not compatible(before, ordered):
                    continue
                for after in cool:
                    if not compatible(after, [before, *ordered]):
                        continue
                    ends = [dict(before, phase="warm-up"), dict(after, phase="cooldown")]
                    if fits_schedule([ends[0], *ordered, ends[1]], budget):
                        return ordered, ends
            return None
        found = find_group([], 0)
        if found:
            main, support = found
            counts = equipment_counts([*main, *support], equipment)
            repaired = True
    if repaired and level == "advanced":
        needed = 2 - sum(e["level"] == "advanced" for e in main)
        hard = [e for e in candidates if e["level"] == "advanced" and compatible(e, [*main, *support])]
        for amount in range(min(needed, len(hard)), 0, -1):
            for extra in combinations(hard, amount):
                if not all(compatible(e, extra[:i]) for i, e in enumerate(extra)):
                    continue
                trial = order_main([*main, *(dict(e, phase="main") for e in extra)], level)
                if fits_schedule([support[0], *trial, support[1]], budget):
                    return trial, support
    return main, support


def advanced_mix_distance(main):
    hard = [e for e in main if e["level"] == "advanced"]
    def work(exercise):
        return timing(exercise)[0] * exercise["sets"]

    shares = (len(hard) / len(main), sum(map(work, hard)) / sum(map(work, main)))
    return sum(max(0.5 - share, share - 0.7, 0) for share in shares)


def trim_advanced_fill(main, equipment, support):
    """Remove easier filler when it dilutes both progression and training time."""
    current = main
    required_coverage = {item: min(EQUIPMENT_TARGET, n)
                         for item, n in equipment_counts([*main, *support], equipment).items()}
    while len(current) > 4:
        best, distance = current, advanced_mix_distance(current)
        medium = sum(e["level"] == "intermediate" for e in current)
        for i, exercise in enumerate(current):
            if exercise["level"] == "advanced" or (exercise["level"] == "intermediate" and medium <= 2):
                continue
            choice = current[:i] + current[i+1:]
            counts = equipment_counts([*choice, *support], equipment)
            if any(counts[item] < target for item, target in required_coverage.items()):
                continue
            score = advanced_mix_distance(choice)
            if score < distance:
                best, distance = choice, score
        if best is current:
            break
        current = best
    return order_main(current, "advanced")


def recommend_workout(goal, level, available_equipment, duration, shuffle=True,
                      random_seed=None, history=None):
    if type(duration) is not int or duration <= 0 or type(shuffle) is not bool:
        return []
    mains = filter_exercises(goal, level, available_equipment)
    if not mains:
        return []
    equipment = set(normalize_equipment(available_equipment))
    pool = [e for e in CANDIDATES if set(e["equipment"]) <= equipment]
    history = history or {}
    rng = random.Random(random_seed)
    selected = []
    budget = duration * 60 - GET_READY_SECONDS
    remaining = budget

    cost = plan_cost

    def pick(candidates, phase, target, budget):
        feasible = [e for e in candidates if suitable_phase(e, phase)
                    and cost(e) <= budget and compatible(e, selected)]
        if not feasible:
            return None
        if phase == "main" and level == "advanced":
            appropriate = [e for e in feasible if e["level"] == target]
            if appropriate:
                feasible = appropriate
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
    equipped = tuple(e["id"] for e in mains if e["equipment"])
    kit = tuple(sorted(equipment))
    prefixes = []
    if equipped:
        _, _, maximum_cost = coverage_targets(equipped, kit)
        prefixes = equipment_prefixes(equipped, kit, min(remaining - reserve, maximum_cost), level)
    if prefixes:
        ranked = sorted(prefixes, key=lambda group: (
            equipment_difficulty(group, level),
            -sum(history.get(e["id"], 0) for e in group),
        ), reverse=True)
        best = ranked[0]
        tied = [group for group in ranked if
                equipment_difficulty(group, level) == equipment_difficulty(best, level)
                and sum(history.get(e["id"], 0) for e in group) == sum(history.get(e["id"], 0) for e in best)]
        main = [dict(deepcopy(e), phase="main") for e in (rng.choice(tied) if shuffle else best)]
    else:
        anchor = pick(mains, "main", level, remaining - reserve)
        if not anchor:
            return []
        main = [anchor]
    selected.extend(main)
    remaining -= sum(map(cost, main))
    support = []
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
        support.append(choice)
        remaining -= cost(choice)
    while len(main) < MAX_MAIN:
        hard = sum(e["level"] == "advanced" for e in main)
        medium = sum(e["level"] == "intermediate" for e in main)
        balance = hard >= 2 and (medium < 2 or hard / len(main) >= 0.6)
        target = "intermediate" if level == "advanced" and balance else level
        choice = pick(mains, "main", target, remaining)
        if not choice:
            break
        main.append(choice)
        selected.append(choice)
        remaining -= cost(choice)
    if level == "advanced" and len(main) >= MAX_MAIN:
        # A joint equipment target can fill all six places with easier
        # movements. Add up to two distinct Hard movements if time allows.
        while sum(e["level"] == "advanced" for e in main) < 2:
            hard_candidates = [e for e in mains if e["level"] == "advanced"]
            choice = pick(hard_candidates, "main", "advanced", remaining)
            if not choice:
                break
            main.append(choice)
            selected.append(choice)
            remaining -= cost(choice)
    main = order_main(main, level)
    if equipment:
        main = repair_coverage(main, support, mains, equipment, budget, level)
        if duration <= 15:
            main, support = short_plan_repair(main, support, mains, equipment, warm_pool,
                                               cool_pool, budget, level)
    if level == "advanced":
        trimmed = trim_advanced_fill(main, equipment, support)
        if fits_schedule([support[0], *trimmed, support[1]], budget):
            main = trimmed
    plan = [support[0], *main, support[1]]
    if (not fits_schedule(plan, budget)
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

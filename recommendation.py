import random
from copy import deepcopy
from itertools import combinations, groupby
from collections import Counter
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
    if not isinstance(e, dict):
        return False
    strings = ("name", "movement_type", "position", "type")
    lists = ("body_area", "goals", "instructions")
    if any(not isinstance(e.get(k), str) or not e[k].strip() for k in strings):
        return False
    if any(not isinstance(e.get(k), list) or not e[k]
           or any(not isinstance(value, str) or not value.strip() for value in e[k]) for k in lists):
        return False
    return (e.get("level") in VALID_LEVELS
            and isinstance(e.get("equipment"), list)
            and all(item in SUPPORTED_EQUIPMENT for item in e["equipment"])
            and len(e["equipment"]) == len(set(e["equipment"]))
            and e.get("phase", "main") in ("warm-up", "main", "cooldown")
            and all(type(e.get(k)) is int and e[k] > 0 for k in ("sets", "duration", "id"))
            and all(e.get(k) is None or type(e[k]) is int and e[k] > 0
                    for k in ("reps", "hold_seconds", "work_seconds"))
            and (e.get("rest_seconds") is None or type(e["rest_seconds"]) is int and e["rest_seconds"] >= 0))


def audit_catalog(records):
    identifiers = Counter(e["id"] for e in records if isinstance(e, dict) and type(e.get("id")) is int)
    accepted, rejected = [], []
    for exercise in records:
        if not valid_metadata(exercise):
            rejected.append((exercise.get("id") if isinstance(exercise, dict) else None, "invalid_metadata"))
        elif identifiers[exercise["id"]] > 1:
            rejected.append((exercise["id"], "duplicate_id"))
        else:
            accepted.append(exercise)
    return tuple(accepted), tuple(rejected)


# Catalog records are static during a server run. Validate once at startup.
CANDIDATES, CATALOG_REJECTIONS = audit_catalog(exercises)
GOALS = sorted({goal for e in CANDIDATES for goal in e["goals"]})


def get_available_goals():
    return GOALS.copy()


def get_available_levels(goal=None):
    return VALID_LEVELS.copy() if goal is None or goal in get_available_goals() else []


def get_available_equipment():
    """Return equipment choices supported by the planner UI."""
    return SUPPORTED_EQUIPMENT.copy()


def normalize_preferences(data):
    """Validate the form/API contract without changing the direct planner's duration range."""
    if not isinstance(data, dict):
        raise ValueError("Provide workout preferences as an object.")
    goal, level, duration = (data.get(key) for key in ("goal", "level", "duration"))
    if goal not in GOALS:
        raise ValueError("Choose a fitness goal from the available options.")
    if level not in VALID_LEVELS:
        raise ValueError("Choose beginner, intermediate, or advanced difficulty.")
    if not isinstance(data.get("equipment"), list):
        raise ValueError("Choose equipment from the available options.")
    equipment = normalize_equipment(data["equipment"])
    if type(duration) is not int or duration not in range(15, 181, 15):
        raise ValueError("Choose a time from 15 minutes to 3 hours in 15-minute increments.")
    if data.get("structure_mode", "stagger") not in ("stagger", "block"):
        raise ValueError("Choose block or stagger workout structure.")
    if data.get("continue_mode", "manual") not in ("auto", "manual"):
        raise ValueError("Choose a transition preference.")
    return goal, level, equipment, duration


def eligibility_reason(exercise, goal, level, equipment, phase, *, replacing=None):
    if set(exercise["equipment"]) - equipment:
        return "equipment_required"
    if VALID_LEVELS.index(exercise["level"]) > VALID_LEVELS.index(level):
        return "difficulty_ceiling"
    if not suitable_phase(exercise, phase):
        return "phase_incompatible"
    if phase == "main" and goal not in exercise["goals"]:
        # Preserve the existing Accessibility Swap movement-overlap rule.
        if not (goal == "accessibility" and replacing is not None
                and replacing["level"] == exercise["level"]
                and set(replacing["goals"]).intersection(exercise["goals"])):
            return "goal_incompatible"
    return None


def filter_exercises(goal, level, available_equipment):
    """Return matching exercises without changing the database."""
    if not isinstance(goal, str) or goal not in get_available_goals():
        return []
    if level not in VALID_LEVELS:
        return []
    try:
        equipment = tuple(sorted(normalize_equipment(available_equipment)))
    except ValueError:
        return []
    matches = [
        exercise.copy() for exercise in phase_pools(goal, level, equipment)["main"]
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


def interleave_sets(members):
    """Repair the round-robin tail only when it contains avoidable repeats."""
    pairs = sorted(((n, e) for e in members for n in range(1, e["sets"] + 1)), key=lambda pair: pair[0])
    if len(members) < 2:
        return pairs
    remaining = [e["sets"] for e in members]
    total = sum(remaining)
    minimum = max(0, 2 * max(remaining) - total - 1)
    repeats = sum(a[1]["id"] == b[1]["id"] for a, b in zip(pairs, pairs[1:]))
    if repeats == minimum:
        return pairs

    pairs = []
    last_seen = [-total] * len(members)
    last = None
    for position in range(total):
        options = []
        for i, count in enumerate(remaining):
            if not count:
                continue
            # After this choice, each other exercise has a gap before its
            # first occurrence. The chosen one has one fewer available gap.
            left = total - position - 1
            bound = max(0, *(2 * (n - (j == i)) - left - (j != i) for j, n in enumerate(remaining)))
            needs_recovery = last is not None and recovery_required(members[last], members[i])
            switches_equipment = last is not None and members[last].get("equipment") != members[i].get("equipment")
            options.append((int(last == i) + bound, i == last, last_seen[i], needs_recovery,
                            switches_equipment, -count, i))
        i = min(options)[-1]
        remaining[i] -= 1
        exercise = members[i]
        pairs.append((exercise["sets"] - remaining[i], exercise))
        last_seen[i], last = position, i
    return pairs


def build_sequence(plan, mode="stagger", *, optimize=True):
    """Keep phases in order and cycle across exercises in each phase."""
    if mode not in ("stagger", "block"):
        raise ValueError("Choose block or stagger workout structure.")
    steps = []
    for _, group in groupby(plan, key=lambda e: e.get("phase", "main")):
        members = list(group)
        if mode == "stagger" and optimize:
            pairs = interleave_sets(members)
        else:
            pairs = [(n, e) for e in members for n in range(1, e["sets"] + 1)]
            if mode == "stagger":
                pairs.sort(key=lambda pair: pair[0])
        for n, e in pairs:
            work, rest, slot = timing(e)
            steps.append(dict(key=f"{e['id']}:{n}", exercise_id=e["id"], set_number=n,
                              phase=e.get("phase", "main"), work_seconds=work,
                              total_sets=e["sets"], position=len(steps),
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
    return {item: len({exercise["id"] for exercise in exercises if item in exercise["equipment"]})
            for item in equipment}


def minimum_coverage(equipment):
    return dict.fromkeys(equipment, 2 if len(equipment) == 1 else 1)


def rank_counts(counts):
    targets = minimum_coverage(counts)
    return (sum(count > 0 for count in counts.values()),
            sum(min(count, targets[item]) for item, count in counts.items()),
            *sorted(min(EQUIPMENT_TARGET, count) for count in counts.values()))


@lru_cache(maxsize=8192)
def phase_pools(goal, level, kit):
    equipment = set(kit)
    allowed = [e for e in CANDIDATES if set(e["equipment"]) <= equipment]
    return {phase: tuple(e for e in allowed if eligibility_reason(e, goal, level, equipment, phase) is None)
            for phase in ("warm-up", "main", "cooldown")}


def minimum_exercise_time(exercise):
    # A lower bound across both styles. Between any two sets of this
    # exercise there is a transition and any prescribed explicit recovery.
    sets = exercise["sets"]
    between_sets = GET_READY_SECONDS + (exercise.get("rest_seconds") or 0)
    return timing(exercise)[0] * sets + between_sets * (sets - 1)


def equipment_availability(plan, goal, level, equipment, duration):
    requested = normalize_equipment(equipment)
    counts = equipment_counts(plan, requested)
    targets = minimum_coverage(requested)
    status, details = ("no_valid_plan" if not plan else "not_requested"), {}
    if requested:
        eligible = {e["id"]: e for entries in phase_pools(goal, level, tuple(sorted(requested))).values() for e in entries}
        for item, target in targets.items():
            matching = [e for e in eligible.values() if item in e["equipment"]]
            # For a missing type, prove that even one exercise could not fit.
            # Inability to reach a two-exercise target is weaker evidence.
            time_target = target if counts[item] else 1
            if counts[item] >= target:
                reason, feedback = "full", ""
            elif not matching:
                reason = "unavailable"
                feedback = f"No suitable {EQUIPMENT_LABELS[item]} exercises are available for this goal and level."
            elif len(matching) < target and counts[item] == len(matching):
                reason = "catalog_shortfall"
                feedback = f"{EQUIPMENT_LABELS[item]}: {counts[item]} suitable exercise included."
            elif sum(sorted(map(minimum_exercise_time, matching))[:time_target]) > duration * 60 - GET_READY_SECONDS:
                reason = "duration_constrained"
                feedback = f"The {EQUIPMENT_LABELS[item]} target exceeds the available workout time."
            else:
                reason = "search_inconclusive"
                feedback = f"{EQUIPMENT_LABELS[item]}: {counts[item]} of {target} included in this plan."
            details[item] = dict(count=counts[item], target=target, eligible=len(matching),
                                 reason=reason, feedback=feedback)
        if plan:
            reasons = {item["reason"] for item in details.values()}
            status = ("full" if reasons == {"full"} else "partial" if any(counts.values())
                      else "search_inconclusive" if "search_inconclusive" in reasons
                      else "duration_constrained" if "duration_constrained" in reasons else "unavailable")
    return dict(requested_equipment=requested, equipment_used=[item for item in requested if counts[item]],
                distinct_coverage=sum(count > 0 for count in counts.values()), counts=counts,
                targets=targets, status=status, items=details)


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
                coverage = rank_counts(counts)
                challenge = equipment_difficulty(group, level)
                options[ids] = (coverage, challenge, -total, group)
        if not options:
            break
        ranked = sorted(options.values(), key=lambda x: x[:3], reverse=True)
        if ranked[0][0] > best_coverage:
            best_coverage = ranked[0][0]
            best = [row[3] for row in ranked[:16] if row[0] == best_coverage]
        if best_coverage[2:] == ceiling:
            break
        beam = [(row[3], -row[2]) for row in ranked[:16]]
    return best


def coverage_rank(plan, equipment):
    return rank_counts(equipment_counts(plan, equipment))


class NoSwapAlternative(ValueError):
    def __init__(self, coverage_blocked):
        self.reason = "equipment_coverage_protected" if coverage_blocked else "no_candidate"
        super().__init__("No suitable alternative preserves this workout's equipment coverage."
                         if coverage_blocked else "No suitable alternative available.")


class StaleSwapTarget(ValueError):
    """The requested exercise no longer belongs to the draft."""


def swap_plan(plan, exercise_id, goal, level, equipment, duration, history=None, previous=None):
    """Replace exactly one card after testing both execution styles."""
    if type(exercise_id) is not int:
        raise ValueError("This preview has changed.")
    index = next((i for i, exercise in enumerate(plan) if exercise["id"] == exercise_id), None)
    if index is None:
        raise StaleSwapTarget("This preview has changed.")
    original = plan[index]
    others = plan[:index] + plan[index + 1:]
    chosen_equipment = set(equipment)
    counts = equipment_counts(plan, equipment)
    targets = minimum_coverage(equipment)
    floor = {item: min(count, targets[item]) for item, count in counts.items()}
    choices = []
    coverage_blocked = False
    for candidate in CANDIDATES:
        if candidate["id"] == exercise_id or not compatible(candidate, others):
            continue
        if eligibility_reason(candidate, goal, level, chosen_equipment, original["phase"], replacing=original):
            continue
        candidate_level = VALID_LEVELS.index(candidate["level"])
        if candidate_level > VALID_LEVELS.index(original["level"]):
            continue
        replacement = dict(candidate, phase=original["phase"])
        revised = [*plan[:index], replacement, *plan[index + 1:]]
        if not fits_schedule(revised, duration * 60 - GET_READY_SECONDS):
            continue
        revised_counts = equipment_counts(revised, equipment)
        if any(revised_counts[item] < minimum for item, minimum in floor.items()):
            coverage_blocked = True
            continue
        coverage = rank_counts(revised_counts)
        losses = sum(max(0, count - revised_counts[item]) for item, count in counts.items())
        rank = (*coverage[:2], -losses, candidate["level"] == original["level"],
                candidate["equipment"] == original["equipment"],
                candidate["movement_type"] == original["movement_type"],
                goal in candidate["goals"],
                bool(set(original["goals"]).intersection(candidate["goals"])),
                candidate["type"] == original["type"],
                *coverage[2:],
                -(history or {}).get(candidate["id"], 0),
                -sum(other["movement_type"] == candidate["movement_type"] for other in others),
                -candidate["id"])
        choices.append((rank, revised, candidate["id"]))
    if not choices:
        raise NoSwapAlternative(coverage_blocked)
    best = max(item[0][:5] for item in choices)
    top = [entry for entry in choices if entry[0][:5] == best]
    fresh = [entry for entry in top if entry[2] != previous]
    return max(fresh or top, key=lambda entry: entry[0])[1]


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


def search_plan(plan, pools, equipment, budget, level):
    """Repair an under-covered plan by testing complete phase assignments.

    The existing prefix and short-plan searches handle the main slots first.
    This pass includes valid equipment-using warm-ups and cooldowns, and keeps
    the best valid intermediate plans to explore pairs of replacements.
    """
    targets = minimum_coverage(equipment)
    available = equipment_counts([e for pool in pools.values() for e in pool], equipment)
    targets = {item: min(target, available[item]) for item, target in targets.items()}
    required_hard = min(2, sum(e["phase"] == "main" and e["level"] == "advanced" for e in plan))

    def meets(candidate):
        return all(value >= targets[item] for item, value in equipment_counts(candidate, equipment).items())

    if plan and meets(plan):
        return plan
    checked = set()
    limit = 384

    def viable(candidate):
        key = tuple((e["id"], e["phase"]) for e in candidate)
        if key in checked or len(checked) >= limit:
            return False
        checked.add(key)
        return (sum(e["phase"] == "main" and e["level"] == "advanced" for e in candidate) >= required_hard
                and all(compatible(e, candidate[:i]) for i, e in enumerate(candidate))
                and fits_schedule(candidate, budget))

    def score(candidate):
        return coverage_rank(candidate, equipment), equipment_difficulty(candidate[1:-1], level)

    ranked_pools = {phase: sorted(pool, key=lambda e: (-len(set(e["equipment"]) & set(targets)),
                                                     plan_cost(e), e["id"]))
                    for phase, pool in pools.items()}
    best = plan
    if not best:
        # Check several anchors independently so incompatible endcaps or a
        # conservative catalog reserve cannot strand a feasible short plan.
        ends = [sorted(pools[phase], key=plan_cost)[:8] for phase in ("warm-up", "cooldown")]
        for anchor in ranked_pools["main"]:
            for warm in ends[0]:
                for cool in ends[1]:
                    candidate = [dict(warm, phase="warm-up"), dict(anchor, phase="main"), dict(cool, phase="cooldown")]
                    if viable(candidate) and (not best or score(candidate) > score(best)):
                        best = candidate
                    if best and meets(best) or len(checked) >= limit:
                        return best
    if not best:
        return []
    beam = [best]
    for _ in range(2):
        alternatives = []
        for current in beam:
            counts = equipment_counts(current, equipment)
            missing = {item for item, target in targets.items() if counts[item] < target}
            positions = [(i, e["phase"]) for i, e in enumerate(current)]
            if len(current) - 2 < max(MAX_MAIN, sum(targets.values())):
                positions.append((len(current) - 1, "main"))
            for index, phase in positions:
                add = (index, phase) == (len(current) - 1, "main")
                tail = current[index if add else index + 1:]
                for e in ranked_pools[phase]:
                    if not missing.intersection(e["equipment"]):
                        continue
                    trial = [*current[:index], dict(e, phase=phase), *tail]
                    trial[1:-1] = order_main(trial[1:-1], level)
                    if viable(trial):
                        if score(trial) > score(best):
                            best = trial
                        if meets(best):
                            return best
                        alternatives.append(trial)
        beam = sorted(alternatives, key=score, reverse=True)[:8]
        if not beam or len(checked) >= limit:
            break
    return best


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
    pools = phase_pools(goal, level, tuple(sorted(equipment)))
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
    warm_pool = pools["warm-up"]
    cool_pool = pools["cooldown"]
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
            return search_plan([], pools, equipment, budget, level)
        main = [anchor]
    selected.extend(main)
    remaining -= sum(map(cost, main))
    support = []
    for phase, candidates, reserve in [
        ("warm-up", warm_pool, min(map(cost, cool_pool))), ("cooldown", cool_pool, 0)
    ]:
        eligible = [e for e in candidates if compatible(e, selected)]
        if not eligible:
            return search_plan([], pools, equipment, budget, level)
        # Aim for up to one eighth of the available time per supporting phase,
        # while allowing the shortest suitable option on a tight budget.
        phase_budget = max(duration * 60 // 8, min(map(cost, eligible)))
        choice = pick(eligible, phase, "beginner", min(phase_budget, remaining - reserve))
        if not choice:
            return search_plan([], pools, equipment, budget, level)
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
    if equipment:
        plan = search_plan(plan, pools, equipment, budget, level)
    if (not fits_schedule(plan, budget)
            or any(not compatible(e, plan[:i]) for i, e in enumerate(plan))
            or any(not set(e["equipment"]) <= equipment or
                   VALID_LEVELS.index(e["level"]) > VALID_LEVELS.index(level) or
                   not suitable_phase(e, e["phase"]) for e in plan)
            or any(goal not in e["goals"] for e in plan[1:-1])):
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

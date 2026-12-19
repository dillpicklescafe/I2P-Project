"""Evaluate the full preference grid twice. Run python benchmark.py."""
from collections import Counter
from itertools import combinations, product
from time import perf_counter, process_time
import json

from recommendation import (
    MOVEMENT_FAMILIES, VALID_LEVELS, build_sequence, filter_exercises, get_available_equipment,
    get_available_goals, recommend_workout, suitable_phase, CANDIDATES, timing,
)


def valid_timing(steps, plan, mode):
    by_id = {exercise["id"]: exercise for exercise in plan}
    since_break = 0
    cadence = {4: 2, 5: 3}.get(len(steps), 3)
    for index, step in enumerate(steps):
        since_break += 1
        exercise = by_id[step["exercise_id"]]
        rest = transition = 0
        kind = None
        left = len(steps) - index - 1
        if left:
            other = by_id[steps[index + 1]["exercise_id"]]
            transition = 5
            hard_types = {"strength", "cardio", "plyometric"}
            repeated = exercise["id"] == other["id"]
            loaded_repeat = repeated and exercise["type"] == "strength" and any(
                item in exercise["equipment"] for item in ("dumbbells", "resistance_band", "bar"))
            hard_overlap = (exercise["level"] == other["level"] == "advanced"
                            and exercise["type"] in hard_types and other["type"] in hard_types
                            and (repeated or exercise["body_area"][0] == other["body_area"][0]))
            if exercise["rest_seconds"] or loaded_repeat or hard_overlap:
                rest, kind = exercise["rest_seconds"] or 15, "required"
            elif since_break == cadence and left >= 2:
                rest, kind = 15, "optional"
            if rest:
                since_break = 0
        if (step["recovery_seconds"] != rest or step["transition_seconds"] != transition
                or step.get("recovery_kind") != kind or step["work_seconds"] <= 0
                or step["seconds"] != step["work_seconds"] + rest + transition):
            return False
    return True


def compatible_group(group):
    ids = [MOVEMENT_FAMILIES.get(e["id"], e["id"]) for e in group]
    return len(set(ids)) == len(ids) and not any(
        e["name"] in (other["easier_variation"], other["harder_variation"])
        for e in group for other in group if e is not other)


def equipment_shortfall(item, candidates, kit, minutes):
    pool = [e for e in CANDIDATES if set(e["equipment"]) <= set(kit)]
    warm = [e for e in pool if suitable_phase(e, "warm-up")]
    cool = [e for e in pool if suitable_phase(e, "cooldown")]
    matching = [e for e in candidates if item in e["equipment"]]
    if len(matching) < 3:
        return "catalog_below_three"
    triples = [group for group in combinations(matching, 3) if compatible_group(group)]
    if not triples:
        return "overlapping_variations"
    could_fit = False
    for group in triples:
        work = sum(timing(e)[0] * e["sets"] for e in group)
        if work > minutes * 60:
            continue
        could_fit = True
        for before in warm:
            for after in cool:
                if not compatible_group([before, *group, after]):
                    continue
                plan = [dict(before, phase="warm-up"), *(dict(e, phase="main") for e in group),
                        dict(after, phase="cooldown")]
                if all(sum(step["seconds"] for step in build_sequence(plan, mode)) <= minutes * 60
                       for mode in ("stagger", "block")):
                    return "standalone_witness_joint_coverage_unproven"
    return "work_alone_exceeds_budget" if not could_fit else "joint_feasibility_unproven"


def evaluate(durations=range(15, 181, 15)):
    equipment = get_available_equipment()
    subsets = [list(items) for n in range(len(equipment) + 1) for items in combinations(equipment, n)]
    counts, advanced, problems = Counter(), Counter(), Counter()
    unique = set()
    coverage = Counter()
    difficulty_shares = Counter()
    elapsed = longest = cpu_elapsed = cpu_longest = 0
    unsuccessful = None
    for goal, level, kit, minutes in product(get_available_goals(), VALID_LEVELS, subsets, durations):
        signatures = set()
        candidates = filter_exercises(goal, level, kit)
        available = sum(e["level"] == "advanced" for e in candidates)
        reasons = {}
        for seed in (3, 17):
            start = perf_counter()
            cpu_start = process_time()
            plan = recommend_workout(goal, level, kit, minutes, random_seed=seed)
            runtime = perf_counter() - start
            cpu = process_time() - cpu_start
            cpu_elapsed += cpu
            cpu_longest = max(cpu_longest, cpu)
            elapsed += runtime
            longest = max(longest, runtime)
            counts["requests"] += 1
            if not plan:
                counts["empty"] += 1
                unsuccessful = [goal, level, kit, minutes, seed]
                continue
            steps = build_sequence(plan)
            block = build_sequence(plan, "block")
            main = plan[1:-1]
            expected = {f"{e['id']}:{n}" for e in plan for n in range(1, e["sets"] + 1)}
            sequences = (steps, block)
            key_lists = [[s["key"] for s in sequence] for sequence in sequences]
            violations = {
                "timing": not (valid_timing(steps, plan, "stagger") and valid_timing(block, plan, "block")),
                "equipment": any(set(e["equipment"]) - set(kit) for e in plan),
                "difficulty": any(VALID_LEVELS.index(e["level"]) > VALID_LEVELS.index(level) for e in plan),
                "goal": any(goal not in e["goals"] for e in main),
                "phase": not main or plan[0]["phase"] != "warm-up" or plan[-1]["phase"] != "cooldown"
                    or any(e["phase"] != "main" for e in main) or any(not suitable_phase(e, e["phase"]) for e in plan),
                "duration": any(5 + sum(s["seconds"] for s in sequence) > minutes * 60 for sequence in sequences),
                "duplicate_sets": any(len(keys) != len(set(keys)) for keys in key_lists),
                "missing_or_extra_sets": any(set(keys) != expected for keys in key_lists),
                "near_equivalent": len({MOVEMENT_FAMILIES.get(e["id"], e["id"]) for e in plan}) != len(plan),
                "variation": any(e["name"] in (o["easier_variation"], o["harder_variation"])
                                 for e in plan for o in plan if e is not o),
            }
            problems.update({k: int(v) for k, v in violations.items()})
            if any(violations.values()):
                continue
            counts["valid"] += 1
            for item in kit:
                covered = sum(item in e["equipment"] for e in plan)
                if covered >= 3:
                    coverage["target_achieved"] += 1
                else:
                    if item not in reasons:
                        reasons[item] = equipment_shortfall(item, candidates, kit, minutes)
                    coverage[reasons[item]] += 1
            signature = tuple(e["id"] for e in plan)
            unique.add(signature)
            signatures.add(signature)
            if level == "advanced":
                selected = sum(e["level"] == "advanced" for e in main)
                advanced[f"{available} available / {selected} selected"] += 1
                hard_ids = {e["id"] for e in main if e["level"] == "advanced"}
                main_work = sum(step["work_seconds"] for step in steps if step["phase"] == "main")
                hard_work = sum(step["work_seconds"] for step in steps if step["exercise_id"] in hard_ids)
                difficulty_shares["distinct 50–70% Hard"] += 0.5 <= selected / len(main) <= 0.7
                difficulty_shares["work time 50–70% Hard"] += 0.5 <= hard_work / main_work <= 0.7
                difficulty_shares["at least two Hard"] += selected >= 2
                difficulty_shares["total Advanced"] += 1
        counts["two_distinct_seed_results"] += len(signatures) == 2
    return dict(counts=counts, unique=len(unique), violations=problems, advanced=advanced, coverage=coverage, difficulty_shares=difficulty_shares,
                average_ms=elapsed * 1000 / counts["requests"], maximum_ms=longest * 1000,
                cpu_average_ms=cpu_elapsed * 1000 / counts["requests"], cpu_maximum_ms=cpu_longest * 1000,
                last_empty=unsuccessful,
                rejects_invalid=not recommend_workout("unknown", "beginner", [], 15),
                insufficient_one_minute=not recommend_workout("first_pushup", "beginner", [], 1))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--durations", type=int, nargs="+", default=list(range(15, 181, 15)))
    print(json.dumps(evaluate(parser.parse_args().durations), indent=2, sort_keys=True))

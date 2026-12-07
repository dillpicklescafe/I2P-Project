"""Evaluate the full preference grid twice. Run python benchmark.py."""
from collections import Counter
from itertools import combinations, product
from time import perf_counter, process_time
import json

from recommendation import (
    MOVEMENT_FAMILIES, VALID_LEVELS, build_sequence, filter_exercises, get_available_equipment,
    get_available_goals, recommend_workout, suitable_phase,
)


def valid_timing(steps, plan, mode):
    by_id = {exercise["id"]: exercise for exercise in plan}
    since_break = 0
    for index, step in enumerate(steps):
        since_break += 1
        exercise = by_id[step["exercise_id"]]
        rest = transition = 0
        if index + 1 < len(steps):
            following = steps[index + 1]
            other = by_id[following["exercise_id"]]
            transition = 5 if exercise["id"] != other["id"] else 0
            shared_area = set(exercise["body_area"]).intersection(other["body_area"])
            required = (exercise.get("rest_seconds") or exercise["level"] == "advanced"
                        or other["level"] == "advanced" or shared_area or exercise["id"] == other["id"])
            if required or since_break >= 3:
                rest = exercise.get("rest_seconds") or 15
                if step.get("recovery_kind") != ("required" if required else "optional"):
                    return False
                since_break = 0
        if (step["recovery_seconds"] != rest or step["transition_seconds"] != transition
                or step["work_seconds"] <= 0 or step["seconds"] != step["work_seconds"] + rest + transition):
            return False
    return True


def evaluate():
    equipment = get_available_equipment()
    subsets = [list(items) for n in range(len(equipment) + 1) for items in combinations(equipment, n)]
    counts, advanced, problems = Counter(), Counter(), Counter()
    unique = set()
    elapsed = longest = cpu_elapsed = cpu_longest = 0
    unsuccessful = None
    for goal, level, kit, minutes in product(get_available_goals(), VALID_LEVELS, subsets, range(15, 181, 15)):
        signatures = set()
        available = sum(e["level"] == "advanced" for e in filter_exercises(goal, level, kit))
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
                "duration": any(sum(s["seconds"] for s in sequence) > minutes * 60 for sequence in sequences),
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
            signature = tuple(e["id"] for e in plan)
            unique.add(signature)
            signatures.add(signature)
            if level == "advanced":
                selected = sum(e["level"] == "advanced" for e in main)
                advanced[f"{available} available / {selected} selected"] += 1
        counts["two_distinct_seed_results"] += len(signatures) == 2
    return dict(counts=counts, unique=len(unique), violations=problems, advanced=advanced,
                average_ms=elapsed * 1000 / counts["requests"], maximum_ms=longest * 1000,
                cpu_average_ms=cpu_elapsed * 1000 / counts["requests"], cpu_maximum_ms=cpu_longest * 1000,
                last_empty=unsuccessful,
                rejects_invalid=not recommend_workout("unknown", "beginner", [], 15),
                insufficient_one_minute=not recommend_workout("first_pushup", "beginner", [], 1))


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, sort_keys=True))

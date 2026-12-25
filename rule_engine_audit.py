"""Catalog coverage and reproducible supplemental benchmark for LockIn."""
import argparse
from collections import Counter
import csv
from itertools import combinations, product
import json
from math import ceil
import os
from pathlib import Path
from statistics import mean, median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


def summarize(values):
    ordered = sorted(values)
    if not ordered:
        return {}
    return dict(mean=round(mean(ordered), 4), median=round(median(ordered), 4),
                p95=round(ordered[ceil(.95 * len(ordered)) - 1], 4), max=round(ordered[-1], 4))


def run(engine, build, catalog_csv=None):
    all_kit = engine.get_available_equipment()
    goals, levels = engine.get_available_goals(), engine.VALID_LEVELS
    recommendation_ms, scheduling_ms, swap_ms, spacing = [], [], [], []
    counters, catalog_gaps = Counter(), Counter()
    minimum_spacing = None

    def counts(plan, kit):
        return {item: len({e["id"] for e in plan if item in e["equipment"]}) for item in kit}

    def phases(goal, level, kit):
        main = engine.filter_exercises(goal, level, kit)
        allowed = [e for e in engine.CANDIDATES if set(e["equipment"]) <= set(kit)]
        return {"warm-up": [e for e in allowed if engine.suitable_phase(e, "warm-up")],
                "main": main,
                "cooldown": [e for e in allowed if engine.suitable_phase(e, "cooldown")]}

    if catalog_csv:
        with catalog_csv.open("w", encoding="utf-8", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(["goal", "level", "equipment", "phase", "eligible_count", "categories", "equipment_counts"])
            kits = [kit for amount in range(len(all_kit) + 1) for kit in combinations(all_kit, amount)]
            for goal, level, kit in product(goals, levels, kits):
                for name, pool in phases(goal, level, kit).items():
                    available = counts(pool, kit)
                    catalog_gaps["rows"] += 1
                    catalog_gaps["no_candidates"] += not pool
                    catalog_gaps["one_candidate"] += len(pool) == 1
                    writer.writerow([goal, level, ",".join(kit), name, len(pool),
                                     json.dumps(Counter(e["type"] for e in pool), sort_keys=True),
                                     json.dumps(available, sort_keys=True)])

    kits = [(), *((item,) for item in all_kit), tuple(all_kit)]
    for goal, level, kit, duration in product(goals, levels, kits, (15, 60, 180)):
        data = dict(goal=goal, level=level, equipment=list(kit), duration=duration)
        start = perf_counter()
        plan = engine.recommend_workout(goal, level, kit, duration, random_seed=3)
        recommendation_ms.append((perf_counter() - start) * 1000)
        counters["requests"] += 1
        if not plan:
            counters["empty"] += 1
            continue
        before = counts(plan, kit)
        if kit:
            targets = {item: 2 if len(kit) == 1 else 1 for item in kit}
            full = all(before[item] >= target for item, target in targets.items())
            covered = any(before.values())
            counters["full" if full else "partial" if covered else "zero_equipment"] += 1
            if not covered:
                eligible = phases(goal, level, kit)
                if not any(counts([e for pool in eligible.values() for e in pool], kit).values()):
                    counters["confirmed_no_eligible"] += 1
                else:
                    counters["zero_unclassified"] += 1
        for mode in ("stagger", "block"):
            start = perf_counter()
            sequence = engine.build_sequence(plan, mode)
            scheduling_ms.append((perf_counter() - start) * 1000)
            expected = {f"{e['id']}:{i}" for e in plan for i in range(1, e["sets"] + 1)}
            keys = [s["key"] for s in sequence]
            counters["missing_sets"] += len(expected - set(keys))
            counters["duplicate_sets"] += len(keys) - len(set(keys))
            phase_ids = [[s["exercise_id"] for s in sequence if s["phase"] == phase]
                         for phase in ("warm-up", "main", "cooldown")]
            for group in phase_ids:
                if not group:
                    continue
                repeats = sum(x == y for x, y in zip(group, group[1:]))
                lower = max(0, 2 * max(Counter(group).values()) - len(group) - 1)
                counters[f"{mode}_adjacent"] += repeats
                counters[f"{mode}_unavoidable"] += lower
            if mode == "stagger":
                last = {}
                for i, step in enumerate(sequence):
                    key = step["exercise_id"]
                    if key in last:
                        distance = i - last[key]
                        spacing.append(distance)
                        minimum_spacing = distance if minimum_spacing is None else min(minimum_spacing, distance)
                    last[key] = i
        if duration != 15:
            continue
        for i, exercise in enumerate(plan):
            counters["swap_requests"] += 1
            start = perf_counter()
            try:
                replacement = build(dict(data, swaps=[exercise["id"]]), 3, base_plan=plan)
            except ValueError:
                counters["swap_unavailable"] += 1
            else:
                counters["swap_success"] += 1
                changed = [j for j,(x,y) in enumerate(zip(plan,replacement)) if x["id"] != y["id"]]
                counters["swap_invalid"] += changed != [i] or len(replacement) != len(plan)
                after = counts(replacement, kit)
                counters["swap_coverage_degraded"] += any(after[item] < before[item] for item in kit)
                counters["swap_equipment_eliminated"] += any(before[item] and not after[item] for item in kit)
            finally:
                swap_ms.append((perf_counter() - start) * 1000)
    return dict(catalog=catalog_gaps, sample=counters, recommendation_ms=summarize(recommendation_ms),
                scheduling_ms=summarize(scheduling_ms), swap_ms=summarize(swap_ms),
                stagger_spacing=dict(minimum=minimum_spacing, mean=round(mean(spacing), 3) if spacing else None))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--catalog", type=Path)
    options = parser.parse_args()
    sys.path.insert(0, str(options.source.resolve()))
    with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        os.environ["LOCKIN_DATABASE"] = str(Path(temp) / "rule-audit.sqlite")
        import recommendation
        from app import build_recommendation
        print(json.dumps(run(recommendation, build_recommendation, options.catalog), indent=2, sort_keys=True))

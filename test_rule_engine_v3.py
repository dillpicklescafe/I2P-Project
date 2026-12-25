from concurrent.futures import ThreadPoolExecutor
from functools import cache
from itertools import product
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app import build_recommendation, create_app, prepare_workout
from recommendation import (
    CANDIDATES, audit_catalog, build_sequence, compatible, equipment_availability,
    equipment_counts, recommend_workout, search_plan, swap_plan,
)


def ids(plan):
    return [exercise["id"] for exercise in plan]


@cache
def optimal_adjacencies(counts, last=-1):
    """Independent exhaustive oracle on small fixtures."""
    if not any(counts):
        return 0
    return min((i == last) + optimal_adjacencies(counts[:i] + (n - 1,) + counts[i + 1:], i)
               for i, n in enumerate(counts) if n)


class RuleEngineTests(unittest.TestCase):
    def test_catalog_rejects_corrupt_and_duplicate_records(self):
        first, second = CANDIDATES[:2]
        accepted, rejected = audit_catalog([first, first.copy(), second, dict(second, id=1000, equipment=[{}])])
        self.assertEqual(accepted, (second,))
        self.assertEqual(rejected, ((first["id"], "duplicate_id"), (first["id"], "duplicate_id"),
                                    (1000, "invalid_metadata")))
        self.assertEqual(audit_catalog([]), ((), ()))

    def test_reported_low_bar_is_a_real_catalog_gap_and_swaps_are_available(self):
        data = dict(goal="accessibility", level="beginner", equipment=["Low Bar"], duration=15)
        plan = build_recommendation(data, random_seed=3)
        self.assertTrue({127, 161}.issubset(ids(plan)))
        report = equipment_availability(plan, "accessibility", "beginner", ["bar"], 15)
        self.assertEqual(report["status"], "unavailable")
        self.assertEqual(report["items"]["bar"]["eligible"], 0)
        self.assertEqual(report["counts"], {"bar": 0})
        for index, original in enumerate(plan):
            after = build_recommendation(dict(data, swaps=[original["id"]]), random_seed=3)
            self.assertNotEqual(ids(after)[index], original["id"])
            self.assertEqual(ids(after)[:index] + ids(after)[index+1:], ids(plan)[:index] + ids(plan)[index+1:])

    def test_distinct_equipment_and_phase_search(self):
        warm, main, cool, warm_with_kit, next_main = [
            dict(CANDIDATES[0], id=i, name=str(i), easier_variation=None, harder_variation=None,
                 duration=1, sets=1, reps=5, rest_seconds=None, level="beginner", phase=phase,
                 equipment=equipment)
            for i, (phase, equipment) in enumerate((
                ("warm-up", []), ("main", []), ("cooldown", []),
                ("warm-up", ["wall"]), ("main", ["wall"]),
            ), 100)
        ]
        base = [warm, main, cool]
        pools = {"warm-up": [warm, warm_with_kit], "main": [main, next_main], "cooldown": [cool]}
        feasible = [
            [before, during, after]
            for before, during, after in product(*pools.values())
            if all(compatible(e, [before, during, after][:i]) for i, e in enumerate((before, during, after)))
            and all(sum(step["seconds"] for step in build_sequence([before, during, after], mode)) <= 600
                    for mode in ("block", "stagger"))
        ]
        self.assertEqual(max(equipment_counts(plan, ["wall"])["wall"] for plan in feasible), 2)
        actual = search_plan(base, pools, ["wall"], 600, "beginner")
        self.assertEqual(equipment_counts(actual, ["wall"]), {"wall": 2})
        self.assertEqual(equipment_counts([next_main] * 3, ["wall"]), {"wall": 1})

    def test_swap_cannot_remove_the_only_low_bar_exercise(self):
        plan = recommend_workout("upper_body_strength", "intermediate", ["bar"], 30, random_seed=3)
        bar = next(e for e in plan if e["equipment"] == ["bar"])
        self.assertEqual(bar["name"], "Inverted Row")
        with self.assertRaisesRegex(ValueError, "preserves this workout's equipment coverage"):
            swap_plan(plan, bar["id"], "upper_body_strength", "intermediate", ["bar"], 30)

    def test_unequal_sets_match_independent_small_oracle(self):
        for counts in product(range(1, 6), repeat=3):
            plan = [dict(exercise, phase="main", sets=count) for exercise, count in zip(CANDIDATES[:3], counts)]
            schedule = build_sequence(plan)
            actual = [step["exercise_id"] for step in schedule]
            self.assertEqual(sum(a == b for a, b in zip(actual, actual[1:])), optimal_adjacencies(counts), counts)
            self.assertEqual(schedule, build_sequence(plan))
            for exercise in plan:
                self.assertEqual([s["set_number"] for s in schedule if s["exercise_id"] == exercise["id"]],
                                 list(range(1, exercise["sets"] + 1)))
            self.assertEqual([step["position"] for step in schedule], list(range(sum(counts))))
            block = build_sequence(plan, "block")
            self.assertEqual([s["exercise_id"] for s in block], [e["id"] for e in plan for _ in range(e["sets"])])

    def test_saved_stamp_keeps_its_original_order_and_required_recovery(self):
        a, b = [dict(e, phase="main", level="beginner", sets=sets, rest_seconds=30 if sets == 3 else None)
                for e, sets in zip(CANDIDATES[:2], (3, 1))]
        schedule = build_sequence([a, b], optimize=False)
        active = dict(exercises=[a, b], timing_version=3, structure_mode="stagger",
                      sequence=schedule, current_key=schedule[1]["key"], completed_set_keys=[schedule[0]["key"]])
        restored = prepare_workout(active)
        self.assertEqual(restored["sequence"], schedule)
        self.assertEqual(restored["current_key"], schedule[1]["key"])
        self.assertTrue(all(s["recovery_seconds"] == 30 for s in build_sequence([a, b])[:-1]
                            if s["exercise_id"] == a["id"]))


class PreviewRevisionTests(unittest.TestCase):
    def test_concurrent_swap_restore_start_and_ownership(self):
        with tempfile.TemporaryDirectory() as temporary:
            app = create_app({"TESTING": True, "DATABASE": str(Path(temporary) / "preview.sqlite")})
            owner, other = app.test_client(), app.test_client()
            for client, name in ((owner, "owner"), (other, "other")):
                self.assertEqual(client.post("/api/auth/register", json=dict(
                    username=name, password="local-test-password", first_name="Test", last_name="User",
                )).status_code, 201)
            data = dict(goal="accessibility", level="beginner", equipment=["bar"], duration=15)
            with patch("app.secrets.randbits", return_value=3):
                base = owner.post("/api/recommendations", json=data).json
            seed = base["recommendation_seed"]
            self.assertEqual(other.get(f"/api/recommendations/{seed}").status_code, 404)
            cookie = owner.get_cookie("session")
            self.assertLess(len(cookie.value), 512)
            snapshot = dict(data, recommendation_seed=seed, preview_revision=base["preview_revision"])

            def replace(target):
                with app.test_client() as client:
                    client.set_cookie("session", cookie.value)
                    return client.post("/api/recommendations", json=dict(snapshot, swaps=[target])).status_code

            with ThreadPoolExecutor(max_workers=2) as workers:
                statuses = list(workers.map(replace, [127, 161]))
            self.assertEqual(sorted(statuses), [200, 409])
            latest = owner.get(f"/api/recommendations/{seed}").json
            self.assertEqual(latest["preview_revision"], base["preview_revision"] + 1)
            self.assertEqual(sum(i != j for i, j in zip(ids(base["exercises"]), ids(latest["exercises"]))), 1)
            self.assertEqual(owner.post("/api/active-workout", json=snapshot).status_code, 409)
            accepted = owner.post("/api/active-workout", json=dict(snapshot, preview_revision=latest["preview_revision"]))
            self.assertEqual(accepted.status_code, 201)
            sequence = latest["sequences"]["stagger"]
            self.assertEqual(accepted.json["active_workout"]["sequence"], sequence)
            self.assertEqual(owner.get("/api/active-workout").json["active_workout"]["sequence"], sequence)

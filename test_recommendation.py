import unittest

from exercises import exercises, all_exercises, excluded_recommendation_ids
from recommendation import calculate_interval_seconds
from recommendation import calculate_workout_duration
from recommendation import filter_exercises
from recommendation import get_available_equipment
from recommendation import get_available_goals
from recommendation import get_available_levels
from recommendation import recommend_workout
from recommendation import build_sequence, timing


REQUIRED_FIELDS = [
    "id", "name", "goals", "level", "body_area", "exercise_type",
    "equipment", "position", "sets", "reps", "hold_seconds",
    "work_seconds", "rest_seconds", "duration", "instructions",
    "easier_variation", "harder_variation", "video_url"
]


class ExerciseDatabaseTests(unittest.TestCase):
    def test_original_source_ids_are_preserved(self):
        ids = []
        for exercise in exercises:
            ids.append(exercise["id"])
        self.assertEqual([e["id"] for e in all_exercises], list(range(1, 177)))
        self.assertEqual(set(ids), set(range(1, 177)) - excluded_recommendation_ids)

    def test_names_are_unique(self):
        names = []
        for exercise in exercises:
            names.append(exercise["name"])
        self.assertEqual(len(names), len(set(names)))

    def test_required_fields_and_types(self):
        for exercise in exercises:
            for field in REQUIRED_FIELDS:
                self.assertIn(field, exercise)
            self.assertIsInstance(exercise["id"], int)
            self.assertIsInstance(exercise["name"], str)
            self.assertIsInstance(exercise["goals"], list)
            self.assertIsInstance(exercise["body_area"], list)
            self.assertIsInstance(exercise["equipment"], list)
            self.assertIsInstance(exercise["instructions"], list)
            self.assertIn(exercise["level"], ["beginner", "intermediate", "advanced"])
            self.assertGreater(exercise["duration"], 0)

    def test_variations_exist_when_provided(self):
        names = []
        for exercise in all_exercises:
            names.append(exercise["name"])
        for exercise in exercises:
            for field in ["easier_variation", "harder_variation"]:
                variation = exercise[field]
                self.assertTrue(variation is None or variation in names)

    def test_video_url_formats(self):
        for exercise in exercises:
            video_url = exercise["video_url"]
            self.assertTrue(
                video_url is None or
                video_url.startswith("https://www.youtube.com/embed/")
            )

    def test_cardio_interval_fields(self):
        timed_cardio_names = [
            "Jumping Jack", "High Knees", "Butt Kicks", "Mountain Climber",
            "Elevated Mountain Climber", "Shadow Boxing", "Speed Skater",
            "Invisible Jump Rope"
        ]

        for exercise in exercises:
            if exercise["name"] in timed_cardio_names:
                self.assertIsInstance(exercise["work_seconds"], int)
                self.assertIsInstance(exercise["rest_seconds"], int)
                self.assertGreater(exercise["work_seconds"], 0)
                self.assertGreaterEqual(exercise["rest_seconds"], 0)
            else:
                self.assertIsNone(exercise["work_seconds"])
                self.assertIsNone(exercise["rest_seconds"])

    def test_cardio_intervals_fit_duration_estimates(self):
        for exercise in exercises:
            interval_seconds = calculate_interval_seconds(exercise)
            if interval_seconds is not None:
                self.assertLessEqual(
                    interval_seconds,
                    exercise["duration"] * 60
                )


class RecommendationTests(unittest.TestCase):
    def test_equipment_filtering(self):
        results = filter_exercises("upper_body_strength", "beginner", [])
        for exercise in results:
            self.assertEqual(exercise["equipment"], [])

    def test_equipment_aliases_preserve_low_bar_and_reject_distinct_bar_types(self):
        from recommendation import normalize_equipment
        self.assertEqual(normalize_equipment([" Low-Bar ", "dumbbell", "Bands"]),
                         ["bar", "dumbbells", "resistance_band"])
        self.assertEqual(normalize_equipment(["No Equipment"]), [])
        for item in ["barbell", "pull-up bar"]:
            with self.assertRaises(ValueError):
                normalize_equipment([item])

    def test_joint_equipment_targets_count_distinct_exercises(self):
        for seed in (3, 17):
            plan = recommend_workout("upper_body_strength", "advanced",
                                     ["Dumbbell", "Resistance Bands"], 60, random_seed=seed)
            for item in ("dumbbells", "resistance_band"):
                ids = {e["id"] for e in plan if item in e["equipment"]}
                self.assertGreaterEqual(len(ids), 3)
            self.assertGreaterEqual(sum(e["level"] == "advanced" for e in plan[1:-1]), 2)
            for style in ("block", "stagger"):
                self.assertLessEqual(sum(s["seconds"] for s in build_sequence(plan, style)), 3600)

        kit = ["bench", "dumbbells", "resistance_band"]
        plan = recommend_workout("upper_body_strength", "advanced", kit, 60, random_seed=17)
        self.assertGreater(len(plan[1:-1]), 6)
        self.assertTrue(all(len({e["id"] for e in plan if item in e["equipment"]}) >= 3 for item in kit))

    def test_short_plan_recovers_joint_equipment_coverage(self):
        kit = ["bar", "dumbbells", "resistance_band"]
        plan = recommend_workout("upper_body_strength", "advanced", kit, 15, random_seed=17)
        required = {"bar": 1, "dumbbells": 3, "resistance_band": 3}
        self.assertTrue(any(e["level"] == "advanced" for e in plan[1:-1]))
        for item, target in required.items():
            self.assertGreaterEqual(len({e["id"] for e in plan if item in e["equipment"]}), target)
        for style in ("block", "stagger"):
            self.assertLessEqual(sum(s["seconds"] for s in build_sequence(plan, style)), 900)

    def test_difficulty_filtering(self):
        results = filter_exercises("cardio", "intermediate", [])
        for exercise in results:
            self.assertIn(exercise["level"], ["beginner", "intermediate"])

    def test_recommendations_never_relax_selected_filters(self):
        requests = [
            ("first_pushup", "beginner", [], 30),
            ("upper_body_strength", "intermediate", ["dumbbells"], 30),
            (
                "cardio",
                "advanced",
                ["bar", "bench", "chair", "dumbbells", "resistance_band", "step", "wall"],
                30,
            ),
        ]
        for goal, level, equipment, duration in requests:
            workout = recommend_workout(
                goal,
                level,
                equipment,
                duration,
                random_seed=10,
            )
            self.assertTrue(workout)
            for exercise in workout:
                if exercise["phase"] == "main":
                    self.assertIn(goal, exercise["goals"])
                levels = ["beginner", "intermediate", "advanced"]
                self.assertLessEqual(levels.index(exercise["level"]), levels.index(level))
                self.assertTrue(set(exercise["equipment"]).issubset(equipment))

    def test_selected_equipment_is_prioritized_over_bodyweight(self):
        workout = recommend_workout(
            "upper_body_strength",
            "beginner",
            ["dumbbells"],
            30,
            random_seed=10,
        )

        equipped_count = sum(bool(exercise["equipment"]) for exercise in workout)
        self.assertGreater(equipped_count, 0)
    def test_goal_filtering(self):
        goal = get_available_goals()[0]
        results = filter_exercises(goal, "beginner", [
            "bench", "chair", "dumbbells", "resistance_band", "wall"
        ])
        for exercise in results:
            self.assertIn(goal, exercise["goals"])

    def test_duration_and_no_duplicates(self):
        workout = recommend_workout("cardio", "beginner", [], 15,
                                    random_seed=10)
        self.assertLessEqual(calculate_workout_duration(workout), 15)
        names = []
        for exercise in workout:
            names.append(exercise["name"])
        self.assertEqual(len(names), len(set(names)))

    def test_duration_scales_prescriptions_to_use_available_time(self):
        # V4.2 fits catalog prescriptions to the budget without inflating sets or reps.
        equipment = get_available_equipment()
        originals = {e["id"]: e for e in exercises}
        for minutes in (15, 30, 120):
            workout = recommend_workout("upper_body_strength", "beginner", equipment, minutes, random_seed=2)
            self.assertTrue(workout)
            for mode in ("block", "stagger"):
                sequence = build_sequence(workout, mode)
                self.assertLessEqual(sum(step["seconds"] for step in sequence), minutes * 60)
                self.assertEqual(len(sequence), sum(e["sets"] for e in workout))
            for exercise in workout:
                source = originals[exercise["id"]]
                self.assertEqual((exercise["sets"], exercise["reps"]), (source["sets"], source["reps"]))

    def test_repetition_ranges_follow_selected_difficulty(self):
        originals = {e["id"]: e for e in exercises}
        levels = ["beginner", "intermediate", "advanced"]
        for level in levels:
            workout = recommend_workout("upper_body_strength", level, get_available_equipment(), 60, random_seed=2)
            self.assertTrue(workout)
            for exercise in workout:
                self.assertLessEqual(levels.index(exercise["level"]), levels.index(level))
                self.assertEqual(exercise["reps"], originals[exercise["id"]]["reps"])
                self.assertEqual(exercise["sets"], originals[exercise["id"]]["sets"])

    def test_strength_duration_uses_reps_rest_and_transition_time(self):
        exercise = dict(exercises[0], sets=2, reps=10, rest_seconds=60, phase="main")
        before = exercise.copy()
        work, rest, _ = timing(exercise)
        sequence = build_sequence([exercise], "block")
        self.assertEqual(exercise, before)
        self.assertEqual(work, exercise.get("work_seconds") or exercise.get("hold_seconds") or exercise["reps"] * 3)
        self.assertEqual(rest, 60)
        self.assertEqual(sequence[0]["recovery_seconds"], rest)
        self.assertEqual(sequence[-1]["recovery_seconds"], 0)
        self.assertEqual(sum(s["seconds"] for s in sequence), sum(s["work_seconds"] + s["recovery_seconds"] + s["transition_seconds"] for s in sequence))

    def test_invalid_inputs_do_not_crash(self):
        self.assertEqual(recommend_workout("not_a_goal", "beginner", [], 10), [])
        self.assertEqual(recommend_workout("mobility", "expert", [], 10), [])
        self.assertEqual(recommend_workout("mobility", "beginner", None, 10), [])
        self.assertEqual(recommend_workout(
            "mobility", "beginner", ["not_equipment"], 10
        ), [])
        self.assertEqual(recommend_workout("mobility", "beginner", [], -1), [])
        self.assertEqual(recommend_workout("mobility", "beginner", [], "ten"), [])

    def test_empty_result_is_handled(self):
        workout = recommend_workout("first_pushup", "advanced", [], 1)
        self.assertEqual(workout, [])

    def test_database_is_not_changed(self):
        original_first_name = exercises[0]["name"]
        workout = recommend_workout("first_pushup", "beginner", [], 10)
        if workout:
            workout[0]["name"] = "Changed only in result"
        self.assertEqual(exercises[0]["name"], original_first_name)

    def test_progression_variations_are_not_repeated(self):
        workout = recommend_workout("first_pushup", "beginner", [], 20,
                                    shuffle=False)
        names = []
        for exercise in workout:
            names.append(exercise["name"])
        self.assertFalse("Wall Push-up" in names and "Incline Push-up" in names)
        self.assertFalse("Wall Push-up" in names and "Knee Push-up" in names)

    def test_option_helpers_return_database_values(self):
        self.assertIn("cardio", get_available_goals())
        self.assertEqual(get_available_levels("first_pushup"), ["beginner", "intermediate", "advanced"])
        self.assertEqual(get_available_levels(), get_available_levels("cardio"))
        self.assertIn("dumbbells", get_available_equipment())


if __name__ == "__main__":
    unittest.main()

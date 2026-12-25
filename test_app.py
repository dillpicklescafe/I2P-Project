from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import (
    build_recommendation,
    create_app,
    get_exercise_keywords,
    save_completed_workout,
)
from exercises import exercises
from workout_storage import (
    get_user_by_id,
    get_user_by_username,
    get_workout_by_id,
    get_workout_history,
    initialize_database,
)


class WorkoutUiTests(unittest.TestCase):

    def test_accessibility_low_bar_reported_cards_have_swap_alternatives(self):
        data = {
            "goal": "accessibility",
            "level": "beginner",
            "equipment": ["bar"],
            "duration": 15,
            "structure_mode": "stagger",
            "continue_mode": "manual",
        }
        plan = None
        plan_seed = None
        for seed in range(200):
            candidate_plan = build_recommendation(data, random_seed=seed)
            names = {exercise["name"] for exercise in candidate_plan}
            if {"Weight Shift Side-to-Side", "Low-impact Squat and Reach"} <= names:
                plan = candidate_plan
                plan_seed = seed
                break
        self.assertIsNotNone(plan)
        names = {exercise["name"] for exercise in plan}
        self.assertIn("Weight Shift Side-to-Side", names)
        self.assertIn("Low-impact Squat and Reach", names)

        for target in (
            next(exercise for exercise in plan if exercise["name"] == "Weight Shift Side-to-Side"),
            next(exercise for exercise in plan if exercise["name"] == "Low-impact Squat and Reach"),
        ):
            target_index = next(
                index for index, exercise in enumerate(plan)
                if exercise["id"] == target["id"]
            )
            swapped = build_recommendation({
                **data,
                "swaps": [target["id"]],
            }, random_seed=plan_seed)
            replacement = swapped[target_index]
            self.assertNotEqual(replacement["id"], target["id"])
            self.assertEqual(replacement["level"], "beginner")
            self.assertTrue(set(replacement["equipment"]).issubset({"bar"}))

    def test_accessibility_swap_preview_preserves_repeated_swap_state(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_app({
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "DATABASE": str(Path(temp_dir) / "swap.db"),
            })
            client = app.test_client()
            registration = client.post("/api/auth/register", json={
                "username": "swap_user",
                "password": "test-password-123",
                "first_name": "Swap",
                "last_name": "User",
            })
            self.assertEqual(registration.status_code, 201)
            data = {
                "goal": "accessibility",
                "level": "beginner",
                "equipment": ["bar"],
                "duration": 15,
                "structure_mode": "stagger",
                "continue_mode": "manual",
            }
            preview = client.post("/api/recommendations", json=data)
            self.assertEqual(preview.status_code, 200)
            payload = preview.get_json()
            seed = payload["recommendation_seed"]
            report_ids = {
                exercise["id"]
                for exercise in payload["exercises"]
                if exercise["name"] in (
                    "Weight Shift Side-to-Side",
                    "Low-impact Squat and Reach",
                )
            }
            self.assertEqual(len(report_ids), 2)

            ids_seen = set()
            for target_id in report_ids:
                swapped = client.post("/api/recommendations", json={
                    **data,
                    "recommendation_seed": seed,
                    "swaps": [target_id],
                })
                self.assertEqual(swapped.status_code, 200)
                result = swapped.get_json()["exercises"]
                replacement = next(
                    exercise for exercise in result
                    if exercise["id"] not in ids_seen
                    and exercise["phase"] == next(
                        exercise["phase"] for exercise in payload["exercises"]
                        if exercise["id"] == target_id
                    )
                )
                ids_seen.add(replacement["id"])
                self.assertNotEqual(replacement["id"], target_id)

            for target in payload["exercises"]:
                repeated = client.post("/api/recommendations", json={
                    **data,
                    "recommendation_seed": seed,
                    "swaps": [target["id"]],
                })
                self.assertIn(repeated.status_code, (200, 400))

    def test_build_recommendation_includes_existing_exercise_details(self):
        result = build_recommendation({
            "goal": "first_pushup",
            "level": "beginner",
            "equipment": [],
            "duration": 30,
        })

        self.assertTrue(result)
        self.assertTrue(all("instructions" in exercise for exercise in result))
        self.assertTrue(all("media_url" in exercise for exercise in result))
        self.assertTrue(all(exercise["keywords"] for exercise in result))
        self.assertTrue(all(exercise["level"] == "beginner" for exercise in result))
        self.assertTrue(all(exercise["duration"] <= 30 for exercise in result))

    def test_speed_skater_has_specific_display_keywords(self):
        speed_skater = next(
            exercise for exercise in exercises if exercise["name"] == "Speed Skater"
        )
        self.assertEqual(
            get_exercise_keywords(speed_skater),
            ["balance", "legs", "cardio"],
        )

    def test_deletion_endpoints_accept_json_with_account_isolation(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = str(Path(temp_dir) / "deletion.db")
            app = create_app({
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "DATABASE": db_path,
            })
            client = app.test_client()
            self.assertEqual(client.post("/api/auth/register", json={
                "username": "delete_owner",
                "password": "test-password-123",
                "first_name": "Delete",
                "last_name": "Owner",
            }).status_code, 201)
            owner = get_user_by_username("delete_owner", db_path)["id"]

            with closing(sqlite3.connect(db_path)) as connection, connection:
                connection.execute(
                    "INSERT INTO workouts (session_id, date, goal, completed, user_id) VALUES (?, ?, ?, ?, ?)",
                    ("delete-history-1", "2026-12-25", "cardio", 1, owner),
                )
                connection.execute(
                    "INSERT INTO paused_workouts (user_id, session_id, workout_json, updated_at) VALUES (?, ?, ?, ?)",
                    (owner, "delete-paused-1", '{"session_id":"delete-paused-1","goal":"cardio","exercises":[],"completed_set_keys":[]}', "2026-12-25T00:00:00+00:00"),
                )

            response = client.delete(
                "/api/history",
                data='{"session_ids":["delete-history-1"]}',
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json()["deleted"], 1)

            response = client.delete(
                "/api/paused-workouts",
                data='{"session_ids":["delete-paused-1"]}',
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json()["deleted"], 1)

            invalid = client.delete("/api/history", data='{"session_ids":"delete-history-1"}',
                                    content_type="application/json")
            self.assertEqual(invalid.status_code, 400)

    def test_exercise_library_returns_filterable_catalog_for_authenticated_users(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_app({
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "DATABASE": str(Path(temp_dir) / "library.db"),
            })
            client = app.test_client()
            self.assertEqual(client.get("/api/library").status_code, 401)

            registration = client.post("/api/auth/register", json={
                "username": "library_user",
                "password": "test-password-123",
                "first_name": "Library",
                "last_name": "User",
            })
            self.assertEqual(registration.status_code, 201)

            response = client.get("/api/library")
            self.assertEqual(response.status_code, 200)
            data = response.get_json()
            self.assertEqual(len(data["exercises"]), len(exercises))
            self.assertIn("dumbbells", data["equipment"])
            self.assertIn("core", data["targets"])
            self.assertIn("cardio", data["targets"])
            self.assertTrue(all(
                {"id", "name", "body_area", "equipment", "type", "media_url", "media_type"}
                <= exercise.keys()
                for exercise in data["exercises"]
            ))

    def test_build_recommendation_rejects_unavailable_level(self):
        with self.assertRaises(ValueError):
            build_recommendation({
                "goal": "first_pushup",
                "level": "expert",
                "equipment": [],
                "duration": 20,
            })

    def test_build_recommendation_accepts_advanced_and_time_steps(self):
        result = build_recommendation({
            "goal": "first_pushup",
            "level": "advanced",
            "equipment": [],
            "duration": 15,
        })

        self.assertTrue(all(exercise["duration"] <= 15 for exercise in result))
        with self.assertRaises(ValueError):
            build_recommendation({
                "goal": "first_pushup",
                "level": "beginner",
                "equipment": [],
                "duration": 20,
            })

    def test_save_completed_workout_stores_only_marked_exercises(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = str(Path(temp_dir) / "workouts.db")
            session_id = save_completed_workout({
                "goal": "first_pushup",
                "completed_exercises": [1],
                "notes": "Felt good",
            }, db_path)

            history = get_workout_history(db_path)
            saved_workout = get_workout_by_id(session_id, db_path)

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["total_exercises"], 1)
        self.assertEqual(saved_workout["notes"], "Felt good")
        self.assertEqual(saved_workout["exercises"][0]["exercise_id"], 1)

    def test_save_completed_workout_requires_a_checked_exercise(self):
        with self.assertRaises(ValueError):
            save_completed_workout({
                "goal": "first_pushup",
                "completed_exercises": [],
            })

    def test_save_completed_workout_stores_completed_set_count(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = str(Path(temp_dir) / "workouts.db")
            session_id = save_completed_workout({
                "goal": "first_pushup",
                "completed_sets": [{"exercise_id": 1, "sets_completed": 1}],
            }, db_path)

            saved_workout = get_workout_by_id(session_id, db_path)

        self.assertEqual(saved_workout["exercises"][0]["exercise_id"], 1)
        self.assertEqual(saved_workout["exercises"][0]["sets_completed"], 1)

    def test_save_completed_workout_rejects_too_many_sets(self):
        with self.assertRaises(ValueError):
            save_completed_workout({
                "goal": "first_pushup",
                "completed_sets": [{"exercise_id": 1, "sets_completed": 3}],
            })

    def test_accounts_and_workout_history_are_private(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_app({
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "DATABASE": str(Path(temp_dir) / "accounts.db"),
            })
            first_client = app.test_client()
            second_client = app.test_client()

            missing_names = first_client.post("/api/auth/register", json={
                "username": "no_names",
                "password": "test-password-123",
            })
            self.assertEqual(missing_names.status_code, 400)

            response = first_client.post("/api/auth/register", json={
                "username": "Runner_1",
                "password": "test-password-123",
                "first_name": " Ada ",
                "last_name": " Runner ",
            })
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.get_json()["user"]["username"], "runner_1")
            self.assertEqual(response.get_json()["user"]["first_name"], "Ada")
            self.assertEqual(response.get_json()["user"]["last_name"], "Runner")
            self.assertEqual(
                first_client.get("/api/auth/me").get_json()["user"]["first_name"],
                "Ada",
            )
            options = first_client.get("/api/options").get_json()
            self.assertEqual(
                options["levels"]["first_pushup"],
                ["beginner", "intermediate", "advanced"],
            )
            unavailable = first_client.post("/api/recommendations", json={
                "goal": "lower_body_strength",
                "level": "advanced",
                "equipment": [
                    "bar",
                    "bench",
                    "chair",
                    "dumbbells",
                    "resistance_band",
                    "step",
                    "wall",
                ],
                "duration": 180,
            })
            self.assertEqual(unavailable.status_code, 200)
            self.assertTrue(unavailable.get_json()["exercises"])
            self.assertIsNone(unavailable.get_json()["empty_message"])

            duplicate = second_client.post("/api/auth/register", json={
                "username": "RUNNER_1",
                "password": "another-password",
                "first_name": "Another",
                "last_name": "Runner",
            })
            self.assertEqual(duplicate.status_code, 409)
            second_registration = second_client.post("/api/auth/register", json={
                "username": "runner_2",
                "password": "second-password-123",
                "first_name": "Second",
                "last_name": "Runner",
            })
            self.assertEqual(second_registration.status_code, 201)

            workout = first_client.post("/api/active-workout", json={
                "goal": "first_pushup", "level": "beginner", "duration": 15, "equipment": []
            }).get_json()["active_workout"]
            progress = {**workout, "completed_set_keys": [s["key"] for s in workout["sequence"]]}
            updated = first_client.put("/api/active-workout", json=progress).json["active_workout"]
            saved = first_client.post("/api/workouts", json=updated)
            self.assertEqual(saved.status_code, 201)
            session_id = saved.get_json()["session_id"]

            self.assertEqual(len(first_client.get("/api/history").get_json()), 1)
            self.assertEqual(second_client.get("/api/history").get_json(), [])

            self.assertEqual(second_client.get("/api/history").get_json(), [])
            self.assertEqual(
                second_client.get("/api/history/" + session_id).status_code,
                404,
            )

            second_client.post("/api/auth/logout")
            login = second_client.post("/api/auth/login", json={
                "username": "runner_2",
                "password": "second-password-123",
            })
            self.assertEqual(login.status_code, 200)
            self.assertEqual(login.get_json()["user"]["first_name"], "Second")
            self.assertEqual(second_client.get("/api/history").get_json(), [])
            second_client.post("/api/auth/logout")
            self.assertEqual(
                second_client.post("/api/recommendations", json={}).status_code,
                401,
            )

    def test_active_workout_progress_survives_logout_and_moves_to_history(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_app({
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "DATABASE": str(Path(temp_dir) / "active-workout.db"),
            })
            client = app.test_client()
            registration = client.post("/api/auth/register", json={
                "username": "active_runner",
                "password": "test-password-123",
                "first_name": "Active",
                "last_name": "Runner",
            })
            self.assertEqual(registration.status_code, 201)

            preferences = {
                "goal": "first_pushup",
                "level": "beginner",
                "equipment": [],
                "duration": 30,
            }
            preview = client.post("/api/recommendations", json=preferences)
            self.assertEqual(preview.status_code, 200)
            preview_data = preview.get_json()
            started = client.post("/api/active-workout", json={
                **preferences,
                "structure_mode": "stagger",
                "recommendation_seed": preview_data["recommendation_seed"],
            })
            self.assertEqual(started.status_code, 201)
            active_workout = started.get_json()["active_workout"]
            self.assertEqual(
                [
                    (exercise["id"], exercise["sets"], exercise["reps"])
                    for exercise in active_workout["exercises"]
                ],
                [
                    (exercise["id"], exercise["sets"], exercise["reps"])
                    for exercise in preview_data["exercises"]
                ],
            )
            self.assertLessEqual(
                sum(exercise["duration"] for exercise in active_workout["exercises"]),
                preferences["duration"],
            )
            catalog = {exercise["id"]: exercise for exercise in exercises}
            for exercise in active_workout["exercises"]:
                self.assertEqual(exercise["sets"], catalog[exercise["id"]]["sets"])
                self.assertEqual(exercise["reps"], catalog[exercise["id"]]["reps"])
            self.assertEqual(active_workout["structure_mode"], "stagger")
            exercise_id = active_workout["exercises"][0]["id"]
            progress = {
                "revision": active_workout["revision"],
                "session_id": active_workout["session_id"],
                "structure_mode": "stagger",
                "completed_set_keys": [f"{exercise_id}:1"],
                "notes": "Keep going",
            }
            updated = client.put("/api/active-workout", json=progress)
            self.assertEqual(updated.status_code, 200)

            client.post("/api/auth/logout")
            self.assertEqual(client.get("/api/active-workout").status_code, 401)
            login = client.post("/api/auth/login", json={
                "username": "active_runner",
                "password": "test-password-123",
            })
            self.assertEqual(login.status_code, 200)
            restored = client.get("/api/active-workout").get_json()["active_workout"]
            self.assertEqual(restored["session_id"], active_workout["session_id"])
            self.assertEqual(restored["structure_mode"], "stagger")
            self.assertEqual(restored["completed_set_keys"], [f"{exercise_id}:1"])
            self.assertEqual(restored["notes"], "Keep going")

            progress.update(revision=restored["revision"], completed_set_keys=[step["key"] for step in restored["sequence"]])
            progress = client.put("/api/active-workout", json=progress).json["active_workout"]
            saved = client.post("/api/workouts", json=progress)
            self.assertEqual(saved.status_code, 201)
            self.assertEqual(
                client.get("/api/active-workout").get_json()["active_workout"],
                None,
            )
            history = client.get("/api/history").get_json()
            self.assertEqual(len(history), 1)
            self.assertEqual(history[0]["total_sets"], len(restored["sequence"]))

    def test_save_and_clear_pauses_and_resumes_workout_progress(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_app({
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "DATABASE": str(Path(temp_dir) / "paused-workout.db"),
            })
            client = app.test_client()
            registration = client.post("/api/auth/register", json={
                "username": "paused_runner",
                "password": "test-password-123",
                "first_name": "Paused",
                "last_name": "Runner",
            })
            self.assertEqual(registration.status_code, 201)

            preferences = {
                "goal": "first_pushup",
                "level": "beginner",
                "equipment": [],
                "duration": 30,
            }
            preview = client.post("/api/recommendations", json=preferences)
            self.assertEqual(preview.status_code, 200)
            self.assertEqual(client.get("/api/stats").json["unfinished_sessions"], 0)
            start_payload = {
                **preferences,
                "structure_mode": "stagger",
                "recommendation_seed": preview.get_json()["recommendation_seed"],
            }
            started = client.post("/api/active-workout", json=start_payload)
            self.assertEqual(started.status_code, 201)
            self.assertEqual(client.get("/api/stats").json["unfinished_sessions"], 1)
            paused_candidate = started.get_json()["active_workout"]
            self.assertEqual(
                client.post("/api/active-workout", json=start_payload).status_code,
                409,
            )
            exercise_id = paused_candidate["exercises"][0]["id"]
            progress = {
                "session_id": paused_candidate["session_id"],
                "revision": paused_candidate["revision"],
                "structure_mode": "stagger",
                "completed_set_keys": [f"{exercise_id}:1"],
                "notes": "Saved progress",
            }
            self.assertEqual(
                client.put("/api/active-workout", json=progress).status_code,
                200,
            )

            self.assertEqual(client.post("/api/active-workout/pause", json=progress).status_code, 409)
            progress["revision"] = client.get("/api/active-workout").json["active_workout"]["revision"]
            paused = client.post("/api/active-workout/pause", json=progress)
            self.assertEqual(paused.status_code, 201)
            self.assertEqual(
                paused.get_json()["paused_workout"]["completed_set_keys"],
                progress["completed_set_keys"],
            )
            self.assertIsNone(
                client.get("/api/active-workout").get_json()["active_workout"]
            )
            self.assertEqual(
                client.get("/api/paused-workouts").get_json()["paused_workouts"][0]["session_id"],
                paused_candidate["session_id"],
            )

            stranger = app.test_client()
            resume_url = f"/api/paused-workouts/{paused_candidate['session_id']}/resume"
            self.assertEqual(stranger.post(resume_url).status_code, 401)
            self.assertEqual(stranger.post("/api/auth/register", json={
                "username":"other_runner", "password":"temporary-test-password",
                "first_name":"Other", "last_name":"Runner"
            }).status_code, 201)
            self.assertEqual(stranger.get("/api/paused-workouts").json["paused_workouts"], [])
            self.assertEqual(stranger.post(resume_url).status_code, 404)
            second_started = client.post("/api/active-workout", json=start_payload)
            self.assertEqual(second_started.status_code, 201)
            self.assertEqual(
                client.post(
                    f"/api/paused-workouts/{paused_candidate['session_id']}/resume"
                ).status_code,
                409,
            )
            second_workout = second_started.get_json()["active_workout"]
            second_pause = client.post("/api/active-workout/pause", json={
                "session_id": second_workout["session_id"],
                "revision": second_workout["revision"],
                "structure_mode": second_workout["structure_mode"],
                "completed_set_keys": [],
                "notes": "",
            })
            self.assertEqual(second_pause.status_code, 201)

            third_started = client.post("/api/active-workout", json=start_payload)
            self.assertEqual(third_started.status_code, 201)
            third_workout = third_started.get_json()["active_workout"]
            third_pause = client.post("/api/active-workout/pause", json={
                "session_id": third_workout["session_id"],
                "revision": third_workout["revision"],
                "structure_mode": third_workout["structure_mode"],
                "completed_set_keys": [],
                "notes": "",
            })
            self.assertEqual(third_pause.status_code, 201)

            resumed = client.post(
                f"/api/paused-workouts/{paused_candidate['session_id']}/resume"
            )
            self.assertEqual(resumed.status_code, 200)
            self.assertEqual(client.put("/api/active-workout", json=progress).status_code, 409)
            self.assertEqual(resumed.json["active_workout"]["sequence"], paused_candidate["sequence"])
            self.assertEqual(resumed.json["active_workout"]["current_key"], paused.json["paused_workout"]["current_key"])
            self.assertEqual(
                resumed.get_json()["active_workout"]["completed_set_keys"],
                progress["completed_set_keys"],
            )
            self.assertEqual(
                {
                    workout["session_id"]
                    for workout in client.get(
                        "/api/paused-workouts"
                    ).get_json()["paused_workouts"]
                },
                {second_workout["session_id"], third_workout["session_id"]},
            )

            for period in ("week", "month"):
                stats = client.get(f"/api/stats?period={period}").get_json()
                self.assertEqual(stats["total_sessions"], 0)
                self.assertEqual(stats["unfinished_sessions"], 3)
                self.assertEqual(sum(bucket["unfinished_sessions"] for bucket in stats["activity"]), 3)

            active = resumed.json["active_workout"]
            progress = {
                "session_id": active["session_id"],
                "revision": active["revision"],
                "structure_mode": active["structure_mode"],
                "completed_set_keys": [step["key"] for step in active["sequence"]],
            }
            updated = client.put("/api/active-workout", json=progress)
            self.assertEqual(updated.status_code, 200)
            saved = client.post("/api/workouts", json=updated.json["active_workout"])
            self.assertEqual(saved.status_code, 201)
            retry = client.post("/api/workouts", json=updated.json["active_workout"])
            self.assertEqual(retry.status_code, 200)
            isolated = stranger.get("/api/stats").json
            self.assertEqual((isolated["total_sessions"], isolated["unfinished_sessions"]), (0, 0))

            for period in ("week", "month"):
                stats = client.get(f"/api/stats?period={period}").get_json()
                self.assertEqual(stats["total_sessions"], 1)
                self.assertEqual(stats["unfinished_sessions"], 2)
                self.assertEqual(sum(bucket["sessions"] for bucket in stats["activity"]), 1)
                self.assertEqual(sum(bucket["unfinished_sessions"] for bucket in stats["activity"]), 2)

            fresh = client.post("/api/active-workout", json=start_payload).json["active_workout"]
            self.assertEqual(client.get("/api/stats").json["unfinished_sessions"], 3)
            discarded = client.delete("/api/active-workout", json={
                "session_id": fresh["session_id"], "revision": fresh["revision"],
            })
            self.assertEqual(discarded.status_code, 200)
            self.assertEqual(client.get("/api/stats").json["unfinished_sessions"], 2)

    def test_save_and_clear_multiple_sessions_revision_checked(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_app({
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "DATABASE": str(Path(temp_dir) / "paused-workout.db"),
            })
            client = app.test_client()
            registration = client.post("/api/auth/register", json={
                "username": "paused_runner",
                "password": "test-password-123",
                "first_name": "Paused",
                "last_name": "Runner",
            })
            self.assertEqual(registration.status_code, 201)

            preferences = {
                "goal": "first_pushup",
                "level": "beginner",
                "equipment": [],
                "duration": 30,
            }
            preview = client.post("/api/recommendations", json=preferences)
            self.assertEqual(preview.status_code, 200)
            start_payload = {
                **preferences,
                "structure_mode": "stagger",
                "recommendation_seed": preview.get_json()["recommendation_seed"],
            }
            started = client.post("/api/active-workout", json=start_payload)
            self.assertEqual(started.status_code, 201)
            paused_candidate = started.get_json()["active_workout"]
            self.assertEqual(
                client.post("/api/active-workout", json=start_payload).status_code,
                409,
            )
            exercise_id = paused_candidate["exercises"][0]["id"]
            progress = {
                "session_id": paused_candidate["session_id"],
                "revision": paused_candidate["revision"],
                "structure_mode": "stagger",
                "completed_set_keys": [f"{exercise_id}:1"],
                "notes": "Saved progress",
            }
            updated = client.put("/api/active-workout", json=progress)
            self.assertEqual(updated.status_code, 200)
            self.assertEqual(client.put("/api/active-workout", json=progress).status_code, 409)
            progress["revision"] = updated.json["active_workout"]["revision"]

            paused = client.post("/api/active-workout/pause", json=progress)
            self.assertEqual(paused.status_code, 201)
            self.assertEqual(
                paused.get_json()["paused_workout"]["completed_set_keys"],
                progress["completed_set_keys"],
            )
            self.assertIsNone(
                client.get("/api/active-workout").get_json()["active_workout"]
            )
            self.assertEqual(
                client.get("/api/paused-workouts").get_json()["paused_workouts"][0]["session_id"],
                paused_candidate["session_id"],
            )

            second_started = client.post("/api/active-workout", json=start_payload)
            self.assertEqual(second_started.status_code, 201)
            self.assertEqual(
                client.post(
                    f"/api/paused-workouts/{paused_candidate['session_id']}/resume"
                ).status_code,
                409,
            )
            second_workout = second_started.get_json()["active_workout"]
            second_pause = client.post("/api/active-workout/pause", json={
                "session_id": second_workout["session_id"],
                "revision": second_workout["revision"],
                "structure_mode": second_workout["structure_mode"],
                "completed_set_keys": [],
                "notes": "",
            })
            self.assertEqual(second_pause.status_code, 201)

            third_started = client.post("/api/active-workout", json=start_payload)
            self.assertEqual(third_started.status_code, 201)
            third_workout = third_started.get_json()["active_workout"]
            third_pause = client.post("/api/active-workout/pause", json={
                "session_id": third_workout["session_id"],
                "revision": third_workout["revision"],
                "structure_mode": third_workout["structure_mode"],
                "completed_set_keys": [],
                "notes": "",
            })
            self.assertEqual(third_pause.status_code, 201)

            resumed = client.post(
                f"/api/paused-workouts/{paused_candidate['session_id']}/resume"
            )
            self.assertEqual(resumed.status_code, 200)
            self.assertEqual(
                resumed.get_json()["active_workout"]["completed_set_keys"],
                progress["completed_set_keys"],
            )
            self.assertEqual(
                {
                    workout["session_id"]
                    for workout in client.get(
                        "/api/paused-workouts"
                    ).get_json()["paused_workouts"]
                },
                {second_workout["session_id"], third_workout["session_id"]},
            )

    def test_existing_user_table_migrates_name_columns(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = str(Path(temp_dir) / "legacy-users.db")
            with closing(sqlite3.connect(db_path)) as connection:
                with connection:
                    connection.execute("""
                        CREATE TABLE users (
                            id INTEGER PRIMARY KEY,
                            username TEXT NOT NULL UNIQUE,
                            password_hash TEXT NOT NULL,
                            created_at TEXT NOT NULL
                        )
                    """)
                    connection.execute("""
                        INSERT INTO users (username, password_hash, created_at)
                        VALUES ('legacy', 'hash', '2026-01-01T00:00:00')
                    """)

            initialize_database(db_path)
            user = get_user_by_id(1, db_path)

        self.assertEqual(user["first_name"], "")
        self.assertEqual(user["last_name"], "")


if __name__ == "__main__":
    unittest.main()

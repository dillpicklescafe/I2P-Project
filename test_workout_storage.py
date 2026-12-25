from datetime import date
import unittest
import tempfile
import os
import sqlite3
from contextlib import closing
from unittest.mock import patch

from workout_log import (
    start_workout,
    add_exercise,
    complete_workout
)

from workout_storage import (
    create_user,
    initialize_database,
    pause_active_workout,
    save_active_workout,
    save_workout,
    get_workout_history,
    get_workout_by_id,
    get_workout_stats,
    get_paused_workouts,
    delete_paused_workouts,
    delete_workouts,
)


class WorkoutStorageTests(unittest.TestCase):

    def setUp(self):
        # Create a temporary database for each test
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(
            self.temp_dir.name,
            "test_fitness.db"
        )

        initialize_database(self.db_path)

        # Create a sample workout session
        self.session = start_workout(
            goal="upper_body_strength",
            notes="Test workout"
        )

        # Exercise must include its original exercise ID
        exercise = {
            "id": 1,
            "name": "Wall Push-up",
            "sets": 2,
            "reps": 10
        }

        add_exercise(
            self.session,
            exercise,
            sets_completed=2,
            reps_completed=10,
            duration_minutes=5
        )

        complete_workout(self.session)

    def tearDown(self):
        # Remove the temporary database after each test
        self.temp_dir.cleanup()

    def test_save_workout(self):
        result = save_workout(
            self.session,
            self.db_path
        )

        self.assertEqual(
            result,
            self.session["session_id"]
        )

    def test_get_workout_history(self):
        save_workout(self.session, self.db_path)

        history = get_workout_history(self.db_path)

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["total_sets"], 2)
        self.assertEqual(history[0]["total_exercises"], 1)

    def test_get_workout_by_id(self):
        save_workout(self.session, self.db_path)

        result = get_workout_by_id(
            self.session["session_id"],
            self.db_path
        )

        self.assertIsNotNone(result)

        self.assertEqual(
            result["exercises"][0]["name"],
            "Wall Push-up"
        )

        self.assertEqual(
            result["exercises"][0]["exercise_id"],
            1
        )

    def test_missing_workout(self):
        result = get_workout_by_id(
            "nonexistent",
            self.db_path
        )

        self.assertIsNone(result)

    def test_stats_return_weekdays_and_monthly_buckets(self):
        workouts = [
            ("monday", "2026-11-23"),
            ("sunday", "2026-11-29"),
            ("march", "2026-03-15"),
            ("november", "2026-11-22"),
            ("last_year", "2025-12-31"),
        ]
        with closing(sqlite3.connect(self.db_path)) as connection:
            with connection:
                connection.executemany("""
                    INSERT INTO workouts (session_id, date, goal, completed)
                    VALUES (?, ?, 'cardio', 1)
                """, workouts)

        class FixedDate(date):
            @classmethod
            def today(cls):
                return cls(2026, 11, 23)

        with patch("workout_storage.date", FixedDate):
            weekly = get_workout_stats("week", self.db_path)
            monthly = get_workout_stats("month", self.db_path)

        self.assertEqual(
            [bucket["date"] for bucket in weekly["activity"]],
            [
                "2026-11-23",
                "2026-11-24",
                "2026-11-25",
                "2026-11-26",
                "2026-11-27",
                "2026-11-28",
                "2026-11-29",
            ],
        )
        self.assertEqual(
            [bucket["sessions"] for bucket in weekly["activity"]],
            [1, 0, 0, 0, 0, 0, 1],
        )
        self.assertEqual(weekly["total_sessions"], 2)
        self.assertEqual(len(monthly["activity"]), 12)
        self.assertEqual(monthly["activity"][2]["date"], "2026-03-01")
        self.assertEqual(monthly["activity"][2]["sessions"], 1)
        self.assertEqual(monthly["activity"][10]["date"], "2026-11-01")
        self.assertEqual(monthly["activity"][10]["sessions"], 2)
        self.assertEqual(monthly["total_sessions"], 3)
        self.assertEqual(monthly["end_date"], "2026-11-23")

    def test_stats_count_active_and_paused_workouts_for_the_current_user(self):
        user = create_user("first", "password-hash", self.db_path)
        other = create_user("second", "password-hash", self.db_path)
        today = date.today().isoformat()
        self.session["date"] = today
        save_workout(self.session, self.db_path, user_id=user)

        paused = {"session_id": "paused"}
        save_active_workout(user, paused, self.db_path)
        paused["started_at"] = today
        pause_active_workout(user, paused, 0, self.db_path)
        active = {"session_id": "active"}
        save_active_workout(user, active, self.db_path)
        save_active_workout(other, {"session_id": "other-user"}, self.db_path)

        with closing(sqlite3.connect(self.db_path)) as connection, connection:
            connection.execute("UPDATE paused_workouts SET updated_at = '2000-01-01'")
            connection.execute("""
                UPDATE active_workouts SET
                    updated_at = ?,
                    workout_json = json_remove(workout_json, '$.started_at')
            """, (today,))

        for period, bucket in (("week", today), ("month", today[:7] + "-01")):
            with self.subTest(period=period):
                stats = get_workout_stats(period, self.db_path, user_id=user)
                activity = {entry["date"]: entry for entry in stats["activity"]}
                self.assertEqual(activity[bucket]["sessions"], 1)
                self.assertEqual(activity[bucket]["unfinished_sessions"], 2)
                self.assertEqual(stats["total_sessions"], 1)
                self.assertEqual(stats["total_sets"], 2)

    def test_delete_workouts_is_account_scoped_and_persistent(self):
        first = create_user("delete-first", "password-hash", self.db_path)
        second = create_user("delete-second", "password-hash", self.db_path)
        first_session = dict(self.session)
        first_session["session_id"] = "first-delete-session"
        second_session = dict(self.session)
        second_session["session_id"] = "second-delete-session"
        save_workout(first_session, self.db_path, user_id=first)
        save_workout(second_session, self.db_path, user_id=second)

        deleted = delete_workouts(first, ["first-delete-session"], self.db_path)
        self.assertEqual(deleted, 1)
        self.assertIsNone(get_workout_by_id("first-delete-session", self.db_path, user_id=first))
        self.assertIsNotNone(get_workout_by_id("second-delete-session", self.db_path, user_id=second))
        self.assertEqual(delete_workouts(first, ["second-delete-session"], self.db_path), 0)

    def test_delete_paused_workouts_is_account_scoped_and_persistent(self):
        first = create_user("paused-first", "password-hash", self.db_path)
        second = create_user("paused-second", "password-hash", self.db_path)
        pause = {"session_id": "paused-first-session", "revision": 0}
        other = {"session_id": "paused-second-session", "revision": 0}
        save_active_workout(first, pause, self.db_path)
        pause_active_workout(first, pause, 0, self.db_path)
        save_active_workout(second, other, self.db_path)
        pause_active_workout(second, other, 0, self.db_path)

        deleted = delete_paused_workouts(first, ["paused-first-session"], self.db_path)
        self.assertEqual(deleted, 1)
        self.assertEqual(delete_paused_workouts(first, ["paused-second-session"], self.db_path), 0)
        remaining = [workout["session_id"] for workout in get_paused_workouts(second, self.db_path)]
        self.assertEqual(remaining, ["paused-second-session"])

    def test_incomplete_workout_rejected(self):
        incomplete = start_workout(goal="cardio")

        with self.assertRaises(ValueError):
            save_workout(incomplete, self.db_path)

    def test_exercise_id_is_required(self):
        session = start_workout(goal="cardio")

        exercise = {
            "name": "Jumping Jack",
            "sets": 2,
            "reps": 10
        }

        with self.assertRaises(ValueError):
            add_exercise(
                session,
                exercise,
                sets_completed=2,
                reps_completed=10,
                duration_minutes=5
            )


if __name__ == "__main__":
    unittest.main()

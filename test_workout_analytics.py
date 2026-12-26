import json
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from app import create_app
from workout_analytics import (checkpoint_activity, recorded_days, comparison, dashboard, distribution, evaluate, movement,
                               period_dates, planned_moves, progression, streaks)
from workout_storage import create_user, initialize_database, save_active_workout, save_workout


def sample(day, reps=8, count=2, target=2):
    keys = [f"4:{i+1}" for i in range(count)]
    plan = dict(exercises=[dict(id=4, name="Push-up", sets=target, reps=8,
                                body_area=["chest", "triceps", "biceps"])],
                sequence=[dict(exercise_id=4, key=f"4:{i+1}", work_seconds=24)
                          for i in range(target)],
                completed_set_keys=keys, set_seconds={k: 18 for k in keys})
    return dict(session_id=day, date=day, completed=True, notes="", goal="strength",
                plan=plan, exercises=[dict(exercise_id=4, name="Push-up", sets_completed=count,
                                          reps_completed=reps, duration_minutes=4, notes="")])


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = str(Path(folder.name) / "history.db")
        self.app = create_app(dict(TESTING=True, DATABASE=self.path, SECRET_KEY="test"))
        self.owner = create_user("first", "test", self.path)
        self.other = create_user("second", "test", self.path)
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)

    def report(self, period="month"):
        with self.db:
            return dashboard(self.db, self.owner, period, date(2024, 3, 12))

    def test_save_resume_retry_and_finish_one_session(self):
        plan = sample("today", count=0, target=1)["plan"]
        plan.update(session_id="partial", goal="strength", timing_version=3,
                    structure_mode="block", current_key="4:1")
        plan["sequence"][0].update(work_seconds=480, seconds=480)
        save_active_workout(self.owner, plan, self.path)

        def reopen():
            client = self.app.test_client()
            # Keep the simulated eight-minute timer away from midnight.
            offset = (12 - datetime.now(timezone.utc).hour) * 60
            client.environ_base["HTTP_X_WORKOUT_OFFSET"] = str(offset)
            with client.session_transaction() as cookie:
                cookie["user_id"] = self.owner
            return client

        client = reopen()
        def stats(period="week"):
            return client.get("/api/stats?analytics=1&period=" + period).json

        self.assertFalse(stats()["seconds"])
        data = dict(session_id="partial", revision=0, completed_set_keys=[],
                    structure_mode="block", current_key="4:1",
                    clock=dict(phase="Workout", total=480, remaining=180, ready=0))
        pause = "/api/active-workout/pause"
        resume = "/api/paused-workouts/partial/resume"
        self.assertEqual(client.post(pause, json=data).status_code, 201)
        self.assertNotEqual(client.post(pause, json=data).status_code, 201)
        client = reopen()
        client.get("/api/demo")
        for period in ("week", "month"):
            report = stats(period)
            self.assertEqual((report["seconds"], report["total_sets"], report["total_sessions"]),
                             (300, 0, 0))
            self.assertEqual(report["timeline"]["points"][-1]["minutes"], 5)
        data["revision"] = client.post(resume).json["active_workout"]["revision"]
        saved = client.put("/api/active-workout", json=data)
        self.assertEqual(client.put("/api/active-workout", json=data).status_code, 409)
        self.assertEqual(stats()["seconds"], 300)
        data.update(revision=saved.json["active_workout"]["revision"],
                    completed_set_keys=["4:1"], finished_interval=dict(key="4:1", remaining=0))
        data["clock"]["remaining"] = 0
        saved = client.put("/api/active-workout", json=data)
        self.assertEqual(stats()["seconds"], 480)
        self.assertEqual(stats()["total_sets"], 1)
        self.assertEqual(stats()["current"], 0)
        self.assertTrue(stats()["muscles"])
        data.pop("finished_interval")
        data["revision"] = saved.json["active_workout"]["revision"]
        self.assertEqual(client.post("/api/workouts", json=data).status_code, 201)
        self.assertEqual(client.post("/api/workouts", json=data).status_code, 200)
        final = stats()
        self.assertEqual((final["seconds"], final["total_sessions"], final["unfinished_sessions"]),
                         (480, 1, 0))

    def test_calendar_days_and_inactive_checkpoints(self):
        row = sample("2024-03-12", count=1, target=1)
        plan = row["plan"]
        plan["sequence"][0]["work_seconds"] = 600
        plan.update(current_key="4:1", completed_set_keys=[], set_seconds={})
        now = datetime(2024, 3, 11, 23, 30, tzinfo=timezone(timedelta(hours=8)))

        def tick(phase, remaining, when):
            after = dict(plan, clock=dict(phase=phase, remaining=remaining, total=600))
            checkpoint_activity(plan, after, {}, when)
            plan.update(after)

        tick("Get Ready", 1, now)
        tick("Rest", 0, now)
        tick("Workout", 300, now)
        tick("Workout", 300, now + timedelta(minutes=20))
        tick("Workout", 120, now + timedelta(hours=1))
        self.assertEqual(plan["activity_days"], {"2024-03-11": 300, "2024-03-12": 180})
        plan.update(completed_set_keys=["4:1"], set_seconds={"4:1": 480})
        save_workout(row, self.path, self.owner)
        for period in ("week", "month"):
            points = self.report(period)["timeline"]["points"]
            self.assertEqual([p["minutes"] for p in points[-2:]], [5, 3])

    def test_midnight_and_legacy_partial_recovery(self):
        plan = sample("today", count=1, target=3)["plan"]
        plan.update(current_key="4:3", skipped_work={"4:2": 20},
                    clock=dict(phase="Rest", resume=dict(phase="Workout", total=24, remaining=22)))
        now = datetime(2026, 12, 27, 0, 0, 4, tzinfo=timezone(timedelta(hours=8)))
        self.assertEqual(recorded_days(plan, now), {"2026-12-27": 24})
        plan["activity_days"] = {"2026-12-26": 24}
        after = dict(plan, clock=dict(phase="Workout", total=24, remaining=12))
        checkpoint_activity(plan, after, {"work_ended_ms": int(now.timestamp()*1000)},
                            now + timedelta(minutes=5))
        self.assertEqual(after["activity_days"], {"2026-12-26": 30, "2026-12-27": 4})

    def test_ownership_empty_and_legacy_contract(self):
        client = self.app.test_client()
        self.assertEqual(client.get("/api/stats?analytics=1").status_code, 401)
        with client.session_transaction() as cookie:
            cookie["user_id"] = self.other
        save_workout(sample("2024-03-01"), self.path, self.owner)
        stats = client.get("/api/stats?analytics=1&period=all").json
        self.assertEqual((stats["series"], stats["unlocked"], stats["total_sessions"]), ([], 0, 0))
        self.assertIsNone(stats["completion"])
        self.assertEqual(len(client.get("/api/stats?period=month").json["activity"]), 12)
        self.assertEqual(client.get("/api/stats?analytics=1&period=no").status_code, 400)

    def test_comparisons_and_muscle_shares(self):
        for day in ["2024-02-01", "2024-02-28", "2024-03-02", "2024-03-09"]:
            save_workout(sample(day), self.path, self.owner)
        stats = self.report()
        self.assertEqual(stats["seconds"], 72)
        self.assertEqual(stats["average"], 36)
        self.assertEqual(stats["total_reps"], 32)
        self.assertEqual(stats["changes"]["total_sessions"], 100)
        self.assertEqual(stats["changes"]["completion"], 0)
        self.assertEqual(stats["muscles"][:2], [dict(name=n, sets=4, percent=50) for n in ("Chest","Arms")])
        self.assertEqual(self.report("week")["total_sessions"], 0)
        self.assertEqual(self.report("year")["total_sessions"], 4)
        self.assertEqual(len(self.report("month")["activity"]), 31)

    def test_activity_aggregates_elapsed_dates_and_distinguishes_missing_time(self):
        for hour in (8, 12):
            save_workout(sample(f"2024-03-02T{hour:02d}:00"), self.path, self.owner)
        legacy = sample("2024-03-03")
        del legacy["plan"]["set_seconds"]
        save_workout(legacy, self.path, self.owner)
        points = self.report()["timeline"]["points"]
        self.assertEqual(len(points), 12)
        self.assertEqual(points[1], dict(date="2024-03-02", minutes=1.2, workouts=2, reps=32, rate=100))
        self.assertIsNone(points[2]["minutes"])
        self.assertEqual(points[0]["minutes"], 0)
        self.assertIsNone(points[0]["rate"])
        yearly = self.report("year")["timeline"]
        self.assertTrue(yearly["monthly"])
        self.assertEqual(yearly["points"][-1]["workouts"], 3)
        self.assertEqual(self.report("all")["timeline"]["points"][0]["date"], "2024-03-02")

    def test_timed_and_skipped_sets(self):
        sample_row = sample("2024-03-10", reps=None)
        plan = sample_row["plan"]
        plan["timed_set_keys"] = ["4:2"]
        plan["exercises"].append(dict(id=17, name="Plank", sets=2, hold_seconds=30))
        save_workout(sample_row, self.path, self.owner)
        result = self.report()
        self.assertEqual(result["total_reps"], 8)
        self.assertEqual(result["series"][0]["best"], 8)
        self.assertEqual(result["total_sets"], 2)
        execution = result["execution"][0]
        self.assertEqual(execution["overall"]["percent"], 50)
        self.assertEqual(execution["exercises"][1]["metrics"][1]["status"], "Not completed")
        self.assertNotIn("perfect", [b["id"] for b in result["badges"] if b["unlocked"]])

    def test_no_record_for_first_entry_or_tie_and_no_duplicate_badges(self):
        for stamp in ["2024-03-10T08:00", "2024-03-10T12:00"]:
            save_workout(sample(stamp), self.path, self.owner)
        self.assertEqual(self.report()["current"], 0)
        self.assertEqual(self.report()["longest"], 1)
        self.assertFalse(any(b["id"] == "record" and b["unlocked"] for b in self.report()["badges"]))
        row = sample("2024-03-12", reps=10)
        save_workout(row, self.path, self.owner)
        with self.assertRaises(sqlite3.IntegrityError):
            save_workout(row, self.path, self.owner)
        stats = self.report()
        self.assertEqual(stats["series"][0]["change"], 25)
        self.assertEqual(stats["series"][0]["best"], 10)
        self.assertEqual(stats["total_sessions"], 3)
        badges = [b["id"] for b in stats["badges"] if b["unlocked"]]
        self.assertCountEqual(badges, ["first", "perfect", "record", "beyond"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM workout_achievements").fetchone()[0], 4)

    def test_historical_backfill_and_persistence(self):
        with self.db:
            self.db.execute("DROP TABLE workout_achievements")
            self.db.execute("INSERT INTO workouts(session_id,user_id,date,completed) VALUES ('legacy',?, '2024-03-01',1)", (self.owner,))
            self.db.execute("""INSERT INTO workout_exercises
                (session_id,name,sets_completed,duration_minutes) VALUES ('legacy','Plank',1,0)""")
        initialize_database(self.path)
        report = self.report()
        self.assertEqual(report["unlocked"], 1)
        self.assertIsNone(report["seconds"])
        self.assertIsNone(report["execution"][0]["overall"]["percent"])
        with self.db:
            self.db.execute("DELETE FROM workouts")
        self.assertEqual(self.report()["unlocked"], 1)
        self.assertEqual(self.report()["series"], [])

    def test_paused_counts_work_but_does_not_unlock_achievements(self):
        row = sample("2024-03-12", count=1)
        plan = dict(row["plan"], started_at=row["date"])
        with self.db:
            self.db.execute("INSERT INTO paused_workouts VALUES (?,?,?,?)",
                            (self.owner, "paused", json.dumps(plan), row["date"]))
        stats = self.report()
        self.assertEqual(stats["execution"][0]["overall"]["percent"], 50)
        self.assertEqual(stats["completion"], 0)
        self.assertEqual(stats["unlocked"], 0)
        self.assertEqual(stats["total_sets"], 1)
        self.assertEqual(stats["seconds"], 18)
        self.assertEqual(stats["timeline"]["points"][-1]["minutes"], 0.3)

    def test_finished_session_may_have_partial_set_completion(self):
        save_workout(sample("2024-03-12", count=3, target=4), self.path, self.owner)
        stats = self.report()
        self.assertEqual(stats["total_sessions"], 1)
        self.assertEqual(stats["unfinished_sessions"], 0)
        self.assertEqual(stats["completion"], 100)
        self.assertTrue(stats["execution"][0]["finished"])
        target = stats["execution"][0]["overall"]
        self.assertEqual((target["actual"], target["target"], target["percent"]), (3, 4, 75))
        self.assertEqual(target["status"], "Partially completed")

    def test_calendar_and_streak_boundaries(self):
        self.assertEqual(period_dates("month", date(2024,3,31))[2], date(2024,2,29))
        self.assertEqual(period_dates("year", date(2024,2,29))[2], date(2023,2,28))
        days = [date(2023,12,31), date(2024,1,1), date(2024,1,1)]
        self.assertEqual(streaks(days, date(2024,1,2)), (2,2))
        self.assertEqual(streaks(days, date(2024,1,3)), (0,2))

    def test_targets_time_series_and_achievements(self):
        self.assertIsNone(comparison("sets", 3, 0)["percent"])
        self.assertEqual(comparison("sets", None, 1)["status"], "Unrecorded")
        self.assertEqual(comparison("sets", 5, 4)["percent"], 125)
        self.assertEqual(comparison("sets", 4, 4)["status"], "Target achieved")
        moves = [movement("Hold", ["core"], 2, 2, seconds=60, time_goal=60, hold=True)]
        rows = [dict(stamp=datetime(2024,1,1) + timedelta(days=i), finished=True, moves=moves)
                for i in [*range(30), 37]]
        self.assertEqual(progression(rows)[0]["unit"], "hold s/set")
        _, earned = evaluate(rows)
        self.assertTrue({"week", "month", "days", "return"} <= earned.keys())
        self.assertNotIn("record", earned)
        self.assertEqual(distribution(moves)[0]["percent"], 100)
        self.assertEqual(planned_moves({}, []), [])

    def test_coach_count_and_time_units(self):
        client = self.app.test_client()
        with client.session_transaction() as cookie:
            cookie.update(user_id=self.owner, coach_context="sample")
        data = dict(mode="Exercise", sequence=[11,17], persona="Alex", index=0, notes="",
                    autoProgression=True, completed=True, startedAt="2024-03-11T12:00:00.000Z",
                    targets=dict(sets=1, repetitions=8, holdSeconds=20, restSeconds=10),
                    items=[dict(sets=1,count=10,adjust=-1,ms=15000,losses=0,observed=0),
                           dict(sets=1,count=0,adjust=0,ms=22000,losses=0,observed=20000)])
        payload = dict(id="8233d68a-ff72-4a77-b4ca-a5c5bfe76f41", op="put", kind="session", data=data, revision=0)
        for _ in range(2):
            response = client.post("/api/coach", json=payload, headers={"X-LockIn-Coach":"sample"})
            self.assertEqual(response.status_code, 200)
        self.assertEqual(self.report()["total_reps"], 9)
        self.assertEqual(self.report()["seconds"], 35)
        self.assertEqual(self.report()["total_sets"], 2)
        self.assertEqual(self.report()["total_sessions"], 1)


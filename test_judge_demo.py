import os
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from app import create_app
from database import connect, is_postgres
from judge_demo import SAMPLES, USERNAME, cli_target, manage_demo, sample_workouts
from workout_storage import save_workout


class DemoFlow:
    def setUp(self):
        self.app = create_app(dict(TESTING=True, DATABASE=self.target,
                                   SECRET_KEY=secrets.token_hex(32), SESSION_COOKIE_SECURE=False))
        self.client = self.app.test_client()
        self.normal_password = secrets.token_urlsafe()
        self.demo_password = secrets.token_urlsafe()

    def register(self, username):
        return self.client.post("/api/auth/register", json=dict(
            username=username, password=self.normal_password, first_name="Normal", last_name="User"))

    def login(self, username, password):
        return self.client.post("/api/auth/login", json=dict(username=username, password=password))

    def log_out(self):
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 200)
        self.assertEqual(self.client.get("/api/history").status_code, 401)

    def add_workout(self, owner, session_id):
        row = next(sample_workouts(datetime.now()))
        row.update(session_id=session_id, notes="User workout")
        save_workout(row, self.target, owner)

    def test_demo_lifecycle_and_isolation(self):
        normal_id = self.register("normal_user").json["user"]["id"]
        self.add_workout(normal_id, "real-workout")
        real_history = self.client.get("/api/history").json
        self.log_out()

        now = datetime.now()
        self.assertEqual(manage_demo(self.target, password=self.demo_password, now=now), len(SAMPLES))
        self.assertEqual(self.login(USERNAME, self.normal_password).status_code, 401)
        response = self.login(USERNAME, self.demo_password)
        self.assertEqual(response.status_code, 200)
        demo_id = response.json["user"]["id"]
        self.assertNotEqual(demo_id, normal_id)
        self.assertEqual((response.json["user"]["first_name"], response.json["user"]["last_name"]),
                         ("Judge", "Demo"))

        history = self.client.get("/api/history").json
        self.assertEqual(len(history), len(SAMPLES))
        self.assertTrue(all(row["is_demo_sample"] for row in history))
        sample_id = history[0]["session_id"]
        self.assertIn("Demo sample", self.client.get(f"/api/history/{sample_id}").json["notes"])
        stats = self.client.get("/api/stats?analytics=1&period=all").json
        self.assertEqual(stats["total_sessions"], len(SAMPLES))
        self.assertGreater(stats["total_sets"], len(SAMPLES))
        self.assertGreater(stats["total_reps"], 0)
        self.assertGreater(stats["seconds"], 0)
        self.assertTrue(stats["muscles"])
        self.assertTrue(any(row["overall"]["percent"] == 80 for row in stats["execution"]))
        self.assertEqual(self.client.get("/api/history/real-workout").status_code, 404)
        self.assertEqual(self.client.post(f"/api/history/{sample_id}/redo").status_code, 201)
        original_active = self.client.get("/api/active-workout").json
        self.assertEqual(manage_demo(self.target, password=self.demo_password, now=now), 0)
        self.assertEqual(self.client.get("/api/history").json, history)

        self.log_out()
        self.assertEqual(self.login(USERNAME, self.demo_password).json["user"]["id"], demo_id)
        self.add_workout(demo_id, "judge-created-workout")
        self.assertEqual(self.client.delete("/api/history", json={"session_ids": [sample_id]}).status_code, 200)
        self.assertEqual(manage_demo(self.target, password=self.demo_password, now=now), 0)
        self.assertEqual(self.client.get(f"/api/history/{sample_id}").status_code, 404)
        tomorrow = now + timedelta(days=1)
        for _ in range(2):
            self.assertEqual(manage_demo(self.target, restore=True, now=tomorrow), len(SAMPLES))
        after = self.client.get("/api/history").json
        self.assertEqual({row["session_id"] for row in after},
                         {row["session_id"] for row in history} | {"judge-created-workout"})
        self.assertEqual(self.client.get(f"/api/history/{sample_id}").json["date"][:10],
                         tomorrow.date().isoformat())
        self.assertEqual(self.client.get("/api/active-workout").json, original_active)
        self.log_out()

        replacement = secrets.token_urlsafe()
        self.assertEqual(manage_demo(self.target, password=replacement), 0)
        self.assertEqual(self.login(USERNAME, self.demo_password).status_code, 401)
        self.assertEqual(self.login(USERNAME, replacement).json["user"]["id"], demo_id)
        self.assertEqual(self.client.get("/api/history").json, after)
        self.log_out()
        self.assertEqual(self.login("normal_user", self.normal_password).status_code, 200)
        self.assertEqual(self.client.get("/api/history").json, real_history)
        self.assertEqual(self.client.get(f"/api/history/{sample_id}").status_code, 404)


class SQLiteDemoTests(DemoFlow, unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.target = str(Path(folder.name) / "demo.db")
        super().setUp()

    def test_username_collision_never_takes_over_real_account(self):
        account = self.register(USERNAME).json["user"]
        self.add_workout(account["id"], "already-present")
        for kwargs in (dict(password=self.demo_password), dict(restore=True)):
            with self.assertRaisesRegex(ValueError, "without the demo ownership marker"):
                manage_demo(self.target, **kwargs)
        self.log_out()
        self.assertEqual(self.login(USERNAME, self.normal_password).json["user"], account)
        self.assertEqual(self.client.get("/api/history").json[0]["session_id"], "already-present")

    def test_conflicting_sample_id_rolls_back_setup(self):
        normal_id = self.register("normal_user").json["user"]["id"]
        conflict = list(sample_workouts(datetime.now()))[-1]["session_id"]
        self.add_workout(normal_id, conflict)
        with self.assertRaises(sqlite3.IntegrityError):
            manage_demo(self.target, password=self.demo_password)
        with closing(connect(self.target)) as db:
            self.assertEqual(db.execute("SELECT username FROM users").fetchall(), [("normal_user",)])
            self.assertEqual(db.execute("SELECT session_id FROM workouts").fetchall(), [(conflict,)])
            self.assertIsNone(db.execute("SELECT 1 FROM app_settings WHERE name='judge_demo_owner'").fetchone())

    def test_cli_backend_requires_an_explicit_match(self):
        with patch.dict(os.environ, {"LOCKIN_DATABASE": self.target}, clear=True):
            self.assertEqual(cli_target("sqlite"), self.target)
            with self.assertRaisesRegex(ValueError, "requires"):
                cli_target("postgres")
        pg = "postgresql://example.invalid/test"
        with patch.dict(os.environ, {"DATABASE_URL": pg, "LOCKIN_DATABASE": self.target}, clear=True):
            self.assertEqual(cli_target("postgres"), pg)
            with self.assertRaisesRegex(ValueError, "unset"):
                cli_target("sqlite")


@unittest.skipUnless(os.getenv("LOCKIN_TEST_DEMO_POSTGRES_URL"), "requires an empty disposable PostgreSQL database")
class PostgresDemoTests(DemoFlow, unittest.TestCase):
    def setUp(self):
        self.target = os.environ["LOCKIN_TEST_DEMO_POSTGRES_URL"]
        self.assertTrue(is_postgres(self.target))
        # Check before the app factory performs its normal schema setup.
        with closing(connect(self.target)) as db, db:
            present = db.execute("SELECT to_regclass('lockin.users')").fetchone()[0]
            if present:
                self.assertEqual(db.execute("SELECT count(*) FROM users").fetchone()[0], 0,
                                 "Use a fresh disposable database. The tests never clear it.")
        super().setUp()

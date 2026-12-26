"""Use an empty disposable LOCKIN_TEST_POSTGRES_URL for the optional import test."""
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from app import create_app
from migrate_sqlite import migrate


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.source = Path(temporary.name) / "source.db"
        self.key = secrets.token_hex(32)
        self.login = dict(username="test_runner", password=secrets.token_hex(12))

    def client(self, target):
        return create_app(dict(TESTING=True, SECRET_KEY=self.key, DATABASE=target)).test_client()

    def populate(self):
        client = self.client(self.source)
        registration = dict(self.login, first_name="Test", last_name="Runner")
        self.assertEqual(client.post("/api/auth/register", json=registration).status_code, 201)
        self.assertEqual(client.get("/api/profile/preferences").status_code, 200)
        args = dict(goal="first_pushup", level="beginner", equipment=[], duration=30)
        seed = client.post("/api/recommendations", json=args).json["recommendation_seed"]
        active = client.post("/api/active-workout", json=dict(
            args, structure_mode="stagger", recommendation_seed=seed)).json["active_workout"]
        progress = dict(session_id=active["session_id"], revision=active["revision"],
                        structure_mode="stagger", notes="restart",
                        completed_set_keys=[step["key"] for step in active["sequence"]])
        updated = client.put("/api/active-workout", json=progress).json["active_workout"]
        self.assertEqual(client.post("/api/workouts", json=updated).status_code, 201)
        with closing(sqlite3.connect(self.source)) as db, db:
            db.execute("INSERT INTO app_settings VALUES ('profile_preferences:1', ?)", ('{"theme":"dark"}',))
            db.execute("INSERT INTO coach_records(owner,id,kind,revision,data) VALUES (1,'preferences','preferences',1,?)",
                       ('{"persona":"Alex","voice":"Off"}',))
            for table in ("active_workouts", "paused_workouts"):
                db.execute(f"INSERT INTO {table} VALUES(1,?,?,CURRENT_TIMESTAMP)",
                           (table, json.dumps(dict(active, session_id=table))))
        return client.get_cookie("session").value

    def verify(self, target, cookie):
        # Fresh interpreter: no inherited Flask app, database connections or in-memory key.
        env = dict(os.environ, FLASK_SECRET_KEY=self.key, RENDER="", DATABASE_URL="",
                   LOCKIN_DATABASE=str(self.source))
        if target != self.source:
            env.update(DATABASE_URL=target, RENDER="true")
        subprocess.run([sys.executable, "-c", """
from app import create_app
import sys
client = create_app().test_client()
client.set_cookie("session", sys.stdin.read())
response = client.get("/api/history", base_url="https://localhost")
assert response.status_code == 200 and len(response.json) == 1
"""], input=cookie, text=True, env=env, check=True)
        client = self.client(target)
        client.set_cookie("session", cookie)
        self.assertEqual(client.get("/api/auth/me").json["user"]["username"], self.login["username"])
        self.assertEqual(client.get("/api/profile/preferences").json["preferences"]["theme"], "dark")
        self.assertEqual(client.get("/api/active-workout").json["active_workout"]["session_id"], "active_workouts")
        self.assertEqual(len(client.get("/api/history").json), 1)
        for period in ("week", "month"):
            stats = client.get("/api/stats?period=" + period).json
            self.assertEqual(stats["total_sessions"], 1)
            self.assertIsInstance(stats["total_sets"], int)
        self.assertEqual(client.get("/api/stats?analytics=1").status_code, 200)
        client.post("/api/auth/logout")
        self.assertEqual(client.get("/api/history").status_code, 401)
        self.assertEqual(self.client(target).post("/api/auth/login", json=self.login).status_code, 200)

    def test_sqlite_restart(self):
        self.verify(self.source, self.populate())

    def test_render_requires_database(self):
        with patch.dict(os.environ, dict(RENDER="true", DATABASE_URL="", FLASK_SECRET_KEY=self.key)):
            with self.assertRaisesRegex(RuntimeError, "DATABASE_URL"):
                create_app()

    @unittest.skipUnless(os.getenv("LOCKIN_TEST_POSTGRES_URL"), "requires disposable PostgreSQL")
    def test_import_and_restart(self):
        url = os.environ["LOCKIN_TEST_POSTGRES_URL"]
        cookie = self.populate()
        before = self.source.read_bytes()
        migrate(self.source, url)
        migrate(self.source, url, apply=True)
        self.assertEqual(before, self.source.read_bytes())
        with self.assertRaisesRegex(ValueError, "contains data"):
            migrate(self.source, url, apply=True)
        self.verify(url, cookie)
        new = dict(self.login, username="second_runner", first_name="Another", last_name="Runner")
        self.assertEqual(self.client(url).post("/api/auth/register", json=new).status_code, 201)

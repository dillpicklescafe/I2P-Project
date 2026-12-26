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
from types import ModuleType
from unittest.mock import MagicMock, patch

from app import create_app
from database import connect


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

    def test_sqlite_startup_without_loading_postgres_driver(self):
        for error in ("ImportError", "OSError"):
            with self.subTest(error=error):
                env = dict(os.environ, DATABASE_URL="", RENDER="", LOCKIN_DATABASE=str(self.source),
                           FLASK_SECRET_KEY=self.key)
                subprocess.run([sys.executable, "-c", """
import os, sys
blocked_error = {"ImportError": ImportError, "OSError": OSError}[sys.argv[1]]
attempts = []
class BlockDriver:
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] == "psycopg":
            attempts.append(name)
            raise blocked_error("driver unavailable")
sys.meta_path.insert(0, BlockDriver())
from app import create_app
from contextlib import closing
from database import connect
app = create_app()
assert app.config["DATABASE"] == os.environ["LOCKIN_DATABASE"]
with closing(connect(app.config["DATABASE"])) as db:
    assert db.execute("PRAGMA foreign_keys").fetchone() == (1,)
assert app.test_client().get("/").status_code == 200
assert attempts == [], attempts
""", error], env=env, check=True)

    def test_postgres_driver_failure_never_opens_sqlite(self):
        import builtins
        original_import = builtins.__import__
        for rejected in ("psycopg", "psycopg.rows"):
            for failure in (ImportError, OSError):
                with self.subTest(rejected=rejected, failure=failure):
                    def blocked(name, *args, **kwargs):
                        if name == rejected:
                            raise failure("driver unavailable")
                        if name == "psycopg":
                            return ModuleType(name)
                        return original_import(name, *args, **kwargs)

                    with patch("builtins.__import__", side_effect=blocked), patch("sqlite3.connect") as local:
                        with patch.dict(os.environ, DATABASE_URL="postgresql://localhost/example",
                                        LOCKIN_DATABASE=str(self.source), FLASK_SECRET_KEY=self.key):
                            with self.assertRaisesRegex(sqlite3.DatabaseError, "PostgreSQL.*psycopg"):
                                create_app()
                        local.assert_not_called()

    def test_postgres_adapter_contract(self):
        driver = ModuleType("psycopg")
        rows = ModuleType("psycopg.rows")
        rows.dict_row = object()
        driver.Error = type("Error", (Exception,), {"sqlstate": "08006"})
        driver.IntegrityError = type("IntegrityError", (driver.Error,), {})
        driver.connect = MagicMock()
        raw = driver.connect.return_value
        with patch.dict(sys.modules, {"psycopg": driver, "psycopg.rows": rows}), patch.dict(os.environ, RENDER="true"):
            with closing(connect("postgres://localhost/example")) as db:
                driver.connect.assert_called_once_with("postgres://localhost/example", connect_timeout=10,
                                                       prepare_threshold=None, sslmode="require")
                self.assertEqual([call.args[0] for call in raw.execute.call_args_list],
                                 ["SET search_path TO lockin, pg_catalog", "SET TIME ZONE 'UTC'"])
                db.row_factory = sqlite3.Row
                with db:
                    db.execute("SELECT ?", (1,))
                raw.cursor.assert_called_with(row_factory=rows.dict_row)
                cursor = raw.cursor.return_value
                cursor.execute.assert_called_once_with("SELECT %s", (1,))
                for error, expected in ((driver.IntegrityError, sqlite3.IntegrityError),
                                        (driver.Error, sqlite3.DatabaseError)):
                    cursor.execute.side_effect = error()
                    with self.assertRaises(expected), db:
                        db.execute("SELECT ?")
                self.assertEqual(raw.rollback.call_count, 2)
            raw.close.assert_called_once()
            driver.connect.side_effect = driver.Error()
            with self.assertRaisesRegex(sqlite3.DatabaseError, "Cannot connect to PostgreSQL"):
                connect("postgresql://localhost/example")

    def test_sqlite_restart(self):
        self.verify(self.source, self.populate())

    def test_render_requires_database(self):
        with patch.dict(os.environ, dict(RENDER="true", DATABASE_URL="", FLASK_SECRET_KEY=self.key)):
            with self.assertRaisesRegex(RuntimeError, "DATABASE_URL"):
                create_app()

    @unittest.skipUnless(os.getenv("LOCKIN_TEST_POSTGRES_URL"), "requires disposable PostgreSQL")
    def test_import_and_restart(self):
        from migrate_sqlite import migrate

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

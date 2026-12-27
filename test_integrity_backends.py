"""The optional real PostgreSQL test requires an empty disposable database."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase,skipUnless

from app import create_app
from integrity_sources import local_address,postgres_snapshot,sqlite_snapshot
from test_workout_integrity import session_payload
from workout_integrity import audit_storage,compare_storage
from workout_storage import create_user,initialize_database,insert_completed_workout

DISPOSABLE=os.getenv("LOCKIN_REVIEW_TEST_POSTGRES_URL")


@skipUnless(DISPOSABLE,"requires an explicitly supplied empty PostgreSQL fixture")
class PostgreSQLReviewTests(TestCase):
    @classmethod
    def setUpClass(cls):
        import psycopg
        from migrate_sqlite import migrate

        local_address(DISPOSABLE)
        # Never initialize or delete an existing test schema accidentally.
        with closing(psycopg.connect(DISPOSABLE)) as connection:
            schema=connection.execute("SELECT 1 FROM information_schema.schemata WHERE schema_name='lockin'").fetchone()
        if schema is not None:
            raise RuntimeError("Provide a fresh disposable database for this suite.")
        temp=TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.sqlite=Path(temp.name)/"sample.sqlite"
        initialize_database(cls.sqlite)
        cls.owner=create_user("cross_backend","test-only-hash",cls.sqlite)
        cls.other=create_user("cross_backend_other","test-only-hash",cls.sqlite)
        with closing(sqlite3.connect(cls.sqlite)) as source,source:
            for identifier,user in (("older",cls.owner),("newer",cls.owner),("private",cls.other)):
                row=session_payload(identifier)
                if identifier=="older":
                    row.update(date="2026-03-08",completed_at="2026-03-08T10:00:00Z")
                insert_completed_workout(source,row,user)
        migrate(cls.sqlite,DISPOSABLE,apply=True)

        # Only a schema created by this suite in its designated fixture is
        # removed. The connection string cannot default to app configuration.
        def cleanup():
            with closing(psycopg.connect(DISPOSABLE)) as connection,connection:
                connection.execute("DROP SCHEMA lockin CASCADE")
        cls.addClassCleanup(cleanup)

    def test_read_only_server_and_sqlite_reports_have_real_parity(self):
        with sqlite_snapshot(self.sqlite) as before,postgres_snapshot(DISPOSABLE) as after:
            sqlite=audit_storage(before)
            postgres=audit_storage(after)
            self.assertEqual(sqlite["errors"],0,sqlite)
            self.assertEqual(postgres["errors"],0,postgres)
            self.assertEqual({key:value for key,value in sqlite["tables"].items() if key!="app_settings"},
                             {key:value for key,value in postgres["tables"].items() if key!="app_settings"})
            result=compare_storage(before,after)
            self.assertTrue(result["equivalent"],result)
            self.assertEqual(result["tables"]["workouts"]["after"],3)

    def test_postgres_reader_rejects_a_write_at_the_server(self):
        import psycopg
        with postgres_snapshot(DISPOSABLE) as reader:
            with self.assertRaises(psycopg.errors.ReadOnlySqlTransaction):
                reader.connection.execute("UPDATE workouts SET goal = 'never-written'")

    def test_compare_counts_match_and_enforce_owner_on_both_dialects(self):
        cases={}
        for key,target in (("sqlite",self.sqlite),("postgres",DISPOSABLE)):
            app=create_app(dict(TESTING=True,DATABASE=str(target),SECRET_KEY="fixture-review-key",SESSION_COOKIE_SECURE=False))
            with app.test_client() as client:
                route="/api/history/review/compare?before=older&after=newer"
                self.assertEqual(client.get(route).status_code,401)
                with client.session_transaction() as session:
                    session["user_id"]=self.owner
                comparison=client.get(route)
                windows=client.get("/api/history/review/windows?start=2026-03-10&end=2026-03-12")
                self.assertEqual(comparison.status_code,200,comparison.json)
                self.assertEqual(windows.status_code,200,windows.json)
                self.assertEqual(windows.json["current"]["sessions"],1)
                self.assertEqual(windows.json["previous"]["sessions"],1)
                self.assertEqual(client.get("/api/history/review/compare?before=older&after=private").status_code,404)
                cases[key]=(comparison.json,windows.json)
        self.assertEqual(cases["sqlite"],cases["postgres"])

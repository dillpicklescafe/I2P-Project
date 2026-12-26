"""LockIn storage connections. PostgreSQL objects live outside the Supabase Data API."""
import os
from pathlib import Path
import sqlite3


def is_postgres(target):
    return str(target).startswith(("postgresql://", "postgres://"))


def connect(target):
    if is_postgres(target):
        return Postgres(target)
    db = sqlite3.connect(target)
    db.execute("PRAGMA foreign_keys = ON")
    return db


class Postgres:
    """Keep the storage layer's qmark parameters, row selection and error contracts."""
    postgres = True
    row_factory = None

    def __init__(self, url):
        try:
            import psycopg
            from psycopg.rows import dict_row
        except (ImportError, OSError) as error:
            raise sqlite3.DatabaseError(
                "PostgreSQL is configured, but psycopg could not load. "
                "Check the psycopg installation and availability of its client libraries."
            ) from error
        self.driver = psycopg
        self.dict_row = dict_row
        options = {"sslmode": "require"} if os.getenv("RENDER") else {}
        try:
            self.raw = psycopg.connect(url, connect_timeout=10, prepare_threshold=None, **options)
            self.raw.execute("SET search_path TO lockin, pg_catalog")
            self.raw.execute("SET TIME ZONE 'UTC'")
            self.raw.commit()
        except self.driver.Error:
            raise sqlite3.DatabaseError("Cannot connect to PostgreSQL") from None

    def close(self):
        self.raw.close()

    def __enter__(self):
        return self

    def __exit__(self, kind, value, traceback):
        try:
            if kind:
                self.raw.rollback()
            else:
                self.raw.commit()
        except self.driver.Error:
            raise sqlite3.DatabaseError("PostgreSQL transaction failed") from None

    def execute(self, sql, params=()):
        # Serialize multi-step decisions that rely on SQLite's immediate write lock.
        if sql == "BEGIN IMMEDIATE":
            sql = "SELECT pg_advisory_xact_lock(67201941)"
        elif sql == "BEGIN":
            sql = "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
        sql = sql.replace("json_extract(workout_json, '$.revision')",
                          "(workout_json::json->>'revision')::bigint")
        sql = sql.replace("json_extract(workout_json, '$.started_at')",
                          "(workout_json::json->>'started_at')")
        sql = sql.replace("json_set(plan_json, '$.feedback', ?)",
                          "jsonb_set(plan_json::jsonb, '{feedback}', to_jsonb(?::text))::text")
        sql = sql.replace("strftime('%Y-%m-01', w.workout_day)",
                          "to_char(w.workout_day, 'YYYY-MM-01')")
        sql = sql.replace("w.workout_day AS workout_date", "w.workout_day::text AS workout_date")
        cursor = self.raw.cursor(row_factory=self.dict_row if self.row_factory else None)
        try:
            return cursor.execute(sql.replace("?", "%s"), params)
        except self.driver.IntegrityError:
            raise sqlite3.IntegrityError("PostgreSQL constraint violation") from None
        except self.driver.Error as error:
            raise sqlite3.DatabaseError(f"PostgreSQL error {error.sqlstate}") from None


def initialize_postgres(url):
    from contextlib import closing
    with closing(connect(url)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.raw.execute(Path(__file__).with_name("postgres.sql").read_text())

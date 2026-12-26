"""Offline import into an empty LockIn schema. Default is a rollback rehearsal."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import psycopg
from tempfile import TemporaryDirectory

from psycopg import sql
from database import connect, is_postgres
from workout_storage import initialize_database

TABLES = ("users", "app_settings", "workouts", "workout_exercises",
          "active_workouts", "paused_workouts", "workout_previews",
          "workout_achievements", "coach_records")


def migrate(source, url, apply=False):
    if not is_postgres(url):
        raise ValueError("Set DATABASE_URL to a PostgreSQL URI.")
    with TemporaryDirectory() as folder:
        copy = Path(folder) / "copy.db"
        with closing(sqlite3.connect(Path(source).resolve().as_uri() + "?mode=ro", uri=True)) as original:
            with closing(sqlite3.connect(copy)) as db:
                original.backup(db)
                names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "users" not in names or names - set(TABLES) - {"sqlite_sequence"}:
                    raise ValueError("Unknown SQLite schema. Review before importing.")
                if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("SQLite integrity check failed.")
        initialize_database(copy)  # Upgrade legacy columns only on the disposable copy.
        with closing(sqlite3.connect(copy)) as db, closing(connect(url)) as target, target:
            target.execute("BEGIN IMMEDIATE")
            pg = target.raw
            pg.execute(Path(__file__).with_name("postgres.sql").read_text())
            for table in TABLES:
                pg.execute(f"LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE NOWAIT")
                if pg.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
                    raise ValueError("Destination contains data. Import refused.")
            for table in TABLES:
                where = " WHERE name <> 'session_key'" if table == "app_settings" else ""
                # Copy SQLite insertion order explicitly. nextval() would survive rollback.
                fields = "rowid, *" if table == "workouts" else "*"
                query = f"SELECT {fields} FROM {table}{where} ORDER BY rowid"
                rows = db.execute(query)
                columns = sql.SQL(",").join(sql.Identifier(c[0]) for c in rows.description)
                with pg.cursor().copy(sql.SQL(f"COPY {table} ({{}}) FROM STDIN").format(columns)) as stream:
                    for row in rows:
                        stream.write_row(row)
                # Compare all values including original password hashes and JSON snapshots.
                source_rows = db.execute(query).fetchall()
                imported = pg.execute(sql.SQL(f"SELECT {{}} FROM {table}").format(columns)).fetchall()
                if len(source_rows) != len(imported) or set(source_rows) != set(imported):
                    raise ValueError(f"Verification failed for {table}")
                print(table, len(imported))
            for table, key in (("users", "id"), ("workout_exercises", "id"), ("workouts", "rowid")):
                last = db.execute("SELECT seq FROM sqlite_sequence WHERE name=?", (table,)).fetchone()
                highest = pg.execute(f"SELECT COALESCE(MAX({key}),0) FROM {table}").fetchone()[0]
                start = max(highest, last[0] if last else 0) + 1
                pg.execute(sql.SQL(f"ALTER SEQUENCE {table}_{key}_seq RESTART WITH {{}}").format(sql.Literal(start)))
            if not apply:
                pg.rollback()
            print("Verified import" if apply else "Verified rehearsal, rolled back")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        migrate(args.source, os.environ.get("DATABASE_URL"), args.apply)
    except psycopg.Error as error:
        # PostgreSQL COPY errors can include sensitive source rows.
        raise SystemExit(f"Import failed (SQLSTATE {error.sqlstate}). Check destination and schema.") from None

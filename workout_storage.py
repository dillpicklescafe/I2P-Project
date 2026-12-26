
import json
import os
import secrets
import sqlite3
from database import connect, is_postgres, initialize_postgres
from contextlib import closing
from datetime import date, datetime, timedelta, timezone

from pathlib import Path
from workout_analytics import awards, dashboard


DATABASE_NAME = os.environ.get("LOCKIN_DATABASE") or str(Path(__file__).with_name("fitness_tracker.db"))


DEMO_SAMPLE_PREFIX = "lockin-judge-sample-"


class WorkoutConflict(ValueError):
    """The stored workout changed since the client read it."""


def local_signing_key(db_path):
    with closing(connect(db_path)) as connection, connection:
        connection.execute("CREATE TABLE IF NOT EXISTS app_settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("INSERT OR IGNORE INTO app_settings VALUES ('session_key', ?)", (secrets.token_hex(32),))
        return connection.execute("SELECT value FROM app_settings WHERE name='session_key'").fetchone()[0]


def recent_counts(user_id, db_path):
    with closing(connect(db_path)) as connection:
        rows = connection.execute("""
            SELECT exercise_id, COUNT(*) FROM workout_exercises
            WHERE session_id IN (
                SELECT session_id FROM workouts WHERE user_id=? AND completed=1
                ORDER BY date DESC, rowid DESC LIMIT 5
            ) GROUP BY exercise_id
        """, (user_id,))
        return dict(rows)



def ensure_initialized(db_path):
    if is_postgres(db_path):
        return
    with closing(connect(db_path)) as connection:
        ready = connection.execute("""
            SELECT COUNT(*) FROM sqlite_master WHERE
            (type='index' AND name='workouts_user_date') OR
            (type='table' AND name IN ('paused_workouts', 'workout_achievements'))
        """).fetchone()[0]
    if ready != 3:
        initialize_database(db_path)


def initialize_database(db_path=DATABASE_NAME):
    """Create or update the workout database."""
    if is_postgres(db_path):
        return initialize_postgres(db_path)

    with closing(connect(db_path)) as connection:
        with connection:
            connection.execute("BEGIN IMMEDIATE")

            connection.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    first_name TEXT NOT NULL DEFAULT '',
                    last_name TEXT NOT NULL DEFAULT '',
                    photo_filename TEXT
                )
            """)

            connection.execute("CREATE TABLE IF NOT EXISTS app_settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("""CREATE TABLE IF NOT EXISTS coach_records(
                owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                id TEXT NOT NULL, kind TEXT NOT NULL, revision INTEGER NOT NULL,
                data TEXT NOT NULL, updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(owner,id))""")
            user_columns = connection.execute(
                "PRAGMA table_info(users)"
            ).fetchall()
            user_column_names = [column[1] for column in user_columns]
            if "photo_filename" not in user_column_names:
                connection.execute("ALTER TABLE users ADD COLUMN photo_filename TEXT")
            if "first_name" not in user_column_names:
                connection.execute("""
                    ALTER TABLE users
                    ADD COLUMN first_name TEXT NOT NULL DEFAULT ''
                """)
            if "last_name" not in user_column_names:
                connection.execute("""
                    ALTER TABLE users
                    ADD COLUMN last_name TEXT NOT NULL DEFAULT ''
                """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS workouts (
                    session_id TEXT PRIMARY KEY,
                    date TEXT NOT NULL,
                    goal TEXT,
                    notes TEXT,
                    completed INTEGER NOT NULL,
                    completed_at TEXT,
                    user_id INTEGER REFERENCES users(id)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS active_workouts (
                    user_id INTEGER PRIMARY KEY,
                    session_id TEXT NOT NULL UNIQUE,
                    workout_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (user_id)
                        REFERENCES users(id)
                        ON DELETE CASCADE
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS workout_previews (
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    seed INTEGER NOT NULL,
                    revision INTEGER NOT NULL,
                    preview_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(user_id, seed)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS paused_workouts (
                    user_id INTEGER NOT NULL,
                    session_id TEXT NOT NULL,
                    workout_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, session_id),
                    FOREIGN KEY (user_id)
                        REFERENCES users(id)
                        ON DELETE CASCADE
                )
            """)

            workout_columns = connection.execute(
                "PRAGMA table_info(workouts)"
            ).fetchall()
            if "user_id" not in [column[1] for column in workout_columns]:
                connection.execute("""
                    ALTER TABLE workouts
                    ADD COLUMN user_id INTEGER REFERENCES users(id)
                """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS workout_exercises (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    exercise_id INTEGER,
                    name TEXT NOT NULL,
                    sets_completed INTEGER NOT NULL,
                    reps_completed INTEGER,
                    duration_minutes REAL NOT NULL,
                    notes TEXT,
                    FOREIGN KEY (session_id)
                        REFERENCES workouts(session_id)
                        ON DELETE CASCADE
                )
            """)

            if "plan_json" not in [column[1] for column in workout_columns]:
                connection.execute("ALTER TABLE workouts ADD COLUMN plan_json TEXT")

            if "elapsed_seconds" not in [column[1] for column in workout_columns]:
                connection.execute("ALTER TABLE workouts ADD COLUMN elapsed_seconds REAL")

            # Migrate existing databases that don't have exercise_id.
            columns = connection.execute(
                "PRAGMA table_info(workout_exercises)"
            ).fetchall()

            column_names = [column[1] for column in columns]

            if "exercise_id" not in column_names:
                connection.execute("""
                    ALTER TABLE workout_exercises
                    ADD COLUMN exercise_id INTEGER
                """)

            connection.execute("CREATE INDEX IF NOT EXISTS workouts_user_date ON workouts(user_id, date DESC)")
            connection.execute("CREATE INDEX IF NOT EXISTS exercise_session ON workout_exercises(session_id)")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS workout_achievements (
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    badge TEXT NOT NULL,
                    unlocked_at TEXT NOT NULL,
                    PRIMARY KEY(user_id, badge)
                )
            """)


def get_workout_preview(user_id, seed, db_path):
    with closing(connect(db_path)) as connection:
        row = connection.execute("""
            SELECT revision, preview_json FROM workout_previews WHERE user_id=? AND seed=?
        """, (user_id, seed)).fetchone()
    return (row[0], json.loads(row[1])) if row else None


def save_workout_preview(user_id, seed, state, db_path, expected_revision=None):
    """Persist a new draft or atomically accept an edit of a known revision."""
    now = datetime.now(timezone.utc)
    content = json.dumps(state)
    with closing(connect(db_path)) as connection, connection:
        if expected_revision is None:
            connection.execute("""
                DELETE FROM workout_previews WHERE user_id=? AND updated_at<?
            """, (user_id, (now - timedelta(days=31)).isoformat()))
            row = connection.execute("""
                INSERT INTO workout_previews (user_id, seed, revision, preview_json, updated_at)
                VALUES (?, ?, 0, ?, ?)
                ON CONFLICT(user_id, seed) DO UPDATE SET revision=workout_previews.revision+1,
                    preview_json=excluded.preview_json, updated_at=excluded.updated_at
                RETURNING revision
            """, (user_id, seed, content, now.isoformat())).fetchone()
            return row[0]
        updated = connection.execute("""
            UPDATE workout_previews SET revision=revision+1, preview_json=?, updated_at=?
            WHERE user_id=? AND seed=? AND revision=?
        """, (content, now.isoformat(), user_id, seed, expected_revision))
        if updated.rowcount != 1:
            raise WorkoutConflict("This preview has changed. Refresh the preview before swapping.")
    return expected_revision + 1


def save_active_workout(user_id, workout, db_path=DATABASE_NAME, expected_revision=None, preview=None):
    """Create or replace the active workout for one account."""

    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ValueError("User ID must be a positive integer.")
    if not isinstance(workout, dict):
        raise ValueError("Active workout must be an object.")
    session_id = workout.get("session_id")
    if not isinstance(session_id, str) or not session_id or len(session_id) > 128:
        raise ValueError("Active workout session ID is invalid.")
    workout["revision"] = 0 if expected_revision is None else expected_revision + 1
    workout["updated_at"] = datetime.now(timezone.utc).isoformat()
    if expected_revision is None:
        workout["started_at"] = workout["updated_at"]
    try:
        workout_json = json.dumps(workout, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValueError("Active workout must contain valid JSON data.") from error

    ensure_initialized(db_path)
    with closing(connect(db_path)) as connection:
        with connection:
            if expected_revision is None:
                if preview is not None:
                    connection.execute("BEGIN IMMEDIATE")
                    seed, revision = preview
                    valid = connection.execute("""
                        SELECT 1 FROM workout_previews WHERE user_id=? AND seed=? AND revision=?
                    """, (user_id, seed, revision)).fetchone()
                    if valid is None:
                        raise WorkoutConflict("This preview changed. Review the updated plan before starting.")
                cursor = connection.execute("""
                    INSERT INTO active_workouts VALUES (?, ?, ?, ?)
                    ON CONFLICT(user_id) DO NOTHING
                """, (user_id, session_id, workout_json, workout["updated_at"]))
            else:
                cursor = connection.execute("""
                    UPDATE active_workouts SET workout_json=?, updated_at=?
                    WHERE user_id=? AND session_id=?
                    AND COALESCE(json_extract(workout_json, '$.revision'), 0)=?
                """, (workout_json, workout["updated_at"], user_id, session_id, expected_revision))
            if cursor.rowcount != 1:
                raise WorkoutConflict("Your active workout changed. Reload to resume the saved workout.")


def discard_active_workout(user_id, session_id, revision, db_path):
    with closing(connect(db_path)) as connection, connection:
        cursor = connection.execute("""
            DELETE FROM active_workouts WHERE user_id=? AND session_id=?
            AND COALESCE(json_extract(workout_json, '$.revision'), 0)=?
        """, (user_id, session_id, revision))
        if cursor.rowcount != 1:
            raise WorkoutConflict("This workout changed. Reload to see the saved progress.")


def get_active_workout(user_id, db_path=DATABASE_NAME):
    """Retrieve the active workout for one account."""
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ValueError("User ID must be a positive integer.")

    ensure_initialized(db_path)
    with closing(connect(db_path)) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute("""
            SELECT workout_json
            FROM active_workouts
            WHERE user_id = ?
        """, (user_id,)).fetchone()

    if row is None:
        return None
    try:
        return json.loads(row["workout_json"])
    except json.JSONDecodeError as error:
        raise sqlite3.DatabaseError("Stored active workout is invalid.") from error


def pause_active_workout(user_id, workout, revision, db_path):
    """Move validated progress atomically. Older clients must reload after resume."""
    session_id = workout["session_id"]
    updated = datetime.now(timezone.utc).isoformat()
    workout.update(revision=revision + 1, updated_at=updated)
    with closing(connect(db_path)) as connection, connection:
        deleted = connection.execute("""
            DELETE FROM active_workouts WHERE user_id=? AND session_id=?
            AND COALESCE(json_extract(workout_json, '$.revision'), 0)=?
        """, (user_id, session_id, revision))
        if deleted.rowcount != 1:
            raise WorkoutConflict("Workout progress changed. Reload before saving.")
        connection.execute("""
            INSERT INTO paused_workouts (user_id, session_id, workout_json, updated_at)
            VALUES (?, ?, ?, ?)
        """, (user_id, session_id, json.dumps(workout), updated))
    return workout


def get_paused_workouts(user_id, db_path=DATABASE_NAME):
    """Retrieve saved paused workouts for one account, newest first."""
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ValueError("User ID must be a positive integer.")

    ensure_initialized(db_path)
    with closing(connect(db_path)) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute("""
            SELECT workout_json
            FROM paused_workouts
            WHERE user_id = ?
            ORDER BY updated_at DESC
        """, (user_id,)).fetchall()

    try:
        return [json.loads(row["workout_json"]) for row in rows]
    except json.JSONDecodeError as error:
        raise sqlite3.DatabaseError("Stored paused workout is invalid.") from error


def delete_paused_workouts(user_id, session_ids, db_path=DATABASE_NAME):
    """Permanently delete paused workouts owned by one account."""
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ValueError("User ID must be a positive integer.")
    if not isinstance(session_ids, list) or not session_ids:
        raise ValueError("At least one workout must be selected.")
    if len(session_ids) > 100:
        raise ValueError("Too many workouts selected.")
    if any(not isinstance(session_id, str) or not session_id or len(session_id) > 128
           for session_id in session_ids):
        raise ValueError("Workout session ID is invalid.")

    ensure_initialized(db_path)
    unique_ids = list(dict.fromkeys(session_ids))
    placeholders = ",".join("?" for _ in unique_ids)
    with closing(connect(db_path)) as connection, connection:
        cursor = connection.execute(
            f"DELETE FROM paused_workouts WHERE user_id=? AND session_id IN ({placeholders})",
            (user_id, *unique_ids),
        )
        return cursor.rowcount


def resume_paused_workout(user_id, session_id, db_path=DATABASE_NAME):
    """Move a paused workout back into the account's active slot."""
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ValueError("User ID must be a positive integer.")
    if not isinstance(session_id, str) or not session_id or len(session_id) > 128:
        raise ValueError("Workout session ID is invalid.")

    ensure_initialized(db_path)
    with closing(connect(db_path)) as connection:
        connection.row_factory = sqlite3.Row
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            active = connection.execute("""
                SELECT 1
                FROM active_workouts
                WHERE user_id = ?
            """, (user_id,)).fetchone()
            if active is not None:
                raise ValueError(
                    "Save and clear your current workout before resuming another."
                )

            row = connection.execute("""
                SELECT workout_json
                FROM paused_workouts
                WHERE user_id = ? AND session_id = ?
            """, (user_id, session_id)).fetchone()
            if row is None:
                return None
            try:
                workout = json.loads(row["workout_json"])
            except json.JSONDecodeError as error:
                raise sqlite3.DatabaseError(
                    "Stored paused workout is invalid."
                ) from error

            connection.execute("""
                INSERT INTO active_workouts (
                    user_id, session_id, workout_json, updated_at
                )
                VALUES (?, ?, ?, ?)
            """, (
                user_id,
                session_id,
                row["workout_json"],
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ))
            connection.execute("""
                DELETE FROM paused_workouts
                WHERE user_id = ? AND session_id = ?
            """, (user_id, session_id))
    return workout


def create_user(
    username,
    password_hash,
    db_path=DATABASE_NAME,
    first_name="",
    last_name=""
):
    """Create an account and return its database ID."""

    ensure_initialized(db_path)

    with closing(connect(db_path)) as connection:
        with connection:
            return insert_user(connection, username, password_hash, first_name, last_name)


def insert_user(connection, username, password_hash, first_name, last_name):
    """Insert an account inside the caller's transaction."""
    return connection.execute("""
        INSERT INTO users (username, password_hash, created_at, first_name, last_name)
        VALUES (?, ?, ?, ?, ?) RETURNING id
    """, (username, password_hash, datetime.now(timezone.utc).isoformat(timespec="seconds"),
          first_name, last_name)).fetchone()[0]


def get_user_by_username(username, db_path=DATABASE_NAME):
    """Retrieve an account by username, including its password hash."""
    ensure_initialized(db_path)

    with closing(connect(db_path)) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute("""
            SELECT id, username, password_hash, first_name, last_name, photo_filename
            FROM users
            WHERE lower(username) = lower(?)
        """, (username,)).fetchone()

    return dict(row) if row is not None else None


def get_user_by_id(user_id, db_path=DATABASE_NAME):
    """Retrieve public account details by ID."""
    ensure_initialized(db_path)

    with closing(connect(db_path)) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute("""
            SELECT id, username, first_name, last_name, photo_filename
            FROM users
            WHERE id = ?
        """, (user_id,)).fetchone()

    return dict(row) if row is not None else None


def save_workout(session, db_path=DATABASE_NAME, user_id=None, expected_revision=None, new_badges=None):
    """Save a completed workout and its exercises to SQLite."""

    if not session.get("completed"):
        raise ValueError("Only completed workouts can be saved.")

    if not session.get("exercises") and not session.get("plan", {}).get("skipped_work"):
        raise ValueError("Workout must contain at least one exercise.")
    if user_id is not None and (
        not isinstance(user_id, int)
        or isinstance(user_id, bool)
        or user_id <= 0
    ):
        raise ValueError("User ID must be a positive integer.")

    # Validate exercise records before saving.
    for exercise in session["exercises"]:
        exercise_id = exercise.get("exercise_id")

        if (
            not isinstance(exercise_id, int)
            or isinstance(exercise_id, bool)
            or exercise_id <= 0
        ):
            raise ValueError("Every exercise must have a valid exercise ID.")

    ensure_initialized(db_path)

    with closing(connect(db_path)) as connection:
        with connection:


            if expected_revision is not None:
                cursor = connection.execute("""
                    DELETE FROM active_workouts WHERE user_id=? AND session_id=?
                    AND COALESCE(json_extract(workout_json, '$.revision'), 0)=?
                """, (user_id, session["session_id"], expected_revision))
                if cursor.rowcount != 1:
                    raise WorkoutConflict("Workout already saved or updated. Reload your workout.")
            insert_completed_workout(connection, session, user_id)

            if user_id is not None:
                connection.execute("""
                    DELETE FROM active_workouts
                    WHERE user_id = ? AND session_id = ?
                """, (user_id, session["session_id"]))
                _, earned = awards(connection, user_id)
                if new_badges is not None:
                    new_badges.extend(earned)

    return session["session_id"]


def insert_completed_workout(connection, session, user_id):
    """Write a completed workout and its exercise records in the caller's transaction."""
    connection.execute("""
        INSERT INTO workouts (
            session_id, date, goal, notes,
            completed, completed_at, user_id, plan_json, elapsed_seconds
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        session["session_id"],
        session["date"],
        session["goal"],
        session["notes"],
        int(session["completed"]),
        session.get("completed_at"),
        user_id, json.dumps(session["plan"]) if "plan" in session else None,
        session.get("elapsed_seconds")
    ))

    for exercise in session["exercises"]:
        connection.execute("""
            INSERT INTO workout_exercises (
                session_id, exercise_id, name,
                sets_completed, reps_completed,
                duration_minutes, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            session["session_id"],
            exercise["exercise_id"],
            exercise["name"],
            exercise["sets_completed"],
            exercise["reps_completed"],
            exercise["duration_minutes"],
            exercise["notes"]
        ))


def get_workout_history(db_path=DATABASE_NAME, user_id=None):
    """Retrieve all saved workouts with progress summaries."""

    ensure_initialized(db_path)

    with closing(connect(db_path)) as connection:
        with connection:
            connection.row_factory = sqlite3.Row

            query = """
                SELECT
                    w.session_id,
                    w.date,
                    w.goal,
                    w.completed,
                    w.elapsed_seconds,
                    COUNT(e.id) AS total_exercises,
                    COALESCE(SUM(e.sets_completed), 0) AS total_sets,
                    COALESCE(SUM(e.duration_minutes), 0)
                        AS total_duration
                FROM workouts w
                LEFT JOIN workout_exercises e
                    ON w.session_id = e.session_id
            """
            parameters = ()
            if user_id is not None:
                query += " WHERE w.user_id = ?"
                parameters = (user_id,)
            query += " GROUP BY w.session_id ORDER BY w.date DESC"
            rows = connection.execute(query, parameters).fetchall()

    history = [dict(row) for row in rows]
    for row in history:
        session_id = row["session_id"]
        if isinstance(session_id, str) and session_id.startswith(DEMO_SAMPLE_PREFIX):
            row["is_demo_sample"] = True
    return history


def delete_workouts(user_id, session_ids, db_path=DATABASE_NAME):
    """Permanently delete completed workout history owned by one account."""
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ValueError("User ID must be a positive integer.")
    if not isinstance(session_ids, list) or not session_ids:
        raise ValueError("At least one workout must be selected.")
    if len(session_ids) > 100:
        raise ValueError("Too many workouts selected.")
    if any(not isinstance(session_id, str) or not session_id or len(session_id) > 128
           for session_id in session_ids):
        raise ValueError("Workout session ID is invalid.")

    ensure_initialized(db_path)
    unique_ids = list(dict.fromkeys(session_ids))
    placeholders = ",".join("?" for _ in unique_ids)
    with closing(connect(db_path)) as connection, connection:
        cursor = connection.execute(
            f"DELETE FROM workouts WHERE user_id=? AND session_id IN ({placeholders})",
            (user_id, *unique_ids),
        )
        return cursor.rowcount


def get_workout_by_id(session_id, db_path=DATABASE_NAME, user_id=None):
    """Retrieve one workout and all its recorded exercises."""

    ensure_initialized(db_path)

    with closing(connect(db_path)) as connection:
        with connection:
            connection.row_factory = sqlite3.Row

            query = """
                SELECT session_id, date, goal, notes, completed, completed_at,
                       user_id, plan_json, elapsed_seconds
                FROM workouts
                WHERE session_id = ?
            """
            parameters = (session_id,)
            if user_id is not None:
                query += " AND user_id = ?"
                parameters = (session_id, user_id)
            workout = connection.execute(query, parameters).fetchone()

            if workout is None:
                return None

            exercises = connection.execute("""
                SELECT
                    exercise_id,
                    name,
                    sets_completed,
                    reps_completed,
                    duration_minutes,
                    notes
                FROM workout_exercises
                WHERE session_id = ?
                ORDER BY id
            """, (session_id,)).fetchall()

    result = dict(workout)
    snapshot = result.pop("plan_json", None)
    if snapshot:
        result["plan"] = json.loads(snapshot)
    result["completed"] = bool(result["completed"])
    result["exercises"] = [dict(row) for row in exercises]

    return result




def get_workout_stats(period="week", db_path=DATABASE_NAME, user_id=None, analytics=False, zone=None):
    """Return completed totals and activity buckets for both workout states."""
    if analytics:
        if user_id is None:
            raise ValueError("An account is required.")
        with closing(connect(db_path)) as connection, connection:
            # The first read can backfill achievements for existing accounts.
            connection.execute("BEGIN IMMEDIATE")
            return dashboard(connection, user_id, period, zone=zone)
    if period not in ("week", "month"):
        raise ValueError("Period must be 'week' or 'month'.")

    today = date.today()

    if period == "week":
        start_date = today - timedelta(days=today.weekday())
        end_date = start_date + timedelta(days=7)
    else:
        start_date = date(today.year, 1, 1)
        end_date = today + timedelta(days=1)

    ensure_initialized(db_path)

    with closing(connect(db_path)) as connection:
        connection.row_factory = sqlite3.Row
        # Keep the totals and chart on the same snapshot during a workout save.
        connection.execute("BEGIN")

        user_filter = ""
        parameters = [start_date.isoformat(), end_date.isoformat()]

        if user_id is not None:
            user_filter = " AND w.user_id = ?"
            parameters.append(user_id)

        totals = connection.execute("""
            SELECT
                COUNT(DISTINCT w.session_id) AS total_sessions,
                COUNT(DISTINCT date(w.date)) AS workout_days,
                COALESCE(SUM(e.duration_minutes), 0) AS total_duration,
                COALESCE(SUM(e.sets_completed), 0) AS total_sets
            FROM workouts w
            LEFT JOIN workout_exercises e
                ON w.session_id = e.session_id
            WHERE w.completed = 1
              AND date(w.date) >= date(?)
              AND date(w.date) < date(?)
        """ + user_filter, parameters).fetchone()

        activity_date = "w.workout_day" if period == "week" else "strftime('%Y-%m-01', w.workout_day)"
        activity = connection.execute(f"""
            SELECT
                {activity_date} AS workout_date,
                SUM(w.completed) AS sessions,
                SUM(1 - w.completed) AS unfinished_sessions
            FROM (
                SELECT user_id, date(date) AS workout_day, 1 AS completed
                FROM workouts WHERE completed = 1
                UNION ALL
                SELECT user_id, COALESCE(date(json_extract(workout_json, '$.started_at')), date(updated_at)), 0
                FROM active_workouts
                UNION ALL
                SELECT user_id, COALESCE(date(json_extract(workout_json, '$.started_at')), date(updated_at)), 0
                FROM paused_workouts
            ) w
            WHERE w.workout_day >= ?
              AND w.workout_day < ?
        """ + user_filter + f"""
            GROUP BY {activity_date}
            ORDER BY {activity_date}
        """, parameters).fetchall()

    counts_by_date = {row["workout_date"]: row for row in activity}
    if period == "week":
        activity_dates = [
            start_date + timedelta(days=offset)
            for offset in range(7)
        ]
    else:
        activity_dates = [
            date(today.year, month, 1)
            for month in range(1, 13)
        ]

    buckets = []
    for activity_date in activity_dates:
        day = activity_date.isoformat()
        counts = counts_by_date.get(day)
        buckets.append({
            "date": day,
            "sessions": counts["sessions"] if counts else 0,
            "unfinished_sessions": counts["unfinished_sessions"] if counts else 0,
        })

    return {
        "period": period,
        "start_date": start_date.isoformat(),
        "end_date": (end_date - timedelta(days=1)).isoformat(),
        "unfinished_sessions": sum(bucket["unfinished_sessions"] for bucket in buckets),
        "total_sessions": totals["total_sessions"],
        "workout_days": totals["workout_days"],
        "total_duration": round(totals["total_duration"], 2),
        "total_sets": totals["total_sets"],
        "activity": buckets,
    }

"""Explicitly provision or refresh the dedicated LockIn judge account."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta
from getpass import GetPassWarning, getpass
import os
from pathlib import Path
import sqlite3
import sys
import warnings

from werkzeug.security import check_password_hash, generate_password_hash

from app import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH, schedule_new_workout
from database import connect, is_postgres
from exercise_media import get_exercise_media
from exercises import exercises
from workout_storage import DATABASE_NAME, DEMO_SAMPLE_PREFIX, insert_completed_workout, insert_user


USERNAME = "lockin_judge_demo"
OWNER_KEY = "judge_demo_owner"
CATALOG = {exercise["id"]: exercise for exercise in exercises}
# Days ago, goal, and (exercise ID, planned sets, completed sets).
SAMPLES = (
    (13, "upper_body_strength", ((4, 2, 2), (17, 2, 2))),
    (8, "lower_body_strength", ((11, 2, 2), (17, 2, 2))),
    (5, "upper_body_strength", ((4, 3, 3), (17, 2, 2))),
    (3, "lower_body_strength", ((11, 3, 3), (17, 2, 2))),
    (2, "first_pushup", ((4, 3, 2), (17, 2, 2))),
    (1, "lower_body_strength", ((11, 3, 3), (17, 2, 2))),
    (0, "upper_body_strength", ((4, 3, 3), (17, 2, 2))),
)


def sample_workouts(now):
    for slot, (days_ago, goal, prescription) in enumerate(SAMPLES, 1):
        session_id = f"{DEMO_SAMPLE_PREFIX}{slot:02}"
        stamp = (now - timedelta(days=days_ago)).replace(hour=9, minute=0, second=0, microsecond=0)
        notes = "Demo sample workout for judges. All activity shown here is fictional."
        plan_exercises = []
        records = []
        counts = {}
        for exercise_id, planned, completed in prescription:
            exercise = {**CATALOG[exercise_id], "sets": planned}
            media = get_exercise_media(exercise_id)
            if media:
                exercise.update(media_url="/static/" + media["media_path"], media_type=media["media_type"])
            plan_exercises.append(exercise)
            counts[exercise_id] = completed
            records.append(dict(exercise_id=exercise_id, name=exercise["name"], sets_completed=completed,
                                reps_completed=exercise.get("reps"), notes=notes))
        plan = schedule_new_workout(dict(
            version=1, goal=goal, level="beginner", duration=15, equipment=[],
            structure_mode="block", continue_mode="manual", exercises=plan_exercises,
            completed_set_keys=[], session_id=session_id, notes=notes,
        ))
        completed = [step for step in plan["sequence"]
                     if step["set_number"] <= counts[step["exercise_id"]]]
        plan["completed_set_keys"] = [step["key"] for step in completed]
        plan["set_seconds"] = {step["key"]: step["work_seconds"] for step in completed}
        plan["skipped_work"] = {step["key"]: step["seconds"] for step in plan["sequence"]
                                if step["key"] not in plan["set_seconds"]}
        for row in records:
            row["duration_minutes"] = sum(step["seconds"] for step in completed
                                          if step["exercise_id"] == row["exercise_id"]) / 60
        elapsed = sum(step["seconds"] for step in completed)
        yield dict(session_id=session_id, date=stamp.isoformat(), goal=goal, notes=notes,
                   completed=True, completed_at=(stamp + timedelta(seconds=elapsed)).isoformat(),
                   plan=plan, exercises=records, elapsed_seconds=elapsed)


def manage_demo(target, *, password=None, restore=False, now=None):
    if restore == (password is not None):
        raise ValueError("Choose setup with a password or restore-samples.")
    if password is not None and not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise ValueError(f"Use a password of {PASSWORD_MIN_LENGTH} to {PASSWORD_MAX_LENGTH} characters.")

    with closing(connect(target)) as db, db:
        # Same transaction primitive as the existing SQLite/PostgreSQL storage.
        db.execute("BEGIN IMMEDIATE")
        marker = db.execute("SELECT value FROM app_settings WHERE name=?", (OWNER_KEY,)).fetchone()
        account = db.execute("SELECT id, password_hash FROM users WHERE lower(username)=?",
                             (USERNAME,)).fetchone()
        if marker is None:
            if account is not None:
                raise ValueError(f"{USERNAME} already exists without the demo ownership marker. No changes made.")
            if restore:
                raise ValueError("Run setup before restoring demo samples.")
            user_id = insert_user(db, USERNAME, generate_password_hash(password), "Judge", "Demo")
            db.execute("INSERT INTO app_settings (name, value) VALUES (?, ?)", (OWNER_KEY, str(user_id)))
        elif account is None or marker[0] != str(account[0]):
            raise ValueError("Demo ownership does not match the dedicated account. No changes made.")
        else:
            user_id, old_hash = account
            if not restore:
                if not check_password_hash(old_hash, password):
                    db.execute("UPDATE users SET password_hash=? WHERE id=?",
                               (generate_password_hash(password), user_id))
                return 0

        samples = list(sample_workouts(now or datetime.now()))
        if restore:
            for sample in samples:
                db.execute("DELETE FROM workouts WHERE user_id=? AND session_id=?",
                           (user_id, sample["session_id"]))
        for sample in samples:
            insert_completed_workout(db, sample, user_id)
        return len(samples)


def cli_target(backend):
    url = os.getenv("DATABASE_URL")
    target = url or os.getenv("LOCKIN_DATABASE") or DATABASE_NAME
    if backend == "postgres":
        if not is_postgres(url):
            raise ValueError("PostgreSQL setup requires the app's existing PostgreSQL DATABASE_URL.")
    else:
        if url or os.getenv("RENDER") or is_postgres(target):
            raise ValueError("For local SQLite, unset DATABASE_URL and RENDER and select the SQLite file.")
        if not Path(target).is_file():
            raise ValueError("Start LockIn with the selected SQLite database once before running setup.")
    return target


def prompt_password():
    if not sys.stdin.isatty():
        raise ValueError("Run setup from an interactive terminal for hidden password entry.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        try:
            password = getpass("Demo password: ")
            confirmation = getpass("Confirm demo password: ")
        except GetPassWarning:
            raise ValueError("This terminal cannot hide password input.") from None
    if password != confirmation:
        raise ValueError("Passwords do not match.")
    return password


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("setup", "restore-samples"))
    parser.add_argument("--backend", required=True, choices=("sqlite", "postgres"))
    args = parser.parse_args()
    try:
        target = cli_target(args.backend)
        restore = args.action == "restore-samples"
        total = manage_demo(target, password=None if restore else prompt_password(), restore=restore)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    except sqlite3.Error:
        parser.exit(1, "Demo setup failed. Check the selected database, schema and database access. "
                    "Any unfinished operation was rolled back.\n")
    except (EOFError, KeyboardInterrupt):
        parser.exit(1, "Demo setup cancelled.\n")
    if total:
        print(f"{USERNAME}: {total} labeled sample workouts {'restored' if restore else 'created'}.")
    else:
        print(f"{USERNAME}: sign-in ready. Existing workouts preserved.")


if __name__ == "__main__":
    main()

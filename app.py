"""Flask application for the LockIn workout planner."""

import os
import json
import secrets
import sqlite3
from database import connect, is_postgres
from copy import deepcopy
from contextlib import closing
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from workout_analytics import checkpoint_activity
from functools import wraps
from pathlib import Path

from music_library import (
    generate_playlist,
    get_music_library,
)

from flask import (
    Flask,
    current_app,
    jsonify,
    request,
    send_from_directory,
    session,
)
from werkzeug.security import check_password_hash, generate_password_hash

from exercise_media import LICENSED_GIFS, get_exercise_media
from exercises import all_exercises, exercises
from recommendation import (
    VALID_LEVELS,
    get_available_equipment, EQUIPMENT_LABELS, normalize_equipment, normalize_preferences,
    equipment_availability, swap_plan, NoSwapAlternative, StaleSwapTarget,
    get_available_goals,
    build_sequence, GET_READY_SECONDS,
    calculate_workout_duration,
    recommend_workout,
)
from workout_feedback import no_workout_feedback, plan_feedback, request_feedback, saved_plan_feedback
from workout_log import add_exercise, complete_workout, start_workout
from workout_storage import (
    DATABASE_NAME,
    WorkoutConflict, local_signing_key, recent_counts,
    get_workout_preview, save_workout_preview,
    create_user,
    discard_active_workout,
    get_user_by_id,
    get_user_by_username,
    get_active_workout,
    get_paused_workouts,
    get_workout_by_id,
    get_workout_history,
    get_workout_stats,
    delete_paused_workouts,
    delete_workouts,
    initialize_database,
    pause_active_workout,
    resume_paused_workout,
    save_active_workout,
    save_workout,
)


PROJECT_DIR = Path(__file__).resolve().parent
STATIC_DIR = PROJECT_DIR / "static"
USERNAME_MIN_LENGTH = 3
USERNAME_MAX_LENGTH = 32
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


def get_exercise_keywords(exercise):
    """Collect concise focus terms from an exercise's existing metadata."""
    keywords = []
    candidates = exercise.get("keywords") or [
        *exercise["goals"],
        *exercise["body_area"],
        exercise["type"],
    ]
    for keyword in candidates:
        if keyword not in keywords:
            keywords.append(keyword)
    return keywords


def build_recommendation(data, random_seed=None, history=None, base_plan=None, previous=None):
    """Validate form selections and return recommended exercises for the UI."""
    goal, level, equipment, duration = normalize_preferences(data)
    recommendations = deepcopy(base_plan) if base_plan is not None else recommend_workout(
        goal, level, equipment, duration, random_seed=random_seed, history=history,
    )
    swaps = data.get("swaps", [])
    if not isinstance(swaps, list) or len(swaps) > 30:
        raise ValueError("Generate a new preview to continue swapping.")
    for exercise_id in swaps:
        recommendations = swap_plan(
            recommendations, exercise_id, goal, level, equipment, duration, history, previous,
        )
    result = []

    for exercise in recommendations:
        media = get_exercise_media(exercise["id"])
        media_url = None
        media_type = None
        if media and (STATIC_DIR / media["media_path"]).is_file():
            media_url = "/static/" + media["media_path"].replace("\\", "/")
            media_type = media["media_type"]

        result.append({
            "phase": exercise["phase"],
            "id": exercise["id"],
            "name": exercise["name"],
            "goals": exercise["goals"],
            "body_area": exercise["body_area"],
            "keywords": get_exercise_keywords(exercise),
            "level": exercise["level"],
            "sets": exercise["sets"],
            "reps": exercise.get("reps"),
            "hold_seconds": exercise.get("hold_seconds"),
            "work_seconds": exercise.get("work_seconds"),
            "rest_seconds": exercise.get("rest_seconds"),
            "type": exercise.get("type"),
            "duration": exercise["duration"],
            "instructions": exercise["instructions"],
            "equipment": exercise["equipment"],
            "media_url": media_url,
            "media_type": media_type,
        })

    return result


def save_completed_workout(
    data,
    db_path=DATABASE_NAME,
    user_id=None,
    session_id=None,
):
    """Save completed exercise sets as a workout for one account."""
    goal = data.get("goal")
    if not isinstance(goal, str) or goal not in get_available_goals():
        raise ValueError("Choose a valid fitness goal.")

    notes = data.get("notes", "")
    if not isinstance(notes, str):
        raise ValueError("Workout notes must be text.")

    exercise_by_id = {exercise["id"]: exercise for exercise in exercises}
    if "completed_sets" in data:
        completed_sets = data["completed_sets"]
        if not isinstance(completed_sets, list) or not completed_sets:
            raise ValueError("Mark at least one set as complete before saving.")

        completed_records = []
        for record in completed_sets:
            if not isinstance(record, dict):
                raise ValueError("The completed sets contain an invalid exercise.")
            exercise_id = record.get("exercise_id")
            sets_completed = record.get("sets_completed")
            if (
                not isinstance(exercise_id, int)
                or isinstance(exercise_id, bool)
                or exercise_id not in exercise_by_id
                or not isinstance(sets_completed, int)
                or isinstance(sets_completed, bool)
                or sets_completed < 1
                or sets_completed > exercise_by_id[exercise_id]["sets"]
            ):
                raise ValueError("The completed sets contain an invalid exercise or set count.")
            completed_records.append((exercise_id, sets_completed))
        if len({exercise_id for exercise_id, _ in completed_records}) != len(completed_records):
            raise ValueError("An exercise can only be recorded once per workout.")
    else:
        completed_ids = data.get("completed_exercises")
        if not isinstance(completed_ids, list) or not completed_ids:
            raise ValueError("Mark at least one exercise as complete before saving.")
        if any(
            not isinstance(exercise_id, int)
            or isinstance(exercise_id, bool)
            or exercise_id not in exercise_by_id
            for exercise_id in completed_ids
        ):
            raise ValueError("The completed exercises contain an invalid exercise.")
        if len(set(completed_ids)) != len(completed_ids):
            raise ValueError("An exercise can only be recorded once per workout.")
        completed_records = [
            (exercise_id, exercise_by_id[exercise_id]["sets"])
            for exercise_id in completed_ids
        ]

    session_data = start_workout(goal=goal, notes=notes)
    if session_id is not None:
        if not isinstance(session_id, str) or not session_id or len(session_id) > 128:
            raise ValueError("Workout session ID is invalid.")
        session_data["session_id"] = session_id
    for exercise_id, sets_completed in completed_records:
        exercise = exercise_by_id[exercise_id]
        add_exercise(
            session_data,
            exercise,
            sets_completed=sets_completed,
            reps_completed=exercise.get("reps"),
            duration_minutes=exercise["duration"],
        )

    complete_workout(session_data)
    return save_workout(session_data, db_path, user_id=user_id)


def plan_limitation(workout, level):
    main = [e for e in workout if e["phase"] == "main"]
    if main and all(e["level"] != level for e in main):
        return "The available time and equipment fit easier main movements."
    if len(main) == 1:
        return "One main movement fits this selection."
    if main and len({e["body_area"][0] for e in main}) == 1:
        return "The selected movements share a primary body area."
    return ""


def prepare_workout(workout):
    # Legacy clients played old active workouts in blocks even if labeled stagger.
    if "sequence" not in workout:
        workout["structure_mode"] = "block"
        workout["sequence"] = build_sequence(workout["exercises"], "block")
    if workout.get("timing_version") not in (2, 3):
        # Existing sessions retain IDs, prescriptions, ordering and completion keys.
        workout["sequence"] = build_sequence(workout["exercises"], workout["structure_mode"], optimize=False)
        workout["timing_version"] = 2
    completed = set(workout["completed_set_keys"]) | workout.get("skipped_work", {}).keys()
    pending = [step for step in workout["sequence"] if step["key"] not in completed]
    workout["remaining_sets"] = len(pending)
    workout["status"] = "active" if pending else "ready_to_finish"
    workout.setdefault("current_key", (pending or workout["sequence"])[0]["key"])
    workout.setdefault("revision", 0)
    workout["estimated_seconds"] = sum(step["seconds"] for step in workout["sequence"]) + sum(
        event.get("added_seconds", 0) - event.get("skipped_seconds", 0)
        for event in workout.get("rest_events", {}).values())
    workout["estimated_seconds"] += (workout.get("opening_ready_seconds", 0)
                                     + sum(workout.get("added_rest", {}).values())
                                     - sum(workout.get("skipped_work", {}).values()))
    return workout


def schedule_new_workout(workout):
    workout["sequence"] = build_sequence(workout["exercises"], workout["structure_mode"])
    workout["timing_version"] = 3
    ready = GET_READY_SECONDS if workout.get("continue_mode") == "auto" else 0
    workout["opening_ready_seconds"] = ready
    if ready:
        workout["clock"] = dict(phase="Get Ready", remaining=ready, total=ready, ready=0)
    return prepare_workout(workout)


def build_active_workout(data, db_path=DATABASE_NAME, user_id=None, history=None, base_plan=None, preview=None):
    """Create and persist a server-owned active workout."""
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ValueError("User ID must be a positive integer.")

    recommendation_seed = data.get("recommendation_seed")
    if recommendation_seed is None:
        recommendation_seed = secrets.randbits(53)
    if (
        not isinstance(recommendation_seed, int)
        or isinstance(recommendation_seed, bool)
        or not 0 <= recommendation_seed < 2**64
    ):
        raise ValueError("Workout recommendation seed is invalid.")
    if history is None:
        history = recent_counts(user_id, db_path)
    if base_plan is not None:
        preview_data = {**data, "swaps": []}
        exercises_for_workout = build_recommendation(
            preview_data,
            recommendation_seed,
            history,
            base_plan=base_plan,
        )
    else:
        exercises_for_workout = build_recommendation(data, recommendation_seed, history)
    if not exercises_for_workout:
        return None

    if data.get("continue_mode", "manual") not in ("manual", "auto"):
        raise ValueError("Choose a transition preference.")
    structure_mode = data.get("structure_mode", "stagger")
    if structure_mode not in ("block", "stagger"):
        raise ValueError("Choose block or stagger workout structure.")

    note = data.get("goal_note", "")
    if not isinstance(note, str) or len(note) > 160:
        raise ValueError("Use up to 160 characters for your goal description.")
    active_workout = {
        "continue_mode": data.get("continue_mode", "manual"),
        "version": 1,
        "session_id": secrets.token_urlsafe(24),
        "goal": data["goal"],
        "level": data["level"],
        "duration": data["duration"],
        "equipment": normalize_equipment(data["equipment"]),
        "exercises": exercises_for_workout,
        "structure_mode": structure_mode,
        "completed_set_keys": [],
        "saved": False,
        "notes": note.strip(),
    }
    schedule_new_workout(active_workout)
    save_active_workout(user_id, active_workout, db_path, preview=preview)
    return active_workout


def build_redo_workout(session_id, db_path=DATABASE_NAME, user_id=None):
    """Create a fresh active workout from a previously completed workout."""

    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ValueError("User ID must be a positive integer.")

    # Do not overwrite an unfinished workout.
    existing_active = get_active_workout(user_id, db_path)
    if existing_active is not None:
        raise ValueError(
            "You already have an unfinished workout. Finish or discard it before redoing another workout."
        )

    # Retrieve the original completed workout.
    original = get_workout_by_id(
        session_id,
        db_path,
        user_id=user_id,
    )

    if original is None or not original["completed"]:
        raise ValueError("Completed workout not found.")

    if original.get("plan"):
        previous = original["plan"]
        workout = {**previous, "completed_set_keys": [], "notes": "", "session_id": secrets.token_urlsafe(24)}
        for key in ("started_at", "updated_at", "revision"):
            workout.pop(key, None)
        workout.pop("feedback", None)
        workout.pop("timed_set_keys", None)
        workout.pop("set_seconds", None)
        for key in ("activity_days", "set_dates", "finished_at"):
            workout.pop(key, None)
        for key in ("rest_events", "skipped_work", "added_rest"):
            workout.pop(key, None)
        workout.pop("clock", None)
        workout.pop("current_key", None)
        schedule_new_workout(workout)
        save_active_workout(user_id, workout, db_path)
        return workout

    exercise_by_id = {
        exercise["id"]: exercise
        for exercise in all_exercises
    }

    rebuilt_exercises = []

    for record in original["exercises"]:
        exercise = exercise_by_id.get(record["exercise_id"])

        if exercise is None:
            raise ValueError(
                f"Exercise ID {record['exercise_id']} is no longer available."
            )

        media = get_exercise_media(exercise["id"])
        media_url = None
        media_type = None

        if media and (STATIC_DIR / media["media_path"]).is_file():
            media_url = "/static/" + media["media_path"].replace("\\", "/")
            media_type = media["media_type"]

        rebuilt_exercises.append({
            "id": exercise["id"],
            "name": exercise["name"],
            "keywords": get_exercise_keywords(exercise),
            "level": exercise["level"],
            "sets": record["sets_completed"],
            "reps": exercise.get("reps"),
            "hold_seconds": exercise.get("hold_seconds"),
            "work_seconds": exercise.get("work_seconds"),
            "rest_seconds": exercise.get("rest_seconds"),
            "type": exercise.get("type"),
            "duration": exercise["duration"],
            "instructions": exercise["instructions"],
            "equipment": exercise["equipment"],
            "media_url": media_url,
            "media_type": media_type,
        })

    if not rebuilt_exercises:
        raise ValueError("This workout has no exercises to redo.")

    active_workout = {
        "version": 1,
        "session_id": secrets.token_urlsafe(24),
        "goal": original["goal"],
        "level": rebuilt_exercises[0]["level"],
        "duration": min(
            180,
            max(
                15,
                ((sum(exercise["duration"] for exercise in rebuilt_exercises) + 14) // 15) * 15
        )
),
        "equipment": list(dict.fromkeys(
            item
            for exercise in rebuilt_exercises
            for item in exercise["equipment"]
        )),
        "exercises": rebuilt_exercises,
        "structure_mode": "block",
        "completed_set_keys": [],
        "saved": False,
        "notes": "",
    }

    schedule_new_workout(active_workout)
    save_active_workout(user_id, active_workout, db_path)

    return active_workout

def valid_clock(clock):
    return (isinstance(clock, dict)
            and all(type(clock.get(k)) is int and 0 <= clock[k] <= 86400
                    for k in ("remaining", "total", "ready"))
            and clock["remaining"] <= clock["total"] and clock["ready"] in (0, 5))


def next_work_clock(step):
    seconds = step["work_seconds"]
    return dict(phase="Workout", remaining=seconds, total=seconds, ready=0)


def apply_work_action(active, updated, data, action):
    """Update an interrupted or skipped work interval at its saved revision."""
    key = active["current_key"]
    sequence = active["sequence"]
    index = next(i for i, step in enumerate(sequence) if step["key"] == key)
    step = sequence[index]
    clock, previous = data.get("clock"), active.get("clock")
    if (data.get("current_key") != key or not clock
            or updated["structure_mode"] != active["structure_mode"]
            or set(updated["completed_set_keys"]) != set(active["completed_set_keys"])
            or key in updated["completed_set_keys"] or key in active.get("skipped_work", {})):
        raise ValueError("The current set has changed. Reload the workout and try again.")
    added = dict(active.get("added_rest", {}))
    if action == "extend_added":
        if (not previous or not previous.get("resume") or clock.get("resume") != previous["resume"]
                or clock["total"] != previous["total"] or clock["remaining"] > previous["remaining"]
                or clock["total"] > 86385):
            raise ValueError("Added rest has changed. Reload the workout and try again.")
        updated["clock"] = {**clock, "remaining": clock["remaining"] + 15, "total": clock["total"] + 15}
        added[key] = added.get(key, 0) + 15
        updated["added_rest"] = added
        return
    if action == "skip_added":
        if (not previous or not previous.get("resume") or clock["phase"] != "Rest"
                or clock.get("resume") != previous["resume"]
                or clock["total"] != previous["total"]
                or clock["remaining"] > previous["remaining"]
                or clock["ready"] != 0
                or clock["remaining"] > added.get(key, 0)):
            raise ValueError("Added recovery has changed. Reload the workout and try again.")
        if clock["remaining"]:
            added[key] -= clock["remaining"]
        if added.get(key) == 0:
            added.pop(key)
        updated["added_rest"] = added
        updated["clock"] = clock["resume"]
        return
    if (clock["phase"] != "Workout" or (previous and previous["phase"] != "Workout")
            or clock["total"] != step["work_seconds"]
            or (previous and clock["remaining"] > previous["remaining"])):
        raise ValueError("Finish the current rest or transition first.")
    if action == "add":
        updated["clock"] = dict(phase="Rest", remaining=15, total=15, ready=0, resume=clock)
        added[key] = added.get(key, 0) + 15
        updated["added_rest"] = added
        return
    skipped = {**active.get("skipped_work", {}), key: clock["remaining"]}
    updated["skipped_work"] = skipped
    settled = set(updated["completed_set_keys"]) | skipped.keys()
    candidates = sequence[index+1:] + sequence[:index]
    following = next((item for item in candidates if item["key"] not in settled), None)
    if following is None:
        updated["clock"] = next_work_clock(step)
        return
    data["current_key"] = following["key"]
    if step["recovery_seconds"]:
        seconds = step["recovery_seconds"]
        updated["clock"] = dict(phase="Rest", remaining=seconds, total=seconds,
                                ready=step["transition_seconds"], after=key)
    elif step["transition_seconds"]:
        seconds = step["transition_seconds"]
        updated["clock"] = dict(phase="Get Ready", remaining=seconds, total=seconds, ready=0, after=key)
    else:
        updated["clock"] = next_work_clock(following)


def browser_zone():
    name = request.headers.get("X-Workout-Zone")
    if name:
        try:
            return ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            pass
    offset = request.headers.get("X-Workout-Offset", type=int)
    if offset is not None and -720 <= offset <= 840:
        return timezone(timedelta(minutes=offset))
    return datetime.now().astimezone().tzinfo


def update_active_workout_progress(active_workout, data, now=None):
    """Validate and apply progress updates to a user's active workout."""
    if data.get("session_id") != active_workout["session_id"]:
        raise WorkoutConflict("This active workout has changed. Reload the page and try again.")

    prepare_workout(active_workout)
    if type(data.get("revision")) is not int or data["revision"] != active_workout["revision"]:
        raise WorkoutConflict("Workout progress changed. Reload to get the latest progress.")

    structure_mode = data.get("structure_mode")
    if structure_mode not in ("block", "stagger"):
        raise ValueError("Choose a valid workout structure.")

    notes = data.get("notes", "")
    if not isinstance(notes, str):
        raise ValueError("Workout notes must be text.")

    completed_set_keys = data.get("completed_set_keys")
    if not isinstance(completed_set_keys, list):
        raise ValueError("Completed sets must be a list.")
    valid_set_keys = {
        f"{exercise['id']}:{set_number}"
        for exercise in active_workout["exercises"]
        for set_number in range(1, exercise["sets"] + 1)
    }
    if (
        any(not isinstance(key, str) or key not in valid_set_keys for key in completed_set_keys)
        or len(set(completed_set_keys)) != len(completed_set_keys)
        or set(completed_set_keys) & active_workout.get("skipped_work", {}).keys()
    ):
        raise ValueError("The completed sets don't match this workout.")

    updated_workout = dict(active_workout)
    if structure_mode != active_workout["structure_mode"]:
        updated_workout["sequence"] = build_sequence(active_workout["exercises"], structure_mode)
    updated_workout["structure_mode"] = structure_mode
    updated_workout["completed_set_keys"] = completed_set_keys
    durations = {k: v for k, v in active_workout.get("set_seconds", {}).items() if k in completed_set_keys}
    if "finished_interval" in data:
        interval = data["finished_interval"]
        if not isinstance(interval, dict):
            raise ValueError("Invalid work interval.")
        key = interval.get("key")
        remaining = interval.get("remaining")
        step = next((s for s in updated_workout["sequence"] if s["key"] == key), None)
        if (not step or key not in completed_set_keys or key in active_workout["completed_set_keys"]
                or type(remaining) is not int or not 0 <= remaining <= step["work_seconds"]):
            raise ValueError("Invalid work interval.")
        durations[key] = step["work_seconds"] - remaining
    updated_workout["set_seconds"] = durations
    eligible = {f"{exercise['id']}:{number}" for exercise in active_workout["exercises"]
                if exercise.get("reps") is None or active_workout.get("continue_mode") == "auto"
                for number in range(1, exercise["sets"] + 1)}
    eligible.update(active_workout.get("timed_set_keys", []))
    timed = data.get("timed_set_keys", [key for key in active_workout.get("timed_set_keys", [])
                                      if key in completed_set_keys])
    if (not isinstance(timed, list) or any(not isinstance(key, str) for key in timed)
            or len(set(timed)) != len(timed) or not set(timed) <= eligible.intersection(completed_set_keys)):
        raise ValueError("Timed intervals must belong to eligible finished sets.")
    updated_workout["timed_set_keys"] = timed
    if "continue_mode" in data:
        if data["continue_mode"] not in ("auto", "manual"):
            raise ValueError("Invalid transition preference.")
        updated_workout["continue_mode"] = data["continue_mode"]
    if "clock" in data:
        clock = data["clock"]
        if clock is not None and (not isinstance(clock, dict) or clock.get("phase") not in ("Workout", "Rest", "Get Ready")
                or not valid_clock(clock)
                or ("resume" in clock and (clock["phase"] != "Rest" or "after" in clock
                    or not valid_clock(clock["resume"]) or clock["resume"].get("phase") != "Workout"
                    or clock["resume"] != (active_workout.get("clock") or {}).get("resume")))
                or ("after" in clock and (clock["phase"] not in ("Rest", "Get Ready") or clock["after"] not in valid_set_keys))):
            raise ValueError("Invalid timer checkpoint.")
        updated_workout["clock"] = clock
    action = data.get("rest_action")
    if action in ("add", "extend_added", "skip_added", "skip_work"):
        # Copy before changing the selected key for a server-scheduled skip.
        data = dict(data)
        apply_work_action(active_workout, updated_workout, data, action)
    elif action is not None:
        if action not in ("skip", "extend"):
            raise ValueError("Invalid rest action.")
        old_clock, clock = active_workout.get("clock"), data.get("clock")
        sequence = active_workout["sequence"]
        index = next((i for i, step in enumerate(sequence) if step["key"] == active_workout.get("current_key")), -1)
        if (index < 0 or not old_clock or not clock or (index == 0 and not old_clock.get("after")) or old_clock.get("phase") != "Rest"
                or clock.get("phase") != "Rest" or clock["total"] != old_clock["total"]
                or clock["ready"] != old_clock["ready"] or clock["remaining"] > old_clock["remaining"]
                or clock.get("after") != old_clock.get("after")
                or data.get("current_key") != active_workout.get("current_key")
                or structure_mode != active_workout["structure_mode"]
                or set(completed_set_keys) != set(active_workout["completed_set_keys"])):
            raise ValueError("Rest has changed; reload the workout and try again.")
        prior = next((step for step in sequence if step["key"] == old_clock.get("after")), sequence[index - 1])
        if (prior["key"] not in completed_set_keys and prior["key"] not in active_workout.get("skipped_work", {})) or not prior.get("recovery_seconds"):
            raise ValueError("There is no scheduled rest to adjust.")
        events = {key: dict(value) for key, value in active_workout.get("rest_events", {}).items()}
        event = events.setdefault(prior["key"], {"added_seconds": 0, "skipped_seconds": 0})
        if action == "extend":
            if clock["total"] > 86385:
                raise ValueError("Rest cannot be extended further.")
            event["added_seconds"] += 15
            updated_workout["clock"] = {**clock, "remaining": clock["remaining"] + 15, "total": clock["total"] + 15}
        else:
            event["skipped_seconds"] += clock["remaining"]
            event["status"] = "skipped"
            event["actual_seconds"] = clock["total"] - clock["remaining"]
            if clock["ready"]:
                updated_workout["clock"] = {"phase": "Get Ready", "remaining": clock["ready"], "total": clock["ready"], "ready": 0, "after":prior["key"]}
            else:
                seconds = sequence[index]["work_seconds"]
                updated_workout["clock"] = {"phase": "Workout", "remaining": seconds, "total": seconds, "ready": 0}
        updated_workout["rest_events"] = events
    updated_workout["notes"] = notes
    current = data.get("current_key")
    if current is None:
        updated_workout.pop("current_key", None)
    elif not isinstance(current, str) or current not in valid_set_keys:
        raise ValueError("Current set does not belong to this plan.")
    else:
        updated_workout["current_key"] = current
    checkpoint_activity(active_workout, updated_workout, data, now or datetime.now().astimezone())
    return prepare_workout(updated_workout)


def create_app(test_config=None):
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        static_folder=str(STATIC_DIR),
        static_url_path="/static",
    )
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("FLASK_SECRET_KEY"),
        SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")) or os.environ.get("LOCKIN_HTTPS") == "1",
        DATABASE=os.environ.get("DATABASE_URL") or os.environ.get("LOCKIN_DATABASE") or DATABASE_NAME,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=1024 * 1024,
        PROFILE_PHOTO_DIR=os.environ.get("LOCKIN_PROFILE_PHOTO_DIR"),
    )
    if test_config:
        app.config.update(test_config)
    if not app.config["SECRET_KEY"] and (os.environ.get("RENDER") or app.config["SESSION_COOKIE_SECURE"]):
        raise RuntimeError("Configure FLASK_SECRET_KEY for HTTPS hosting.")
    pg = is_postgres(app.config["DATABASE"])
    isolated_test = app.testing and test_config and "DATABASE" in test_config
    if not isolated_test and (os.getenv("RENDER") or os.getenv("DATABASE_URL")) and not is_postgres(os.getenv("DATABASE_URL")):
        raise RuntimeError("Configure a PostgreSQL DATABASE_URL.")
    if pg and not app.config["SECRET_KEY"]:
        raise RuntimeError("Configure a stable FLASK_SECRET_KEY.")
    initialize_database(app.config["DATABASE"])
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = local_signing_key(app.config["DATABASE"])

    @app.errorhandler(WorkoutConflict)
    def conflict(error):
        return planner_failure(request_feedback("stale_revision", str(error)), 409)

    def authenticated_api(handler):
        @wraps(handler)
        def wrapped(*args, **kwargs):
            user_id = session.get("user_id")
            if not isinstance(user_id, int):
                return jsonify(error="Please log in to continue."), 401
            return handler(*args, **kwargs)
        return wrapped

    @app.before_request
    def restrict_exercise_gifs():
        if request.endpoint == "static":
            filename = request.view_args["filename"]
            normalized = filename.lower().replace("\\", "/")
            if (normalized.endswith(".gif") and "exercises/" in normalized
                    and filename not in LICENSED_GIFS):
                return "", 404

    @app.get("/api/demo")
    def demo():
        from workout_analytics import demo_report
        return jsonify(demo_report())

    from coach_storage import register_coach
    register_coach(app, authenticated_api)
    from profile_photo import photo_url, register_profile_photo
    register_profile_photo(app, authenticated_api)

    def json_body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ValueError("Request body must be a JSON object.")
        return data

    @app.get("/api/music/library")
    @authenticated_api
    def music_library():
        tracks, manager = get_music_library()
        library_status = manager.validate_library()
        return jsonify(
            tracks=tracks,
            library=library_status,
        )

    @app.post("/api/music/playlist")
    @authenticated_api
    def music_playlist():
        try:
            data = json_body()
            track_ids = data.get("track_ids")
            shuffle = data.get("shuffle", True)
            seed = data.get("seed")
            cycles = data.get("cycles", 1)
            if not isinstance(track_ids, list):
                raise ValueError("Choose valid music tracks.")
            if type(shuffle) is not bool:
                raise ValueError("Choose a valid shuffle setting.")
            if seed is not None and (
                type(seed) is not int or isinstance(seed, bool) or not 0 <= seed < 2**64
            ):
                raise ValueError("Choose a valid music shuffle seed.")
            if type(cycles) is not int or isinstance(cycles, bool) or not 1 <= cycles <= 4:
                raise ValueError("Choose a valid playlist cycle count.")
            tracks, manager = get_music_library()
            available_indices = [
                track["track_index"]
                for track in tracks
                if manager.validate_asset(track)
            ]
            filtered = [
                track_index for track_index in track_ids
                if type(track_index) is int
                and track_index in available_indices
            ]
            if len(filtered) != len(track_ids):
                raise ValueError("One or more music tracks are unavailable.")
            playlist = generate_playlist(filtered, shuffle=shuffle, seed=seed, cycles=cycles)
        except (ValueError, TypeError, KeyError) as error:
            return jsonify(error=str(error)), 400
        return jsonify(
            playlist=playlist,
            seed=seed,
            shuffle=shuffle,
        )

    def planner_failure(feedback, status, *, legacy_error=None):
        return jsonify(error=legacy_error or feedback["message"], feedback=feedback), status

    def planner_server_error(*, swap=False):
        current_app.logger.exception("Workout planner request failed")
        return planner_failure(request_feedback("server_failure", "", swap=swap), 500)

    def empty_workout(data):
        goal, level, equipment, _ = normalize_preferences(data)
        return planner_failure(no_workout_feedback(goal, level, equipment), 422)

    def active_payload(workout):
        # Feedback belongs to the response, not the persisted workout clock.
        return jsonify(active_workout=({**workout, "feedback": saved_plan_feedback(workout)} if workout else None))

    def database_error():
        current_app.logger.exception("Workout database request failed")
        return jsonify(error="A database error occurred. Please try again."), 500

    @app.route("/api/profile/preferences", methods=["GET", "PUT"])
    @authenticated_api
    def profile_preferences():
        key = "profile_preferences:" + str(session["user_id"])
        try:
            with closing(connect(app.config["DATABASE"])) as db, db:
                if request.method == "GET":
                    row = db.execute("SELECT value FROM app_settings WHERE name=?", (key,)).fetchone()
                    created = db.execute("SELECT created_at FROM users WHERE id=?", (session["user_id"],)).fetchone()
                    preferences = json.loads(row[0]) if row else {}
                    if "equipment" in preferences:
                        preferences["equipment"] = normalize_equipment(preferences["equipment"])
                    return jsonify(preferences=preferences, member_since=created[0] if created else None)
                data = json_body()
                allowed = {"goal", "level", "duration", "structure_mode", "continue_mode", "equipment", "theme", "audio"}
                if set(data) - allowed:
                    raise ValueError("Unknown preference.")
                if (data.get("goal") not in ["", *get_available_goals()] or data.get("level") not in VALID_LEVELS
                    or type(data.get("duration")) is not int or data["duration"] not in range(15,181,15)
                    or data.get("structure_mode") not in ("stagger", "block")
                    or data.get("continue_mode") not in ("auto", "manual") or data.get("theme") not in ("light", "dark")):
                    raise ValueError("Choose valid workout and appearance preferences.")
                equipment = data.get("equipment")
                if not isinstance(equipment, list):
                    raise ValueError("Choose valid equipment.")
                data["equipment"] = normalize_equipment(equipment)
                audio = data.get("audio")
                if (not isinstance(audio, dict) or set(audio) != {"voice", "effects", "music", "volume", "shuffle", "loop", "track"}
                    or audio["voice"] not in ("guided", "minimal", "off")
                    or any(type(audio[k]) is not bool for k in ("effects", "music", "shuffle", "loop"))
                    or type(audio["volume"]) not in (float, int) or not 0 <= audio["volume"] <= 1
                    or type(audio["track"]) is not int
                    or audio["track"] not in range(len(get_music_library()[0]))):
                    raise ValueError("Choose valid audio preferences.")
                db.execute("INSERT INTO app_settings(name,value) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",
                           (key, json.dumps(data, separators=(",", ":"))))
                return jsonify(preferences=data)
        except (ValueError, TypeError, KeyError) as error:
            return jsonify(error=str(error)), 400
        except sqlite3.Error:
            return database_error()

    @app.get("/")
    def home():
        return send_from_directory(STATIC_DIR, "index.html")

    @app.get("/api/auth/me")
    def current_user():
        user_id = session.get("user_id")
        user = get_user_by_id(user_id, app.config["DATABASE"]) if isinstance(user_id, int) else None
        if user is None:
            session.clear()
            return jsonify(user=None)
        return jsonify(user={
            "id": user["id"],
            "username": user["username"],
            "first_name": user["first_name"],
            "last_name": user["last_name"],
            "photo_url": photo_url(user["photo_filename"]),
        })

    @app.post("/api/auth/register")
    def register():
        try:
            data = json_body()
            username = data.get("username")
            password = data.get("password")
            first_name = data.get("first_name")
            last_name = data.get("last_name")
            if not isinstance(first_name, str) or not first_name.strip():
                raise ValueError("Enter your first name.")
            if not isinstance(last_name, str) or not last_name.strip():
                raise ValueError("Enter your last name.")
            first_name = first_name.strip()
            last_name = last_name.strip()
            if len(first_name) > 50 or len(last_name) > 50:
                raise ValueError("Names must be 50 characters or fewer.")
            if not isinstance(username, str):
                raise ValueError("Enter a username.")
            username = username.strip().lower()
            if (
                not USERNAME_MIN_LENGTH <= len(username) <= USERNAME_MAX_LENGTH
                or not username.replace("_", "").isalnum()
            ):
                raise ValueError(
                    "Username must be 3–32 letters, numbers, or underscores."
                )
            if not isinstance(password, str) or not (
                PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH
            ):
                raise ValueError("Password must be 8–128 characters.")
            user_id = create_user(
                username,
                generate_password_hash(password),
                app.config["DATABASE"],
                first_name=first_name,
                last_name=last_name,
            )
        except ValueError as error:
            return jsonify(error=str(error)), 400
        except sqlite3.IntegrityError:
            return jsonify(error="That username is already taken."), 409
        except sqlite3.Error:
            return database_error()

        session.clear()
        session.permanent = True
        session["user_id"] = user_id
        return jsonify(user={
            "id": user_id,
            "username": username,
            "first_name": first_name,
            "last_name": last_name,
            "photo_url": None,
        }), 201

    @app.post("/api/auth/login")
    def login():
        try:
            data = json_body()
        except ValueError as error:
            return jsonify(error=str(error)), 400
        username = data.get("username")
        password = data.get("password")
        if (
            not isinstance(username, str)
            or not isinstance(password, str)
            or len(username) > USERNAME_MAX_LENGTH
            or len(password) > PASSWORD_MAX_LENGTH
        ):
            return jsonify(error="Username or password is incorrect."), 401

        try:
            user = get_user_by_username(
                username.strip().lower(),
                app.config["DATABASE"],
            )
        except sqlite3.Error:
            return database_error()
        if user is None or not check_password_hash(user["password_hash"], password):
            return jsonify(error="Username or password is incorrect."), 401

        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        return jsonify(user={
            "id": user["id"],
            "username": user["username"],
            "first_name": user["first_name"],
            "last_name": user["last_name"],
            "photo_url": photo_url(user["photo_filename"]),
        })

    @app.post("/api/auth/logout")
    def logout():
        session.clear()
        return jsonify(ok=True)

    @app.get("/api/options")
    @authenticated_api
    def options():
        goals = get_available_goals()
        return jsonify(
            goals=goals,
            levels={goal: list(VALID_LEVELS) for goal in goals},
            equipment=get_available_equipment(),
            equipment_labels=EQUIPMENT_LABELS,
        )

    @app.get("/api/library")
    @authenticated_api
    def exercise_library():
        library_exercises = []
        targets = []
        for exercise in exercises:
            media = get_exercise_media(exercise["id"])
            media_url = None
            media_type = None
            if media and (STATIC_DIR / media["media_path"]).is_file():
                media_url = "/static/" + media["media_path"].replace("\\", "/")
                media_type = media["media_type"]

            library_exercises.append({
                "id": exercise["id"],
                "name": exercise["name"],
                "goals": exercise["goals"],
                "level": exercise["level"],
                "body_area": exercise["body_area"],
                "equipment": exercise["equipment"],
                "type": exercise["type"],
                "duration": exercise["duration"],
                "sets": exercise["sets"],
                "reps": exercise.get("reps"),
                "hold_seconds": exercise.get("hold_seconds"),
                "work_seconds": exercise.get("work_seconds"),
                "rest_seconds": exercise.get("rest_seconds"),
                "instructions": exercise["instructions"],
                "media_url": media_url,
                "media_type": media_type,
            })
            for target in exercise["body_area"]:
                if target not in targets:
                    targets.append(target)
            if exercise["type"] == "cardio" and "cardio" not in targets:
                targets.append("cardio")

        return jsonify(
            exercises=library_exercises,
            equipment=get_available_equipment(),
            equipment_labels=EQUIPMENT_LABELS,
            goals=get_available_goals(),
            levels=VALID_LEVELS,
            targets=targets,
        )

    @app.get("/api/library/search")
    @authenticated_api
    def library_search():
        from exercise_search import library_index, parse_query

        queries = request.args.getlist("q")
        headers = {"Cache-Control": "private, no-store"}
        if len(queries) != 1:
            return jsonify(error="Provide one exercise search query."), 400, headers
        try:
            parse_query(queries[0])
        except ValueError as error:
            return jsonify(error=str(error)), 400, headers
        try:
            matches = library_index().search(queries[0])
        except Exception:
            app.logger.warning("Exercise Library search unavailable")
            return jsonify(error="Related exercise search is unavailable."), 503, headers
        return jsonify(matches=matches), 200, headers

    def catalog_plan(workout):
        by_id = {exercise["id"]: exercise for exercise in exercises}
        return [dict(by_id[exercise["id"]], phase=exercise["phase"]) for exercise in workout]

    def preview_preferences(data):
        goal, level, equipment, duration = normalize_preferences(data)
        return dict(goal=goal, level=level, equipment=sorted(equipment), duration=duration)

    def read_preview(seed, data):
        if type(seed) is not int or not 0 <= seed < 2**53:
            raise ValueError("Generate a new preview before swapping.")
        stored = get_workout_preview(session["user_id"], seed, app.config["DATABASE"])
        if stored is None:
            legacy = session.get("preview", [])
            if not legacy or legacy[0] != seed:
                raise WorkoutConflict("This preview expired. Generate a new plan.")
            history = dict(legacy[1])
            plan = legacy[2] if len(legacy) >= 3 else catalog_plan(
                build_recommendation({**data, "swaps": []}, seed, history),
            )
            return None, dict(preferences=preview_preferences(data), history=legacy[1], plan=plan, previous={})
        revision, state = stored
        if data.get("preview_revision") is not None and (
                type(data["preview_revision"]) is not int or data["preview_revision"] != revision):
            raise WorkoutConflict("This preview has changed. Refresh the preview before swapping.")
        if state["preferences"] != preview_preferences(data):
            raise WorkoutConflict("These workout preferences changed. Generate a new preview.")
        return revision, state

    def preview_payload(workout, data, seed, revision):
        coverage = equipment_availability(workout, data["goal"], data["level"], data["equipment"], data["duration"])
        sequences = {style: build_sequence(workout, style) for style in ("block", "stagger")}
        estimates = {style: sum(step["seconds"] for step in sequence) for style, sequence in sequences.items()}
        opening = GET_READY_SECONDS
        notice = plan_feedback(workout, coverage)
        note = plan_limitation(workout, data["level"])
        return dict(
            exercises=workout, sequences=sequences, estimates=estimates, opening_ready_seconds=opening,
            estimated_seconds=estimates[data.get("structure_mode", "stagger")] + (opening if data.get("continue_mode") == "auto" else 0),
            limitation=notice["message"] or note, plan_note=note, feedback=notice,
            equipment_coverage=coverage,
            empty_message=None,
            recommendation_seed=seed, preview_revision=revision,
        )

    @app.post("/api/recommendations")
    @authenticated_api
    def recommendations():
        swaps = []
        try:
            data = json_body()
            preferences = preview_preferences(data)
            swaps = data.get("swaps", [])
            if not isinstance(swaps, list) or len(swaps) > 30 or any(type(item) is not int for item in swaps):
                raise ValueError("Generate a new preview to continue swapping.")
            user_id, db_path = session["user_id"], app.config["DATABASE"]
            if swaps:
                seed = data.get("recommendation_seed")
                revision, state = read_preview(seed, data)
                original = state["plan"]
                index = next((i for i, exercise in enumerate(original) if exercise["id"] == swaps[0]), None)
                previous = state["previous"].get(str(index)) if index is not None and len(swaps) == 1 else None
                workout = build_recommendation(
                    data, seed, dict(state["history"]), base_plan=original, previous=previous,
                )
                for i, (before, after) in enumerate(zip(original, workout)):
                    if before["id"] != after["id"]:
                        state["previous"][str(i)] = before["id"]
            else:
                seed, revision = secrets.randbits(53), None
                counts = recent_counts(user_id, db_path)
                workout = build_recommendation(data, seed, counts)
                state = dict(preferences=preferences, history=list(counts.items()), previous={})
            if not workout:
                return empty_workout(data)
            payload = preview_payload(workout, data, seed, revision)
            state["plan"] = catalog_plan(workout)
            payload["preview_revision"] = save_workout_preview(user_id, seed, state, db_path, revision)
            session.pop("preview", None)
            return jsonify(payload)
        except WorkoutConflict:
            raise
        except NoSwapAlternative as error:
            notice = request_feedback("no_swap_alternative", str(error), swap=True, reason=error.reason)
            return planner_failure(notice, 400, legacy_error=str(error))
        except StaleSwapTarget as error:
            # Keep the existing response status for an invalid Swap target.
            return planner_failure(request_feedback("stale_revision", str(error)), 400)
        except ValueError as error:
            return planner_failure(request_feedback("invalid_configuration", str(error)), 400)
        except Exception:
            return planner_server_error(swap=bool(swaps))

    @app.get("/api/recommendations/<int:seed>")
    @authenticated_api
    def restore_preview(seed):
        try:
            stored = get_workout_preview(session["user_id"], seed, app.config["DATABASE"]) if seed < 2**53 else None
            if stored is None:
                return planner_failure(request_feedback(
                    "stale_revision", "This preview expired. Generate a new plan.", reason="preview_expired"), 404)
            revision, state = stored
            data = state["preferences"]
            workout = build_recommendation(data, seed, dict(state["history"]), base_plan=state["plan"])
            if not workout:
                return empty_workout(data)
            return jsonify({**preview_payload(workout, data, seed, revision), "preferences": data})
        except Exception:
            return planner_server_error()

    @app.get("/api/active-workout")
    @authenticated_api
    def active_workout():
        try:
            workout = get_active_workout(
                session["user_id"],
                app.config["DATABASE"],
            )
            if workout is not None:
                prepare_workout(workout)
                exercises_by_id = {exercise["id"]: exercise for exercise in exercises}
                for planned_exercise in workout["exercises"]:
                    source = exercises_by_id.get(planned_exercise["id"])
                    if source is not None and "goals" not in planned_exercise:
                        planned_exercise["goals"] = source["goals"]
                    if source is not None and "body_area" not in planned_exercise:
                        planned_exercise["body_area"] = source["body_area"]
                    if "keywords" not in planned_exercise:
                        if source is not None:
                            planned_exercise["keywords"] = get_exercise_keywords(source)
            return active_payload(workout)
        except sqlite3.Error:
            return database_error()

    @app.get("/api/paused-workouts")
    @authenticated_api
    def paused_workouts():
        try:
            return jsonify(
                paused_workouts=get_paused_workouts(
                    session["user_id"],
                    app.config["DATABASE"],
                )
            )
        except sqlite3.Error:
            return database_error()

    @app.delete("/api/paused-workouts")
    @authenticated_api
    def delete_paused_user_workouts():
        try:
            data = json_body()
            deleted = delete_paused_workouts(
                session["user_id"],
                data.get("session_ids"),
                app.config["DATABASE"],
            )
            return jsonify(deleted=deleted)
        except (ValueError, TypeError) as error:
            return jsonify(error=str(error)), 400
        except sqlite3.Error:
            return database_error()

    @app.post("/api/active-workout/pause")
    @authenticated_api
    def pause_user_workout():
        try:
            data = json_body()
            workout = get_active_workout(
                session["user_id"],
                app.config["DATABASE"],
            )
            if workout is None:
                return jsonify(error="There is no active workout to save."), 404
            updated_workout = update_active_workout_progress(workout, data, datetime.now(browser_zone()))
            paused_workout = pause_active_workout(session["user_id"], updated_workout, data["revision"], app.config["DATABASE"])
            return jsonify(paused_workout=paused_workout), 201
        except WorkoutConflict:
            raise
        except (ValueError, TypeError) as error:
            return jsonify(error=str(error)), 400
        except sqlite3.Error:
            return database_error()

    @app.post("/api/paused-workouts/<session_id>/resume")
    @authenticated_api
    def resume_user_workout(session_id):
        try:
            workout = resume_paused_workout(
                session["user_id"],
                session_id,
                app.config["DATABASE"],
            )
            if workout is None:
                return jsonify(error="Saved unfinished workout was not found."), 404
            return active_payload(prepare_workout(workout))
        except ValueError as error:
            return jsonify(error=str(error)), 409
        except sqlite3.Error:
            return database_error()

    @app.post("/api/active-workout")
    @authenticated_api
    def start_user_workout():
        try:
            data = json_body()
            seed = data.get("recommendation_seed")
            revision, preview = read_preview(seed, data) if seed is not None else (None, None)
            if get_active_workout(
                session["user_id"],
                app.config["DATABASE"],
            ) is not None:
                return jsonify(
                    error="Save and clear your current workout before starting another."
                ), 409
            workout = build_active_workout(
                data,
                app.config["DATABASE"],
                user_id=session["user_id"],
                history=dict(preview["history"]) if preview else None,
                base_plan=preview["plan"] if preview else None,
                preview=(seed, revision) if revision is not None else None,
            )
            if workout is None:
                return empty_workout(data)
            return active_payload(workout), 201
        except WorkoutConflict:
            raise
        except (ValueError, TypeError) as error:
            return planner_failure(request_feedback("invalid_configuration", str(error)), 400)
        except Exception:
            return planner_server_error()

    @app.delete("/api/active-workout")
    @authenticated_api
    def discard_user_workout():
        try:
            data = json_body()
            if not isinstance(data.get("session_id"), str) or type(data.get("revision")) is not int:
                raise ValueError("Provide the saved workout ID and revision.")
            discard_active_workout(session["user_id"], data["session_id"], data["revision"], app.config["DATABASE"])
            return jsonify(ok=True)
        except WorkoutConflict:
            raise
        except ValueError as error:
            return jsonify(error=str(error)), 400
        except sqlite3.Error:
            return database_error()

    @app.put("/api/active-workout")
    @authenticated_api
    def update_user_workout():
        try:
            data = json_body()
            workout = get_active_workout(
                session["user_id"],
                app.config["DATABASE"],
            )
            if workout is None:
                return jsonify(error="There is no active workout to update."), 404
            updated_workout = update_active_workout_progress(workout, data, datetime.now(browser_zone()))
            save_active_workout(
                session["user_id"],
                updated_workout,
                app.config["DATABASE"], expected_revision=data["revision"],
            )
            return jsonify(active_workout=updated_workout)
        except WorkoutConflict:
            raise
        except (ValueError, TypeError) as error:
            return jsonify(error=str(error)), 400
        except sqlite3.Error:
            return database_error()

    @app.get("/api/history")
    @authenticated_api
    def workout_history():
        try:
            history = get_workout_history(
                app.config["DATABASE"],
                user_id=session["user_id"],
            )
            return jsonify(history)
        except sqlite3.Error:
            return database_error()

    @app.delete("/api/history")
    @authenticated_api
    def delete_user_workouts():
        try:
            data = json_body()
            deleted = delete_workouts(
                session["user_id"],
                data.get("session_ids"),
                app.config["DATABASE"],
            )
            return jsonify(deleted=deleted)
        except (ValueError, TypeError) as error:
            return jsonify(error=str(error)), 400
        except sqlite3.Error:
            return database_error()

    @app.get("/api/history/review/windows")
    @authenticated_api
    def history_windows():
        from history_review_source import ReviewLimitError
        from history_window_review import history_review

        headers = {"Cache-Control": "private, no-store"}
        if any(len(request.args.getlist(field)) != 1 for field in ("start", "end")):
            return jsonify(error="Provide one start date and one end date."), 400, headers
        try:
            report = history_review(app.config["DATABASE"], session["user_id"],
                                    request.args["start"], request.args["end"], browser_zone())
        except ReviewLimitError as error:
            return jsonify(error=str(error)), 422, headers
        except ValueError as error:
            return jsonify(error=str(error)), 400, headers
        except sqlite3.Error:
            return jsonify(error="Workout history review is unavailable."), 503, headers
        return jsonify(report), 200, headers

    @app.get("/api/history/review/compare")
    @authenticated_api
    def history_comparison():
        from plan_comparison import lookup_comparison

        headers = {"Cache-Control": "private, no-store"}
        if any(len(request.args.getlist(field)) != 1 for field in ("before", "after")):
            return jsonify(error="Choose two saved workouts."), 400, headers
        try:
            report = lookup_comparison(app.config["DATABASE"], session["user_id"],
                                       request.args["before"], request.args["after"], browser_zone())
        except ValueError as error:
            return jsonify(error=str(error)), 400, headers
        except sqlite3.Error:
            return jsonify(error="Workout comparison is unavailable."), 503, headers
        if report is None:
            return jsonify(error="Workout not found."), 404, headers
        return jsonify(report), 200, headers

    @app.get("/api/history/<session_id>")
    @authenticated_api
    def workout_detail(session_id):
        try:
            workout = get_workout_by_id(
                session_id,
                app.config["DATABASE"],
                user_id=session["user_id"],
            )
        except sqlite3.Error:
            return database_error()
        if workout is None:
            return jsonify(error="Workout not found."), 404
        return jsonify(workout)

    
    @app.patch("/api/history/<session_id>/feedback")
    @authenticated_api
    def save_workout_feedback(session_id):
        try:
            feedback = json_body().get("feedback")
            if feedback not in ("", "Easy", "Comfortable", "Challenging"):
                raise ValueError("Choose one of the listed feedback options.")
            with closing(connect(app.config["DATABASE"])) as db, db:
                saved = db.execute("""
                    UPDATE workouts SET plan_json = json_set(plan_json, '$.feedback', ?)
                    WHERE session_id = ? AND user_id = ? AND plan_json IS NOT NULL
                """, (feedback, session_id, session["user_id"]))
                if saved.rowcount != 1:
                    return jsonify(error="Workout not found."), 404
            return jsonify(feedback=feedback)
        except ValueError as error:
            return jsonify(error=str(error)), 400
        except sqlite3.Error:
            return database_error()

    @app.post("/api/history/<session_id>/redo")
    @authenticated_api
    def redo_user_workout(session_id):
        try:
            # Check whether the user already has an unfinished workout.
            active_workout = get_active_workout(
                session["user_id"],
                app.config["DATABASE"],
            )

            if active_workout is not None:
                return jsonify(
                    error="Finish or discard your current workout before redoing another one."
                ), 409

            workout = build_redo_workout(
                session_id,
                app.config["DATABASE"],
                user_id=session["user_id"],
            )

            return jsonify(active_workout=workout), 201

        except WorkoutConflict:
            raise
        except ValueError as error:
            return jsonify(error=str(error)), 404

        except sqlite3.Error:
            return database_error()

    @app.get("/api/stats")
    @authenticated_api
    def workout_statistics():
        period = request.args.get("period", "week")

        try:
            stats = get_workout_stats(
                period=period,
                db_path=app.config["DATABASE"],
                user_id=session["user_id"],
                analytics=request.args.get("analytics") == "1",
                zone=browser_zone(),
            )
            return jsonify(stats), 200, {"Cache-Control": "private, no-store"}
        except ValueError as error:
            return jsonify(error=str(error)), 400
        except sqlite3.Error:
            return database_error()

        
    @app.post("/api/workouts")
    @authenticated_api
    def save_user_workout():
        try:
            data = json_body()
            active_workout = get_active_workout(
                session["user_id"],
                app.config["DATABASE"],
            )
            session_id = data.get("session_id")
            if not isinstance(session_id, str):
                raise ValueError("Start a workout before recording completion.")
            if active_workout is None or active_workout["session_id"] != session_id:
                if get_workout_by_id(session_id, app.config["DATABASE"], session["user_id"]):
                    return jsonify(session_id=session_id)
                raise WorkoutConflict("This workout is no longer active.")
            now = datetime.now(browser_zone())
            progress = update_active_workout_progress(active_workout, data, now)
            progress["finished_at"] = now.isoformat()
            planned_keys = {step["key"] for step in progress["sequence"]}
            skipped = active_workout.get("skipped_work", {})
            completed = set(active_workout["completed_set_keys"])
            if completed | skipped.keys() != planned_keys or set(progress["completed_set_keys"]) != completed:
                raise ValueError("Finish or skip each scheduled set before saving.")
            progress["timed_set_keys"] = active_workout.get("timed_set_keys", [])
            record = start_workout(goal=progress["goal"], notes=progress["notes"])
            feedback = data.get("feedback")
            if feedback not in (None, "", "Easy", "Comfortable", "Challenging"):
                raise ValueError("Choose one of the listed feedback options.")
            progress["feedback"] = feedback
            record.update(session_id=session_id, plan=progress)
            for exercise in progress["exercises"]:
                steps = [step for step in progress["sequence"] if step["exercise_id"] == exercise["id"]
                         and step["key"] in completed]
                if not steps:
                    continue
                estimated = any(step["key"] in progress["timed_set_keys"] for step in steps)
                reps = None if estimated else exercise.get("reps")
                add_exercise(record, exercise, len(steps), reps,
                             sum(step["seconds"] for step in steps) / 60)
            if active_workout.get("started_at"):
                started = datetime.fromisoformat(active_workout["started_at"])
                record["elapsed_seconds"] = max(0, (datetime.now(timezone.utc) - started).total_seconds())
            complete_workout(record, allow_empty=bool(skipped) and not completed)
            unlocked = []
            save_workout(record, app.config["DATABASE"], session["user_id"], data["revision"], unlocked)

        except WorkoutConflict:
            raise
        except (ValueError, TypeError) as error:
            return jsonify(error=str(error)), 400
        except sqlite3.Error:
            return database_error()

        return jsonify(session_id=session_id, unlocked=unlocked), 201


    return app


def __getattr__(name):
    # WSGI servers can still load app:app. Importing test helpers opens no database.
    if name == "app":
        globals()["app"] = create_app()
        return globals()["app"]
    raise AttributeError(name)


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=8000, debug=False)

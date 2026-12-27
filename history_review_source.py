"""Read-only data adapters for the two optional saved-workout reports."""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta
import json
import unicodedata

from database import connect
from workout_analytics import local_time, number

MAX_SESSIONS = 2_000
SAMPLE_PREFIX = "lockin-judge-sample-"


class ReviewLimitError(ValueError):
    """A date range contains too many sessions for an interactive report."""


@dataclass(frozen=True, order=True)
class ExerciseKey:
    identifier: int | None
    legacy_label: str = ""

    def token(self) -> str:
        return str(self.identifier) if self.identifier is not None else f"legacy:{self.legacy_label}"


@dataclass(frozen=True)
class RecordedSet:
    exercise: ExerciseKey
    title: str
    sets: int | None
    reps_per_set: int | None


@dataclass(frozen=True)
class PlannedCard:
    exercise: ExerciseKey
    title: str
    phase: str | None
    equipment: tuple[str, ...] | None
    sets: int | None
    reps: int | None
    hold_seconds: int | None
    work_seconds: int | None


@dataclass(frozen=True)
class SavedWorkout:
    session_id: str
    local_day: date | None
    goal: str
    finished: bool
    elapsed_seconds: float | None
    sample: bool
    snapshot: dict | None
    recorded: tuple[RecordedSet, ...]


def count_int(value) -> int | None:
    """Preserve historical zeros and distinguish them from unavailable values."""
    return value if type(value) is int and 0 <= value < 10**9 else None


def _positive(value) -> int | None:
    value = count_int(value)
    return value if value else None


def clean_label(value, fallback: str = "Unknown exercise") -> str:
    return value.strip() if isinstance(value, str) and value.strip() else fallback


def exercise_key(identifier, name) -> ExerciseKey:
    if _positive(identifier) is not None:
        return ExerciseKey(identifier)
    normalized = unicodedata.normalize("NFKC", clean_label(name)).casefold()
    return ExerciseKey(None, " ".join(normalized.split()))


def snapshot_of(raw) -> dict | None:
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, (str, bytes)):
        return None
    try:
        decoded = json.loads(raw)
    except (TypeError, ValueError, RecursionError):
        return None
    return decoded if isinstance(decoded, dict) else None


def recorded_card(identifier, title, sets, reps) -> RecordedSet:
    return RecordedSet(exercise_key(identifier, title), clean_label(title), count_int(sets), count_int(reps))


def planned_cards(snapshot: dict | None) -> tuple[PlannedCard, ...]:
    records = (snapshot or {}).get("exercises")
    if not isinstance(records, list):
        return ()
    result = []
    for record in records:
        if not isinstance(record, dict):
            continue
        identifier = _positive(record.get("id"))
        title = record.get("name")
        if identifier is None and (not isinstance(title, str) or not title.strip()):
            continue
        raw_kit = record.get("equipment")
        kit = (tuple(sorted({item for item in raw_kit if item}))
               if isinstance(raw_kit, list) and all(isinstance(item, str) and item for item in raw_kit) else None)
        phase = record.get("phase")
        if phase not in ("warm-up", "main", "cooldown"):
            phase = None
        result.append(PlannedCard(exercise_key(identifier, title), clean_label(title), phase, kit,
                                  _positive(record.get("sets")), _positive(record.get("reps")),
                                  _positive(record.get("hold_seconds")), _positive(record.get("work_seconds"))))
    return tuple(result)


def saved_workout(row, records: tuple[RecordedSet, ...], zone=None) -> SavedWorkout:
    identifier, raw_date, goal, completed, completed_at, raw, elapsed = row
    snapshot = snapshot_of(raw)
    stamp = (local_time((snapshot or {}).get("finished_at"), zone)
             or local_time(completed_at, zone) or local_time(raw_date, zone))
    return SavedWorkout(identifier, stamp.date() if stamp else None, clean_label(goal, "workout"),
                        completed == 1, number(elapsed), identifier.startswith(SAMPLE_PREFIX),
                        snapshot, records)


def _load_saved(target, owner: int, condition: str, parameters: tuple, zone=None) -> list[SavedWorkout]:
    """Keep owner and SQL parameters separate for both database adapters."""
    if type(owner) is not int or owner <= 0:
        raise ValueError("A signed-in account is required.")
    with closing(connect(target)) as db:
        cursor = db.execute(f"""
            WITH owned AS (
                SELECT session_id, date, goal, completed, completed_at, plan_json, elapsed_seconds
                FROM workouts
                WHERE user_id = ? AND ({condition})
                ORDER BY date DESC, session_id
                LIMIT ?
            )
            SELECT w.session_id, w.date, w.goal, w.completed, w.completed_at, w.plan_json, w.elapsed_seconds,
                   e.id, e.exercise_id, e.name, e.sets_completed, e.reps_completed
            FROM owned w LEFT JOIN workout_exercises e ON e.session_id = w.session_id
            ORDER BY w.session_id, e.id
        """, (owner, *parameters, MAX_SESSIONS + 1))
        sessions = {}
        for row in cursor:
            session_id = row[0]
            if session_id not in sessions:
                if len(sessions) >= MAX_SESSIONS:
                    raise ReviewLimitError("Choose a shorter range to review fewer saved workouts.")
                sessions[session_id] = (row[:7], [])
            if row[7] is not None:
                sessions[session_id][1].append(recorded_card(*row[8:]))
    return [saved_workout(row, tuple(records), zone) for row, records in sessions.values()]


def by_session_ids(target, owner, ids: tuple[str, str], zone=None) -> dict[str, SavedWorkout]:
    return {workout.session_id: workout
            for workout in _load_saved(target, owner, "session_id IN (?, ?)", ids, zone)}


def in_local_days(target, owner, first: date, last: date, zone=None) -> list[SavedWorkout]:
    """Use a coarse stored-date range, then apply the existing local-time rule."""
    lower = date.fromordinal(max(1, first.toordinal() - 2)).isoformat()
    upper_day = date.fromordinal(min(date.max.toordinal(), last.toordinal() + 3))
    # The date maximum cannot be used as an exclusive midnight boundary.
    upper = upper_day.isoformat() + ("T99" if upper_day == date.max else "")
    workouts = _load_saved(target, owner,
                          "(date >= ? AND date < ?) OR (completed_at >= ? AND completed_at < ?)",
                          (lower, upper, lower, upper), zone)
    return [workout for workout in workouts if workout.local_day is not None and first <= workout.local_day <= last]

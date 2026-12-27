"""Compare two equal-length calendar windows of saved workout history."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
import re

from history_review_source import ExerciseKey, SavedWorkout, in_local_days, planned_cards
from workout_analytics import percent

MAX_DAYS = 366
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


@dataclass(frozen=True)
class DateWindow:
    first: date
    last: date

    @property
    def days(self) -> int:
        return (self.last - self.first).days + 1

    def includes(self, day: date | None) -> bool:
        return day is not None and self.first <= day <= self.last

    def payload(self) -> dict:
        return dict(start=self.first.isoformat(), end=self.last.isoformat(), days=self.days)


@dataclass
class ExerciseWindow:
    title: str
    recorded_sessions: int = 0
    planned_sessions: int = 0
    unmatched_sessions: int = 0
    completed_sets: int = 0
    prescribed_sets: int = 0
    comparable_completed: int = 0
    comparable_planned: int = 0

    def payload(self) -> dict:
        return dict(recorded_sessions=self.recorded_sessions, planned_sessions=self.planned_sessions,
                    unmatched_sessions=self.unmatched_sessions, completed_sets=self.completed_sets,
                    prescribed_sets=self.prescribed_sets,
                    comparable_sets=dict(actual=self.comparable_completed, target=self.comparable_planned,
                                         percent=percent(self.comparable_completed,self.comparable_planned)))


def parse_windows(start, end) -> tuple[DateWindow, DateWindow]:
    if any(not isinstance(value, str) or not ISO_DATE.fullmatch(value) for value in (start,end)):
        raise ValueError("Choose a start and end date.")
    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError as error:
        raise ValueError("Choose valid calendar dates.") from error
    window = DateWindow(first,last)
    if not 1 <= window.days <= MAX_DAYS:
        raise ValueError(f"Choose a date range of 1 to {MAX_DAYS} days.")
    try:
        return window, DateWindow(first-timedelta(days=window.days), first-timedelta(days=1))
    except OverflowError as error:
        raise ValueError("Choose a range with an earlier comparison period.") from error


def _prescribed(workout: SavedWorkout) -> dict[ExerciseKey, tuple[str, int | None]]:
    specs = {}
    for card in planned_cards(workout.snapshot):
        name, target = specs.get(card.exercise, (card.title,0))
        specs[card.exercise] = (name, target + card.sets if target is not None and card.sets is not None else None)
    return specs


def _recorded(workout: SavedWorkout) -> dict[ExerciseKey, tuple[str, int | None]]:
    results = {}
    for entry in workout.recorded:
        name, count = results.get(entry.exercise, (entry.title,0))
        results[entry.exercise] = (name, count + entry.sets if count is not None and entry.sets is not None else None)
    return results


def _window(workouts: list[SavedWorkout], window: DateWindow) -> tuple[dict, dict[ExerciseKey, ExerciseWindow]]:
    selected = sorted((item for item in workouts if window.includes(item.local_day)),
                      key=lambda item: (item.local_day,item.session_id))
    movements = {}
    daily = Counter()
    measured_sessions = 0
    elapsed = 0
    sessions_with_targets = 0
    for workout in selected:
        daily[workout.local_day] += 1
        if workout.elapsed_seconds is not None:
            elapsed += workout.elapsed_seconds
            measured_sessions += 1
        planned = _prescribed(workout)
        recorded = _recorded(workout)
        sessions_with_targets += any(target is not None for _,target in planned.values())
        for key in planned.keys() | recorded.keys():
            title = (recorded.get(key) or planned[key])[0]
            row = movements.setdefault(key,ExerciseWindow(title))
            row.title = title
            _, target = planned.get(key, ("",None))
            # A saved plan can have an exercise with zero completed sets,
            # even though no workout_exercises row was written for it.
            _, actual = recorded.get(key, ("",0 if key in planned and workout.finished else None))
            if actual is not None:
                row.completed_sets += actual
                row.recorded_sessions += int(key in recorded)
            if target is not None:
                row.prescribed_sets += target
                row.planned_sessions += 1
            if target is not None and actual is not None:
                row.comparable_completed += actual
                row.comparable_planned += target
            else:
                row.unmatched_sessions += 1

    included = dict(
        **window.payload(),
        sessions=len(selected),
        workout_days=len(daily),
        sample_sessions=sum(item.sample for item in selected),
        measured_sessions=measured_sessions,
        elapsed_seconds=round(elapsed,2) if measured_sessions else None,
        sessions_with_targets=sessions_with_targets,
        completed_sets=sum(info.completed_sets for info in movements.values()),
        comparable_sets=dict(
            actual=sum(info.comparable_completed for info in movements.values()),
            target=sum(info.comparable_planned for info in movements.values())),
        activity=[dict(day=day.isoformat(),sessions=daily[day]) for day in sorted(daily)],
    )
    paired=included["comparable_sets"]
    paired["percent"]=percent(paired["actual"],paired["target"])
    return included,movements


def compare_windows(workouts: list[SavedWorkout], current: DateWindow, previous: DateWindow) -> dict:
    recent,now = _window(workouts,current)
    earlier,then = _window(workouts,previous)
    highlights = []
    for key in now.keys() | then.keys():
        item = now.get(key) or then[key]
        new = now.get(key)
        old = then.get(key)
        highlights.append(dict(exercise=key.token(),title=item.title,
                               current=new.payload() if new else None, previous=old.payload() if old else None,
                               completed_delta=(new.completed_sets if new else 0)-(old.completed_sets if old else 0)))
    highlights.sort(key=lambda row: (-abs(row["completed_delta"]),row["title"].casefold(),row["exercise"]))
    return dict(
        current=recent,previous=earlier,
        changes=dict(sessions=recent["sessions"]-earlier["sessions"],
                     workout_days=recent["workout_days"]-earlier["workout_days"],
                     completed_sets=recent["completed_sets"]-earlier["completed_sets"]),
        exercises=highlights,
    )


def history_review(target, owner: int, start: str, end: str, zone=None) -> dict:
    current, previous = parse_windows(start,end)
    workouts = in_local_days(target,owner,previous.first,current.last,zone)
    return compare_windows(workouts,current,previous)

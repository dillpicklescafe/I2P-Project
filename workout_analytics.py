"""Account-scoped analytics. Workout dates use the same local calendar as workout_log."""
import json
from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from math import isfinite

from exercises import exercises

CATALOG = {e["id"]: e for e in exercises}
BY_NAME = {e["name"].casefold(): e for e in exercises}
GROUPS = ("Chest", "Back", "Shoulders", "Arms", "Core", "Quadriceps",
          "Hamstrings", "Glutes", "Calves", "Full body", "Hips", "Legs", "Neck")
ALIASES = {"quads": "Quadriceps", "biceps": "Arms", "triceps": "Arms",
           "forearms": "Arms", "spine": "Back", "hip_flexors": "Hips",
           "inner_thighs": "Legs", "full_body": "Full body"}


def number(value):
    if type(value) in (int, float) and 0 <= value < 10**12 and isfinite(value):
        return value
    return None


def unpack(raw):
    try:
        data = json.loads(raw or "{}")
    except (ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def local_time(value, zone=None):
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return stamp.astimezone(zone).replace(tzinfo=None) if stamp.tzinfo else stamp
    except (AttributeError, ValueError, TypeError, OverflowError):
        return None


def percent(value, target):
    return round(100 * value / target, 1) if target and value is not None else None


def comparison(unit, actual, target):
    ratio = percent(actual, target)
    if ratio is None:
        status = "No target" if not target else "Unrecorded"
    elif actual > target:
        status = "Target exceeded"
    elif actual == target:
        status = "Target achieved"
    else:
        status = "Partially completed" if actual else "Not completed"
    return dict(unit=unit, actual=actual, target=target, percent=ratio, status=status)


def movement(name, areas, sets, target, reps=None, rep_goal=None, seconds=None,
             time_goal=None, hold=False):
    groups = []
    for area in areas or []:
        if isinstance(area, str):
            group = ALIASES.get(area, area.capitalize())
            if group in GROUPS and group not in groups:
                groups.append(group)
    metrics = [comparison("sets", sets, target)]
    if reps is not None or rep_goal:
        metrics.append(comparison("reps", reps, rep_goal))
    if seconds is not None or time_goal:
        metrics.append(comparison("hold s" if hold else "work s", seconds, time_goal))
    return dict(name=name, groups=groups, sets=sets, reps=reps, rep_sets=sets,
                seconds=seconds, metrics=metrics)


def planned_moves(plan, records, unfinished=False):
    """Join the saved prescription to actual set counts, including fully skipped exercises."""
    planned = {e["id"]: e for e in plan.get("exercises") or []
               if isinstance(e, dict) and type(e.get("id")) is int}
    steps = defaultdict(list)
    for step in plan.get("sequence") or []:
        if (isinstance(step, dict) and isinstance(step.get("key"), str)
                and type(step.get("exercise_id")) is int):
            steps[step["exercise_id"]].append(step)
    timed = set(plan.get("timed_set_keys") or [])
    done = set(plan.get("completed_set_keys") or [])
    clocks = plan.get("set_seconds") or {}
    if not isinstance(clocks, dict):
        clocks = {}
    moves = []
    seen = {r["exercise_id"] for r in records}
    for row in [*records, *({"exercise_id": key} for key in planned if key not in seen)]:
        key = row["exercise_id"]
        spec = planned.get(key, {})
        name = row.get("name") or spec.get("name") or "Unknown exercise"
        catalog = CATALOG.get(key) or BY_NAME.get(name.casefold(), {})
        completed = [s for s in steps[key] if s["key"] in done]
        count = len(completed) if unfinished else number(row.get("sets_completed")) or 0
        target = number(spec.get("sets"))
        per_set = number(spec.get("reps"))
        rep_goal = per_set * target if per_set and target else None
        # reps_completed is per confirmed set. Auto-advance never proves a rep count.
        recorded = number(row.get("reps_completed"))
        reps = recorded * count if recorded is not None else None
        confirmed = count
        if per_set and reps is None:
            confirmed = sum(s["key"] not in timed for s in completed)
            if confirmed or not count:
                reps = per_set * min(count, confirmed)
        work = [number(s.get("work_seconds")) for s in steps[key]]
        prescribed = number(spec.get("hold_seconds")) or number(spec.get("work_seconds"))
        time_goal = prescribed * target if prescribed and target else None
        if not per_set and work and None not in work:
            time_goal = sum(work)
        durations = []
        for step in completed:
            step_key = step["key"]
            duration = number(clocks.get(step_key))
            if duration is None and step_key in timed:
                duration = number(step.get("work_seconds"))
            if duration is not None:
                durations.append(duration)
        seconds = sum(durations) if len(durations) == count else None
        # Historical duration_minutes may include rest and setup. Keep it as
        # an estimate only; it cannot establish an active-time personal best.
        moves.append(movement(name, spec.get("body_area") or catalog.get("body_area"),
                              count, target, reps, rep_goal, seconds, time_goal,
                              bool(spec.get("hold_seconds"))))
        moves[-1]["rep_sets"] = min(confirmed, count)
        moves[-1]["estimated_minutes"] = number(row.get("duration_minutes"))
    return moves


def work_elapsed(clock, total):
    """Only a work timer (including one suspended for extra rest) measures work."""
    clock = clock or {}
    if clock.get("phase") == "Rest":
        clock = clock.get("resume") or {}
    remaining = number(clock.get("remaining"))
    if (clock.get("phase") == "Workout" and clock.get("total") == total
            and remaining is not None and remaining <= total):
        return total - remaining
    return 0


def recorded_days(plan, stamp):
    """Recover only measured intervals from pre-ledger snapshots."""
    if "activity_days" in plan:
        return dict(plan["activity_days"])
    done = set(plan.get("completed_set_keys") or [])
    timed = set(plan.get("timed_set_keys") or [])
    clocks = plan.get("set_seconds") or {}
    skipped = plan.get("skipped_work") or {}
    seconds = 0
    for step in plan.get("sequence") or []:
        if not isinstance(step, dict):
            continue
        key = step.get("key")
        total = number(step.get("work_seconds"))
        if not total:
            continue
        if key in done:
            value = number(clocks.get(key))
            if value is None and key in timed:
                value = total
            seconds += min(total, value or 0)
        elif key in skipped:
            remaining = number(skipped[key])
            if remaining is not None:
                seconds += max(0, total - remaining)
        elif key == plan.get("current_key"):
            seconds += work_elapsed(plan.get("clock"), total)
    return {stamp.date().isoformat(): seconds} if seconds else {}


def checkpoint_activity(before, after, data, now):
    """Credit only the change since the last committed revision."""
    stamp = local_time(before.get("updated_at") or before.get("started_at"), now.tzinfo) or now.replace(tzinfo=None)
    # A confirmation dialog or a slow request can cross midnight after pause.
    end = now
    millis = data.get("work_ended_ms")
    if type(millis) is int and 0 < millis <= (now.timestamp() + 5) * 1000:
        candidate = datetime.fromtimestamp(millis / 1000, now.tzinfo)
        if candidate.replace(tzinfo=None) >= stamp - timedelta(seconds=5) or not before.get("updated_at"):
            end = min(candidate, now)
    days = recorded_days(before, stamp)
    after["activity_days"] = days
    dates = before.get("set_dates", {})
    done = set(before["completed_set_keys"])
    after["set_dates"] = {
        k: dates.get(k, stamp.date().isoformat()) if k in done else end.date().isoformat()
        for k in after["completed_set_keys"]
    }
    key = before.get("current_key")
    if not key or key in done or key in before.get("skipped_work", {}):
        return
    step = next((s for s in before["sequence"] if s["key"] == key), None)
    if not step:
        return
    total = step["work_seconds"]
    previous = work_elapsed(before.get("clock"), total)
    interval = data.get("finished_interval") or {}
    if interval.get("key") == key:
        elapsed = total - interval["remaining"]
    elif key in after.get("skipped_work", {}):
        elapsed = total - after["skipped_work"][key]
    elif "departing_remaining" in data:
        remaining = data["departing_remaining"]
        if type(remaining) is not int or not 0 <= remaining <= total:
            raise ValueError("Invalid work checkpoint.")
        elapsed = total - remaining
    elif key == after.get("current_key"):
        elapsed = work_elapsed(after.get("clock"), total)
    else:
        return
    delta = elapsed - previous
    if delta <= 0:
        return
    midnight = end.replace(hour=0, minute=0, second=0, microsecond=0)
    today = min(delta, int(end.timestamp() - midnight.timestamp()))
    for day, seconds in ((end.date(), today), (end.date() - timedelta(days=1), delta - today)):
        if seconds:
            label = day.isoformat()
            days[label] = days.get(label, 0) + seconds


def coach_session(data, updated, zone=None):
    """Train uses cumulative counts, corrected reps, observed plank ms and active ms."""
    if data.get("mode") != "Exercise":
        return None
    stamp = local_time(data.get("startedAt"), zone) or local_time(updated + "Z", zone)
    targets = data.get("targets") or {}
    target = number(targets.get("sets")) if data.get("autoProgression", True) else None
    moves = []
    for key, item in zip(data.get("sequence", []), data.get("items", [])):
        if key not in (4, 11, 17) or not isinstance(item, dict):
            continue
        hold = key == 17
        sets = number(item.get("sets")) or 0
        reps = None if hold else max(0, item.get("count", 0) + item.get("adjust", 0))
        seconds = item.get("observed" if hold else "ms", 0) / 1000
        goal = number(targets.get("holdSeconds" if hold else "repetitions"))
        total = target * goal if target and goal else None
        moves.append(movement(CATALOG[key]["name"], CATALOG[key]["body_area"], sets, target,
                              reps, None if hold else total, seconds, total if hold else None, hold))
    if not moves or not stamp:
        return None
    finished = bool(target and data.get("completed") is not False and
                    all(m["sets"] >= target for m in moves))
    return dict(stamp=stamp, name="Coach Train", finished=finished, moves=moves)


def planner_row(plan, stamp, name, finished, records, open_plan=False):
    moves = planned_moves(plan, records, open_plan)
    return dict(stamp=stamp, name=name, finished=finished, moves=moves,
                days=recorded_days(plan, stamp), plan=plan)


def daily_effort(rows):
    """Separate calendar activity from session outcomes and personal bests."""
    for row in rows:
        stamp = row["stamp"]
        moves = row["moves"]
        plan = row.get("plan", {})
        days = row.get("days")
        if days is None or not plan.get("sequence"):
            measured = [m["seconds"] for m in moves if m["seconds"] is not None]
            days = {stamp.date().isoformat(): sum(measured)} if measured else {}
        by_date = defaultdict(list)
        dates = plan.get("set_dates", {})
        if dates:
            for day in set(dates.values()):
                keys = [k for k, value in dates.items() if value == day]
                subset = dict(plan, completed_set_keys=keys)
                by_date[day] = [m for m in planned_moves(subset, [], True) if m["sets"]]
        else:
            by_date[stamp.date().isoformat()] = moves
        for day in sorted(days.keys() | by_date.keys()):
            yield dict(stamp=datetime.fromisoformat(day), moves=by_date[day], seconds=days.get(day))


def history(db, owner, include_open=True, zone=None):
    records = defaultdict(list)
    for sid, eid, name, sets, reps, minutes in db.execute("""
        SELECT e.session_id, e.exercise_id, e.name, e.sets_completed, e.reps_completed, e.duration_minutes
        FROM workout_exercises e JOIN workouts w ON w.session_id=e.session_id
        WHERE w.user_id=? ORDER BY e.id
    """, (owner,)):
        records[sid].append(dict(exercise_id=eid, name=name, sets_completed=sets,
                                 reps_completed=reps, duration_minutes=minutes))
    rows = []
    for sid, when, goal, finished, raw in db.execute("""
        SELECT session_id,date,goal,completed,plan_json FROM workouts WHERE user_id=? ORDER BY rowid
    """, (owner,)):
        plan = unpack(raw)
        stamp = local_time(plan.get("finished_at"), zone) or local_time(when, zone)
        if stamp and (finished or include_open):
            rows.append(planner_row(plan, stamp, (goal or "Workout").replace("_", " ").capitalize(),
                                    bool(finished), records[sid]))
    if include_open:
        for raw, updated in db.execute("""
            SELECT workout_json, updated_at FROM active_workouts WHERE user_id=?
            UNION ALL SELECT workout_json, updated_at FROM paused_workouts WHERE user_id=?
        """, (owner, owner)):
            plan = unpack(raw)
            stamp = local_time(plan.get("updated_at") or updated, zone) or local_time(plan.get("started_at"), zone)
            if stamp:
                rows.append(planner_row(plan, stamp, (plan.get("goal") or "Workout").replace("_", " ").capitalize(),
                                        False, [], True))
    if getattr(db, "postgres", False) or db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='coach_records'").fetchone():
        for raw, updated in db.execute("SELECT data,updated FROM coach_records WHERE owner=? AND kind='session'", (owner,)):
            session = coach_session(unpack(raw), updated, zone)
            if session and (include_open or session["finished"]):
                rows.append(session)
    return sorted(rows, key=lambda r: r["stamp"])


def period_dates(period, today):
    """Compare elapsed calendar periods, clamping month ends and leap days."""
    if period == "week":
        start = today - timedelta(days=today.weekday())
        return start, start - timedelta(days=7), today - timedelta(days=7)
    if period == "month":
        start = today.replace(day=1)
        last = start - timedelta(days=1)
        return start, last.replace(day=1), last.replace(day=min(today.day, last.day))
    if period == "year":
        start = today.replace(day=1, month=1)
        day = min(today.day, monthrange(today.year - 1, today.month)[1])
        return start, start.replace(year=today.year - 1), today.replace(year=today.year - 1, day=day)
    if period == "all":
        return date.min, None, None
    raise ValueError("Choose week, month, year or all.")


def streaks(days, today):
    run = longest = 0
    previous = None
    for day in sorted(set(days)):
        run = run + 1 if previous and (day - previous).days == 1 else 1
        previous = day
        longest = max(longest, run)
    return (run if previous and (today - previous).days <= 1 else 0), longest


def summary(rows, today, effort=None):
    finished = [r for r in rows if r["finished"]]
    days = {r["stamp"].date() for r in finished}
    current, longest = streaks(days, today)
    moves = [m for r in (rows if effort is None else effort) for m in r["moves"] if m["sets"]]
    frequency = Counter(m["name"] for m in moves)
    times = [sum(m["seconds"] or 0 for m in r["moves"]) for r in finished
             if r["moves"] and all(m["seconds"] is not None for m in r["moves"])]
    measured = times if effort is None else [r["seconds"] for r in effort if r["seconds"] is not None]
    return dict(total_sessions=len(finished), unfinished_sessions=len(rows) - len(finished),
                workout_days=len(days), total_sets=sum(m["sets"] for m in moves),
                total_duration=round(sum(m.get("estimated_minutes") or 0 for r in finished for m in r["moves"]), 2),
                total_reps=sum(m["reps"] or 0 for m in moves), current=current, longest=longest,
                completion=percent(len(finished), len(rows)), timed_sessions=len(times),
                seconds=round(sum(measured), 2) if measured else None,
                average=round(sum(times) / len(times), 1) if times else None,
                favorite=frequency.most_common(1)[0][0] if frequency else None)


def distribution(moves):
    """Split each set equally among distinct tagged areas. Counts show all involving sets."""
    shares, counts = Counter(), Counter()
    for move in moves:
        for group in move["groups"]:
            shares[group] += move["sets"] / len(move["groups"])
            counts[group] += move["sets"]
    total = sum(shares.values())
    result = [dict(name=g, sets=counts[g], percent=percent(shares[g], total) or 0)
              for g in GROUPS]
    return sorted(result, key=lambda g: -g["percent"])


def progression(rows):
    series = defaultdict(list)
    for row in rows:
        for move in row["moves"]:
            if not move["sets"]:
                continue
            values = {"sets": move["sets"]}
            if move["reps"] is not None and move["rep_sets"]:
                values["reps/set"] = round(move["reps"] / move["rep_sets"], 2)
            elif move["seconds"] is not None and not any(m["unit"] == "reps" for m in move["metrics"]):
                values["hold s/set" if move["metrics"][-1]["unit"] == "hold s" else "work s/set"] = round(
                    move["seconds"] / move["sets"], 2)
            for unit, value in values.items():
                series[move["name"], unit].append(dict(date=row["stamp"].isoformat(), value=value))
    result = []
    for (name, unit), points in series.items():
        values = [p["value"] for p in points]
        change = percent(values[-1] - values[0], values[0]) if len(points) > 1 else None
        result.append(dict(name=name, unit=unit, points=points, best=max(values),
                           average=round(sum(values) / len(values), 2), change=change))
    return sorted(result, key=lambda s: (s["name"], s["unit"] == "sets"))


def execution(row):
    items = [m for m in row["moves"] if m["metrics"][0]["target"]]
    actual = sum(m["sets"] for m in items)
    target = sum(m["metrics"][0]["target"] for m in items)
    return dict(date=row["stamp"].isoformat(), name=row["name"], finished=row["finished"],
                overall=comparison("sets", actual, target),
                exercises=[dict(name=m["name"], metrics=m["metrics"]) for m in row["moves"]])


BADGES = {
    "first": ("First Lock", "Finish your first workout", 1),
    "week": ("Locked In", "Finish workouts on 7 consecutive days", 7),
    "month": ("Unstoppable", "Reach a 30-day streak", 30),
    "hundred": ("Century Club", "Record 100 reps", 100),
    "thousand": ("Rep Machine", "Record 1,000 reps", 1000),
    "record": ("Record Breaker", "Beat an earlier exercise best", 1),
    "perfect": ("Perfectionist", "Meet every recorded target in a workout", 1),
    "return": ("Comeback Mode", "Return after 7 inactive days", 1),
    "fifty": ("Elite Mode", "Finish 50 workouts", 50),
    "hours": ("Time Master", "Log 10 hours of active time", 36000),
    "days": ("Consistency King", "Train on 20 days in one calendar month", 20),
    "beyond": ("Beyond Limits", "Exceed a recorded target", 1),
}


def demo_report(today=None):
    """Read-only fixtures. No database connection or account identifiers."""
    today = today or date.today()
    rows = []
    for index, offset in enumerate((29, 26, 22, 19, 15, 12, 9, 6, 4, 2, 1, 0)):
        sets = 3 + index % 2
        reps = sets * (8 + index // 3)
        moves = [
            movement("Squat", ["quads", "glutes"], sets, sets, reps, sets * 8, reps * 4),
            movement("Push-up", ["chest", "triceps"], sets, sets, reps, sets * 8, reps * 3),
            movement("Plank", ["core"], sets, sets, seconds=sets * 40, time_goal=sets * 40, hold=True),
        ]
        stamp = datetime.combine(today - timedelta(days=offset), datetime.min.time())
        rows.append(dict(finished=True, stamp=stamp, moves=moves))
    _, unlocked = evaluate(rows)
    periods = {}
    for days in (7, 30):
        recent = [r for r in rows if (today - r["stamp"].date()).days < days]
        periods[str(days)] = dict(
            summary=summary(recent, today),
            muscles=distribution([m for r in recent for m in r["moves"]]),
            history=[dict(date=r["stamp"].date().isoformat(), moves=r["moves"])
                     for r in reversed(recent)])
    return dict(periods=periods, achievements=[BADGES[key][0] for key in unlocked])


def evaluate(rows):
    progress = Counter()
    unlocked = {}
    previous = None
    run = month_days = 0
    best = {}
    for row in rows:
        if not row["finished"]:
            continue
        stamp = row["stamp"]
        day = stamp.date()
        if day != previous:
            gap = (day - previous).days if previous else 0
            run = run + 1 if gap == 1 else 1
            month_days = month_days + 1 if previous and day.replace(day=1) == previous.replace(day=1) else 1
            progress["days"] = max(progress["days"], month_days)
            progress["week"] = progress["month"] = max(progress["week"], run)
            if gap >= 8:
                progress["return"] = 1
            previous = day
        progress["first"] += 1
        progress["fifty"] += 1
        moves = row["moves"]
        progress["hundred"] += sum(m["reps"] or 0 for m in moves)
        progress["thousand"] = progress["hundred"]
        if all(m["seconds"] is not None for m in moves):
            progress["hours"] += sum(m["seconds"] for m in moves)
        criteria = [metric for m in moves for metric in m["metrics"] if metric["target"]]
        if criteria and all(m["metrics"][0]["target"] for m in moves) and all(
                c["actual"] is not None and c["actual"] >= c["target"] for c in criteria):
            progress["perfect"] = 1
        if any(c["status"] == "Target exceeded" for c in criteria):
            progress["beyond"] = 1
        for series in progression([row]):
            key = (series["name"], series["unit"])
            if key in best and series["best"] > best[key]:
                progress["record"] = 1
            best[key] = max(series["best"], best.get(key, 0))
        for key, (_, _, target) in BADGES.items():
            if progress[key] >= target:
                unlocked.setdefault(key, stamp.isoformat())
    return progress, unlocked


def awards(db, owner, rows=None):
    """Run inside the caller's transaction, including on the first historical read."""
    if rows is None:
        rows = history(db, owner, include_open=False)
    progress, earned = evaluate(rows)
    dates = dict(db.execute("SELECT badge,unlocked_at FROM workout_achievements WHERE user_id=?", (owner,)))
    new = []
    for key, stamp in earned.items():
        if key not in dates:
            inserted = db.execute("INSERT INTO workout_achievements VALUES (?,?,?) ON CONFLICT DO NOTHING", (owner, key, stamp))
            if inserted.rowcount:
                new.append(BADGES[key][0])
            dates[key] = stamp
    gallery = [dict(id=key, title=title, description=description, unlocked=dates.get(key),
                    progress=100 if key in dates else min(100, percent(progress[key], goal)))
               for key, (title, description, goal) in BADGES.items()]
    return gallery, new


def activity_series(rows, start, today, period, effort):
    """Use elapsed calendar buckets only. Unknown measurements break the line."""
    monthly = period == "year" or (period == "all" and (today - start).days > 60)
    grouped = defaultdict(list)
    for row in rows:
        day = row["stamp"].date()
        grouped[day.replace(day=1) if monthly else day].append(row)
    work = defaultdict(list)
    for row in effort:
        day = row["stamp"].date()
        work[day.replace(day=1) if monthly else day].append(row)
    cursor = start.replace(day=1) if monthly else start
    points = []
    while cursor <= today:
        sessions = grouped[cursor]
        totals = summary(sessions, cursor, work[cursor])
        count = totals["total_sessions"]
        complete_times = totals["seconds"] is not None or count == totals["timed_sessions"]
        unknown_reps = any(m["sets"] and m["reps"] is None and
                           any(metric["unit"] == "reps" for metric in m["metrics"])
                           for row in work[cursor] for m in row["moves"])
        points.append(dict(date=cursor.isoformat(), workouts=count,
                           minutes=round((totals["seconds"] or 0) / 60, 2) if complete_times else None,
                           reps=None if unknown_reps else totals["total_reps"],
                           rate=totals["completion"]))
        cursor += timedelta(days=monthrange(cursor.year, cursor.month)[1] if monthly else 1)
    return dict(monthly=monthly, points=points)


def dashboard(db, owner, period, today=None, zone=None):
    today = today or datetime.now(zone).date()
    start, prior_start, prior_end = period_dates(period, today)
    rows = [r for r in history(db, owner, zone=zone) if r["stamp"].date() <= today]
    selected = [r for r in rows if r["stamp"].date() >= start]
    finished = [r for r in selected if r["finished"]]
    if period == "all":
        start = rows[0]["stamp"].date() if rows else today
    effort = list(daily_effort(rows))
    if period == "all":
        start = min([start] + [r["stamp"].date() for r in effort])
    active = [r for r in effort if start <= r["stamp"].date() <= today]
    stats = summary(selected, today, active)
    stats["current"], stats["longest"] = streaks(
        [r["stamp"].date() for r in rows if r["finished"]], today)
    changes = {}
    if prior_start:
        previous = summary([r for r in rows if prior_start <= r["stamp"].date() <= prior_end], prior_end,
                           [r for r in effort if prior_start <= r["stamp"].date() <= prior_end])
        for key in ("total_sessions", "seconds", "completion", "total_reps", "total_sets", "average"):
            before, now = previous[key], stats[key]
            if before is not None and now is not None:
                changes[key] = round(now - before, 1) if key == "completion" else percent(now - before, before)

    if period == "year":
        dates = [start.replace(month=m) for m in range(1, 13)]
    elif period == "all":
        dates = [date(y, 1, 1) for y in range(start.year, today.year + 1)]
    else:
        length = 7 if period == "week" else monthrange(today.year, today.month)[1]
        dates = [start + timedelta(days=i) for i in range(length)]
    buckets = {d: dict(date=d.isoformat(), sessions=0, unfinished_sessions=0) for d in dates}
    for r in selected:
        day = r["stamp"].date()
        if period == "year":
            day = day.replace(day=1)
        elif period == "all":
            day = day.replace(month=1, day=1)
        buckets[day]["sessions" if r["finished"] else "unfinished_sessions"] += 1

    gallery, _ = awards(db, owner, rows)
    moves = [m for r in active for m in r["moves"]]
    return dict(**stats, period=period, start_date=start.isoformat(), end_date=today.isoformat(),
                timeline=activity_series(selected, start, today, period, active),
                activity=list(buckets.values()), changes=changes, muscles=distribution(moves),
                unclassified=sum(m["sets"] for m in moves if not m["groups"]),
                series=progression(finished), execution=[execution(row) for row in reversed(selected)],
                badges=gallery, unlocked=sum(bool(b["unlocked"]) for b in gallery))


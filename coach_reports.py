"""UTC reports for account-owned Coach activity."""
from calendar import monthrange
from datetime import datetime, timedelta, timezone
import re

EXERCISES = {11: "Squat", 4: "Push-up", 17: "Plank"}
PERIODS = ("7", "30", "3m", "1y", "all")


def integer(value, signed=False):
    if type(value) is int and abs(value) < 2**53 and (signed or value >= 0):
        return value
    return 0


def timestamp(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:\.\d+)?Z?", value
    ):
        return None
    try:
        return datetime.fromisoformat(value.rstrip("Z")).replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def session_rows(records):
    rows = []
    # The database primary key (owner, id) selects the latest revision.
    for record in records:
        data = record["data"]
        if record["kind"] not in ("draft", "session") or data.get("mode") not in ("Learn", "Exercise"):
            continue
        stamp = timestamp(data.get("startedAt")) or timestamp(record["updated"])
        sequence = data.get("sequence", [])
        saved = data.get("items", [])
        items = [dict(saved[i] if i < len(saved) else {}, id=exercise)
                 for i, exercise in enumerate(sequence) if exercise in EXERCISES]
        target = integer(data.get("targets", {}).get("sets"))
        complete = (record["kind"] == "session" and data.get("completed") is not False
                    and data.get("autoProgression") is not False and target > 0
                    and bool(items) and len(items) == len(sequence)
                    and all(integer(item.get("sets")) >= target for item in items))
        rows.append(dict(record, items=items, time=int(stamp.timestamp()*1000) if stamp else None,
                         day=stamp.date().isoformat() if stamp else None, completed=complete,
                         mode="Learn" if data["mode"] == "Learn" else "Train"))
    return sorted(rows, key=lambda row: (row["time"] is None, -(row["time"] or 0), row["id"]))


def period_start(period, now):
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period in ("7", "30"):
        return today - timedelta(days=int(period)-1)
    tomorrow = today + timedelta(days=1)
    month = tomorrow.year * 12 + tomorrow.month - 1 - (3 if period == "3m" else 12)
    year, index = divmod(month, 12)
    return tomorrow.replace(year=year, month=index+1, day=min(tomorrow.day, monthrange(year, index+1)[1]))


def summarize(rows, mode, period):
    if mode == "Learn":
        bars = {key: dict(id=key, name=name, sets=0, reps=0, hold=0, measured=False)
                for key, name in EXERCISES.items()}
        for row in rows:
            for item in row["items"]:
                bar = bars[item["id"]]
                bar["sets"] += integer(item.get("sets"))
                if item["id"] == 17:
                    observed = item.get("observed")
                    bar["measured"] |= type(observed) is int and 0 <= observed < 2**53
                    bar["hold"] += integer(observed)
                else:
                    bar["reps"] += max(0, integer(item.get("count")) + integer(item.get("adjust"), signed=True))
        return dict(bars=list(bars.values()), totals=[sum(b[k] for b in bars.values()) for k in ("reps", "sets")])
    monthly = period == "1y" or (period == "all" and len({r["day"] for r in rows}) > 14)
    bins = {}
    completed = sum(r["completed"] for r in rows)
    for row in rows:
        key = row["day"][:7 if monthly else 10] if row["day"] else "Undated"
        bar = bins.setdefault(key, dict(name=key, completed=0, unfinished=0))
        bar["completed" if row["completed"] else "unfinished"] += 1
    return dict(monthly=monthly, bars=[bins[k] for k in sorted(bins)], totals=[completed, len(rows)-completed])


def report(records, now=None):
    now = now or datetime.now(timezone.utc)
    rows = session_rows(records)
    reports = {}
    for mode in ("Learn", "Train"):
        reports[mode] = {}
        for period in PERIODS:
            start = period_start(period, now).timestamp()*1000 if period != "all" else None
            selected = [r for r in rows if r["mode"] == mode and
                        (start is None or (r["time"] is not None and start <= r["time"] <= now.timestamp()*1000))]
            reports[mode][period] = dict(summarize(selected, mode, period), ids=[r["id"] for r in selected])
    return dict(rows=rows, reports=reports)

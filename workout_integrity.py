"""Validate persisted LockIn snapshots against their own recorded contracts."""
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import date, datetime
from hashlib import sha256
import json
from math import isfinite
import re

from integrity_sources import JSON_COLUMNS, REQUIRED_TABLES, TABLES

MAX_SNAPSHOT_BYTES = 1_000_000
SET_KEY = re.compile(r"[1-9][0-9]{0,17}:[1-9][0-9]{0,8}")
PHASE_ORDER = {"warm-up":0,"main":1,"cooldown":2}
SNAPSHOTS = {"active_workouts":"workout_json","paused_workouts":"workout_json",
             "workout_previews":"preview_json","workouts":"plan_json","coach_records":"data"}
PRIVATE_FIELDS = frozenset({"notes","password","password_hash","session_key","photo_filename","email"})


@dataclass(frozen=True,order=True)
class Finding:
    severity: str
    code: str
    table: str
    field: str


class AuditReport:
    """Group issues and keep bounded examples by row ordinal."""

    def __init__(self, example_limit):
        self.totals=Counter()
        self.examples=defaultdict(list)
        self.example_limit=example_limit

    def add(self,severity,code,table,field="",row=None,count=1):
        key=Finding(severity,code,table,field)
        self.totals[key]+=count
        if row is not None and len(self.examples[key])<self.example_limit:
            self.examples[key].append(row)

    def result(self,engine,tables):
        findings=[dict(**asdict(key),count=self.totals[key],example_rows=self.examples[key]) for key in sorted(self.totals)]
        return dict(version=1,engine=engine,tables=tables,findings=findings,
                    errors=sum(row["count"] for row in findings if row["severity"]=="error"),
                    warnings=sum(row["count"] for row in findings if row["severity"]=="warning"))


def nonnegative_integer(value):
    return type(value) is int and value>=0


def positive_integer(value):
    return type(value) is int and value>0


def finite_duration(value):
    return type(value) in (int,float) and 0<=value<10**12 and isfinite(value)


def valid_timestamp(value):
    if not isinstance(value,str) or not value:
        return False
    try:
        datetime.fromisoformat(value.replace("Z","+00:00"))
    except (ValueError,OverflowError):
        return False
    return True


def decode_record(raw):
    if not isinstance(raw,(str,bytes)):
        return None,"invalid_snapshot"
    if len(raw)>MAX_SNAPSHOT_BYTES:
        return None,"snapshot_size"
    try:
        def invalid_constant(_):
            raise ValueError("non-finite value")
        def unique_fields(pairs):
            result={}
            for key,item in pairs:
                if key in result:
                    raise ValueError("duplicate snapshot field")
                result[key]=item
            return result
        value=json.loads(raw,parse_constant=invalid_constant,object_pairs_hook=unique_fields)
    except (ValueError,TypeError,RecursionError):
        return None,"invalid_snapshot"
    return (value,"") if isinstance(value,dict) else (None,"invalid_snapshot")


def _valid_interval(clock):
    remaining,total=clock.get("remaining"),clock.get("total")
    return nonnegative_integer(remaining) and nonnegative_integer(total) and remaining<=total


def _inspect_clock(snapshot,add):
    clock=snapshot.get("clock")
    if clock is None:
        return
    if not isinstance(clock,dict):
        add("error","invalid_clock","clock")
        return
    if clock.get("phase") not in ("Workout","Rest","Get Ready"):
        add("warning","unknown_clock_phase","clock.phase")
    if not _valid_interval(clock):
        add("error","invalid_clock_interval","clock")
    if "resume" in clock:
        resume=clock["resume"]
        if (not isinstance(resume,dict) or clock.get("phase")!="Rest"
                or resume.get("phase")!="Workout" or not _valid_interval(resume)):
            add("error","invalid_rest_resume","clock.resume")


def _cards(raw,add):
    if not isinstance(raw,list):
        if raw is not None:
            add("error","invalid_exercise_plan","exercises")
        return {}
    cards={}
    for row in raw:
        if not isinstance(row,dict) or not positive_integer(row.get("id")):
            add("error","invalid_snapshot_exercise","exercises")
            continue
        identifier=row["id"]
        if identifier in cards:
            add("error","duplicate_snapshot_exercise","exercises")
        if row.get("sets") is not None and not positive_integer(row["sets"]):
            add("error","invalid_prescribed_sets","exercises.sets")
        cards[identifier]=row
    return cards


def _inspect_sequence(snapshot,cards,add):
    raw=snapshot.get("sequence")
    if raw is None:
        add("notice","legacy_sequence_absent","sequence")
        return None
    if not isinstance(raw,list) or not raw:
        add("error","invalid_sequence","sequence")
        return {}
    seen={}
    position_by_exercise=Counter()
    last_phase=-1
    for position,step in enumerate(raw):
        if not isinstance(step,dict):
            add("error","invalid_set_instance","sequence")
            continue
        key=step.get("key")
        if not isinstance(key,str) or not SET_KEY.fullmatch(key):
            add("error","invalid_set_key","sequence.key")
            continue
        identity,ordinal=step.get("exercise_id"),step.get("set_number")
        if not positive_integer(identity) or not positive_integer(ordinal) or key!=f"{identity}:{ordinal}":
            add("error","set_key_mismatch","sequence.key")
            continue
        if key in seen:
            add("error","duplicate_set_key","sequence.key")
            continue
        seen[key]=identity
        position_by_exercise[identity]+=1
        if cards and identity not in cards:
            add("error","unknown_sequence_exercise","sequence.exercise_id")
        if ordinal!=position_by_exercise[identity]:
            add("error","set_order_mismatch","sequence.set_number")
        if "position" in step and step["position"]!=position:
            add("error","set_position_mismatch","sequence.position")
        phase=step.get("phase")
        if isinstance(phase,str) and phase in PHASE_ORDER:
            if PHASE_ORDER[phase]<last_phase:
                add("error","phase_order_mismatch","sequence.phase")
            last_phase=PHASE_ORDER[phase]
            card_phase=cards.get(identity,{}).get("phase")
            if card_phase and phase!=card_phase:
                add("error","set_phase_mismatch","sequence.phase")
        fields=("work_seconds","recovery_seconds","transition_seconds","seconds")
        for field in fields:
            if field in step and not finite_duration(step[field]):
                add("error","invalid_set_interval",f"sequence.{field}")
        interval=[step.get(field) for field in fields]
        if all(finite_duration(value) for value in interval) and abs(sum(interval[:3])-interval[3])>1e-6:
            add("warning","interval_total_mismatch","sequence.seconds")
    for identity,row in cards.items():
        if positive_integer(row.get("sets")) and position_by_exercise[identity]!=row["sets"]:
            add("error","prescribed_set_count_mismatch","sequence")
    return seen


def _keys(snapshot,name,add):
    raw=snapshot.get(name)
    if raw is None:
        return set()
    if not isinstance(raw,list) or any(not isinstance(key,str) for key in raw):
        add("error","invalid_set_key_list",name)
        return set()
    if len(set(raw))!=len(raw):
        add("error","duplicate_progress_key",name)
    return set(raw)


def _key_map(snapshot,name,add):
    raw=snapshot.get(name)
    if raw is None:
        return {}
    if not isinstance(raw,dict):
        add("error","invalid_progress_map",name)
        return {}
    return raw


def inspect_workout(snapshot,session_id,add):
    stored=snapshot.get("session_id")
    if stored is not None and stored!=session_id:
        add("error","session_id_mismatch","session_id")
    if "revision" in snapshot and not nonnegative_integer(snapshot["revision"]):
        add("error","invalid_revision","revision")
    cards=_cards(snapshot.get("exercises"),add)
    sequence=_inspect_sequence(snapshot,cards,add)
    done=_keys(snapshot,"completed_set_keys",add)
    timed=_keys(snapshot,"timed_set_keys",add)
    skipped=_key_map(snapshot,"skipped_work",add)
    seconds=_key_map(snapshot,"set_seconds",add)
    dates=_key_map(snapshot,"set_dates",add)
    for name,values in (("skipped_work",skipped),("set_seconds",seconds)):
        if any(not finite_duration(value) for value in values.values()):
            add("error","invalid_elapsed_value",name)
    for stamp in dates.values():
        try:
            date.fromisoformat(stamp)
        except (TypeError,ValueError):
            add("warning","invalid_set_date","set_dates")
    if not timed<=done:
        add("error","timed_set_not_completed","timed_set_keys")
    if done & skipped.keys():
        add("error","completed_and_skipped","skipped_work")
    if not seconds.keys()<=done:
        add("warning","seconds_without_completed_set","set_seconds")
    if sequence is not None:
        for name,keys in (("completed_set_keys",done),("skipped_work",skipped),("set_dates",dates),
                          ("rest_events",_key_map(snapshot,"rest_events",add))):
            for _ in set(keys)-sequence.keys():
                add("error","unknown_progress_key",name)
        current=snapshot.get("current_key")
        if current is not None and (not isinstance(current,str) or current not in sequence):
            add("error","unknown_current_set","current_key")
    _inspect_clock(snapshot,add)
    if sequence is not None and isinstance(snapshot.get("completed_set_keys"),list):
        return Counter(sequence[key] for key in done & sequence.keys())
    return None


def _inspect_preview(snapshot,add):
    preferences=snapshot.get("preferences")
    if preferences is not None and not isinstance(preferences,dict):
        add("error","invalid_preview_preferences","preferences")
    if isinstance(preferences,dict):
        duration=preferences.get("duration")
        if duration is not None and not positive_integer(duration):
            add("error","invalid_preview_duration","preferences.duration")
        kit=preferences.get("equipment")
        if kit is not None and (not isinstance(kit,list) or any(not isinstance(item,str) for item in kit)):
            add("error","invalid_preview_equipment","preferences.equipment")
    if "plan" in snapshot:
        _cards(snapshot["plan"],add)


def audit_storage(reader,example_limit=3):
    report=AuditReport(example_limit)
    totals,shapes={},{}
    for table,spec in TABLES.items():
        columns=reader.schema.get(table)
        if columns is None:
            report.add("error" if table in REQUIRED_TABLES else "notice","table_absent",table)
        elif missing:=set(spec.required)-columns:
            for field in sorted(missing):
                report.add("error","required_column_absent",table,field)
        else:
            shapes[table]=columns
    for severity,code,table,total in reader.physical_issues():
        report.add(severity,code,table,count=total)

    owners=set()
    sessions=set()
    active=set()
    actual=defaultdict(Counter)
    expected={}
    for table in shapes:
        count=0
        observed_keys=set()
        owner_field="owner" if table=="coach_records" else "user_id"
        for count,row in enumerate(reader.rows(table),1):
            def add(severity,code,field=""):
                report.add(severity,code,table,field,count)
            identity=tuple(row[field] for field in TABLES[table].keys)
            if identity in observed_keys:
                add("error","duplicate_row_identity","primary_key")
            observed_keys.add(identity)
            if table=="users":
                owners.add(row["id"])
            elif row.get(owner_field) is not None and "users" in shapes and row[owner_field] not in owners:
                add("error","missing_account_link",owner_field)
            elif owner_field in shapes[table] and table!="workouts" and row.get(owner_field) is None:
                add("error","missing_account_link",owner_field)
            identifier=row.get("session_id")
            if "session_id" in row and (not isinstance(identifier,str) or not identifier):
                add("error","invalid_session_id","session_id")
                continue
            if table=="workouts":
                sessions.add(identifier)
                if row["completed"] not in (0,1):
                    add("error","invalid_completion_flag","completed")
                if not valid_timestamp(row["date"]):
                    add("warning","invalid_workout_date","date")
            elif table=="workout_exercises":
                if "workouts" in shapes and identifier not in sessions:
                    add("error","missing_workout_link","session_id")
                if not nonnegative_integer(row["sets_completed"]):
                    add("error","invalid_recorded_sets","sets_completed")
                elif positive_integer(row.get("exercise_id")):
                    actual[identifier][row["exercise_id"]]+=row["sets_completed"]
                if row.get("duration_minutes") is not None and not finite_duration(row["duration_minutes"]):
                    add("error","invalid_recorded_duration","duration_minutes")
            elif table=="active_workouts":
                active.add((row["user_id"],identifier))
                if identifier in sessions:
                    add("warning","completed_session_still_active","session_id")
            elif table=="paused_workouts":
                if (row["user_id"],identifier) in active or identifier in sessions:
                    add("warning","duplicate_saved_session","session_id")

            if "revision" in row and not nonnegative_integer(row["revision"]):
                add("error","invalid_revision","revision")
            if table=="workout_previews" and not nonnegative_integer(row["seed"]):
                add("error","invalid_preview_seed","seed")
            for stamp in ("updated","updated_at","completed_at"):
                if row.get(stamp) is not None and not valid_timestamp(row[stamp]):
                    add("warning","invalid_timestamp",stamp)
            field=SNAPSHOTS.get(table)
            if not field or row.get(field) is None:
                continue
            snapshot,problem=decode_record(row[field])
            if problem:
                add("error",problem,field)
            elif table=="workout_previews":
                _inspect_preview(snapshot,add)
            elif table!="coach_records":
                counts=inspect_workout(snapshot,identifier,add)
                if table=="workouts" and counts is not None:
                    expected[identifier]=(count,counts)
        totals[table]=count

    if "workout_exercises" in shapes:
        for identifier,(row,counts) in expected.items():
            if counts!=actual[identifier]:
                report.add("warning","completed_set_summary_mismatch","workouts","plan_json",row)
    return report.result(reader.engine,totals)


def _project(value):
    if isinstance(value,dict):
        return {key:_project(item) for key,item in value.items() if key not in PRIVATE_FIELDS}
    if isinstance(value,list):
        return [_project(item) for item in value]
    if isinstance(value,bytes):
        return {"blob_bytes":len(value),"sha256":sha256(value).hexdigest()}
    if type(value) is float:
        if not isfinite(value):
            return {"invalid_number":True}
        if value.is_integer():
            return int(value)
    return value


def _canonical(row,columns):
    payload={}
    for key in columns:
        value=row.get(key)
        if key in JSON_COLUMNS and value is not None:
            decoded,problem=decode_record(value)
            value=decoded if not problem else {"unreadable_snapshot":problem,
                                               "digest":sha256(value.encode() if isinstance(value,str) else value).hexdigest()}
        payload[key]=_project(value)
    return tuple(
        sha256(json.dumps(payload[key],sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()).digest()
        for key in columns
    )


def _row_digests(reader,name,columns):
    rows={}
    repeated=Counter()
    for row in reader.rows(name):
        if name=="app_settings" and row.get("name")=="session_key":
            continue
        key=tuple(row[field] for field in TABLES[name].keys)
        if key in rows:
            repeated[key]+=1
        else:
            rows[key]=_canonical(row,columns)
    return rows,repeated


def compare_storage(before,after):
    """Return per-table counts without revealing record data or identifiers."""
    result={}
    for name,spec in TABLES.items():
        first,second=before.schema.get(name,set()),after.schema.get(name,set())
        if not (set(spec.required)<=first and set(spec.required)<=second):
            result[name]=dict(status="unavailable",missing_before=sorted(set(spec.required)-first),
                              missing_after=sorted(set(spec.required)-second))
            continue
        columns=[field for field in spec.columns if field in first and field in second]
        omitted=sorted((first^second)&set(spec.columns))
        left,repeated_before=_row_digests(before,name,columns)
        right,repeated_after=_row_digests(after,name,columns)
        uncertain=set(repeated_before)|set(repeated_after)
        removed=len(left.keys()-right.keys())
        added=len(right.keys()-left.keys())
        common = (left.keys() & right.keys())-uncertain
        changed_fields = Counter()
        changed = 0
        for key in common:
            if left[key] == right[key]:
                continue
            changed += 1
            changed_fields.update(field for field, old, new in zip(columns,left[key],right[key]) if old!=new)
        status="different" if removed or added or changed else "equivalent"
        if uncertain:
            status="ambiguous"
        result[name]=dict(status=status,scoped_columns=columns,omitted_columns=omitted,
                          before=len(left)+sum(repeated_before.values()),
                          after=len(right)+sum(repeated_after.values()),
                          duplicate_identities_before=len(repeated_before),
                          duplicate_identities_after=len(repeated_after),
                          added=added,removed=removed,changed=changed,changed_fields=dict(sorted(changed_fields.items())))
    return dict(version=1,before=before.engine,after=after.engine,tables=result,
                equivalent=all(row["status"]=="equivalent" and not row["omitted_columns"] for row in result.values()))

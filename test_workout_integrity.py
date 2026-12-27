from collections import Counter
from contextlib import closing,redirect_stdout
import copy
import io
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from check_lockin_integrity import main
from integrity_sources import (IntegritySourceError,file_identity,local_address,sqlite_snapshot,verify_identity)
from workout_integrity import audit_storage,compare_storage,decode_record,inspect_workout
from workout_storage import create_user,initialize_database,insert_completed_workout


def step(identity,ordinal,phase="main",position=0):
    return dict(key=f"{identity}:{ordinal}",exercise_id=identity,set_number=ordinal,total_sets=2,
                phase=phase,position=position,work_seconds=20,recovery_seconds=0,transition_seconds=5,seconds=25)


def plan(identifier="fixture"):
    return dict(session_id=identifier,revision=1,exercises=[dict(id=9,name="Example",sets=2,phase="main")],
                sequence=[step(9,1),step(9,2,position=1)],completed_set_keys=["9:1"],
                timed_set_keys=["9:1"],set_seconds={"9:1":20},current_key="9:2",
                clock=dict(phase="Workout",remaining=10,total=20))


def codes(snapshot,identifier="fixture"):
    issues=Counter()
    counts=inspect_workout(snapshot,identifier,lambda _,code,__:issues.update([code]))
    return counts,issues


def session_payload(identifier="fixture",snapshot=None,completed=1):
    return dict(session_id=identifier,date="2026-03-10",completed_at="2026-03-10T10:00:00Z",goal="balance",
                notes="test-only private text",completed=True,elapsed_seconds=20,
                plan=plan(identifier) if snapshot is None else snapshot,
                exercises=[dict(exercise_id=9,name="Example",sets_completed=completed,reps_completed=None,
                                duration_minutes=1,notes="private fixture exercise note")])


class SnapshotIntegrityTests(TestCase):
    def test_valid_workout_uses_persisted_order_and_progress(self):
        review=plan()
        before=copy.deepcopy(review)
        self.assertEqual(codes(review),(Counter({9:1}),Counter()))
        self.assertEqual(review,before)

    def test_stable_identity_and_ordinals(self):
        workout=plan()
        workout["sequence"][0]["key"]="9:3"
        workout["sequence"][1]["position"]=4
        _,findings=codes(workout)
        self.assertIn("set_key_mismatch",findings)
        self.assertIn("set_order_mismatch",findings)
        self.assertIn("set_position_mismatch",findings)
        self.assertIn("prescribed_set_count_mismatch",findings)

    def test_duplicate_and_unknown_set_references(self):
        workout=plan()
        workout["sequence"][1]=dict(workout["sequence"][0])
        workout["current_key"]="99:1"
        workout["completed_set_keys"]=["9:1","9:1","x"]
        workout["skipped_work"]={"9:1":10,"9:4":15}
        _,findings=codes(workout)
        for code in ("duplicate_set_key","unknown_current_set","duplicate_progress_key",
                     "unknown_progress_key","completed_and_skipped","prescribed_set_count_mismatch"):
            self.assertIn(code,findings)
        self.assertEqual(findings["unknown_progress_key"],2)

    def test_phase_and_work_prescription_checks_use_saved_cards(self):
        workout=plan()
        workout["sequence"][0]["phase"]="cooldown"
        workout["sequence"][1]["seconds"]=26
        workout["sequence"][1]["recovery_seconds"]=-1
        workout["sequence"][0]["seconds"]=100
        _,findings=codes(workout)
        self.assertIn("set_phase_mismatch",findings)
        self.assertIn("phase_order_mismatch",findings)
        self.assertIn("invalid_set_interval",findings)
        self.assertIn("interval_total_mismatch",findings)

    def test_bad_dynamic_values_do_not_become_zero_or_drop_other_checks(self):
        workout=plan()
        workout["set_dates"]={"9:1":"2026-02-29"}
        workout["set_seconds"]={"9:2":"20"}
        workout["clock"]=dict(phase="Rest",remaining=10,total=5,resume=dict(phase="Workout",remaining=-1,total=20))
        workout["timed_set_keys"].append("9:2")
        workout["revision"]=False
        _,findings=codes(workout)
        self.assertEqual(findings,Counter(invalid_set_date=1,invalid_elapsed_value=1,
                                         seconds_without_completed_set=1,invalid_clock_interval=1,
                                         invalid_rest_resume=1,timed_set_not_completed=1,invalid_revision=1))

    def test_legacy_without_sequence_is_reported_without_guessing_progress(self):
        workout=plan()
        del workout["sequence"]
        counts,findings=codes(workout)
        self.assertIsNone(counts)
        self.assertEqual(findings,Counter(legacy_sequence_absent=1))

    def test_saved_states_with_bad_fields_are_handled_independently(self):
        for value in (None,[],{},False,""):
            changed=plan()
            changed["clock"]=value
            changed["exercises"]=[dict(id=9,sets=False),dict(id=9,sets=2)]
            changed["completed_set_keys"]=[{},None]
            changed["skipped_work"]=[]
            _,findings=codes(changed,"other")
            for code in ("session_id_mismatch","invalid_set_key_list","invalid_progress_map",
                         "duplicate_snapshot_exercise","invalid_prescribed_sets"):
                self.assertIn(code,findings)

    def test_json_decoder_distinguishes_size_shape_and_constants(self):
        self.assertEqual(decode_record('{"a":1}'),({"a":1},""))
        for value in (None,True,'[]','{"revision":1,"revision":2}','{"value":NaN}','{"value":Infinity}',"{",b"\xff"):
            with self.subTest(value=value):
                self.assertEqual(decode_record(value),(None,"invalid_snapshot"))
        self.assertEqual(decode_record("x"*1_000_001),(None,"snapshot_size"))


class StorageIntegrityTests(TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root=Path(directory.name)
        self.database=self.root/"test.sqlite"
        initialize_database(self.database)
        self.owner=create_user("inspect_fixture","fixture-hash",self.database)

    def execute(self,sql,arguments=()):
        with closing(sqlite3.connect(self.database)) as connection,connection:
            connection.execute(sql,arguments)

    def add_workout(self,identifier="fixture",snapshot=None,completed=1):
        with closing(sqlite3.connect(self.database)) as connection,connection:
            insert_completed_workout(connection,session_payload(identifier,snapshot,completed),self.owner)

    def audit(self,examples=3):
        with sqlite_snapshot(self.database) as source:
            return audit_storage(source,example_limit=examples)

    def copy(self,name="other.sqlite"):
        destination=self.root/name
        with closing(sqlite3.connect(self.database)) as source, closing(sqlite3.connect(destination)) as target:
            source.backup(target)
        return destination

    def compare(self,other):
        with sqlite_snapshot(self.database) as first,sqlite_snapshot(other) as second:
            return compare_storage(first,second)

    def test_audit_refuses_writes_and_keeps_file_bytes_exact(self):
        self.add_workout()
        before=self.database.read_bytes()
        with sqlite_snapshot(self.database) as reader:
            with self.assertRaisesRegex(sqlite3.Error,"readonly"):
                reader.connection.execute("DELETE FROM workouts")
            report=audit_storage(reader)
        self.assertEqual(report["errors"],0,report)
        self.assertEqual(report["tables"]["workouts"],1)
        self.assertEqual(before,self.database.read_bytes())
        self.assertNotIn("private",json.dumps(report))

    def test_audit_detects_orphans_and_limits_issue_examples(self):
        for n in range(5):
            self.execute("""INSERT INTO workout_exercises(session_id,exercise_id,name,sets_completed,duration_minutes)
                            VALUES(?,?,?,?,?)""",(f"private-session-{n}",1,"fixture",1,1))
        report=self.audit(2)
        by_code={row["code"]:row for row in report["findings"]}
        self.assertEqual(by_code["missing_workout_link"]["count"],5)
        self.assertEqual(by_code["missing_workout_link"]["example_rows"],[1,2])
        self.assertEqual(by_code["sqlite_foreign_key"]["count"],5)
        self.assertNotIn("private-session",json.dumps(report))

    def test_disagreement_with_recorded_history_is_diagnostic_only(self):
        self.add_workout(completed=2)
        self.assertIn("completed_set_summary_mismatch",{item["code"] for item in self.audit()["findings"]})
        self.assertEqual(self.audit()["errors"],0)

    def test_owner_and_same_workout_in_active_and_paused(self):
        raw=json.dumps(plan(42))
        self.execute("INSERT INTO active_workouts VALUES(?,?,?,?)",(self.owner,"fixture",raw,"2026-03-10T10:00"))
        self.execute("INSERT INTO paused_workouts VALUES(?,?,?,?)",(self.owner,"fixture",raw,"2026-03-10T10:00"))
        issues={row["code"] for row in self.audit()["findings"]}
        self.assertIn("duplicate_saved_session",issues)
        self.assertIn("session_id_mismatch",issues)

    def test_legacy_shape_and_corrupt_json_are_distinct(self):
        self.add_workout(snapshot={})
        report=self.audit()
        self.assertIn("legacy_sequence_absent",{f["code"] for f in report["findings"]})
        self.execute("UPDATE workouts SET plan_json='['")
        report=self.audit()
        self.assertIn("invalid_snapshot",{f["code"] for f in report["findings"]})

    def test_preview_and_missing_schema_diagnostics_are_non_mutating(self):
        raw=json.dumps(dict(preferences=dict(duration=0,equipment="bar"),plan=[dict(id=9,sets=0)]))
        self.execute("INSERT INTO workout_previews VALUES(?,?,?,?,?)",(self.owner,5,-1,raw,"invalid"))
        report=self.audit()
        self.assertTrue({"invalid_preview_duration","invalid_preview_equipment","invalid_prescribed_sets",
                         "invalid_revision","invalid_timestamp"}.issubset({row["code"] for row in report["findings"]}))
        old=self.root/"old.sqlite"
        with closing(sqlite3.connect(old)) as db,db:
            db.execute("CREATE TABLE workouts(session_id TEXT)")
        with sqlite_snapshot(old) as reader:
            report=audit_storage(reader)
        findings={(row["table"],row["code"]) for row in report["findings"]}
        self.assertIn(("workouts","required_column_absent"),findings)
        self.assertIn(("users","table_absent"),findings)

    def test_equivalent_copy_ignores_local_keys_and_private_notes(self):
        self.add_workout()
        duplicate=self.copy()
        with closing(sqlite3.connect(duplicate)) as db,db:
            db.execute("UPDATE workouts SET notes='other local note'")
            db.execute("INSERT OR REPLACE INTO app_settings VALUES('session_key','different-local-key')")
            db.execute("UPDATE workouts SET plan_json=?",(json.dumps(plan(),sort_keys=True,indent=4),))
        report=self.compare(duplicate)
        self.assertTrue(report["equivalent"],report)
        self.assertNotIn("different-local-key",json.dumps(report))

    def test_parity_counts_added_changed_and_removed_rows(self):
        self.add_workout("left")
        self.add_workout("shared")
        duplicate=self.copy()
        with closing(sqlite3.connect(duplicate)) as db,db:
            db.execute("DELETE FROM workouts WHERE session_id='left'")
            db.execute("UPDATE workouts SET elapsed_seconds=35 WHERE session_id='shared'")
            insert_completed_workout(db,session_payload("right"),self.owner)
        report=self.compare(duplicate)
        workouts=report["tables"]["workouts"]
        self.assertFalse(report["equivalent"])
        self.assertEqual((workouts["added"],workouts["removed"],workouts["changed"]),(1,1,1))

    def test_parity_reports_field_names_and_counts_without_record_values(self):
        self.add_workout("fixture-1")
        self.add_workout("fixture-2")
        duplicate=self.copy()
        with closing(sqlite3.connect(duplicate)) as db,db:
            db.execute("UPDATE workouts SET elapsed_seconds=35")
            db.execute("UPDATE workouts SET goal='local marker' WHERE session_id='fixture-1'")
        row=self.compare(duplicate)["tables"]["workouts"]
        self.assertEqual(row["changed"],2)
        self.assertEqual(row["changed_fields"],{"elapsed_seconds":2,"goal":1})
        self.assertNotIn("local marker",json.dumps(row))

    def test_parity_distinguishes_nested_changes_from_json_formatting(self):
        self.add_workout()
        duplicate=self.copy()
        revised=plan()
        revised["clock"]["remaining"]=1
        revised["notes"]="fixture text omitted from comparison"
        with closing(sqlite3.connect(duplicate)) as db,db:
            db.execute("UPDATE workouts SET plan_json=?",(json.dumps(revised,indent=2),))
        row=self.compare(duplicate)["tables"]["workouts"]
        self.assertEqual(row["changed_fields"],{"plan_json":1})
        self.assertNotIn("fixture text",json.dumps(row))

    def test_copied_duplicate_keys_never_produce_false_parity(self):
        self.add_workout()
        duplicate=self.copy()
        with closing(sqlite3.connect(duplicate)) as db,db:
            db.execute("ALTER TABLE workouts RENAME TO saved_workouts")
            db.execute("CREATE TABLE workouts AS SELECT * FROM saved_workouts")
            db.execute("INSERT INTO workouts SELECT * FROM saved_workouts")
        diff=self.compare(duplicate)["tables"]["workouts"]
        self.assertEqual(diff["status"],"ambiguous")
        self.assertEqual((diff["before"],diff["after"],diff["duplicate_identities_after"]),(1,2,1))
        self.assertNotIn("fixture",json.dumps(diff))
        with sqlite_snapshot(duplicate) as source:
            report=audit_storage(source)
        self.assertTrue(any(issue["code"]=="duplicate_row_identity" for issue in report["findings"]))

    def test_missing_table_is_not_counted_as_an_equivalent_copy(self):
        duplicate=self.copy()
        with closing(sqlite3.connect(duplicate)) as db,db:
            db.execute("DROP TABLE workout_previews")
        report=self.compare(duplicate)
        self.assertFalse(report["equivalent"])
        self.assertEqual(report["tables"]["workout_previews"]["status"],"unavailable")

    def test_missing_file_is_not_created(self):
        path=self.root/"absent.sqlite"
        with self.assertRaises(IntegritySourceError), sqlite_snapshot(path):
            self.fail("missing source opened")
        self.assertFalse(path.exists())

    def test_checksum_detects_changed_backup_and_accepts_renaming(self):
        backup=self.copy()
        saved=file_identity(backup)
        manifest=self.root/"backup.json"
        manifest.write_text(json.dumps(saved),encoding="utf-8")
        renamed=backup.with_name("renamed.sqlite")
        backup.rename(renamed)
        self.assertTrue(verify_identity(renamed,manifest)["verified"])
        with renamed.open("ab") as target:
            target.write(b"x")
        with self.assertRaisesRegex(IntegritySourceError,"differs"):
            verify_identity(renamed,manifest)

    def test_manifest_rejects_nonempty_wal_and_bad_fields(self):
        backup=self.copy()
        wal=backup.with_name(backup.name+"-wal")
        wal.write_bytes(b"not a standalone backup")
        with self.assertRaisesRegex(IntegritySourceError,"WAL"):
            file_identity(backup)
        wal.unlink()
        manifest=self.root/"backup.json"
        for body in ('[]','{"version":1,"bytes":true,"sha256":"bad"}','a'*16385):
            manifest.write_text(body,encoding="utf-8")
            with self.assertRaises(IntegritySourceError):
                verify_identity(backup,manifest)

    def test_cli_manifest_verify_compare_and_audit_return_structured_status(self):
        self.add_workout()
        backup=self.copy()
        output=io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["manifest",str(backup)]),0)
        manifest=self.root/"backup.json"
        manifest.write_text(output.getvalue(),encoding="utf-8")
        with redirect_stdout(io.StringIO()) as result:
            self.assertEqual(main(["verify",str(backup),"--manifest",str(manifest)]),0)
        self.assertTrue(json.loads(result.getvalue())["backup"]["verified"])
        with redirect_stdout(io.StringIO()) as result:
            self.assertEqual(main(["compare","--before-sqlite",str(self.database),"--after-sqlite",str(backup)]),0)
        self.assertTrue(json.loads(result.getvalue())["equivalent"])
        with redirect_stdout(io.StringIO()) as result:
            self.assertEqual(main(["audit","--postgres-env","LOCKIN_FIXTURE_UNSET"]),2)
        self.assertIn("error",json.loads(result.getvalue()))

    def test_postgres_rejects_remote_implicit_and_non_postgres_urls(self):
        for url in ("postgresql://server.example:55000/fixture","postgresql://localhost/fixture",
                    "postgresql://localhost:55000/","sqlite://localhost:55000/fixture",
                    "postgresql://[::1]:bad/fixture"):
            with self.subTest(url=url),self.assertRaises(IntegritySourceError):
                local_address(url)
        self.assertEqual(local_address("postgresql://fixture@[::1]:55000/fixture").port,55000)

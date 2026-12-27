from contextlib import closing
from itertools import combinations, product
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from app import create_app
from database import connect
from history_review_source import recorded_card,saved_workout
from plan_comparison import common_order_size,compare_workouts,lookup_comparison,shared_fraction
from workout_storage import insert_completed_workout


def exercise(identifier,name,sets=2,phase="main",**fields):
    return dict(id=identifier,name=name,sets=sets,phase=phase,**fields)


def stored(session_id,cards=None,sequence=None,**fields):
    plan=None if cards is None else dict(exercises=cards,sequence=sequence,**fields.get("plan",{}))
    return saved_workout((session_id,"2026-03-05","balance",1,None,plan,fields.get("elapsed")),
                         tuple(fields.get("records",())))


def step(identifier,n,phase="main"):
    return dict(key=f"{identifier}:{n}",exercise_id=identifier,phase=phase,set_number=n)


class WorkoutComparisonTests(TestCase):
    def test_overlap_uses_ids_and_counts_distinct_exercises(self):
        a=stored("a",[exercise(1,"Previous name"),exercise(2,"Removed")])
        b=stored("b",[exercise(1,"New name"),exercise(3,"Added"),exercise(3,"Added")])
        report=compare_workouts(a,b)
        self.assertEqual(report["overlap"],dict(basis="planned",similarity=.3333,shared=1,added=1,
                                                removed=1,distinct_before=2,distinct_after=2))
        self.assertEqual([row["status"] for row in report["exercises"]],["added","removed","shared"])
        self.assertEqual(report["exercises"][-1]["title"],"New name")

    def test_legacy_comparison_uses_recorded_for_both_sides(self):
        a=stored("legacy",records=[recorded_card(1,"A",3,5)])
        b=stored("plan",[exercise(1,"A"),exercise(2,"B")],records=[recorded_card(1,"A",2,None)])
        report=compare_workouts(a,b)
        self.assertEqual(report["overlap"]["basis"],"recorded")
        self.assertEqual(report["overlap"]["similarity"],1)
        self.assertIsNone(report["card_order"])
        only=report["exercises"][0]
        self.assertEqual(only["completed_sets_delta"],-1)
        self.assertIsNone(only["planned_sets_delta"])

    def test_empty_and_unknown_data_remain_unknown(self):
        report=compare_workouts(stored("before"),stored("after"))
        self.assertIsNone(report["structure"]["changed"])
        self.assertIsNone(report["overlap"]["similarity"])
        self.assertIsNone(report["equipment"]["removed"])
        self.assertIsNone(report["durations"]["delta"]["estimate_seconds"])

    def test_equipment_comparison_is_a_set_and_preserves_no_equipment(self):
        a=stored("before",[exercise(1,"A",equipment=["bench","dumbbells"]),
                           exercise(2,"B",equipment=["bench"])])
        b=stored("after",[exercise(1,"A",equipment=[]),exercise(2,"B",equipment=["wall"])])
        self.assertEqual(compare_workouts(a,b)["equipment"],
                         dict(before=["bench","dumbbells"],after=["wall"],complete=True,
                              before_complete=True,after_complete=True,added=["wall"],removed=["bench","dumbbells"]))
        missing=compare_workouts(a,stored("old",[exercise(1,"A")]))["equipment"]
        self.assertFalse(missing["complete"])
        self.assertIsNone(missing["removed"])

    def test_duration_budget_estimate_and_elapsed_are_separate(self):
        a=stored("a",[exercise(1,"A")],plan=dict(duration=15,estimated_seconds=600,structure_mode="block"),
                 elapsed=200.5)
        b=stored("b",[exercise(1,"A")],plan=dict(duration=30,estimated_seconds=700,structure_mode="stagger"))
        report=compare_workouts(a,b)
        self.assertEqual(report["durations"]["delta"],
                         dict(budget_seconds=900,estimate_seconds=100,elapsed_seconds=None))
        self.assertEqual(report["structure"],dict(changed=True,before="block",after="stagger"))

    def test_reps_and_time_prescriptions_are_independent(self):
        a=stored("a",[exercise(1,"A",reps=8)])
        b=stored("b",[exercise(1,"A",3,hold_seconds=20)])
        row=compare_workouts(a,b)["exercises"][0]
        self.assertEqual(row["planned_sets_delta"],1)
        self.assertTrue(row["prescription_changed"])
        self.assertEqual(row["after"]["prescriptions"][0]["hold_seconds"],20)
        self.assertIsNone(row["after"]["prescriptions"][0]["reps"])

    def test_saved_schedule_comparison_respects_phase_and_instance_keys(self):
        cards=[exercise(1,"Warm",1,"warm-up"),exercise(2,"A"),exercise(3,"B"),
               exercise(4,"Cool",1,"cooldown")]
        first=[step(1,1,"warm-up"),step(2,1),step(2,2),step(3,1),step(3,2),step(4,1,"cooldown")]
        second=[step(1,1,"warm-up"),step(2,1),step(3,1),step(2,2),step(3,2),step(4,1,"cooldown")]
        report=compare_workouts(stored("a",cards,first),stored("b",cards,second))
        self.assertTrue(report["card_order"]["identical"])
        self.assertFalse(report["execution_order"]["identical"])
        phases=report["execution_order"]["phases"]
        self.assertEqual([row["reordered"] for row in phases],[0,1,0])
        self.assertEqual(phases[1]["shared"],4)
        self.assertEqual(phases[1]["in_same_order"],3)

    def test_missing_and_corrupt_schedules_are_not_regenerated(self):
        cards=[exercise(1,"A",1)]
        left=stored("a",cards,[step(1,1)])
        for old in (None,[],[step(1,1),step(1,1)],[step(1,2)],[step(2,1)],
                    [step(1,1,"cooldown")],[dict(exercise_id="1",set_number=1,phase="main")]):
            with self.subTest(sequence=old):
                self.assertIsNone(compare_workouts(left,stored("b",cards,old))["execution_order"])

    def test_unreliable_phase_order_and_keys_are_not_used_as_comparison_evidence(self):
        cards=[exercise(1,"A",2),exercise(2,"Cool",1,"cooldown")]
        ordered=[step(1,1),step(1,2),step(2,1,"cooldown")]
        good=stored("a",cards,ordered)
        malformed=[
            [ordered[0],ordered[2],ordered[1]],
            [ordered[1],ordered[0],ordered[2]],
            [dict(ordered[0],key="another:1"),*ordered[1:]],
            [dict(ordered[0],position=-1),*ordered[1:]],
        ]
        for sequence in malformed:
            with self.subTest(sequence=sequence):
                report=compare_workouts(good,stored("b",cards,sequence))
                self.assertIsNone(report["execution_order"])
                self.assertTrue(report["card_order"]["identical"])

    def test_lcs_matches_independent_subsequence_enumeration(self):
        words=[()] + [value for length in range(1,4) for value in product((1,2),repeat=length)]
        def subsets(word):
            return {subset for size in range(len(word)+1) for subset in combinations(word,size)}
        for first,second in product(words,repeat=2):
            self.assertEqual(common_order_size(first,second),
                             max(map(len,subsets(first)&subsets(second))))

    def test_similarity_and_deltas_are_symmetric(self):
        for left,right in (({1,2},{2}),(set(),{4}),({2,3,4},{4,5}),({1},{1})):
            self.assertEqual(shared_fraction(left,right),shared_fraction(right,left))
        first=stored("a",[exercise(1,"A",2)])
        second=stored("b",[exercise(1,"A",5)])
        self.assertEqual(compare_workouts(first,second)["exercises"][0]["planned_sets_delta"],3)
        self.assertEqual(compare_workouts(second,first)["exercises"][0]["planned_sets_delta"],-3)


class CompareApiTests(TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database=str(Path(directory.name)/"review.sqlite")
        self.app=create_app(dict(TESTING=True,DATABASE=self.database))
        self.one=self.app.test_client()
        self.two=self.app.test_client()

    def register(self,client,username):
        response=client.post("/api/auth/register",json=dict(username=username,password="test-review-password",
                                                             first_name="Review",last_name="Test"))
        self.assertEqual(response.status_code,201)
        with client.session_transaction() as session:
            return session["user_id"]

    def record(self,owner,identifier,name):
        with closing(connect(self.database)) as db,db:
            insert_completed_workout(db,dict(session_id=identifier,date="2026-03-05",completed_at="2026-03-05",
                goal="endurance",notes="private workout text",completed=True,
                plan=dict(exercises=[exercise(1,name,1,equipment=[])]),exercises=[]),owner)

    def test_compare_auth_scope_and_read_only_history(self):
        url="/api/history/review/compare?before=first&after=second"
        self.assertEqual(self.one.get(url).status_code,401)
        owner=self.register(self.one,"compare_owner")
        other=self.register(self.two,"compare_other")
        self.record(owner,"first","Movement A")
        self.record(owner,"second","Movement A")
        self.record(other,"other","Movement private")
        before=self.one.get("/api/history/first").json
        response=self.one.get(url)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json["overlap"]["shared"],1)
        self.assertEqual(response.headers["Cache-Control"],"private, no-store")
        self.assertNotIn("private workout text", response.get_data(as_text=True))
        self.assertEqual(self.two.get(url).status_code,404)
        self.assertEqual(self.one.get("/api/history/review/compare?before=first&after=other").status_code,404)
        self.assertEqual(self.one.get("/api/history/first").json,before)

    def test_duplicate_request_parameters_and_missing_ids(self):
        self.register(self.one,"compare_invalid")
        for suffix in ("?before=a&before=b&after=c","?before=x","?before=x&after=x","?before=%00&after=y"):
            self.assertEqual(self.one.get("/api/history/review/compare"+suffix).status_code,400)

    def test_read_failure_is_redacted(self):
        self.register(self.one,"compare_failure")
        with patch("plan_comparison.by_session_ids",side_effect=sqlite3.OperationalError("sensitive sql fragment")):
            response=self.one.get("/api/history/review/compare?before=a&after=b")
        self.assertEqual(response.status_code,503)
        self.assertNotIn("sensitive",response.get_data(as_text=True))

    def test_invalid_ids_never_open_a_database(self):
        with patch("plan_comparison.by_session_ids") as read:
            for first,second in (([],None), ("one","one"), ("x"*129,"two")):
                with self.assertRaises(ValueError):
                    lookup_comparison(self.database,1,first,second)
            read.assert_not_called()

from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zoneinfo import ZoneInfo

from app import create_app
from database import connect
from history_review_source import (ReviewLimitError, by_session_ids, in_local_days, planned_cards,
                                   recorded_card, saved_workout)
from history_window_review import compare_windows, parse_windows
from workout_storage import insert_completed_workout


def snapshot(*cards):
    return dict(exercises=list(cards))


def planned(identifier=1,name="Exercise",sets=3,**fields):
    return dict(id=identifier,name=name,sets=sets,phase="main",equipment=[],**fields)


def saved(identifier, timestamp, plan=None, rows=(), **fields):
    day=timestamp[:10]
    return saved_workout((identifier,day,"overall_fitness",fields.get("finished",True),timestamp,
                          plan,fields.get("elapsed")),tuple(rows),fields.get("zone"))


class WindowReviewTests(TestCase):
    def review(self, sessions, start="2026-03-10", end="2026-03-12"):
        return compare_windows(sessions,*parse_windows(start,end))

    def test_equal_calendar_windows_include_leap_day_and_boundary(self):
        current,previous=parse_windows("2024-03-01","2024-03-02")
        self.assertEqual(current.days,2)
        self.assertEqual(previous.payload(),dict(start="2024-02-28",end="2024-02-29",days=2))
        self.assertFalse(current.includes(date(2024,2,29)))
        self.assertTrue(previous.includes(date(2024,2,29)))

    def test_date_validation_and_prior_window_overflow(self):
        for start,end in (("bad","2026-01-01"),("2026-02-30","2026-03-01"),
                          ("20260101","2026-01-05"),("2026-02-02","2026-01-01"),
                          ("0001-01-01","0001-01-01"),("2024-01-01","2026-01-01")):
            with self.subTest(start=start,end=end),self.assertRaises(ValueError):
                parse_windows(start,end)

    def test_empty_windows_have_unknown_duration_and_target_ratio(self):
        result=self.review([])
        self.assertEqual(result["changes"],dict(sessions=0,workout_days=0,completed_sets=0))
        for name in ("current","previous"):
            self.assertIsNone(result[name]["elapsed_seconds"])
            self.assertIsNone(result[name]["comparable_sets"]["percent"])
            self.assertFalse(result[name]["activity"])
        self.assertEqual(result["exercises"],[])

    def test_renames_follow_exercise_id_and_keep_latest_title(self):
        new=saved("new","2026-03-10",snapshot(planned(4,"New title",4)),
                  [recorded_card(4,"New title",3,None)])
        old=saved("old","2026-03-08",snapshot(planned(4,"Old title",2)),
                  [recorded_card(4,"Old title",2,None)])
        review=self.review([old,new])
        self.assertEqual(len(review["exercises"]),1)
        move=review["exercises"][0]
        self.assertEqual((move["title"],move["exercise"],move["completed_delta"]),("New title","4",1))
        self.assertEqual(move["current"]["comparable_sets"],dict(actual=3,target=4,percent=75.0))
        self.assertEqual(move["previous"]["comparable_sets"]["percent"],100.0)

    def test_legacy_record_counts_without_inventing_a_target(self):
        history=saved("legacy","2026-03-10",None,[recorded_card(None,"Old movement",2,12)])
        report=self.review([history])
        self.assertEqual(report["current"]["completed_sets"],2)
        self.assertEqual(report["current"]["sessions_with_targets"],0)
        self.assertEqual(report["exercises"][0]["current"]["unmatched_sessions"],1)
        self.assertEqual(report["exercises"][0]["exercise"],"legacy:old movement")

    def test_fully_skipped_exercise_keeps_prescription(self):
        report=self.review([saved("skip","2026-03-11",snapshot(planned(2,"Skipped",3)))])
        self.assertEqual(report["exercises"][0]["current"]["comparable_sets"],
                         dict(actual=0,target=3,percent=0.0))
        self.assertEqual(report["current"]["sessions_with_targets"],1)

    def test_invalid_actual_does_not_create_a_zero_percent_outcome(self):
        row=recorded_card(3,"Example",False,10)
        workout=saved("bad","2026-03-12",snapshot(planned(3,"Example",5)),[row])
        report=self.review([workout])
        current=report["exercises"][0]["current"]
        self.assertEqual(current["prescribed_sets"],5)
        self.assertIsNone(current["comparable_sets"]["percent"])

    def test_elapsed_coverage_and_day_counts_are_separate(self):
        reports=self.review([saved("late","2026-03-11",elapsed=22.1),saved("early","2026-03-11"),
                             saved("lockin-judge-sample-01","2026-03-12",elapsed=0)])
        current=reports["current"]
        self.assertEqual((current["sessions"],current["workout_days"],current["measured_sessions"]),(3,2,2))
        self.assertEqual(current["elapsed_seconds"],22.1)
        self.assertEqual(current["sample_sessions"],1)
        self.assertEqual([item["sessions"] for item in current["activity"]],[2,1])

    def test_timezone_offsets_use_the_saved_completion_day(self):
        taipei=ZoneInfo("Asia/Taipei")
        workout=saved("cross","2026-03-09T18:00:00Z",zone=taipei)
        source=saved("fin","2026-03-08T10:00:00Z",dict(finished_at="2026-03-09T17:00:00Z"),zone=taipei)
        report=self.review([workout,source])
        self.assertEqual(report["current"]["sessions"],2)
        self.assertEqual(report["current"]["activity"],[dict(day="2026-03-10",sessions=2)])

    def test_malformed_old_snapshot_only_marks_unavailable_fields(self):
        fixture=dict(exercises=[None,{},dict(id=1,name="A",sets=3,equipment=[{}]),planned(2,"B")])
        cards=planned_cards(fixture)
        self.assertEqual(len(cards),2)
        self.assertIsNone(cards[0].equipment)
        self.assertEqual(cards[1].equipment,())
        self.assertEqual(planned_cards({"exercises":"old shape"}),())


class HistoryReviewApiTests(TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database=str(Path(directory.name)/"history.sqlite")
        self.app=create_app(dict(TESTING=True,DATABASE=self.database))
        self.client=self.app.test_client()
        self.other=self.app.test_client()

    def register(self,client,name):
        response=client.post("/api/auth/register",json=dict(username=name,password="fixture-history-pass",
                                                             first_name="Local",last_name="History"))
        self.assertEqual(response.status_code,201)
        with client.session_transaction() as session:
            return session["user_id"]

    def insert(self,owner,identifier,day):
        row=dict(session_id=identifier,date=day,completed_at=day,goal="accessibility",notes="private-note",
                 completed=True,elapsed_seconds=9,plan=snapshot(planned()),exercises=[
                     dict(exercise_id=1,name="Exercise",sets_completed=2,reps_completed=None,
                          duration_minutes=1,notes="private-exercise-note")])
        with closing(connect(self.database)) as connection,connection:
            insert_completed_workout(connection,row,owner)

    def url(self,start="2026-03-10",end="2026-03-12"):
        return f"/api/history/review/windows?start={start}&end={end}"

    def test_owner_scope_and_existing_contract(self):
        self.assertEqual(self.client.get(self.url()).status_code,401)
        owner=self.register(self.client,"history_owner")
        other=self.register(self.other,"history_other")
        self.insert(owner,"present","2026-03-10")
        self.insert(owner,"previous","2026-03-08")
        self.insert(other,"foreign","2026-03-11")
        before=self.client.get("/api/history").json
        response=self.client.get(self.url())
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.headers["Cache-Control"],"private, no-store")
        self.assertEqual(response.json["current"]["sessions"],1)
        self.assertEqual(response.json["previous"]["sessions"],1)
        self.assertNotIn("private-note",response.get_data(as_text=True))
        self.assertEqual(before,self.client.get("/api/history").json)
        self.assertEqual(self.other.get(self.url()).json["current"]["sessions"],1)
        self.assertEqual(by_session_ids(self.database,other,("present","previous")),{})

    def test_window_validation_and_redacted_read_failure(self):
        self.register(self.client,"bad_dates")
        self.assertEqual(self.client.get(self.url("2026-03-13","2026-03-11")).status_code,400)
        with patch("history_window_review.in_local_days",side_effect=sqlite3.OperationalError("internal table")):
            response=self.client.get(self.url())
        self.assertEqual(response.status_code,503)
        self.assertNotIn("internal table",response.get_data(as_text=True))

    def test_load_uses_coarse_range_then_local_day(self):
        owner=self.register(self.client,"local_user")
        self.insert(owner,"east", "2026-03-09T18:00:00Z")
        self.insert(owner,"west", "2026-03-10T15:00:00Z")
        day=date(2026,3,10)
        rows=in_local_days(self.database,owner,day,day,ZoneInfo("Asia/Tokyo"))
        self.assertEqual([row.session_id for row in rows],["east"])

    def test_range_limit_returns_a_clear_error_instead_of_partial_results(self):
        owner=self.register(self.client,"many_rows")
        self.insert(owner,"one","2026-03-10")
        self.insert(owner,"two","2026-03-11")
        with patch("history_review_source.MAX_SESSIONS",1):
            response=self.client.get(self.url())
        self.assertEqual(response.status_code,422)
        self.assertIn("shorter range",response.json["error"])

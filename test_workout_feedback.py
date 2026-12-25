from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app import build_recommendation, create_app
from recommendation import CANDIDATES, equipment_availability
from workout_feedback import no_workout_feedback, plan_feedback, saved_plan_feedback


LOW_BAR = dict(goal="accessibility", level="beginner", duration=15, equipment=["bar"])


class CoverageFeedbackTests(unittest.TestCase):
    def test_real_catalog_shortage_and_bodyweight_fallback(self):
        plan = build_recommendation(LOW_BAR, 3)
        coverage = equipment_availability(plan, **LOW_BAR)
        notice = plan_feedback(plan, coverage)
        self.assertEqual(notice["status"], "bodyweight_fallback")
        self.assertEqual(notice["reason"], "catalog_shortage")
        self.assertEqual(notice["title"], "Equipment unavailable")
        self.assertEqual(notice["severity"], "warning")
        self.assertEqual(notice["unavailable_equipment"], ["bar"])
        self.assertTrue(notice["bodyweight_fallback"])
        self.assertIn("No suitable Low Bar exercises", notice["message"])
        self.assertTrue(all(not e["equipment"] for e in plan))

    def test_one_suitable_exercise_and_full_or_unrequested_coverage_are_quiet(self):
        data = dict(LOW_BAR, goal="upper_body_strength", level="intermediate", duration=30)
        one = build_recommendation(data, 3)
        self.assertEqual(equipment_availability(one, **data)["items"]["bar"]["eligible"], 1)
        self.assertFalse(plan_feedback(one, equipment_availability(one, **data))["message"])
        for equipment in ([], ["dumbbells"]):
            prefs = dict(data, equipment=equipment)
            plan = build_recommendation(prefs, 3)
            coverage = equipment_availability(plan, **prefs)
            self.assertIn(coverage["status"], {"not_requested", "full"})
            self.assertFalse(plan_feedback(plan, coverage)["message"])

    def test_partial_with_multiple_used_types_and_dynamic_names(self):
        data = dict(LOW_BAR, goal="upper_body_strength", level="beginner", duration=60,
                    equipment=["dumbbells", "resistance_band", "bar"])
        plan = build_recommendation(data, 3)
        notice = plan_feedback(plan, equipment_availability(plan, **data))
        self.assertEqual(notice["title"], "Partial equipment match")
        self.assertEqual(notice["used_equipment"], ["dumbbells", "resistance_band"])
        self.assertEqual(notice["unavailable_equipment"], ["bar"])
        self.assertIn("Dumbbells and Resistance Band", notice["message"])
        self.assertFalse(notice["bodyweight_fallback"])

    def test_duration_proof_and_inconclusive_search_are_distinct(self):
        bodyweight = build_recommendation(LOW_BAR, 3)
        equipped = dict(CANDIDATES[0], equipment=["bar"], sets=4, work_seconds=240, reps=None)
        eligible = {phase: [equipped] if phase == "main" else [] for phase in ("warm-up", "main", "cooldown")}
        with patch("recommendation.phase_pools", return_value=eligible):
            limited = plan_feedback(bodyweight, equipment_availability(bodyweight, **LOW_BAR))
            self.assertEqual(limited["title"], "Limited equipment coverage")
            self.assertEqual(limited["unavailable_equipment"], [])
            self.assertIsNone(limited["suggested_action"])
            # Either could fit, although taking both would exceed the budget.
            eligible["main"] = [dict(equipped, id=i, work_seconds=130) for i in (201, 202)]
            uncertain = plan_feedback(bodyweight, equipment_availability(bodyweight, **LOW_BAR))
            self.assertEqual(uncertain["status"], "search_inconclusive")
            self.assertNotIn("No suitable", uncertain["message"])
            self.assertEqual(uncertain["unavailable_equipment"], [])

    def test_combined_limits_get_one_notice_and_a_precise_reason(self):
        prefs = dict(LOW_BAR, equipment=["bar", "wall", "chair", "bench"])
        plan = [dict(CANDIDATES[0], equipment=["wall"])]
        slow = dict(CANDIDATES[1], equipment=["bar"], work_seconds=1000)
        maybe = dict(CANDIDATES[2], equipment=["bench"])
        with patch("recommendation.phase_pools", return_value={"main": [slow, maybe]}):
            notice = plan_feedback(plan, equipment_availability(plan, **prefs))
        self.assertEqual(notice["title"], "Limited equipment coverage")
        self.assertEqual(notice["reason"], "mixed_equipment_limits")
        self.assertEqual(notice["unavailable_equipment"], ["chair"])
        self.assertIn("Bar", notice["message"])
        self.assertIn("Bench", notice["message"])
        self.assertIn("Wall", notice["message"])

    def test_no_plan_reason_and_legacy_saved_preferences(self):
        with patch("workout_feedback.phase_pools", return_value={"main": [], "warm-up": [], "cooldown": []}):
            self.assertEqual(no_workout_feedback("accessibility", "beginner", ["bar"])["reason"], "no_eligible_main")
        self.assertIsNone(saved_plan_feedback({"duration": None}))
        self.assertIsNone(saved_plan_feedback(dict(LOW_BAR, equipment=["obsolete_equipment"], exercises=[])))
        plan = build_recommendation(LOW_BAR, 3)
        restored = saved_plan_feedback(dict(LOW_BAR, equipment=["Low-Bar"], exercises=plan))
        self.assertEqual(restored["selected_equipment"], ["bar"])


class FeedbackApiTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        app = create_app({"TESTING": True, "DATABASE": str(Path(folder.name) / "test.sqlite")})
        self.client = app.test_client()
        account = self.client.post("/api/auth/register", json=dict(
            username="feedback_test", password="feedback-test-pass", first_name="Feedback", last_name="Test"))
        self.assertEqual(account.status_code, 201)

    def draft(self, preferences=LOW_BAR):
        with patch("app.secrets.randbits", return_value=3):
            response = self.client.post("/api/recommendations", json=preferences)
        self.assertEqual(response.status_code, 200)
        data = response.json
        return data, dict(preferences, recommendation_seed=data["recommendation_seed"],
                          preview_revision=data["preview_revision"])

    def test_invalid_configuration_and_empty_plan_are_distinct_errors(self):
        invalid = self.client.post("/api/recommendations", json=dict(LOW_BAR, equipment=["bar", "none"]))
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.json["feedback"]["status"], "invalid_configuration")
        with patch("app.build_recommendation", return_value=[]), patch("app.save_workout_preview") as save:
            empty = self.client.post("/api/recommendations", json=LOW_BAR)
            save.assert_not_called()
        self.assertEqual(empty.status_code, 422)
        self.assertEqual(empty.json["feedback"]["title"], "No matching workout found")
        self.assertEqual(empty.json["feedback"]["suggested_action"], "edit_preferences")
        self.assertNotIn("exercises", empty.json)

    def test_impossible_swap_and_server_error_preserve_draft(self):
        preferences = dict(LOW_BAR, goal="upper_body_strength", level="intermediate", duration=30)
        draft, request = self.draft(preferences)
        target = next(e["id"] for e in draft["exercises"] if e["equipment"] == ["bar"])
        none = self.client.post("/api/recommendations", json=dict(request, swaps=[target]))
        self.assertEqual(none.json["feedback"]["status"], "no_swap_alternative")
        self.assertEqual(none.json["feedback"]["reason"], "equipment_coverage_protected")
        self.assertEqual(none.json["feedback"]["message"], "No suitable alternative available.")
        with patch("app.save_workout_preview", side_effect=sqlite3.OperationalError("private database detail")):
            failure = self.client.post("/api/recommendations", json=dict(request, swaps=[draft["exercises"][0]["id"]]))
        self.assertEqual(failure.status_code, 500)
        self.assertEqual(failure.json["feedback"]["status"], "server_failure")
        self.assertNotIn("private database detail", failure.get_data(as_text=True))
        latest = self.client.get("/api/recommendations/3").json
        for key in ("exercises", "sequences", "preview_revision"):
            self.assertEqual(latest[key], draft[key])

    def test_swap_feedback_recalculates_and_stale_requests_do_not_mutate(self):
        prefs = dict(LOW_BAR, goal="upper_body_strength", level="intermediate", duration=30)
        # Use the existing catalog and Swap algorithm to verify the HTTP adapter.
        draft_plan = build_recommendation(dict(prefs, equipment=[]), 3)
        with patch("app.build_recommendation", return_value=draft_plan):
            draft, request = self.draft(prefs)
        self.assertEqual(draft["feedback"]["status"], "search_inconclusive")
        for e in draft_plan:
            response = self.client.post("/api/recommendations", json=dict(request, swaps=[e["id"]]))
            if response.status_code == 200 and response.json["feedback"]["used_equipment"]:
                break
            if response.status_code == 200:
                request["preview_revision"] = response.json["preview_revision"]
        else:
            self.fail("No existing plan slot gained Low Bar coverage")
        self.assertFalse(response.json["feedback"]["message"])
        stale = self.client.post("/api/recommendations", json=dict(request, swaps=[e["id"]]))
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.json["feedback"]["status"], "stale_revision")
        latest = self.client.get("/api/recommendations/3").json
        self.assertEqual(latest["feedback"], response.json["feedback"])
        self.assertEqual(latest["sequences"], response.json["sequences"])

    def test_active_workout_reload_recalculates_feedback_without_rescheduling(self):
        _, request = self.draft()
        started = self.client.post("/api/active-workout", json=request)
        self.assertEqual(started.status_code, 201)
        before = started.json["active_workout"]
        after = self.client.get("/api/active-workout").json["active_workout"]
        self.assertEqual(after["feedback"]["status"], "bodyweight_fallback")
        for key in ("sequence", "revision", "current_key", "completed_set_keys"):
            self.assertEqual(before[key], after[key])

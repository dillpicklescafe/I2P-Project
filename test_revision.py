from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import sqlite3
from unittest.mock import patch
import copy
import tempfile
import unittest
from pathlib import Path

from werkzeug.security import check_password_hash
from app import create_app
from exercises import exercises
from recommendation import build_sequence, recommend_workout, calculate_workout_duration
from workout_storage import get_user_by_username, recent_counts, initialize_database


class PlannerTests(unittest.TestCase):
    def test_rest_actions_validate_and_preserve_revisions(self):
        from app import update_active_workout_progress
        a, b = [dict(e, sets=4, phase="main", level="beginner", body_area=[m])
                for e, m in zip(exercises[:2], ["arms", "legs"])]
        seq = build_sequence([a, b])
        rest_index = next(i for i, step in enumerate(seq) if step.get("recovery_kind") == "optional")
        after = seq[rest_index]["key"]
        base = dict(session_id="session", revision=4, exercises=[a,b], structure_mode="stagger",
                    sequence=seq, timing_version=2, completed_set_keys=[s["key"] for s in seq[:rest_index+1]],
                    current_key=seq[rest_index+1]["key"], clock=dict(phase="Rest", remaining=15, total=15, ready=5, after=after))
        request = dict(session_id="session", revision=4, structure_mode="stagger", notes="",
                       completed_set_keys=base["completed_set_keys"], current_key=base["current_key"],
                       clock=dict(phase="Rest", remaining=10, total=15, ready=5, after=after))
        extended = update_active_workout_progress(base, {**request, "rest_action":"extend"})
        self.assertEqual(extended["clock"]["remaining"], 25)
        self.assertEqual(extended["clock"]["total"], 30)
        self.assertEqual(extended["estimated_seconds"], sum(s["seconds"] for s in seq) + 15)
        extended["revision"] = 5
        skipped = update_active_workout_progress(extended, {**request, "revision":5,
            "clock":dict(phase="Rest", remaining=20, total=30, ready=5, after=after), "rest_action":"skip"})
        self.assertEqual(skipped["clock"]["phase"], "Get Ready")
        self.assertEqual(skipped["rest_events"][after]["actual_seconds"], 10)
        self.assertEqual(skipped["estimated_seconds"], sum(s["seconds"] for s in seq) - 5)
        required = {**base, "sequence":[{**s, "recovery_kind":"required"} for s in seq]}
        skipped_required = update_active_workout_progress(required, {**request, "rest_action":"skip"})
        self.assertEqual(skipped_required["rest_events"][after]["status"], "skipped")
        self.assertEqual(skipped_required["clock"]["phase"], "Get Ready")
        from workout_storage import WorkoutConflict
        with self.assertRaises(WorkoutConflict):
            update_active_workout_progress(extended, {**request, "rest_action":"skip"})
        # An out-of-order selection can return to an earlier unfinished set.
        after = seq[rest_index]["key"]
        out_of_order = {**base, "completed_set_keys":[after], "current_key":seq[0]["key"],
                        "clock":{**base["clock"], "after":after}}
        changed = {**request, "completed_set_keys":[after], "current_key":seq[0]["key"],
                   "clock":{**request["clock"], "after":after}, "rest_action":"skip"}
        resumed = update_active_workout_progress(out_of_order, changed)
        self.assertEqual(resumed["rest_events"][after]["status"], "skipped")
        self.assertEqual(resumed["clock"]["after"], after)

    def test_round_robin_unequal_and_block(self):
        a, b = [dict(e, sets=n, phase="main") for e, n in zip(exercises[:2], [3, 2])]
        for sets, expected in [(2, ["1:1", "2:1", "1:2", "2:2"]),
                               (3, ["1:1", "2:1", "1:2", "2:2", "1:3"])]:
            a["sets"] = sets
            steps = build_sequence([a, b])
            self.assertEqual([s["key"] for s in steps], expected)
            self.assertEqual(steps[-1]["seconds"], steps[-1]["work_seconds"])
            self.assertTrue(all(s["transition_seconds"] == (5 if s["exercise_id"] != n["exercise_id"] else 0) for s,n in zip(steps,steps[1:])))
        self.assertEqual([s["key"] for s in build_sequence([a, b], "block")],
                         ["1:1", "1:2", "1:3", "2:1", "2:2"])
        self.assertEqual(len(build_sequence([a])), 3)

    def test_rest_groups_and_explicit_rest(self):
        a, b = [dict(e, sets=4, phase="main", level="beginner", body_area=["arms"], equipment=[])
                for e in exercises[:2]]
        for mode in ("block", "stagger"):
            with self.subTest(mode=mode):
                steps = build_sequence([a, b], mode)
                self.assertEqual([i + 1 for i, step in enumerate(steps) if step["recovery_seconds"]], [3, 6])
                self.assertTrue(all(step.get("recovery_kind") == "optional" for step in steps if step["recovery_seconds"]))
                self.assertEqual([step["transition_seconds"] for step in steps], [5] * 7 + [0])
                self.assertTrue(all(step["seconds"] == step["work_seconds"] + step["recovery_seconds"]
                                    + step["transition_seconds"] for step in steps))
        short = build_sequence([dict(a, sets=4)])
        self.assertEqual([step["recovery_seconds"] for step in short], [0, 15, 0, 0])
        a["rest_seconds"] = 30
        self.assertEqual(build_sequence([a,b])[0]["recovery_seconds"], 30)
        self.assertEqual(build_sequence([a,b], "block")[0]["recovery_kind"], "required")
        loaded = dict(a, rest_seconds=None, level="intermediate", type="strength", equipment=["dumbbells"])
        self.assertEqual(build_sequence([loaded], "block")[0]["recovery_kind"], "required")
        light_advanced = dict(a, rest_seconds=None, level="advanced", type="mobility")
        self.assertEqual(build_sequence([light_advanced], "block")[0]["recovery_seconds"], 0)

    def test_preview_swaps_and_invalid_ids(self):
        from app import build_recommendation
        prefs = dict(goal="cardio", equipment=[], duration=30, level="intermediate")
        before = build_recommendation(prefs, 17)
        after = build_recommendation({**prefs, "swaps":[before[0]["id"]]}, 17)
        self.assertNotEqual(before[0]["id"], after[0]["id"])
        self.assertEqual(before[1:], after[1:])
        self.assertEqual(after[0]["phase"], before[0]["phase"])
        self.assertEqual(after[0]["level"], before[0]["level"])
        self.assertLessEqual(calculate_workout_duration(after), prefs["duration"])
        with self.assertRaises(ValueError):
            build_recommendation({**prefs,"swaps":[-1]}, 17)

    def test_prescriptions_and_total(self):
        for e in exercises:
            steps = build_sequence([e])
            self.assertEqual(sum(s["seconds"] for s in steps), round(calculate_workout_duration([e]) * 60))
            self.assertGreater(steps[0]["work_seconds"], 0)
            if e["hold_seconds"] or e["work_seconds"]:
                self.assertEqual(steps[0]["work_seconds"], e["hold_seconds"] or e["work_seconds"])
            if e["rest_seconds"] and len(steps) > 1:
                self.assertGreaterEqual(steps[0]["recovery_seconds"], e["rest_seconds"])

    def test_seed_history_and_progression(self):
        args = ("upper_body_strength", "advanced", ["dumbbells", "bench"], 60)
        original = copy.deepcopy(exercises)
        plan = recommend_workout(*args, random_seed=17)
        self.assertEqual(plan, recommend_workout(*args, random_seed=17))
        self.assertNotEqual(plan, recommend_workout(*args, random_seed=3))
        history = {e["id"]: 5 for e in plan}
        varied = recommend_workout(*args, random_seed=17, history=history)
        self.assertLess(sum(e["id"] in history for e in varied), len(plan))
        main = plan[1:-1]
        self.assertGreaterEqual(sum(e["level"] == "advanced" for e in main), 2)
        self.assertLessEqual(sum(e["id"] in (32, 75, 154) for e in main), 1)
        levels = [e["level"] for e in main]
        self.assertLess(levels.index("intermediate"), levels.index("advanced"))
        self.assertEqual(main[-1]["level"], "intermediate")
        self.assertGreater(len({e["movement_type"] for e in main}), 1)
        self.assertGreater(len({tuple(e["body_area"]) for e in main}), 1)
        plan[0]["instructions"].clear()
        self.assertEqual(exercises, original)

    def test_missing_phase_and_insufficient_time(self):
        args = ("upper_body_strength", "beginner", ["wall"], 15)
        with patch("recommendation.CANDIDATES", tuple(e for e in exercises if e["movement_type"] != "stretch")):
            self.assertEqual(recommend_workout(*args, random_seed=1), [])
        self.assertEqual(recommend_workout("first_pushup", "beginner", [], 1), [])

    def test_every_candidate_has_valid_metadata(self):
        from recommendation import valid_metadata
        self.assertTrue(all(valid_metadata(e) for e in exercises))
        for field, invalid in (("level", "unknown"), ("equipment", ["unknown"]), ("sets", 0),
                               ("reps", -1), ("duration", -1), ("movement_type", "")):
            self.assertFalse(valid_metadata({**exercises[0], field: invalid}))



class TimedProgressTests(unittest.TestCase):
    def test_timed_progress_rejects_reps_and_preserves_legacy_writes(self):
        from app import update_active_workout_progress
        plan = recommend_workout("cardio", "beginner", [], 15, random_seed=3)
        workout = {"exercises": plan, "completed_set_keys": [], "structure_mode": "block",
                   "session_id": "test-plan", "revision": 0}
        rep = next(f"{e['id']}:1" for e in plan if e["reps"] is not None)
        timed = next(f"{e['id']}:1" for e in plan if e["reps"] is None)
        update = {"session_id": "test-plan", "revision": 0, "structure_mode": "block",
                  "completed_set_keys": [rep, timed]}
        with self.assertRaises(ValueError):
            update_active_workout_progress(workout, {**update, "timed_set_keys": [rep]})
        saved = update_active_workout_progress(workout, {**update, "timed_set_keys": [timed]})
        self.assertEqual(saved["timed_set_keys"], [timed])
        self.assertEqual(update_active_workout_progress(saved, update)["timed_set_keys"], [timed])
        self.assertEqual(update_active_workout_progress(saved, {**update, "completed_set_keys": [rep]})["timed_set_keys"], [])


class RestartTests(unittest.TestCase):
    def test_rest_controls_round_trip_and_skip_required_recovery(self):
        with tempfile.TemporaryDirectory() as directory, patch("app.secrets.randbits", return_value=1):
            path = str(Path(directory) / "rest.db")
            client = create_app({"TESTING":True,"DATABASE":path}).test_client()
            client.post("/api/auth/register", json=dict(username="rest_test", password="test-password", first_name="Test", last_name="User"))
            payload = dict(goal="cardio",level="beginner",duration=15,equipment=[])
            preview = client.post("/api/recommendations", json=payload).json
            w = client.post("/api/active-workout", json={**payload,
                "recommendation_seed":preview["recommendation_seed"]}).json["active_workout"]
            seq = w["sequence"]
            required = next(i for i,s in enumerate(seq[:-1]) if s.get("recovery_kind") == "required")
            optional = next(i for i,s in enumerate(seq[:-1]) if s.get("recovery_kind") == "optional")
            def checkpoint(index, revision):
                step = seq[index]
                return dict(session_id=w["session_id"], revision=revision, structure_mode="stagger", notes="",
                    completed_set_keys=[s["key"] for s in seq[:index+1]], current_key=seq[index+1]["key"],
                clock=dict(phase="Rest",remaining=step["recovery_seconds"],total=step["recovery_seconds"],ready=step["transition_seconds"],after=step["key"]))
            request = checkpoint(required, 0)
            self.assertEqual(client.put("/api/active-workout", json=request).status_code, 200)
            request["revision"] = 1
            skipped_required = client.put("/api/active-workout", json={**request,"rest_action":"skip"})
            self.assertEqual(skipped_required.status_code, 200, skipped_required.json)
            self.assertEqual(skipped_required.json["active_workout"]["rest_events"][seq[required]["key"]]["status"], "skipped")
            request = checkpoint(optional, 2)
            self.assertEqual(client.put("/api/active-workout", json=request).status_code, 200)
            request["revision"] = 3
            result = client.put("/api/active-workout", json={**request,"rest_action":"extend"})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json["active_workout"]["clock"]["total"], request["clock"]["total"] + 15)
            self.assertEqual(client.put("/api/active-workout", json={**request,"rest_action":"extend"}).status_code, 409)
            saved = client.get("/api/active-workout").json["active_workout"]
            self.assertEqual(saved["clock"], result.json["active_workout"]["clock"])
            request.update(revision=4, clock=saved["clock"])
            result = client.put("/api/active-workout", json={**request,"rest_action":"skip"})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json["active_workout"]["rest_events"][seq[optional]["key"]]["status"], "skipped")
            self.assertEqual(client.get("/api/active-workout").json["active_workout"]["clock"], result.json["active_workout"]["clock"])

    def test_skip_added_recovery_resumes_work_and_excludes_unused_time(self):
        with tempfile.TemporaryDirectory() as directory, patch("app.secrets.randbits", return_value=3):
            client = create_app({"TESTING": True, "DATABASE": str(Path(directory) / "skip_added.db")}).test_client()
            client.post("/api/auth/register", json=dict(username="skip_added", password="test-password",
                                                         first_name="Test", last_name="User"))
            active = client.post("/api/active-workout", json=dict(goal="overall_fitness", level="beginner",
                                 duration=30, equipment=[], continue_mode="auto")).json["active_workout"]
            step = active["sequence"][0]
            work = dict(phase="Workout", remaining=13, total=step["work_seconds"], ready=0)
            payload = dict(session_id=active["session_id"], structure_mode="stagger", notes="",
                           current_key=step["key"], completed_set_keys=[], revision=0)
            started = client.put("/api/active-workout", json={**payload, "clock": work})
            self.assertEqual(started.status_code, 200, started.json)
            active = started.json["active_workout"]
            added = client.put("/api/active-workout", json={**payload, "revision": active["revision"],
                                     "clock": work, "rest_action": "add"})
            self.assertEqual(added.status_code, 200, added.json)
            resting = added.json["active_workout"]
            skip_clock = {**resting["clock"], "remaining": 5}
            skipped = client.put("/api/active-workout", json={**payload, "revision": resting["revision"],
                                      "clock": skip_clock, "rest_action": "skip_added"})
            self.assertEqual(skipped.status_code, 200, skipped.json)
            result = skipped.json["active_workout"]
            self.assertEqual(result["clock"], work)
            self.assertEqual(result["added_rest"], {step["key"]: 10})
            self.assertEqual(result["estimated_seconds"], active["estimated_seconds"] + 10)

    def test_opening_clock_and_preview_use_the_same_schedule(self):
        with tempfile.TemporaryDirectory() as directory, patch("app.secrets.randbits", return_value=1):
            client = create_app({"TESTING": True, "DATABASE": str(Path(directory) / "opening.db")}).test_client()
            client.post("/api/auth/register", json=dict(username="opening", password="test-password",
                                                        first_name="Test", last_name="User"))
            for mode, continuation in (("stagger", "auto"), ("block", "manual")):
                payload = dict(goal="overall_fitness", level="beginner", duration=30, equipment=[],
                               structure_mode=mode, continue_mode=continuation)
                preview = client.post("/api/recommendations", json=payload).json
                active = client.post("/api/active-workout",
                                     json={**payload, "recommendation_seed": preview["recommendation_seed"]}).json["active_workout"]
                self.assertEqual(active["sequence"], preview["sequences"][mode])
                self.assertEqual(preview["estimated_seconds"], active["estimated_seconds"])
                opening = 5 if continuation == "auto" else 0
                self.assertEqual(active["estimated_seconds"], sum(s["seconds"] for s in active["sequence"]) + opening)
                self.assertEqual(active["opening_ready_seconds"], opening)
                if opening:
                    self.assertEqual(active["clock"], dict(phase="Get Ready", remaining=5, total=5, ready=0))
                    self.assertEqual(client.get("/api/active-workout").json["active_workout"]["clock"], active["clock"])
                else:
                    self.assertIsNone(active.get("clock"))
                result = client.delete("/api/active-workout", json=dict(session_id=active["session_id"], revision=active["revision"]))
                self.assertEqual(result.status_code, 200)

    def test_added_rest_and_skipped_set_survive_reload_and_save(self):
        with tempfile.TemporaryDirectory() as directory, patch("app.secrets.randbits", return_value=3):
            app = create_app({"TESTING": True, "DATABASE": str(Path(directory) / "controls.db")})
            client = app.test_client()
            client.post("/api/auth/register", json=dict(username="controls", password="test-password",
                                                         first_name="Test", last_name="User"))
            active = client.post("/api/active-workout", json=dict(goal="overall_fitness", level="beginner",
                                 duration=30, equipment=[], continue_mode="auto")).json["active_workout"]
            step = active["sequence"][0]
            key = step["key"]
            work = dict(phase="Workout", remaining=13, total=step["work_seconds"], ready=0)
            payload = dict(session_id=active["session_id"], structure_mode="stagger", notes="",
                           current_key=key, completed_set_keys=[], clock=work, revision=0)
            # Auto starts with the server-persisted five-second Get Ready clock.
            # Model its automatic expiry before testing controls that apply to work.
            started = client.put("/api/active-workout", json={**payload, "clock": work})
            self.assertEqual(started.status_code, 200, started.json)
            active = started.json["active_workout"]
            payload["revision"] = active["revision"]
            response = client.put("/api/active-workout", json={**payload, "rest_action": "add"})
            self.assertEqual(response.status_code, 200, response.json)
            resting = response.json["active_workout"]
            self.assertEqual(resting["clock"]["resume"], work)
            self.assertEqual(resting["estimated_seconds"], active["estimated_seconds"] + 15)
            self.assertEqual(client.put("/api/active-workout", json={**payload, "rest_action": "add"}).status_code, 409)
            self.assertEqual(client.get("/api/active-workout").json["active_workout"]["clock"], resting["clock"])
            extension = client.put("/api/active-workout", json={**payload, "clock": resting["clock"],
                                   "revision": resting["revision"], "rest_action": "extend_added"})
            self.assertEqual(extension.status_code, 200, extension.json)
            self.assertEqual(extension.json["active_workout"]["clock"]["total"], 30)
            resumed = client.put("/api/active-workout", json={**payload, "revision": extension.json["active_workout"]["revision"]})
            self.assertEqual(resumed.status_code, 200, resumed.json)
            skipped = client.put("/api/active-workout", json={**payload, "revision": resumed.json["active_workout"]["revision"], "rest_action": "skip_work"})
            self.assertEqual(skipped.status_code, 200, skipped.json)
            result = skipped.json["active_workout"]
            self.assertEqual(result["completed_set_keys"], [])
            self.assertEqual(result["skipped_work"], {key: 13})
            self.assertNotEqual(result["current_key"], key)
            self.assertEqual(result["estimated_seconds"], active["estimated_seconds"] + 30 - 13)
            finished = {**payload, "revision": result["revision"], "current_key": result["current_key"],
                        "completed_set_keys": [row["key"] for row in result["sequence"][1:]]}
            self.assertEqual(client.put("/api/active-workout", json=finished).status_code, 200)
            finished["revision"] += 1
            self.assertEqual(client.post("/api/workouts", json=finished).status_code, 201)
            self.assertEqual(client.post("/api/workouts", json=finished).status_code, 200)
            history = client.get("/api/history").json
            self.assertEqual(len(history), 1)
            self.assertEqual(history[0]["total_sets"], len(result["sequence"]) - 1)
            path = "/api/history/" + active["session_id"]
            self.assertEqual(client.patch(path + "/feedback", json={"feedback": "Comfortable"}).status_code, 200)
            self.assertEqual(client.get(path).json["plan"]["feedback"], "Comfortable")
            other = app.test_client()
            other.post("/api/auth/register", json=dict(username="other_controls", password="test-password",
                                                        first_name="Other", last_name="User"))
            self.assertEqual(other.patch(path + "/feedback", json={"feedback": "Easy"}).status_code, 404)

    def test_skipping_every_set_records_zero_performed_sets(self):
        with tempfile.TemporaryDirectory() as directory:
            client = create_app({"TESTING": True, "DATABASE": str(Path(directory) / "skip.db")}).test_client()
            client.post("/api/auth/register", json=dict(username="skip_all", password="test-password",
                                                        first_name="Test", last_name="User"))
            active = client.post("/api/active-workout", json=dict(goal="overall_fitness", level="beginner",
                                                                 duration=15, equipment=[], continue_mode="auto")).json["active_workout"]
            def progress(clock):
                return dict(session_id=active["session_id"], revision=active["revision"],
                            structure_mode=active["structure_mode"], current_key=active["current_key"],
                            completed_set_keys=[], clock=clock)
            for step in active["sequence"]:
                clock = dict(phase="Workout", remaining=step["work_seconds"], total=step["work_seconds"], ready=0)
                response = client.put("/api/active-workout", json=progress(clock))
                self.assertEqual(response.status_code, 200, response.json)
                active = response.json["active_workout"]
                response = client.put("/api/active-workout", json={**progress(clock), "rest_action": "skip_work"})
                self.assertEqual(response.status_code, 200, response.json)
                active = response.json["active_workout"]
            saved = client.post("/api/workouts", json=progress(active["clock"]))
            self.assertEqual(saved.status_code, 201, saved.json)
            self.assertEqual(client.get("/api/history").json[0]["total_sets"], 0)
            detail = client.get("/api/history/" + active["session_id"]).json
            self.assertEqual(detail["exercises"], [])
            self.assertEqual(len(detail["plan"]["skipped_work"]), len(active["sequence"]))

    def test_profile_preferences_are_validated_and_isolated(self):
        from recommendation import get_available_goals, get_available_equipment
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "profiles.db")
            app = create_app({"TESTING":True, "DATABASE":path})
            first, second = app.test_client(), app.test_client()
            for client, name in [(first,"profile_one"),(second,"profile_two")]:
                self.assertEqual(client.post("/api/auth/register", json={"username":name,"password":"test-password", "first_name":"Test", "last_name":"User"}).status_code, 201)
            values = dict(goal=get_available_goals()[0], level="beginner", duration=30, structure_mode="stagger",
                continue_mode="auto", equipment=get_available_equipment()[:1], theme="dark",
                audio=dict(voice="guided", effects=False, music=True, volume=.65, shuffle=False, loop=False, track=0))
            self.assertEqual(first.put("/api/profile/preferences", json={**values, "equipment": ["Low-Bar"]}).status_code, 200)
            self.assertEqual(second.get("/api/profile/preferences").json["preferences"], {})
            changed = {**values,"theme":"light","equipment":[],"goal":""}
            self.assertEqual(second.put("/api/profile/preferences", json=changed).status_code, 200)
            self.assertEqual(first.get("/api/profile/preferences").json["preferences"], values)
            self.assertEqual(second.put("/api/profile/preferences", json={**changed,"equipment":["invalid"]}).status_code, 400)
            self.assertEqual(second.get("/api/profile/preferences").json["preferences"], changed)
            self.assertEqual(app.test_client().get("/api/profile/preferences").status_code, 401)
            reopened = create_app({"TESTING":True, "DATABASE":path}).test_client()
            self.assertEqual(reopened.post("/api/auth/login", json={"username":"profile_one","password":"test-password"}).status_code, 200)
            self.assertEqual(reopened.get("/api/profile/preferences").json["preferences"], values)

    def test_restart_clients_conflicts_completion_and_redo(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "persistent.db")
            config = {"TESTING": True, "DATABASE": path}
            first = create_app(config).test_client()
            profile = dict(username="test_reader", password="fictional-test-only", first_name="Example", last_name="Test")
            user = first.post("/api/auth/register", json=profile).json["user"]
            stored = get_user_by_username(profile["username"], path)
            self.assertNotEqual(profile["password"], stored["password_hash"])
            self.assertTrue(check_password_hash(stored["password_hash"], profile["password"]))
            prefs = dict(goal="cardio", level="intermediate", equipment=[], duration=30)
            w = first.post("/api/active-workout", json=prefs).json["active_workout"]
            progress = dict(session_id=w["session_id"], revision=0, structure_mode="stagger",
                            completed_set_keys=[w["sequence"][0]["key"]])
            progress.update(continue_mode="auto", clock={"phase":"Rest","total":15,"remaining":1,"ready":5})
            self.assertEqual(first.put("/api/active-workout", json={**progress,"continue_mode":"unknown"}).status_code, 400)
            self.assertEqual(first.put("/api/active-workout", json={**progress,"clock":{**progress["clock"], "remaining":16}}).status_code, 400)
            self.assertEqual(first.put("/api/active-workout", json=progress).status_code, 200)
            initialize_database(path)
            second_app = create_app(config)
            reopened = second_app.test_client()
            reopened.set_cookie("session", first.get_cookie("session").value)
            self.assertEqual(reopened.get("/api/auth/me").json["user"], user)
            other = second_app.test_client()
            self.assertEqual(other.post("/api/auth/login", json={**profile, "password":"incorrect"}).status_code, 401)
            self.assertEqual(other.post("/api/auth/login", json=profile).status_code, 200)
            w = other.get("/api/active-workout").json["active_workout"]
            self.assertEqual(w["clock"], progress["clock"])
            self.assertEqual(w["continue_mode"], "auto")
            self.assertEqual(w["completed_set_keys"], progress["completed_set_keys"])
            self.assertEqual(other.put("/api/active-workout", json=progress).status_code, 409)
            self.assertEqual(other.post("/api/active-workout", json=prefs).status_code, 409)
            progress["revision"] = 1
            self.assertEqual(other.post("/api/workouts", json=progress).status_code, 400)
            progress["completed_set_keys"] = ["99999:1"]
            self.assertEqual(other.put("/api/active-workout", json=progress).status_code, 400)
            progress["completed_set_keys"] = [s["key"] for s in w["sequence"]]
            self.assertEqual(other.post("/api/workouts", json=progress).status_code, 400)
            progress = other.put("/api/active-workout", json=progress).json["active_workout"]
            self.assertEqual(other.post("/api/workouts", json=progress).status_code, 201)
            self.assertEqual(first.post("/api/workouts", json=progress).status_code, 200)
            self.assertEqual(first.put("/api/active-workout", json=progress).status_code, 404)
            self.assertEqual(first.get("/api/history").json, other.get("/api/history").json)
            row, = first.get("/api/history").json
            self.assertEqual(row["total_sets"], len(w["sequence"]))
            self.assertGreaterEqual(row["elapsed_seconds"], 0)
            self.assertAlmostEqual(row["total_duration"], w["estimated_seconds"] / 60)
            self.assertEqual(row["total_exercises"], len(w["exercises"]))
            self.assertIsNone(first.get("/api/active-workout").json["active_workout"])
            self.assertTrue(recent_counts(user["id"], path))
            stranger = second_app.test_client()
            private = stranger.post("/api/auth/register", json={**profile,"username":"another_reader"}).json["user"]
            self.assertFalse(recent_counts(private["id"], path))
            self.assertEqual(stranger.post("/api/workouts", json=progress).status_code, 409)
            self.assertEqual(stranger.get("/api/history/" + w["session_id"]).status_code, 404)
            redo = first.post("/api/history/" + w["session_id"] + "/redo").json["active_workout"]
            self.assertEqual(redo["sequence"], w["sequence"])
            self.assertEqual(redo["completed_set_keys"], [])
            self.assertNotEqual(redo["session_id"], w["session_id"])
            self.assertEqual(second_app.test_client().delete("/api/active-workout", json=redo).status_code, 401)
            self.assertEqual(stranger.delete("/api/active-workout", json=redo).status_code, 409)
            self.assertEqual(first.delete("/api/active-workout", json={**redo, "revision":9}).status_code, 409)
            self.assertEqual(first.delete("/api/active-workout", json=redo).status_code, 200)
            self.assertIsNone(other.get("/api/active-workout").json["active_workout"])
            self.assertEqual(len(first.get("/api/history").json), 1)

    def test_hosted_cookie_attributes_and_missing_key(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            config = {"TESTING": True, "DATABASE": str(Path(directory) / "host.db")}
            with patch.dict(os.environ, {"RENDER":"true", "FLASK_SECRET_KEY":""}):
                with self.assertRaisesRegex(RuntimeError, "FLASK_SECRET_KEY"):
                    create_app(config)
                client = create_app({**config, "SECRET_KEY":"temporary-test-key"}).test_client()
                response = client.post("/api/auth/register", base_url="https://localhost", json={
                    "username":"cookie_test", "password":"temporary-test-password",
                    "first_name":"Test", "last_name":"Client"
                })
                cookie = response.headers["Set-Cookie"]
                for attribute in ("Secure", "HttpOnly", "SameSite=Lax", "Expires="):
                    self.assertIn(attribute, cookie)

    def test_missing_animation_falls_back_to_existing_file(self):
        import exercise_media as media
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            animated = {"media_type":"gif", "media_path":"missing.gif"}
            still = {"media_type":"jpg", "media_path":"still.jpg"}
            with (patch.object(media, "STATIC_DIR", root),
                  patch.dict(media.EXERCISE_MEDIA, {1:animated}),
                  patch.dict(media.STATIC_EXERCISE_IMAGES, {1:still})):
                self.assertIsNone(media.get_exercise_media(1))
                (root / "still.jpg").touch()
                self.assertEqual(media.get_exercise_media(1), still)

    def test_legacy_snapshot_and_concurrent_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "test.db")
            app = create_app({"DATABASE":path, "TESTING":True})
            first = app.test_client()
            profile = dict(username="legacy_test", password="test-only-password", first_name="A", last_name="B")
            first.post("/api/auth/register", json=profile)
            second = app.test_client()
            second.post("/api/auth/login", json=profile)
            w = first.post("/api/active-workout", json=dict(goal="cardio", level="beginner",
                           equipment=[], duration=15)).json["active_workout"]
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE active_workouts SET workout_json=json_remove(workout_json, '$.revision', '$.sequence', '$.current_key')")
            legacy = second.get("/api/active-workout").json["active_workout"]
            self.assertEqual(legacy["structure_mode"], "block")
            keys = [s["key"] for s in legacy["sequence"]]
            progress = dict(session_id=w["session_id"], revision=0, structure_mode="block",
                            current_key=keys[-1], completed_set_keys=[keys[0]])
            with ThreadPoolExecutor(2) as pool:
                codes = list(pool.map(lambda client: client.put("/api/active-workout", json=progress).status_code,
                                      [first, second]))
            self.assertEqual(sorted(codes), [200, 409])
            stored = first.get("/api/active-workout").json["active_workout"]
            self.assertEqual(stored["current_key"], keys[-1])
            self.assertEqual(stored["remaining_sets"], len(keys) - 1)
            progress.update(revision=1, completed_set_keys=keys)
            progress = first.put("/api/active-workout", json=progress).json["active_workout"]
            with ThreadPoolExecutor(2) as pool:
                codes = list(pool.map(lambda client: client.post("/api/workouts", json=progress).status_code,
                                      [first, second]))
            self.assertIn(201, codes)
            self.assertTrue(set(codes) <= {200, 201, 409})
            self.assertEqual(len(first.get("/api/history").json), 1)
            self.assertIsNone(second.get("/api/active-workout").json["active_workout"])
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(list(db.execute("PRAGMA foreign_key_check")), [])

import tempfile
import unittest
from pathlib import Path

from app import create_app
from exercise_media import EXERCISE_MEDIA, LICENSED_GIFS, get_exercise_media
from workout_storage import create_user


class RefinementTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = str(Path(folder.name) / "test.db")
        app = create_app(dict(TESTING=True, DATABASE=path, SECRET_KEY="test"))
        self.guest = app.test_client()
        self.member = app.test_client()
        with self.member.session_transaction() as session:
            session["user_id"] = create_user("member", "test", path)

    def test_read_only_demo(self):
        data = self.guest.get("/api/demo").json
        self.assertTrue(data["achievements"])
        for period, count in (("7", 5), ("30", 12)):
            report = data["periods"][period]
            self.assertEqual(report["summary"]["total_sessions"], count)
            self.assertEqual(len(report["history"]), count)
            self.assertEqual(report["summary"]["current"], 3)
            self.assertEqual(report["summary"]["seconds"], sum(
                m["seconds"] for row in report["history"] for m in row["moves"]))
        self.assertEqual(self.member.get("/api/demo?user_id=1").json, data)
        self.assertEqual(self.guest.get("/api/demo").json, data)
        self.assertEqual(self.guest.post("/api/demo").status_code, 405)
        self.assertEqual(self.guest.get("/api/stats").status_code, 401)
        self.assertEqual(self.member.get("/api/stats?period=all&analytics=1").json["total_sessions"], 0)

    def test_no_equipment_and_goal_note(self):
        prefs = dict(goal="overall_fitness", level="beginner", duration=30, equipment=[])
        preview = self.member.post("/api/recommendations", json=prefs).json
        prefs.update(recommendation_seed=preview["recommendation_seed"], goal_note="My goal")
        workout = self.member.post("/api/active-workout", json=prefs).json["active_workout"]
        self.assertTrue(workout["exercises"])
        self.assertFalse(any(e["equipment"] for e in workout["exercises"]))
        self.assertEqual(workout["notes"], "My goal")

    def test_gif_sources(self):
        self.assertTrue(LICENSED_GIFS)
        for key, media in EXERCISE_MEDIA.items():
            if media["media_type"] != "gif":
                continue
            path = media["media_path"]
            if path not in LICENSED_GIFS:
                self.assertEqual(self.guest.get("/static/" + path).status_code, 404)
                self.assertNotEqual((get_exercise_media(key) or {}).get("media_type"), "gif")

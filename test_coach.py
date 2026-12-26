import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from app import create_app
from workout_storage import create_user


class CoachStorageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = str(Path(temp.name) / "db")
        self.app = create_app({"DATABASE": path, "SECRET_KEY":"test", "TESTING":True})
        self.clients = []
        for name in ("alpha","bravo"):
            client = self.app.test_client()
            uid = create_user(name, "test-hash", path)
            with client.session_transaction() as cookie:
                cookie["user_id"] = uid
            client.get("/coach")
            with client.session_transaction() as cookie:
                client.environ_base["HTTP_X_LOCKIN_COACH"]=cookie["coach_context"]
            self.clients.append(client)
        self.key = str(uuid4())
        self.data = dict(sequence=[4],mode="Learn",persona="Luna",index=0,notes="",items=[dict(count=0,adjust=-1,sets=1,ms=1200,observed=500,losses=1)])

    def write(self, kind="draft", revision=0, client=0, **changes):
        return self.clients[client].post("/api/coach", json=dict(id=self.key,kind=kind,op="put",revision=revision,data={**self.data,**changes}))

    def test_private_and_minimal(self):
        guest = self.app.test_client()
        page = guest.get("/coach")
        self.assertEqual(page.status_code, 302)
        self.assertEqual(page.location, "/#login")
        self.assertEqual(page.headers["Cache-Control"], "no-store")
        for path in ("/api/coach", "/api/coach/context"):
            denied = guest.get(path)
            self.assertEqual(denied.status_code, 401)
            self.assertTrue(denied.is_json)
        self.assertEqual(guest.post("/api/coach", json={}).status_code, 401)
        with guest.session_transaction() as cookie:
            cookie["user_id"] = 999999
        self.assertEqual(guest.get("/coach").location, "/#login")
        signed_in = self.clients[0].get("/coach")
        self.assertEqual(signed_in.status_code, 200)
        self.assertEqual(signed_in.headers["Cache-Control"], "no-store")
        self.assertIn(b'coach-context', signed_in.data)
        self.assertEqual(self.write(points=[]).status_code,400)
        self.assertEqual(self.write(sequence=[12]).status_code,400)
        self.assertEqual(self.write().status_code,200)
        self.assertEqual(self.clients[1].get("/api/coach").json["records"],[])
        self.assertNotEqual(self.clients[1].post("/api/coach",json=dict(op="delete",id=self.key,revision=1,kind="draft")).status_code,200)

    def test_recovery_conflict_and_completion(self):
        self.assertEqual(self.write().json["revision"],1)
        self.assertEqual(self.write().status_code,409)
        self.assertEqual(self.clients[0].get("/api/coach").json["records"][0]["data"],self.data)
        self.assertEqual(self.write("session",1).json["revision"],2)
        self.assertEqual(self.write("session",1).json["revision"],2)
        self.assertEqual(self.write("draft",2).status_code,409)
        self.clients[1].post("/api/coach",json={"op":"clear"})
        self.assertEqual(len(self.clients[0].get("/api/coach").json["records"]),1)
        self.clients[0].post("/api/coach",json={"op":"clear"})
        self.assertEqual(self.clients[0].get("/api/coach").json["records"],[])

    def test_presets_preferences_and_revision_checked_delete(self):
        owner, other = self.clients
        payload = {"op":"put","kind":"preset","id":self.key,"revision":0,"data":{"sequence":[4,17,11],"name":"Practice"}}
        self.assertEqual(owner.post("/api/coach",json=payload).json["revision"],1)
        payload["revision"]=1
        payload["data"]["sequence"]=[17,4]
        self.assertEqual(owner.post("/api/coach",json=payload).json["revision"],2)
        self.assertNotEqual(owner.post("/api/coach",json={**payload,"op":"delete"}).status_code,200)
        self.assertEqual(owner.post("/api/coach",json={**payload,"op":"delete","revision":2}).status_code,200)
        pref={"op":"put","id":"preferences","kind":"preferences","revision":0,"data":{"persona":"Alex","voice":"Off"}}
        self.assertEqual(owner.post("/api/coach",json=pref).status_code,200)
        self.assertEqual(other.get("/api/coach").json["records"],[])
        self.assertEqual(owner.get("/api/coach").json["records"][0]["data"],pref["data"])

    def test_summary_draft_and_stale_delete(self):
        result = self.write(resumeAt="summary")
        self.assertEqual(result.status_code, 200)
        client = self.clients[0]
        record = client.get("/api/coach").json["records"][0]
        self.assertEqual(record["data"]["resumeAt"], "summary")
        self.assertEqual(client.post("/api/coach",json={"op":"delete","kind":"draft","id":self.key,"revision":0}).status_code,409)
        self.assertEqual(self.write("session",1,resumeAt="summary").status_code,400)
        self.assertEqual(self.write("session",1).status_code,200)

    def test_open_set_is_a_draft_only_boolean(self):
        self.assertEqual(self.write(setOpen=1).status_code, 400)
        self.assertEqual(self.write(setOpen=True).status_code, 200)
        record = self.clients[0].get("/api/coach").json["records"][0]
        self.assertIs(record["data"]["setOpen"], True)
        self.assertEqual(self.write("session", 1, setOpen=True).status_code, 400)
        self.assertEqual(self.write("session", 1).status_code, 200)

    def test_tracking_totals_are_bounded_and_backward_compatible(self):
        item=self.data["items"][0]
        self.assertEqual(self.write(items=[dict(item,cameraFrames=1,usableFrames=2)]).status_code,400)
        self.assertEqual(self.write(items=[dict(item,cameraFrames=2,usableFrames=1)]).status_code,200)
        self.assertEqual(self.write("session",1).status_code,200)

    def test_smart_progression_targets_and_set_observations_are_validated(self):
        targets = {"sets": 3, "repetitions": 8, "holdSeconds": 30, "restSeconds": 25}
        item = dict(self.data["items"][0], setCount=4, setObserved=12000, cameraFrames=20, usableFrames=18)
        self.assertEqual(self.write(targets=targets, items=[item]).status_code, 200)
        record = self.clients[0].get("/api/coach").json["records"][0]
        self.assertEqual(record["data"]["targets"], targets)
        self.assertEqual(record["data"]["items"][0]["setCount"], 4)
        self.assertEqual(self.write("session", 1, targets={**targets, "restSeconds": 301}, items=[item]).status_code, 400)
        self.assertEqual(self.write("session", 1, targets=targets, items=[dict(item, setCount=9)]).status_code, 400)
        self.assertEqual(self.write("session", 1, targets=targets, items=[dict(item, setObserved=30001)]).status_code, 400)

    def test_open_ended_progression_is_backward_compatible(self):
        targets = {"sets": 3, "repetitions": 2, "holdSeconds": 1, "restSeconds": 0}
        item = dict(self.data["items"][0], setCount=12, setObserved=20000)
        self.assertEqual(self.write(autoProgression=False, targets=targets, items=[item]).status_code, 200)
        self.assertEqual(self.write(autoProgression=1, targets=targets, items=[item]).status_code, 400)

    def test_stats_access_and_outcomes(self):
        self.assertEqual(self.app.test_client().get("/api/coach/context").status_code, 401)
        owner, other = self.clients
        ctx = owner.get("/api/coach/context")
        self.assertTrue(ctx.cache_control.no_store)
        self.assertEqual(other.get("/api/coach", headers={"X-LockIn-Coach":ctx.json["token"]}).status_code, 403)
        options = dict(autoProgression=True, targets=dict(sets=1, repetitions=8, holdSeconds=30, restSeconds=15))
        self.assertEqual(self.write(startedAt="invalid").status_code, 400)
        options["startedAt"] = "2026-12-23T23:59:59.500Z"
        self.assertEqual(self.write(completed=True, **options).status_code, 400)
        self.assertEqual(self.write("session", completed=True, **{**options, "autoProgression":False}).status_code, 400)
        self.assertEqual(self.write("session", completed=True, items=[dict(self.data["items"][0],sets=0)], **options).status_code, 400)
        self.assertEqual(self.write(resumeAt="summary", completed=True, **options).status_code, 200)
        for _ in range(2):
            self.assertEqual(self.write("session",1,completed=True, **options).status_code, 200)
        rows = owner.get("/api/coach").json["records"]
        self.assertEqual(len(rows),1)
        self.assertTrue(rows[0]["data"]["completed"])
        self.assertEqual(rows[0]["data"]["startedAt"],options["startedAt"])
        self.assertEqual(other.get("/api/coach").json["records"],[])
        view = "/api/coach?view=stats"
        self.assertEqual(self.app.test_client().get(view).status_code, 401)
        self.assertEqual(other.get(view, headers={"X-LockIn-Coach":ctx.json["token"]}).status_code, 403)
        response = owner.get(view)
        self.assertTrue(response.cache_control.no_store)
        self.assertEqual(response.json["reports"]["Learn"]["all"]["ids"], [self.key])
        self.assertEqual(other.get(view).json["rows"], [])

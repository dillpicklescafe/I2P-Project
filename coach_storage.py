"""Account-owned Coach records. Only explicitly allowed aggregate fields enter storage."""
import json
from coach_reports import report
from database import connect
import secrets
from contextlib import closing
from datetime import datetime
from uuid import UUID
from workout_analytics import awards
from flask import jsonify, request, session, render_template, current_app, redirect, url_for
from workout_storage import get_user_by_id


PERSONAS = ("Alex", "Blaze", "Luna", "Ziggy", "Nova", "Mochi")


def sequence(value):
    return isinstance(value, list) and 1 <= len(value) <= 24 and all(type(i) is int and i in (4, 11, 17) for i in value)


def valid(kind, data):
    if not isinstance(data, dict):
        return False
    if kind == "preferences":
        return set(data) in ({"persona", "voice"}, {"persona", "voice", "volume"}) and type(data.get("volume", 1)) in (int, float) and 0 <= data.get("volume", 1) <= 1 and data["persona"] in PERSONAS and data["voice"] in ("Guided", "Minimal", "Off")
    if kind == "preset":
        return set(data) == {"name", "sequence"} and isinstance(data["name"], str) and 1 <= len(data["name"].strip()) <= 60 and sequence(data["sequence"])
    fields = {"sequence", "mode", "persona", "items", "index", "notes"}
    if "startedAt" in data:
        fields.add("startedAt")
        try:
            datetime.strptime(data["startedAt"], "%Y-%m-%dT%H:%M:%S.%fZ")
        except (TypeError, ValueError):
            return False
    if "completed" in data:
        if type(data["completed"]) is not bool or (kind == "draft" and data.get("resumeAt") != "summary"):
            return False
        fields.add("completed")
    if "autoProgression" in data:
        if type(data["autoProgression"]) is not bool:
            return False
        fields.add("autoProgression")
    if "targets" in data:
        fields.add("targets")
        targets = data["targets"]
        if not isinstance(targets, dict) or set(targets) != {"sets", "repetitions", "holdSeconds", "restSeconds"}:
            return False
        limits = {"sets": (1, 12), "repetitions": (1, 100), "holdSeconds": (1, 600), "restSeconds": (0, 300)}
        if any(type(targets[key]) is not int or not low <= targets[key] <= high for key, (low, high) in limits.items()):
            return False
    if kind == "draft" and "setOpen" in data:
        if type(data["setOpen"]) is not bool:
            return False
        fields.add("setOpen")
    if kind == "draft" and "resumeAt" in data:
        fields.add("resumeAt")
        if data["resumeAt"] not in ("summary", "paused"):
            return False
    if set(data) != fields or not sequence(data["sequence"]) or data["mode"] not in ("Learn", "Exercise") or data["persona"] not in PERSONAS:
        return False
    if not isinstance(data["notes"], str) or len(data["notes"]) > 800 or type(data["index"]) is not int or not 0 <= data["index"] < len(data["sequence"]):
        return False
    if not isinstance(data["items"], list) or len(data["items"]) != len(data["sequence"]):
        return False
    keys = {"count", "adjust", "sets", "ms", "observed", "losses"}
    for item in data["items"]:
        if not isinstance(item, dict):
            return False
        item_keys = set(item)
        progression_keys = {"setCount", "setObserved"}
        valid_keys = (keys, keys | {"cameraFrames", "usableFrames"}, keys | progression_keys, keys | progression_keys | {"cameraFrames", "usableFrames"})
        if not any(item_keys == allowed for allowed in valid_keys):
            return False
        for key, value in item.items():
            lower, upper = (-999, 999) if key == "adjust" else (0, 2147483647)
            if type(value) is not int or not lower <= value <= upper:
                return False
        if item.get("usableFrames", 0) > item.get("cameraFrames", 0):
            return False
        if "targets" in data and data.get("autoProgression", True) and (
            item.get("setCount", 0) > data["targets"]["repetitions"]
            or item.get("setObserved", 0) > data["targets"]["holdSeconds"] * 1000
        ):
            return False
    if data.get("completed") and not (
        data.get("autoProgression") and "targets" in data
        and all(item["sets"] >= data["targets"]["sets"] for item in data["items"])
    ):
        return False
    return True


def register_coach(app, authenticated):
    @app.get("/coach")
    def coach_home():
        # HTML navigation should lead to the existing login UI, not an API error.
        # Keep the API authentication decorator unchanged on all API endpoints.
        user_id = session.get("user_id")
        if not isinstance(user_id, int) or get_user_by_id(user_id, app.config["DATABASE"]) is None:
            session.clear()
            return redirect(url_for("home", _anchor="login")), 302, {"Cache-Control": "no-store"}
        token = session.setdefault("coach_context", secrets.token_urlsafe(24))
        return render_template("coach.html", coach_context=token), 200, {"Cache-Control": "no-store", "Permissions-Policy": "camera=(self), microphone=()"}

    @app.get("/api/coach/context")
    @authenticated
    def coach_context():
        token = session.setdefault("coach_context", secrets.token_urlsafe(24))
        return jsonify(owner=session["user_id"], token=token), 200, {"Cache-Control": "no-store"}

    @app.route("/api/coach", methods=["GET", "POST"])
    @authenticated
    def coach_records():
        owner = session["user_id"]
        token = session.get("coach_context")
        supplied = request.headers.get("X-LockIn-Coach", "")
        if not token or not supplied.isascii() or not secrets.compare_digest(supplied, token):
            return jsonify(error="Coach login changed. Open Coach again."), 403
        with closing(connect(current_app.config["DATABASE"])) as db, db:
            if request.method == "GET":
                if request.args.get("view") == "stats":
                    rows = db.execute("""SELECT id,kind,revision,data,updated FROM coach_records
                                         WHERE owner=? AND kind IN ('session','draft')""", (owner,))
                    records = (dict(id=i, kind=k, revision=r, data=json.loads(d), updated=t)
                               for i,k,r,d,t in rows)
                    return jsonify(report(records)), 200, {"Cache-Control": "no-store"}
                rows = db.execute("SELECT id,kind,revision,data,updated FROM coach_records WHERE owner=? ORDER BY updated DESC,id", (owner,))
                return jsonify(records=[dict(id=i, kind=k, revision=r, data=json.loads(d), updated=t) for i,k,r,d,t in rows]), 200, {"Cache-Control": "no-store"}
            body = request.get_json(silent=True)
            if not isinstance(body, dict):
                return jsonify(error="Invalid record."), 400
            op, key, kind, rev = (body.get(k) for k in ("op","id","kind","revision"))
            if op == "clear" and set(body) == {"op"}:
                db.execute("DELETE FROM coach_records WHERE owner=? AND kind='session'", (owner,))
                return jsonify(ok=True)
            try:
                if key != "preferences" and str(UUID(key)) != key:
                    raise ValueError
            except (ValueError, AttributeError, TypeError):
                return jsonify(error="Invalid ID."), 400
            if type(rev) is not int or rev < 0 or kind not in ("preferences", "draft", "preset", "session") or (key == "preferences") != (kind == "preferences"):
                return jsonify(error="Invalid revision or type."), 400
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT kind,revision,data FROM coach_records WHERE owner=? AND id=?", (owner,key)).fetchone()
            if op == "delete":
                if not row:
                    return jsonify(error="Record unavailable."), 404
                if row[:2] != (kind, rev):
                    return jsonify(error="Record changed. Reload before continuing."), 409
                db.execute("DELETE FROM coach_records WHERE owner=? AND id=?", (owner,key))
                return jsonify(ok=True)
            data = body.get("data")
            if op != "put" or not valid(kind,data):
                return jsonify(error="Invalid Coach update."), 400
            encoded = json.dumps(data,sort_keys=True)
            if kind == "session" and row and row[0] == kind and row[2] == encoded:
                return jsonify(revision=row[1])
            if (row[1] if row else 0) != rev or (row and (row[0] == "session" or (row[0] != kind and (row[0],kind) != ("draft","session")))):
                return jsonify(error="Record changed. Reload before continuing."), 409
            db.execute("""INSERT INTO coach_records(owner,id,kind,revision,data) VALUES(?,?,?,?,?)
                ON CONFLICT(owner,id) DO UPDATE SET kind=excluded.kind,revision=excluded.revision,data=excluded.data,updated=CURRENT_TIMESTAMP""",
                (owner,key,kind,rev+1,encoded))
            if kind == "session" and data["mode"] == "Exercise":
                awards(db, owner)
            return jsonify(revision=rev+1)

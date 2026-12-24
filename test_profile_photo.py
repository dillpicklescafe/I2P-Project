from contextlib import closing
from io import BytesIO
from pathlib import Path
import random
import sqlite3
import tempfile
import unittest

from PIL import Image
from app import create_app
from workout_storage import initialize_database


class ProfilePhotoTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "test.db"
        self.photos = self.db.parent / ".lockin-profile-photos"
        self.app = create_app({
            "TESTING": True, "SECRET_KEY": "test", "DATABASE": self.db,
            "PROFILE_PHOTO_DIR": None,
        })
        self.owner = self.app.test_client()
        self.other = self.app.test_client()
        for client, name in ((self.owner, "photo_owner"), (self.other, "photo_other")):
            result = client.post("/api/auth/register", json={
                "username": name, "password": "test-password-123",
                "first_name": "Photo", "last_name": "Tester",
            })
            self.assertEqual(result.status_code, 201)
        self.headers = {"X-LockIn-Profile": str(self.owner.get("/api/auth/me").json["user"]["id"])}

    def image(self, fmt="PNG", color="red"):
        stream = BytesIO()
        Image.new("RGB", (60, 40), color).save(stream, fmt)
        stream.seek(0)
        return stream

    def upload(self, content, client=None, name="../../ignored.png"):
        return (client or self.owner).put(
            "/api/profile/photo", data={"photo": (content, name)}, headers=self.headers,
        )

    def test_save_replace_remove_and_sign_in(self):
        photo = self.upload(self.image()).json["photo_url"]
        response = self.owner.get(photo)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/webp")
        self.assertTrue(response.cache_control.no_store)
        self.assertEqual(Image.open(BytesIO(response.data)).size, (384, 384))
        response.close()
        self.assertEqual(len(list(self.photos.iterdir())), 1)
        self.owner.post("/api/auth/logout")
        self.assertEqual(self.owner.get(photo).status_code, 401)
        sign_in = self.owner.post("/api/auth/login", json={
            "username": "photo_owner", "password": "test-password-123",
        })
        self.assertEqual(sign_in.json["user"]["photo_url"], photo)
        self.assertEqual(self.owner.get("/api/auth/me").json["user"]["photo_url"], photo)
        initialize_database(self.db)
        new_photo = self.upload(self.image("JPEG", "blue"), name="photo.jpeg").json["photo_url"]
        self.assertNotEqual(photo, new_photo)
        self.assertEqual(self.owner.get(photo).status_code, 404)
        self.assertEqual(len(list(self.photos.iterdir())), 1)
        self.assertEqual(self.upload(self.image("WEBP")).status_code, 200)
        self.assertIsNone(self.owner.delete("/api/profile/photo", headers=self.headers).json["photo_url"])
        self.assertEqual(list(self.photos.iterdir()), [])
        self.assertIsNone(self.owner.get("/api/auth/me").json["user"]["photo_url"])

    def test_invalid_upload_preserves_current_photo(self):
        photo = self.upload(self.image()).json["photo_url"]
        self.assertEqual(self.upload(BytesIO(b"<svg/>")).status_code, 400)
        self.assertEqual(self.upload(self.image("GIF")).status_code, 400)
        self.assertEqual(self.upload(BytesIO(b"x" * (5 * 1024 * 1024 + 1))).status_code, 413)
        self.assertEqual(self.upload(BytesIO(b"x" * (6 * 1024 * 1024))).status_code, 413)
        self.assertEqual(self.owner.get("/api/auth/me").json["user"]["photo_url"], photo)
        self.assertEqual(len(list(self.photos.iterdir())), 1)

    def test_upload_above_default_request_limit(self):
        stream = BytesIO()
        pixels = random.Random(3).randbytes(700 * 700 * 3)
        Image.frombytes("RGB", (700, 700), pixels).save(stream, "PNG")
        self.assertGreater(stream.tell(), self.app.config["MAX_CONTENT_LENGTH"])
        stream.seek(0)
        self.assertEqual(self.upload(stream).status_code, 200)

    def test_account_isolation(self):
        anonymous = self.app.test_client()
        self.assertEqual(self.upload(self.image(), anonymous).status_code, 401)
        self.assertEqual(self.owner.delete("/api/profile/photo").status_code, 403)
        photo = self.upload(self.image()).json["photo_url"]
        self.assertEqual(self.other.get(photo).status_code, 404)
        self.assertEqual(self.other.delete("/api/profile/photo", headers=self.headers).status_code, 403)
        self.assertEqual(self.upload(self.image(), self.other).status_code, 403)
        self.assertEqual(self.owner.get("/api/profile/photo/../test.db").status_code, 404)
        self.assertIsNone(self.other.get("/api/auth/me").json["user"]["photo_url"])
        self.assertEqual(self.owner.get("/api/auth/me").json["user"]["photo_url"], photo)

    def test_additive_migration(self):
        legacy = self.db.parent / "legacy.db"
        with closing(sqlite3.connect(legacy)) as db, db:
            db.execute("""CREATE TABLE users (
                id INTEGER PRIMARY KEY, username TEXT, password_hash TEXT,
                created_at TEXT, first_name TEXT, last_name TEXT
            )""")
            db.execute("INSERT INTO users VALUES (1, 'existing', 'hash', '2025-01-01', 'Existing', 'User')")
        initialize_database(legacy)
        initialize_database(legacy)
        with closing(sqlite3.connect(legacy)) as db, db:
            self.assertEqual(db.execute("SELECT username, first_name, photo_filename FROM users").fetchone(),
                             ("existing", "Existing", None))
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

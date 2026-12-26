"""Private, account-owned profile photos stored beside the application database."""
from contextlib import closing
from io import BytesIO
from pathlib import Path
import re
import sqlite3
from database import connect, is_postgres
from uuid import uuid4

from flask import jsonify, request, send_file, session, url_for
from PIL import Image, ImageOps
from werkzeug.exceptions import RequestEntityTooLarge

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 20_000_000
FORMATS = ("JPEG", "PNG", "WEBP")


def photo_url(filename):
    return url_for("profile_photo_image", filename=filename) if filename else None


def normalize_photo(upload):
    raw = upload.stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise RequestEntityTooLarge()
    try:
        with Image.open(BytesIO(raw), formats=FORMATS) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("Choose an image smaller than 20 megapixels.")
            if getattr(image, "is_animated", False):
                raise ValueError("Choose a still image for your profile photo.")
            image.verify()
        with Image.open(BytesIO(raw), formats=FORMATS) as image:
            image = ImageOps.exif_transpose(image).convert("RGBA")
            thumb = ImageOps.fit(image, (384, 384), Image.Resampling.LANCZOS)
            output = BytesIO()
            thumb.save(output, format="WEBP", quality=86)
            return output.getvalue()
    except Image.DecompressionBombError as exc:
        raise ValueError("Choose an image smaller than 20 megapixels.") from exc
    except (OSError, SyntaxError) as exc:
        raise ValueError("Choose a valid JPG, PNG, or WebP image.") from exc


def register_profile_photo(app, authenticated):
    def photo_directory():
        configured = app.config.get("PROFILE_PHOTO_DIR")
        return Path(configured) if configured else Path(__file__ if is_postgres(app.config["DATABASE"]) else app.config["DATABASE"]).resolve().parent / ".lockin-profile-photos"

    def valid_filename(name):
        return isinstance(name, str) and re.fullmatch(r"[0-9a-f]{32}\.webp", name)

    def remove_file(directory, name):
        if valid_filename(name):
            try:
                (directory / name).unlink(missing_ok=True)
            except OSError:
                app.logger.warning("Could not remove a retired profile photo", exc_info=True)

    @app.get("/api/profile/photo/<filename>")
    @authenticated
    def profile_photo_image(filename):
        if not valid_filename(filename):
            return jsonify(error="Photo unavailable."), 404
        with closing(connect(app.config["DATABASE"])) as db:
            row = db.execute("SELECT photo_filename FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        if not row or row[0] != filename:
            return jsonify(error="Photo unavailable."), 404
        try:
            content = (photo_directory() / filename).read_bytes()
        except FileNotFoundError:
            return jsonify(error="Photo unavailable."), 404
        response = send_file(BytesIO(content), mimetype="image/webp", conditional=False)
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.route("/api/profile/photo", methods=["PUT", "DELETE"])
    @authenticated
    def update_profile_photo():
        if request.headers.get("X-LockIn-Profile") != str(session["user_id"]):
            return jsonify(error="Invalid profile photo request."), 403

        directory = photo_directory()
        filename = None
        if request.method == "PUT":
            # Keep the app-wide request limit for every other route.
            request.max_content_length = MAX_BYTES + 65536
            try:
                upload = request.files.get("photo")
                if not upload:
                    return jsonify(error="Select a photo to upload."), 400
                content = normalize_photo(upload)
            except RequestEntityTooLarge:
                return jsonify(error="Choose a photo that is 5 MB or smaller."), 413
            except ValueError as exc:
                return jsonify(error=str(exc)), 400
            filename = uuid4().hex + ".webp"

        created = False
        try:
            with closing(connect(app.config["DATABASE"])) as db, db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT photo_filename FROM users WHERE id = ?", (session["user_id"],)).fetchone()
                if row is None:
                    return jsonify(error="Please log in to continue."), 401
                if filename:
                    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                    with (directory / filename).open("xb") as file:
                        created = True
                        file.write(content)
                db.execute("UPDATE users SET photo_filename = ? WHERE id = ?", (filename, session["user_id"]))
        except (OSError, sqlite3.Error):
            if created:
                remove_file(directory, filename)
            app.logger.exception("Could not save profile photo")
            return jsonify(error="Could not save your photo. Try again."), 500

        remove_file(directory, row[0])
        return jsonify(photo_url=photo_url(filename))

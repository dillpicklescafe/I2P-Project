# LockIn on Render with Supabase PostgreSQL

## Findings and checks before any change

The original Flask app chooses LOCKIN_DATABASE or fitness_tracker.db beside workout_storage.py. It ignores DATABASE_URL. On Render, only paths under an attached persistent disk survive instance replacement. A new instance without the original file creates empty tables. Multiple instances with local files can also disagree. Startup uses additive schema changes. It does not delete accounts. A stable FLASK_SECRET_KEY signs permanent cookies (31 days by default, Secure on Render, HttpOnly, SameSite=Lax). Changing the key invalidates cookies but leaves password login possible. Registration uses Werkzeug salted hashing and login checks the stored hash. A second bug left app_settings absent on fresh databases when a key was supplied.

Live Render settings were unavailable during local testing. The following steps distinguish disk loss from session expiry. **Do not restart, redeploy, change variables or attach a disk before securing the live data.** Even a configuration change can replace the instance.

1. In Render Dashboard → LockIn → Events, record the deployed commit and restart times. Under Environment check whether FLASK_SECRET_KEY is set once and stable, and whether LOCKIN_DATABASE points at a persistent disk. Under Disks record the mount path. Check instance count. Do not share secret values.
2. On the original instance in Render Shell, from the app root, run this read-only check for the original SQLite version. Repeat on each existing instance and any local source. If Shell is unavailable, obtain an existing backup or authorized access before replacing the instance.
   ```bash
   python - <<'PY'
   from pathlib import Path
   import os, sqlite3
   path = Path(os.getenv("LOCKIN_DATABASE") or "fitness_tracker.db").resolve()
   print(path, "key configured", bool(os.getenv("FLASK_SECRET_KEY")))
   db = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
   for table in ("users", "workouts"):
       print(table, db.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
   PY
   ```
3. Compare the resolved path to the mount and counts to known backups. If old users can log in after cookie loss, investigate signing key rotation, expiry, HTTPS and hostname changes. If the file is outside the disk and counts vanished after replacement, that confirms file loss. A missing file cannot be recovered from a session cookie.
4. Freeze writes without replacing the instance, including Coach updates. Make a private consistent snapshot using the original app root. Use a fresh output path outside the repository.
   ```bash
   umask 077
   python - <<'PY'
   import os, sqlite3, tempfile
   from pathlib import Path
   path = Path(os.getenv("LOCKIN_DATABASE") or "fitness_tracker.db").resolve()
   src = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
   out = Path(tempfile.mkdtemp()) / "lockin.sqlite"
   dest = sqlite3.connect(out)
   src.backup(dest)
   assert dest.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
   dest.close()
   print(out)
   PY
   ```
5. Securely copy the snapshot off the instance immediately, for example with Render SSH/SCP where available. Verify file checksums and counts. Back up LOCKIN_PROFILE_PHOTO_DIR or the .lockin-profile-photos directory beside SQLite separately. Keep encrypted backups. Never commit them. If sources diverge, preserve each and reconcile user IDs, usernames and ownership offline before cutover. The importer intentionally refuses to merge into a populated destination.

## Supabase

1. Create a dedicated Supabase project near the Render region. Generate a strong database password in a password manager. Enable backups appropriate to the project.
2. Open **Connect → Session pooler → URI**. Select port **5432** (IPv4 compatible). Copy the exact host, username and database shown. Direct port 5432 is also suitable with IPv6 connectivity. Avoid transaction pooling because this backend uses session settings.
3. Replace the password placeholder with the URL-encoded database password. Append `?sslmode=require` (or `&sslmode=require` if a query already exists). The shape is `postgresql://postgres.PROJECT_REF:ENCODED_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require`. Use the database URI, never the Supabase HTTP endpoint or API keys.
4. Use a database role allowed to create and own the lockin schema and its objects. The project database owner works for initial setup. Keep lockin outside the Data API exposed schemas. Do not grant anon or authenticated access. The app continues to authenticate its own users.

## Rehearsal and authorized import

1. On a trusted computer with this revision, Python 3.12 and the verified snapshot, use Bash in the project root. A hidden prompt keeps the URI out of command history.
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   read -rsp 'Supabase database URI: ' DATABASE_URL
   echo
   export DATABASE_URL
   python migrate_sqlite.py /private/path/lockin.sqlite
   ```
2. The default rehearsal rolls back. Compare printed counts to the snapshot. All nine tables are compared by value, including IDs, password hashes, exercise records, plan JSON, active and paused workouts, previews, achievements, preferences and Coach records. The SQLite-only session_key is excluded. Statistics and streaks derive from history. The planner calorie goal in this revision is transient. No separate calorie log exists in the inspected schema. Unknown tables stop import for review.
3. After authorization, with writes still frozen and a current backup, run once against an empty destination.
   ```bash
   python migrate_sqlite.py /private/path/lockin.sqlite --apply
   unset DATABASE_URL
   ```
   The tool upgrades only a temporary copy of SQLite. It locks destination tables, refuses existing rows and rolls back on failure. It never runs during app startup. Check counts again in Supabase SQL Editor with `SELECT count(*) FROM lockin.users;` and `SELECT count(*) FROM lockin.workouts;`. Keep the old database intact.

## Render configuration after approval

1. Disable automatic deployment before connecting a new branch. Confirm the reviewed revision is selected. Keep the existing public hostname. Use the Python runtime, build command `python -m pip install -r requirements.txt` and start command `gunicorn --bind 0.0.0.0:$PORT app:app`. Do not add an import or reset command.
2. Under **Environment → Edit**, set **DATABASE_URL** to the full Supabase URI above and **FLASK_SECRET_KEY** to the existing strong secret for the same account-to-ID mapping. Use literal values without shell quotes. Do not put either value in source control. If the original key is unavailable or IDs could map to different people, generate a new key once privately with `python -c "import secrets; print(secrets.token_hex(32))"` and require everyone to sign in again. Never generate a key in the start command.
3. Remove the obsolete LOCKIN_DATABASE override after recording its original path. Render provides RENDER automatically. Secure cookies are automatic there. LOCKIN_HTTPS=1 is optional for other HTTPS hosts. For photos, mount a persistent disk at /var/data and set **LOCKIN_PROFILE_PHOTO_DIR** to **/var/data/.lockin-profile-photos**. Restore the private files there with their original names. Without durable file storage the database retains photo references only.
4. Choose **Save only** if available. Only after deployment approval, deploy the reviewed commit. A missing or invalid production database configuration stops startup. No automatic SQLite fallback occurs.
5. Before reopening writes, verify existing login, preferences, history, badges, streaks, unfinished workouts, Coach and stats over HTTPS. With a test account, register, log out, log in, save a workout and leave another incomplete. After an approved restart, reuse the same browser and verify the session and both workouts. Compare counts. If verification fails, keep writes paused and investigate. Revert to the original version and verified original storage only if no new writes would be lost. Otherwise snapshot PostgreSQL and reconcile first.

## Local use and tests

Leave DATABASE_URL and RENDER unset for SQLite. LOCKIN_DATABASE accepts an absolute local path. Local SQLite retains its signing key in app_settings when FLASK_SECRET_KEY is absent. For local PostgreSQL set DATABASE_URL and FLASK_SECRET_KEY. Run `python -m pytest -q` with pytest installed. To include the PostgreSQL import test set LOCKIN_TEST_POSTGRES_URL to an **empty disposable local database only**. That test commits synthetic data and leaves it in place.

# LockIn judge demo account

The ordinary LockIn username is **lockin_judge_demo** and the account displays as **Judge Demo**. It uses the existing login, logout, account permissions, and workout features. The setup command creates seven labeled sample workouts across the last two weeks. The usual analytics compute time, reps, sets, muscle distribution and planned-versus-completed sets from those workouts. Coach remains available through the usual controls.

Generate a strong password in a password manager and enter the same password at the two setup prompts on each database. Share it with judges privately. Keep it out of shell arguments, deployment variables, source files, and logs. Setup requires a terminal that can hide input. It never prints the password. Each database stores its own salted password hash.

## Local SQLite

1. From the LockIn app directory, activate its existing Python environment. In that shell leave `DATABASE_URL` and `RENDER` unset. If you use a custom SQLite database, set `LOCKIN_DATABASE` to the same absolute path the app uses. Otherwise the command uses the existing `fitness_tracker.db` beside the application.
2. Start the app once with `python app.py` if the selected SQLite database has not been initialized. Stop it with Ctrl+C, or run the next command in a second terminal with the same environment.
3. Run this command and enter the password twice at the hidden prompts.

   ```text
   python judge_demo.py setup --backend sqlite
   ```

4. Start the app with `python app.py`. At `http://127.0.0.1:8000/#login`, sign in as `lockin_judge_demo`, open Workout Tracker, and check the **Demo sample** history labels and Summary. Log out and sign in again with the same password.

## Render PostgreSQL, after separate approval

1. Confirm the authorized LockIn service uses its existing PostgreSQL `DATABASE_URL` and that the deployed app has initialized its schema. Keep the current database configuration and `FLASK_SECRET_KEY`.
2. In a private, authorized Render Shell or SSH terminal with the service environment, use the reviewed checkout that contains `judge_demo.py`. If the deployed revision does not contain the script, make it available through an approved code update before continuing.
3. Run the one-time command manually and enter the same password chosen for SQLite. Keep the existing database URL in the service environment. Keep this command out of build, deploy, and start hooks.

   ```text
   python judge_demo.py setup --backend postgres
   ```

4. Open the deployed LockIn site at `/#login` over HTTPS. Verify the demo can sign in, see sample history and statistics, log out, and sign in again. Verify an authorized regular account independently.

## Repeat or restore

Re-running `setup` with the same password preserves the account and all workout data. Enter a new password to rotate it for that database. A matching username with no matching internal ownership record stops setup. If that happens, confirm who owns the account before proceeding.

Run the standalone restore action in the same environment, with the appropriate backend.

```text
python judge_demo.py restore-samples --backend sqlite
python judge_demo.py restore-samples --backend postgres
```

This replaces only the seven seeded workout slots for the verified demo account, brings the sample dates forward, and restores deleted samples. It preserves other workouts created by judges, active sessions, preferences, Coach records, and all other accounts. It runs only when explicitly requested.

## Tests

Run `python -m unittest -v test_judge_demo`. To include the PostgreSQL end-to-end test, set `LOCKIN_TEST_DEMO_POSTGRES_URL` to a fresh, empty disposable PostgreSQL database. The test writes demo and ordinary fixture accounts. Use a separate disposable database from the migration tests and from Render.

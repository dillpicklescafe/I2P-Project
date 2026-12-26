CREATE SCHEMA IF NOT EXISTS lockin;
REVOKE ALL ON SCHEMA lockin FROM PUBLIC;

CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    username TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    first_name TEXT NOT NULL DEFAULT '',
    last_name TEXT NOT NULL DEFAULT '',
    photo_filename TEXT
);

CREATE TABLE IF NOT EXISTS app_settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS coach_records(
    owner BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    id TEXT NOT NULL, kind TEXT NOT NULL, revision BIGINT NOT NULL,
    data TEXT NOT NULL, updated TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP::text),
    PRIMARY KEY(owner,id)
);

CREATE TABLE IF NOT EXISTS workouts (
    rowid BIGSERIAL UNIQUE,
    session_id TEXT PRIMARY KEY,
    date TEXT NOT NULL,
    goal TEXT,
    notes TEXT,
    completed BIGINT NOT NULL,
    completed_at TEXT,
    user_id BIGINT REFERENCES users(id),
    plan_json TEXT,
    elapsed_seconds DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS active_workouts (
    user_id BIGINT PRIMARY KEY,
    session_id TEXT NOT NULL UNIQUE,
    workout_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS workout_previews (
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    seed BIGINT NOT NULL,
    revision BIGINT NOT NULL,
    preview_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(user_id, seed)
);

CREATE TABLE IF NOT EXISTS paused_workouts (
    user_id BIGINT NOT NULL,
    session_id TEXT NOT NULL,
    workout_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, session_id),
    FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS workout_exercises (
    id BIGSERIAL PRIMARY KEY,
    session_id TEXT NOT NULL,
    exercise_id BIGINT,
    name TEXT NOT NULL,
    sets_completed INTEGER NOT NULL,
    reps_completed BIGINT,
    duration_minutes DOUBLE PRECISION NOT NULL,
    notes TEXT,
    FOREIGN KEY (session_id)
        REFERENCES workouts(session_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS workouts_user_date ON workouts(user_id, date DESC);

CREATE INDEX IF NOT EXISTS exercise_session ON workout_exercises(session_id);

CREATE TABLE IF NOT EXISTS workout_achievements (
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    badge TEXT NOT NULL,
    unlocked_at TEXT NOT NULL,
    PRIMARY KEY(user_id, badge)
);
CREATE UNIQUE INDEX IF NOT EXISTS users_username_ci ON users(lower(username));

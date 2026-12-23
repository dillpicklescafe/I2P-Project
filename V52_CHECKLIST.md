# LockIn V5.2 implementation checklist

Base: `fcd5f35133b788c78a5a96aed041fb9b96bb36a5` (V5.1)

Branch: `feature/lockin-v5.2-smart-coach`

Local Git author: `Jesslyn <jesslyn.one@gmail.com>` (verified; GitHub credentials and global config untouched).

Statuses distinguish implementation from verification. “Implemented; browser/manual validation pending” is not a browser pass.

| Requirement | Status | Evidence / limitation |
|---|---|---|
| Begin acknowledges immediately and arms while user prepares | IMPLEMENTED; browser validation pending | `app.mjs::begin` enters `waiting`; session unit checks `SessionMachine.begin`. |
| Stable exercise starting position and 3-second countdown | IMPLEMENTED; browser validation pending | `analysis.mjs`, `session.mjs`; deterministic position/countdown/cancel checks in `test_coach_analysis.mjs`. |
| Squat and push-up exercise-specific cycle gates | IMPLEMENTED; synthetic tests pass; physical accuracy unverified | `movements/squat.mjs`, `movements/pushup.mjs`, `analysis.mjs`; 10-cycle, partial, jitter, gesture, speed, and tracking-loss fixtures. |
| Plank valid hold timing and invalid-time exclusion | IMPLEMENTED; synthetic tests pass; physical accuracy unverified | `movements/plank.mjs`, `analysis.mjs`, `hold-status.mjs`; invalid alignment yields zero hold time; valid holds do not trigger dynamic inactivity. |
| Dynamic 5-second auto-pause and movement-based auto-resume | IMPLEMENTED; deterministic logic tests pass; end-to-end browser validation pending | `activity-monitor.mjs`, `app.mjs`; threshold, resume, manual-pause, rest, and 60-second cases covered. Resume-frame cycle preservation is covered in `progression.mjs` tests. |
| 60-second inactivity confirmation | IMPLEMENTED; deterministic logic test passes; browser validation pending | Measured from last meaningful activity in `activity-monitor.mjs`; not triggered by valid plank, rest, or manual pause in unit fixtures. |
| Tracking loss, ambiguity, and recovery | IMPLEMENTED; state/analyzer fixtures pass; integration pending | `analysis.mjs`, `app.mjs`, `session.mjs`; recovery requires a fresh position/countdown; no biometric identity added. |
| Automatic sets, rest, mixed exercise progression, duplicate prevention | IMPLEMENTED; deterministic progression tests pass; browser validation pending | `progression.mjs`, `app.mjs`; duplicate completion rejected; final set skips extra rest; schema shape is kept compatible. |
| Existing open-ended practice | IMPLEMENTED; deterministic progression test passes; browser validation pending | “Automatic target progression” can be disabled. Legacy drafts lacking targets restore open-ended; target controls are not mandatory. |
| Guided/Minimal/Off feedback, event priority, speech and clip fallback, music ducking | IMPLEMENTED; simulated audio tests pass; browser playback pending | `feedback.mjs`; unavailable/failed clips fall back to TTS when supported; progression never waits on audio. |
| Status, countdown, rest, summary, setup, responsive/accessibility refinements | IMPLEMENTED; browser/responsive audit pending | `coach.html`, `coach.css`, `app.mjs`; text status and live regions added. Screenshot and viewport review not possible in this run. |
| Drafts, revisions, account isolation, session history and backward compatibility | EXISTING architecture preserved; latest backend changes BLOCKED from execution | `coach_storage.py`; added strict `autoProgression` validation and open-ended target bounds. Updated Python tests are not runnable on this host. Prior 75-test baseline predates these edits and is not current verification. |
| Privacy: no camera frames/raw landmarks in Coach record payload | EXISTING safeguards preserved; full browser payload check pending | Client recording still uses bounded aggregate counts; Python/Chrome integration harness could not run here. |
| Camera engine / MediaPipe retained | IMPLEMENTED; hardware validation pending | Existing `camera.mjs`, `model.mjs`, and worker remain in use; no physical camera available to this agent. |
| Performance measurements | NOT VERIFIED | No benchmark was run; no improvement claim made. |
| Full backend suite, browser integration, responsive screenshots | BLOCKED | `python.exe`/`py.exe` resolve to inaccessible WindowsApps aliases. Browser harness requires Python/Flask; prior headless Chrome/Edge launch also failed at GPU startup. |
| Feature branch isolation and Git identity | VERIFIED | Current branch is the required feature branch and local author is confirmed. Any commit remains on this branch; no `main` operation is authorized. |

## Remaining acceptance work

1. Run `python -m unittest discover -v` with a working Python runtime, including the updated `test_coach.py` storage validation tests.
2. Run `python coach_browser_check.py` with Chrome and temporary databases. Exercise the single-Start sample auto-completion path, open-ended mode, persistence/reload, camera recovery, audio, and responsive viewports.
3. Review actual browser screenshots and resolve any UI regression.
4. Complete physical laptop webcam checks for squat, push-up, plank, interruption recovery, auto-pause/resume, and target progression. Do not claim recognition accuracy before this review.
5. After the blocked checks are completed, publish only `feature/lockin-v5.2-smart-coach` if accepted. Never merge `main`.

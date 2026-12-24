# LockIn revision and verification

## Implementation and diagnosis

LockIn uses Flask for authentication and routing, SQLite for accounts and workout records, Python dictionaries for the catalog and a single static HTML/CSS/JavaScript frontend. The original app already hashed passwords, stored profile names and scoped history and active workouts by account. The repository had no hosting manifest or persistent-disk configuration. Local source inspection cannot establish whether a particular hosted instance has lost database records.

The previous startup generated a different signing key when the environment variable was absent. That invalidated session cookies on restart. Browser-session cookies also lacked a persistent expiry. The SQLite path always pointed into the application directory. A new server pointing to an empty database would present a fresh account list. The frontend reconstructed blocks regardless of the saved structure mode. Its restore validator rejected WebP illustrations. JavaScript could also lose precision when round-tripping a 64-bit recommendation seed. Active-workout writes could replace an unfinished plan or roll back another client's progress.

The revised app keeps the legacy database path as its local default and supports an explicit absolute `LOCKIN_DATABASE` path. Permanent signed cookies use Flask's 31-day default lifetime, HttpOnly and SameSite=Lax. Hosted HTTPS uses Secure cookies and requires `FLASK_SECRET_KEY`. For local runs the app creates a stable key in the selected database. A foreign-key-enabled connection, parameterized queries and authenticated session IDs scope reads and writes. An account's five most recent completed workouts inform recommendation scores through one indexed aggregate query.

Startup creates missing tables, columns and indexes in a transaction. It preserves existing rows, source IDs and history ownership. History rows gain nullable plan and elapsed-time fields. Newly completed workouts retain their plan snapshot for redo. Older rows can redo their recorded set counts using retained catalog records. Existing active sessions retain their exercises and get the actual legacy block sequence when first read. Progress is authoritative in SQLite. The in-set countdown is local to the open step and restarts when that step is reopened.

## Planner and session contract

The old planner filtered by exact goal and level, shuffled, searched three-exercise foundations and greedily appended candidates. The revised planner selects individual movements, allocates phase time, scores feasible alternatives, accounts for prior selections and recent account history, and uses bounded weighted selection. The final check enforces the ceiling and budget. Scheduling emits each planned set once. The [member guide](MEMBER1_GUIDE.md) gives the exact scoring weights, timing arithmetic, phase rules and presentation walkthrough.

For a presentation, show one catalog row and two seeds for the same request. The row supplies the movement's instructions and prescription. The planner decides whether it fits alongside movements already chosen, what phase it serves, which alternatives score well and when each set runs. A recently completed movement can lose its place to another valid candidate. These decisions happen at request time.

| Route | Contract |
|---|---|
| POST /api/recommendations | Validated preferences return exercises with phase, estimated_seconds, a limitation message and a browser-safe seed. A signed session retains the preview's history input. |
| POST /api/active-workout | Uses the preview seed or generates a new plan. Accepts stagger or block. A second unfinished plan returns 409. |
| GET /api/active-workout | Returns the account's active snapshot or null. The sequence contains exercise_id, key, set_number, phase, work_seconds, recovery_seconds, transition_seconds and total seconds per slot. |
| PUT /api/active-workout | Send session_id, revision, structure_mode, completed_set_keys and optionally current_key and notes. The response returns the new revision, cursor and remaining count. A stale revision returns 409. Reload to retrieve the winning state. |
| DELETE /api/active-workout | Confirmed discard sends the current session ID and revision. It removes only the matching unfinished workout. |
| POST /api/workouts | Send the same session ID, current revision and complete planned key set after saving progress. The server validates the stored keys and builds history from its plan. One transaction checks the revision, removes the active row and writes history. A completed-session retry can return its existing ID. |
| GET /api/history, /api/history/&lt;id&gt;, /api/stats | Read the signed-in user's history, detail or summary. History distinguishes estimated minutes from wall-clock elapsed time including breaks. Older records can have unknown elapsed time. |
| POST /api/history/&lt;id&gt;/redo | Starts a fresh session with a fresh ID, empty progress and the saved plan when available. |

The client displays phase, difficulty, current and next set, instructions, demonstrations, timer, recovery, transition and progress. Set completion and carousel navigation save the current key. New sessions default to interleaving. Timers are optional and completion still requires user input. The catalog, library, stats, redo and local media remain integrated. The audited source contained no workout voice or audio-guidance subsystem. MP4 controls remain available.

## Audit and automated tests

Baseline on an isolated copy of the original Python modules: **42 executed, 37 passed, 5 failed, 0 skipped**. The failures were `test_accounts_and_workout_history_are_private` and `test_recommendations_never_relax_selected_filters` (both assumed advanced lower-body recommendations were empty), `test_original_source_ids_are_preserved` (110 active IDs), `test_option_helpers_return_database_values` (old levels) and `test_variations_exist_when_provided` (looked up variation references only among active records). The revised assertions check actual retained IDs, strict ceilings, real goal support and the full source variation namespace.

**51 automated unit and Flask integration tests passed, 0 failed, 0 skipped.** Authentication tests cover duplicate registration, hashes, valid and invalid login, logout, denial of unauthenticated access, profile and private history. Independent Flask clients and a newly created app on the same temporary database retrieved saved progress, profile and history. The signed cookie survived app recreation. A threaded test issued simultaneous updates and completions. One progress write won, one was rejected, history contained one row and the active row was gone. A separate account could neither read nor complete the first account's workout. Foreign-key checks returned no violations. A read-only backup of the actual workspace database was migrated twice in a temporary directory. Comparisons of original account, active, history and exercise fields were equal and the migrated copy passed the SQLite integrity check.

**One additional headless Chrome journey passed.** A temporary browser registered, previewed and started a workout, ran a timer, saved a set and reloaded. The browser process closed. A second clean browser profile signed into the same local server, resumed the same session, completed the remaining sets and displayed the matching history total. The test also checked the profile name, library search, tracker total, redo and confirmed discard. It loaded decoded video data for all seven mapped MP4s. These runs used one computer and a loopback server.

The catalog has **176 retained IDs, 155 active records and 21 existing exclusions**. Active names are unique. All active records passed the planner's required metadata checks. Direct variation names resolve in the retained catalog. Four continuous exercises derive work time from their catalog duration. Similar movements such as seated/standing dumbbell presses and supported/unsupported rows retain separate IDs and instructions. Required support was corrected on IDs 1, 128, 134, 151 and 152. There was no catalog reduction. All active IDs resolved to local visuals. See the [media audit](MISSING_EXERCISE_MEDIA.md).

## Hosting and data preservation

The actual hosting account, disk, hostname and second physical device were unavailable. Local account persistence is verified. Production redeployment, HTTPS cookies on the actual site and physical cross-device operation require an operator check. On Render the default service filesystem is ephemeral and a persistent disk requires an eligible paid service. SQLite with one service instance is sufficient for this design. [Render persistent disks](https://render.com/docs/disks)

1. Before any hosting change that restarts the old service, pause application writes and take a consistent SQLite backup from the **currently running** service. For example, run `python -c "import sqlite3; s=sqlite3.connect('fitness_tracker.db'); d=sqlite3.connect('lockin-before-move.sqlite'); s.backup(d); d.close(); s.close()"` from its database directory with a fresh backup filename. Download that backup privately. Check `PRAGMA integrity_check` returns `ok` and compare user, workout and active-workout row counts. Keep the backup outside the old service. If the old database is already gone, recovery requires a prior backup.
2. To migrate existing records safely, prepare a separate single-instance Python web service using an authorized release of this revision. In its advanced settings attach a disk at `/var/data`. Use build command `pip install -r requirements.txt` and start command `gunicorn --bind 0.0.0.0:$PORT 'app:create_app()'`. For a fresh installation set `LOCKIN_DATABASE=/var/data/fitness_tracker.db`. For a migration initially point the service to a separate bootstrap filename on the disk. [Render Flask setup](https://render.com/docs/deploy-flask)
3. Set `FLASK_SECRET_KEY` to a stable randomly generated secret in the hosting environment manager. Use the existing configured key when retaining existing cookies matters. Otherwise generate one privately with `python -c "import secrets; print(secrets.token_hex(32))"`. Set `LOCKIN_HTTPS=1` and use the HTTPS URL.
4. For migration, transfer the verified backup privately to a **new unused path** such as `/var/data/lockin-restored.sqlite`. In the service shell open it read-only and recheck integrity and counts. Set `LOCKIN_DATABASE` to that exact path and restart the service. The app adds its schema changes on opening the database. Keep old writes paused until cutover.
5. On two devices, sign in to a test account, save one set, resume on the other device, complete the session and check its history. Restart and redeploy the same disk-backed service and repeat the account, history and active-session reads. Switch traffic only after these checks. The local revision did not perform a hosting action.

## Local files and execution

| Files | Change |
|---|---|
| app.py, workout_storage.py | Authentication configuration, database migrations, revision checks, plan snapshots, account-scoped history and atomic completion. |
| recommendation.py, exercises.py | Validated candidate pool, phase allocation, ranking, progression, scheduling and equipment corrections. |
| static/app.js, static/index.html | Server sequence, schedule choice, progress and cursor saving, timers, profile details and media fallback. |
| test_app.py, test_recommendation.py | Updated obsolete assertions and exercised the authenticated session contract. |
| test_revision.py, test_browser.py | Added restart, conflict, metadata, scheduling and two-profile browser checks. |
| benchmark.py | Added the reproducible full-grid evaluator. |
| README.md, MEMBER1_GUIDE.md, MISSING_EXERCISE_MEDIA.md | Updated execution instructions, algorithm guide and verified media counts. |
| REVISION_CHECKLIST.md, REVISION_REPORT.md | Added requirement-level status and verification evidence. |

Use `py -m pip install -r requirements.txt`, `py app.py`, `py -m unittest discover -v`, `py test_browser.py` and `py benchmark.py` from the project root. The [README](README.md) gives the local environment configuration. The DB hash before and after testing was `181C64323BED52D9372FC5E0D594DC93F00AB997CBCB32CA8AC3FA1095C8A1C1`. All changes are local and unstaged.

## Benchmark and generated examples

The full Cartesian product covered 14 goals, 3 ceilings, 128 equipment subsets and 12 durations. Each of the 64,512 combinations ran with seeds 3 and 17 and empty history. All 129,024 requests produced valid plans. Zero requests had equipment, ceiling, goal, phase, duration, variation, near-equivalent family, missing-set or duplicated-set violations. Both seeds gave different exercise-ID sequences for every combination. Across the entire grid there were 1,017 distinct ordered exercise-ID lists. Several equipment supersets permit the same plan. These counts describe this catalog and these seeds.

Final run, planner only: mean wall time 1.217 ms, maximum 45.476 ms. Mean process CPU time 1.162 ms, maximum 31.250 ms (coarse Windows process timer). An earlier full run before the near-equivalent family constraint had full coverage but a wall-clock maximum of 213,213 ms. Its cause was unverified. The repeat measured CPU separately. Neither measurement includes Flask, SQLite or browser rendering.

Advanced requests grouped by the number of compatible advanced main candidates before pairwise conflicts and timing constraints. Cells count generated plans.

| Available | Selected 1 | Selected 2 | Selected 3 | Selected 4 |
|---:|---:|---:|---:|---:|
| 2 | 256 | 4352 | 0 | 0 |
| 3 | 800 | 4576 | 11520 | 0 |
| 4 | 480 | 1288 | 11032 | 4096 |
| 5 | 384 | 1060 | 2460 | 704 |

Short budgets leave fewer slots after warm-up and cooldown. Intermediates can take an entry or exit slot, and variation conflicts remove some advanced candidates. Additional time eventually reaches the six-main-movement cap. These rules can leave time unused.

Actual calls below used seed 17 and empty history. Names are in scheduled exercise-group order. Each number following a name is its planned set count.

- **first_pushup, beginner, no equipment, 15 minutes**. Estimated 13.00 min. Ankle Circles (warm-up, beginner, 1) / Knee Plank (main, beginner, 2) / Knee Push-up (main, beginner, 2) / Scapular Push-up (main, beginner, 2) / Overhead Triceps Stretch (cooldown, beginner, 2).
- **cardio, intermediate, no equipment, 30 minutes**. Estimated 24.00 min. Shoulder Roll (warm-up, beginner, 1) / Step Touch (main, beginner, 1) / Mountain Climber (main, intermediate, 2) / High Knees (main, intermediate, 2) / Speed Skater (main, intermediate, 2) / Step-back Burpee (main, intermediate, 2) / Jumping Jack (main, intermediate, 2) / Butterfly Stretch (cooldown, beginner, 2).
- **upper_body_strength, advanced, dumbbells, bench, 60 minutes**. Estimated 32.00 min. Thoracic Open Book (warm-up, beginner, 2) / Triceps Kickback (main, beginner, 2) / Prone Y-T-W Raise (main, intermediate, 2) / Tempo Push-up with Pause (main, advanced, 4) / Inchworm Push-up Walkout (main, advanced, 2) / Squat Thrust to Push-up (main, advanced, 3) / Zottman Curl (main, intermediate, 2) / Butterfly Stretch (cooldown, beginner, 2).
- **upper_body_strength, advanced, dumbbells, bench, 15 minutes**. Estimated 15.00 min. Ankle Circles (warm-up, beginner, 1) / Prone Y-T-W Raise (main, intermediate, 2) / Tempo Push-up with Pause (main, advanced, 4) / Overhead Triceps Stretch (cooldown, beginner, 2).

For a one-minute first_pushup beginner request with no equipment the Python helper returned []. A compatible warm-up, main movement and cooldown could not fit the time budget. One minute is outside the web form options. For an insufficient-candidate test at a supported duration, the unit test temporarily removed all stretches from the candidate pool without changing any record on disk.
The restricted 15-minute request returned `[]` because its cooldown pool was empty.

### Scheduling evidence

The following keys came directly from build_sequence. Each key combines source exercise ID and set number.

- 109 Mountain Climber (2 sets), 107 High Knees (2 sets), 118 Speed Skater (2 sets), 116 Step-back Burpee (2 sets), 106 Jumping Jack (2 sets). Interleaved sequence `109:1 107:1 118:1 116:1 106:1 109:2 107:2 118:2 116:2 106:2`.

- 154 Tempo Push-up with Pause (4 sets), 174 Inchworm Push-up Walkout (2 sets), 172 Squat Thrust to Push-up (3 sets). Interleaved sequence `154:1 174:1 172:1 154:2 174:2 172:2 154:3 172:3 154:4`.

## Git audit before teammate integration

Initially clean on main tracking origin/main. Final local diff: 11 tracked files changed, 650 insertions, 538 deletions. Five new untracked files: REVISION_CHECKLIST.md, REVISION_REPORT.md, benchmark.py, test_browser.py and test_revision.py. Git diff --check exited successfully. No staging, commit, push, pull or deployment was performed.

## Teammate integration audit

**Scope.** Local HEAD and the verified merge base are both `bb7a0a24e230c8d7a712a27eee7f16e99fbfb50b`. The source of incoming changes was `3a58a8f`. HEAD was cleanly identifiable beneath 11 previously modified tracked files and five untracked master deliverables. The sibling master backup exists. Its database, planner, benchmark, exercise catalog and sampled overlapping Python and JavaScript files matched the pre-integration versions.

| Incoming history | Integrated effect |
|---|---|
| 7729ff3 | Complete-set guide controls. |
| 6d553a3 | Completion overlay, save-and-clear, account-scoped unfinished list, resume and persistence. |
| f6b34c6 | Merge joining the teammate work to the shared history. |
| b4754b0 | Fourteen goal-card JPEGs and their filename mapping. |
| cc2bbaa | Tracker and history styling, simplified hover previews, registration-only password minimum, weekday and year-to-date monthly chart buckets. |
| 0a64323 | Confirmation and recovery flows for creating, starting, resuming and redoing workouts. |
| 3a58a8f | Visible header branding updated to LockIn. |

**Three-way file inventory.** The five overlapping tracked files were app.py, workout_storage.py, static/app.js, static/index.html and test_app.py. Target-only changes were static/app.css, test_workout_storage.py and the 14 JPEGs under static/workout-focus. All JPEG blobs matched the target byte for byte. Local-only tracked changes at intake were MEMBER1_GUIDE.md, MISSING_EXERCISE_MEDIA.md, README.md, exercises.py, recommendation.py and test_recommendation.py. The five untracked master files were retained: REVISION_CHECKLIST.md, REVISION_REPORT.md, benchmark.py, test_browser.py and test_revision.py. This integration extended the browser test, checklist, report and README.

**Conflict decisions.** The guide uses each backend step's key, phase, timing and cursor. Interleaved and block modes round-trip through the start request. The target's profile removal conflicted with the working master profile, so the profile navigation, content and responsive icon styling were retained. Confirmed discard remains available separately from save-and-clear. The overlay requires successful set saves before finishing. Closing the sheet preserves progress as a paused snapshot. A browser refresh leaves the active slot available for automatic restoration.

The three new endpoints are GET /api/paused-workouts, POST /api/active-workout/pause and POST /api/paused-workouts/&lt;session_id&gt;/resume. Each uses the authenticated account ID. Pause validates the same revision, cursor, set keys and mode as a progress update. It compares and deletes the active row and inserts the incremented snapshot in one transaction. Resume takes a SQLite write lock before checking the active slot and restores exactly one saved session. This preserves the original plan, totals and sequence across a switch. The teammate API test now sends the current revision and additionally verifies stale rejection before pause and after resume. An unrelated account cannot list or resume the saved session.

**Exclusion audit.** The diff from `3a58a8f` to `1e54f8f` touches exactly six files. In recommendation.py it adds TRANSITION_SECONDS (30), MAX_SETS_PER_EXERCISE (6), REP_SECONDS_BY_TYPE, REST_SECONDS_BY_TYPE and REP_RANGES_BY_LEVEL. It introduces _rest_seconds, _exercise_duration_seconds, _update_exercise_duration, _prepare_exercise and _scale_exercise_volume, and changes recommend_workout to calculate rounded exercise minutes and grow prescriptions toward the requested time. MEMBER1_GUIDE.md describes those rules. test_app.py and test_recommendation.py add or revise expectations for scaled volume, difficulty-specific rep ranges and strength timing. In static/app.js it adds instructions-first preview ordering and renderWorkoutTimeEstimate, invoked when rendering or clearing a workout and after generating a plan. static/index.html adds an estimate element and a cache-busting script query. These hunks were excluded. The retained local planner and benchmark match the pre-integration backup. Budgeting, set counts, rest, transitions, the set timer and estimated duration still follow the master server sequence.

**Verification.** The pre-integration suite passed 51/51. The integrated suite passed 53/53 with zero skipped. Both new target tests run alongside the existing unit, Flask, app recreation, authorization and multi-client conflict tests. The independent two-profile Chrome journey passed, including eight scheduled sets in the final browser run. It decoded all 14 goal images, saved progress, refreshed, logged in from a clean profile, paused and resumed the same workout, completed the guide and checked history. It also checked profile, library, stats, redo, cancellation and confirmation of a new plan, starting in block mode, discarding it and resuming the earlier redo. All 155 active exercise records resolved to local media. Static inspection found zero duplicate HTML IDs, missing literal DOM references or duplicated named JavaScript functions.

The integration-time database SHA-256 was `E98F7C5E5AFC83B7311B01E49755F93508EFFF31745E9DE159CDD8E0C5564AD1`. This is a new baseline measured before this task's tests. A read-only backup was migrated twice in a temporary directory. All original fields and rows in users, active_workouts, workouts and workout_exercises compared equal, and SQLite integrity and foreign-key checks passed.

**Future Git reconciliation.** These are working-tree changes. Local HEAD still trails the fetched origin/main by eight commits. A maintainer can later preserve the reviewed integrated snapshot in a local commit, fetch again, then prepare a review branch based on the current shared tip. If the team agrees to undo the timing change across the project, revert 1e54f8f with a new commit on that review branch. Apply the reviewed local integration and reconcile overlapping hunks against the verified snapshot. Preserve any newer remote contributions, rerun the checks and merge through a normal pull request. This keeps the original timing commit visible in shared history. Production checks still require an authorized release, persistent hosting storage and testing on physical devices as described above.

**Full-grid benchmark.** The unchanged benchmark ran 64,512 preference combinations with both original seeds. All 129,024 plans passed. There were zero insufficient requests in the supported grid. The separate one-minute probe returned insufficient and the invalid-input probe was rejected. Equipment, goal, ceiling, duration, phase, variation, near-equivalent, missing/extra set and duplicate-set violations were all zero. All 64,512 seed pairs produced different lists. There were 1,017 unique lists across the grid. Of 43,008 advanced requests, 41,088 selected more than one advanced exercise. The detailed available/selected distribution matched the master table above.

The planner averaged 1.088 ms wall time with a 67.552 ms maximum, compared with 1.217 and 45.476 ms previously. Mean CPU time was 1.053 ms and maximum CPU time was 15.625 ms. Coverage, variation and advanced selection counts matched. The higher single wall-clock maximum has no identified cause. The planner source and benchmark were unchanged.

**Final local state.** The real database hash matched the integration-time baseline after testing. Git diff --check passed. The index was empty of staged changes. Against HEAD, 13 tracked files changed, with 1,656 insertions and 733 deletions. The 19 untracked files consist of the five pre-existing master deliverables and 14 focus images. No commit, pull, push, branch change or deployment occurred.

## Workout experience revision

This audit covers the local working tree on 6 December 2026. The earlier sections record historical runs with their own database checksums. The requirement ledger in REVISION_CHECKLIST.md retains the original UI/UX prompt from section 0 through section 26 and the final execution instructions. Its evidence references apply to the individual items in each group.

### Timer investigation and schedule

**PASS.** The previous `recommendation.py:timing` budgeted a complete catalog slot. The previous `static/app.js:renderCurrentWorkoutStep` ran work, recovery and transition against that slot, then explicitly displayed any time left as “Setup / pacing allowance.” For Regular Push-up (ID 4), the 100-second slot contained 24 seconds of work, 15 of recovery and 5 of preparation. The remaining 56 seconds explain a countdown close to a minute. The earlier timer also assigned a transition to repeated sets and retained recovery and preparation after the final set. No second interval was necessary to reproduce this result.

**PASS.** The planner still uses the conservative catalog cost to select exercises. `build_sequence` now totals only playable work, scheduled rest and a five-second preparation when switching exercises. One at a Time groups sets. Mix It Up alternates within the same phase and difficulty. Different body areas may alternate within a round without default rest. Explicit rest, repeated movements, round boundaries and advanced work preserve recovery between entries. The last entry ends after work. No additional volume is introduced to spend unused time. All 155 catalog prescriptions were checked. The synthetic two-movement test verifies both grouped recovery and the explicit-rest override.

**PASS.** `paintClock`, `runClock`, `freezeClock` and `clockExpired` display Workout, Rest and Get Ready with a single interval. Each set requires confirmation. In automatic mode the next exercise starts when its scheduled waits expire. In manual mode the user starts the next exercise and any required preparation plays once. A mode change pauses and checkpoints the timer. The user can stop the countdown or add 15 seconds of rest repeatedly. Independent Chrome profiles verified refresh, resumed progress and saved preference. Display checks cover 00:00, 00:01, 00:05 and 10:01 and their percentages.

### Interaction and visual review

| Requirement | Result and evidence |
|---|---|
| Style labels and responsive controls | PASS. Native selectors in static/index.html keep the existing block/stagger values. static/app.js supplies examples, plain-language descriptions and the currently selected style's estimate. Chrome exercised both styles. |
| Circular timer and spacing | PASS. static/app.css uses the existing dark plum surface, lavender work accent, muted blue preparation and olive rest. State names and numeric values accompany the circle. The controls wrap, timer digits have fixed-width numerals and destructive actions have separate spacing. Reduced-motion styles and carousel scroll behavior honor the browser preference. |
| End Workout | PASS. A native dialog initially focuses Keep Working Out. Save Progress & Exit uses the account's unfinished-workout store, including before the first set. End Without Saving checks session and revision and removes only the active session. Browser checks verified keep, save, resume, discard, stale deletion rejection and preservation of history. |
| Workout Journey and Why This Workout | PASS. renderJourney uses the returned exercises, phases, levels and actual completed set keys. Each entry shows its set fraction and status. The active sheet also exposes the journey. The explanation uses the actual goal, difficulty ceiling, equipment, estimated minutes and requested budget. |
| Smart Exercise Swap | PASS. build_recommendation filters the replacement against phase, level, goal, equipment, remaining budget and movement compatibility. It reuses the preview seed and history snapshot. Only preview cards expose swap controls. Start and swap are mutually exclusive while replacing an exercise. The browser exercises preview, swap and start. PlannerTests checks that other entries remain intact and an invalid ID is rejected. |
| Voice Coach and sound | PASS for local software behavior. announce uses browser speech synthesis and one optional short Web Audio cue at a state change. Pausing cancels speech. The interval updates visuals only. The controls are independent, persist locally and disable unavailable APIs. Chrome exercised toggles and completed a session with both APIs unavailable. Audible quality on real speakers is BLOCKED by the headless environment. |
| Completion recap | PASS. save_user_workout associates optional feedback with the authenticated session. The existing completion overlay fetches saved history before showing its goal, exercise count, set count, planned duration and elapsed time including breaks. The two-profile browser test verified the stored feedback and history count, then exercised redo. |
| Accessibility and responsive review | PASS for local DOM, keyboard focus, screenshots and headless Chrome. The native end dialog focuses its least destructive action. Timers avoid broadcasting every tick through a live region. The mobile-sized viewport passed the horizontal overflow check. Reviewed the seven images below. The review led to higher-contrast timer text, a clearer next-exercise cue and an accessible journey inside the active sheet. |

Local screenshots from the real Chrome interface:

- [Workout style selection](screenshots/workout-style.png)
- [Workout Journey](screenshots/journey.png)
- [Workout timer](screenshots/work.png)
- [Mobile Rest](screenshots/rest.png)
- [Mobile Get Ready](screenshots/ready.png)
- [Mobile End Workout confirmation](screenshots/end.png)
- [Mobile completion recap](screenshots/recap.png)

### Persistence, architecture and verification

**PASS.** Flask keeps the account-scoped snapshot and compare-and-set revision. prepare_workout updates legacy sequences while retaining progress keys. update_active_workout_progress validates the clock checkpoint and preference. The existing workout and history routes handle completion, feedback, resume and deletion. The planner owns the schedule, and JavaScript consumes its durations. This revision adds no application dependency, table, service, camera feature or external API.

**PASS.** The baseline suite passed 53 tests. Final `python -m unittest discover` passed 55 with zero failures and zero skips. The additional cases cover a constraint-preserving swap and grouped versus explicit recovery. Existing tests were extended for legacy snapshots, restart restoration, invalid clock data, mode validation, unequal sets, stale writers and duplicate saves. Test databases and Chrome profiles were temporary.

**PASS.** Final `python test_browser.py` completed seven scheduled sets across two independent Chrome profiles. The run covered registration, media decoding, preview explanations, swap, set confirmation, pause, refresh, sign-in from a clean profile, stale deletion, manual and automatic transitions, a mode change, extra rest, an unsupported audio environment, saved recap and feedback, tracker, profile, library, unfinished sessions, redo and new-plan confirmation. It checked that expiry did not confirm an exercise. An earlier complete run exercised nine sets. The final harness also monitored JavaScript errors and unhandled rejections and tested speech dispatch and mute behavior where supported. A separate screenshot journey completed eight sets. A delayed native-dialog close event found during regression testing was fixed so it cannot clear a newly opened confirmation.

**PASS.** All 155 exercises resolve to local media through the application's actual media lookup, including its fallback. All 14 focus image Git blob hashes matched 3a58a8f. Static inspection found zero duplicate HTML IDs and zero unresolved literal el() references. The real fitness_tracker.db SHA-256 before and after the revision was `4B21D698BC5F49DB09846E09F8E7523F10F0DAF49508B86540304C5560175F9D`.

**Git and files.** Branch main remains at bb7a0a2. The working tree includes the previous local master work and teammate work through 3a58a8f. The integration ledger above records the source boundary. This revision used no changes from 1e54f8f. The 13 modified tracked paths are MEMBER1_GUIDE.md, MISSING_EXERCISE_MEDIA.md, README.md, app.py, exercises.py, recommendation.py, static/app.css, static/app.js, static/index.html, test_app.py, test_recommendation.py, test_workout_storage.py and workout_storage.py. The untracked deliverables are both revision documents, benchmark.py, test_browser.py, test_revision.py, the 14 goal images under static/workout-focus and seven screenshots. The index is empty and git diff --check passed. Git reported its ordinary working-copy line-ending advisory for test_workout_storage.py.

**External verification and limits.** Hosted persistence across redeployment and physical cross-device behavior are BLOCKED. This task permits local work only and provided neither a second physical device nor a persistent hosting environment for release testing. Two local browser profiles and a Flask restart against persistent temporary SQLite passed. Speech quality and real speaker output require hardware. A forcibly killed browser may return to the last acknowledged checkpoint because its pagehide request might never reach the server. Reopening leaves the timer stopped and preserves confirmed sets.


### Final full-grid benchmark

**PASS.** benchmark.py evaluated 64,512 preference combinations at seeds 3 and 17. All 129,024 plans passed. Each plan was expanded and independently checked in both styles, giving 258,048 checked sequences. The validator checked expected rest, exact switch duration, positive work, slot totals, unique set keys and the time budget. Equipment, difficulty, goal, phase, variation, near-equivalent movement, duration, duplicate sets, missing/extra sets and timing each had zero violations. All seed pairs differed. The run produced 1,017 distinct exercise lists. The one-minute and invalid-input probes returned the expected results.

Mean planner wall time was 1.08848 ms and the maximum was 73.431 ms. Mean CPU time was 1.06073 ms and the maximum was 15.625 ms. The previous integration run averaged 1.088 ms with a 67.552 ms maximum. Coverage and selection counts were preserved. These timings measure recommendation generation and exclude the benchmark’s sequence validation.

## LockIn V3 audit

The V3 baseline passed 55 automated tests. The interrupted tree already contained the Focus Mode structure, audio controller, original WAV tracks and initial timed-set metadata. Its browser harness still called the former announce function. The earlier V2 results above are historical evidence.

The setup screen now uses Same Exercise, Alternate Exercises and Continue Mode. Your Plan and About Your Plan expand on demand. The active player gives priority to the demonstration, set information and circular timer. The set list and visible exercise instructions are expandable. Audio and Player Settings have separate dialogs. The recap uses the existing history route and identifies which recorded sets were timed intervals.

| Independent finding | Resolution and evidence |
|---|---|
| Speech could hold the start without explaining the wait | static/app.js runClock, speakSetup and clockExpired coordinate the current sentence. A preparation wait explicitly shows Get Ready and Listen with the time label hidden. The planned countdown starts with movement guidance. |
| Browser used obsolete announce call | test_browser.py now uses playerAudio.say and restores native speech methods in finally blocks. The second profile also exercises missing speech and Web Audio APIs. |
| Manual completion stopped music | completeSet and renderCurrentWorkoutStep preserve the active transport across set, rest and preparation boundaries. A genuine workout pause stops music and speech. The browser advances through manual waiting while checking live media state. |
| Refresh checkpoint could lag | saveLeavingCheckpoint pauses and requests a revision-checked write when the document is hidden or leaves. Restart or refresh returns to the latest acknowledged snapshot. An abrupt kill may skip the final event. |
| Music provenance undocumented | README.md records local synthesis and the distribution basis for each WAV. Python verified the three PCM containers and Chrome requested local tracks. |
| Repeated-set speech chose a fixed index | exerciseGuidance uses a movement reminder selected for concise cues from the existing instructions. Replay speaks the full metadata. The coach provides no physical observation. |
| Music was ducked too far and faded too quickly | The single controller in static/workout-audio.js targets 35% of user volume during speech, with 300 ms fade-down and 1,000 ms recovery. At 65% it targets 22.75%. Controlled browser checks verify midpoint, endpoint, speech chains, track switches, volume changes, mute, error and watchdog. |
| Continue label implied exercise-only changes | Continue Mode applies to sets and exercises. Auto advances scheduled timed work. Manual waits for the next start. Done confirms repetitions. |
| Voice capability checked incompletely | createWorkoutAudio checks both speech objects. Unavailable Voice Coach controls are disabled and the Audio panel explains why. |
| Audio contained unrelated settings | The Audio dialog contains voice and music controls plus sound effects. Player Settings contains continuation, wake lock and the keyboard reference. Fullscreen remains in the player header. |

Ordinary work expiry ends the workout interval while preserving the current spoken sentence. Scheduled rest can run concurrently with that sentence. The remaining speech queue is dropped at the boundary. A sentence must finish or reach a bounded browser-event fallback before another movement starts. Pausing, disabling voice or exiting cancels speech immediately. An explicit transport pause and Music off operate independently from the workout timer. Guided is the setup default. Microphone commands were optional and were left disabled by design. Buttons and keyboard shortcuts provide completion, pause, resume and replay.

Timed sets still count toward scheduled progress, and the saved timed_set_keys distinguish elapsed intervals from confirmation. Flask validates those keys against the authenticated plan and rejects a repetition set labeled as timed. The existing SQLite schema and recommendation algorithm support the revision.

**Automated checks.** 56 tests passed with zero failures or skips. The benchmark verified 129,024 plans and 258,048 sequences with zero measured constraint violations. Average planner time was 1.08824 ms and maximum was 77.806 ms. Media resolution was 155 of 155. All 14 teammate focus assets matched 3a58a8f. Static inspection found no duplicate IDs or unresolved literal el() IDs.

**Database and Git.** fitness_tracker.db remained at V3 intake SHA-256 E17A6F71279F82D1A0E0D19A50D75388C06159F397C748060AEB97D23E501517. The current application database differs from the older V2 historical checksum. This audit compares only the V3 intake and post-test file. All test accounts used temporary SQLite databases. The staging area remained empty and git diff --check passed. V3 source changes touch app.py, static/index.html, static/app.css, static/app.js, static/workout-audio.js, test_browser.py and test_revision.py. The three WAVs and v3 screenshots are local additions. The revision does not incorporate 1e54f8f.

**Verification limits.** Actual listening quality, physical-device synchronization and hosted persistence require external hardware or hosting. Browser-controlled volume tests verify software gain behavior. Browser/OS speech output, system autoplay rules, hardware volume restrictions and wake-lock permissions still apply. An abrupt browser termination may restore the last acknowledged checkpoint.


### Final Chrome and visual evidence

The final two-profile Chrome run passed an eight-set session. It used a deterministic recommendation seed so the same journey includes a repetition set and a time-based set. Checks covered preview, swap, Focus Mode, keyboard pause, Guided, Minimal and Off, Preview Voice and Replay, active speech at both work boundaries, music through Manual waiting, Auto advancement, unsupported APIs, refresh, separate-profile restoration, stale deletion, optional feedback, recap, history and redo. Headless Chrome loaded metadata for all three tracks. The capture run also exercised fullscreen with a simulated user gesture. Actual voice sentences and gain changes were observed through controlled browser interfaces, with real media playback state and asset decoding checked separately.

The eight screenshots were visually reviewed. The audio panel review led to darker heading text and higher-contrast controls.

- [Setup](screenshots/v3-setup.png)
- [Focus Mode](screenshots/v3-player.png)
- [Workout countdown](screenshots/v3-timer.png)
- [Rest](screenshots/v3-rest.png)
- [Get Ready](screenshots/v3-ready.png)
- [Audio settings](screenshots/v3-audio.png)
- [Recap](screenshots/v3-recap.png)
- [Mobile player](screenshots/v3-mobile.png)

## Settings and recovery follow-up

The Player Settings header was missing its closing tag. Its flex layout therefore contained the entire dialog. The header now encloses only the title and Done button. Player and Audio settings use a responsive 520px maximum width, content-sized height, wrapping rows and vertical overflow where needed. Desktop and mobile Player Settings and mobile Audio Settings screenshots were inspected. Chrome checked both dialogs for horizontal overflow in desktop and mobile profiles.

The scheduler's fallback is 15 seconds. Some cardio records explicitly require 30 seconds. Explicit rest is preserved. In Same Exercise mode, the generic fallback is omitted when switching between different, non-advanced exercises with disjoint body areas. Consecutive sets, overlapping areas and advanced movements retain recovery. Alternate Exercises continues to group compatible entries within a round. A switch retains five seconds of preparation. Take a break is accessible during work and preparation, and rest can be extended.

The final automated suite passed 56 tests. The two-profile browser journey passed eight sets, including voice at timer expiry, music during manual waiting, ducking and persistence. Screenshots are screenshots/v3-settings-desktop.png, screenshots/v3-settings-mobile.png and screenshots/v3-audio.png. The real database hash observed after testing was 045184D3CAF5EF1AAC5F8C76F4143A7FEAC85C2393363899DF0DB710871E3315. No intake hash was recorded during this follow-up, so an exact before-and-after comparison for this turn is unavailable. Tests used temporary databases.
The full-grid benchmark passed 129,024 plans and 258,048 sequences with zero measured violations. Mean recommendation time was 1.303 ms and the maximum was 65.954 ms.

## V4 work in progress

The original LockIn mark is HTML and CSS in the existing project. No separate logo or favicon asset was found. The V4 override preserves its existing shape, typography and colors. Theme controls and an initial Obsidian Plum palette have been added, along with explicit authentication input and autofill colors. These are a foundation requiring further visual and interaction work. The 56-test baseline and the existing eight-set two-profile Chrome regression passed. The complete V4 redesign, both-theme visual audit, motion integrations and final verification remain outstanding. The application database SHA-256 at V4 intake was 045184D3CAF5EF1AAC5F8C76F4143A7FEAC85C2393363899DF0DB710871E3315.


## V4 continuation

The Obsidian Plum interface now includes a long-form public story using the existing cardio image and an actual exercise demonstration, split-screen authentication, local Manrope, Light/Dark preference, a desktop sidebar, mobile bottom navigation, an asymmetric planner and theme-aware workout/settings surfaces. The existing LockIn brand markup and colors are retained. The auth form uses explicit opaque input colors and a password visibility button. The design uses restrained glass on the contextual panel and solid timer and input surfaces for readability.

GSAP/ScrollTrigger 3.13.0 drives selected landing reveals. Motion 12.23.12 supplies the application page scale/fade. Lenis 1.3.8 is restricted to the public page and coordinated with ScrollTrigger. Motion initializes only when the browser does not request reduced motion. The existing timer and audio managers are independent of these animations. Sources and licenses are listed in README.md. Library APIs were checked against https://github.com/darkroomengineering/lenis, https://motion.dev/docs/animate and https://gsap.com/docs/v3/Plugins/ScrollTrigger/.

The actual browser images under screenshots/v3-landing.png, v3-story.png, v3-login.png, v3-login-typed.png, v3-login-error.png, v3-signup.png, v3-dashboard.png, v3-dashboard-light.png, v3-plan.png, v3-player.png, v3-rest.png, v3-ready.png, v3-settings-mobile.png, v3-audio.png, v3-end-confirm.png, v3-tracker.png, v3-recap.png, v3-mobile-auth.png and v3-mobile.png were captured in temporary browser profiles. The landing, authentication, dashboard, player, dialog, tracker and recap images were inspected. The first review found low contrast in the active Light navigation, Dark tracker and Dark recap. Their colors were corrected and the tracker and recap were recaptured and reviewed.

The 56-test suite passed. The final Chrome regression passed an eight-set two-profile session including landing links, theme switching during an active workout, swap, auto/manual transitions, voice, music, pause, restoration and recap. The full recommendation benchmark produced 129,024 valid plans and 258,048 sequences with zero measured violations. Mean planner time was 1.146 ms, maximum 81.350 ms. The real database hash remained 045184D3CAF5EF1AAC5F8C76F4143A7FEAC85C2393363899DF0DB710871E3315. The index remained empty and git diff --check passed with a line-ending advisory.

V4 remains partially verified. Browser autofill, all six requested viewport widths in both themes, exhaustive component contrast, reduced-motion runtime behavior, landscape layouts, history-specific screenshots and real-device performance were not fully audited. The existing cardio image was reused from the integrated teammate files; its original licensing was not independently re-established. The complete individual acceptance audit remains pending. Hosted persistence, physical cross-device behavior and real-speaker quality remain external checks.


## V4 acceptance follow-up

The teammate cardio photograph is present in commit b4754b04d2a8d7239d0ea70b8c3a8fe203e6505e, which records only that workout-focus images were added. The repository's RepDB attribution applies to RepDB exercise data and does not establish the photograph's rights. Its EXIF and XMP identify no creator or license. Its license therefore remains unverified. Preserve the teammate file locally and obtain its license or replace the public-page use with an appropriately licensed image before public distribution.

A real Chrome desktop and mobile journey measured authentication input foreground and placeholder contrast against the rendered white background in both themes. Both exceeded 4.5:1. The harness checked labels, focus outline, password visibility, failed login and successful registration/login. Browser-managed autofill itself was not reproduced in the temporary headless profiles. The CSS autofill treatment is implemented but the native autofill appearance remains unverified.

A reduced-motion Chrome run completed eight sets with the landing motion and Lenis disabled. A normal run checked that GSAP, Motion and Lenis loaded, that a Motion page animation was requested, and that landing animations and smooth scrolling stopped after sign-in. The browser journey also exercises modal, timer, voice and music behavior. These checks do not establish low-powered-device performance.

A separate mobile workout-history screenshot is screenshots/v3-history.png. Review exposed low contrast in its goal label, so static/app.css now gives the Dark theme label a light foreground. Chrome was rerun to capture the correction. The desktop/mobility viewport matrix uses test_v4_matrix.cjs and Chrome DevTools with widths 320, 390, 768, 1024, 1440 and 1920 in both themes. It checks document and open-dialog horizontal overflow at 900px height. A first version incorrectly counted the desktop scrollbar as overflow. The check now compares document width with the actual viewport width. These checks do not substitute for comprehensive WCAG testing or physical-device review.


The final matrix completed the two-profile, eight-set workout journey and all 12 theme/width combinations for the landing, login, signup, dashboard, plan, player, Player Settings, Audio Settings, End Workout, recap, tracker and library. The measured criterion was horizontal overflow and dialog bounds. A Chrome DevTools Tab key event also moved focus from username to password. The refreshed history screenshot was inspected and its goal label is readable. The earlier full recommendation benchmark remains applicable because no planner or benchmark code changed during this follow-up.

The footer brand now retains its original foreground color in both themes. On Light mode it has a dark surrounding surface for visibility. The baseline and final database hashes both equal 045184D3CAF5EF1AAC5F8C76F4143A7FEAC85C2393363899DF0DB710871E3315. The final full automated suite passed 56 tests. git diff --check reported only line-ending advisories and no staged changes were present.


## V4.1 refinement

The wheel issue was caused by leaving Lenis attached after calling stop() at sign-in. A stopped Lenis continued intercepting wheel input on application pages. The landing instance is now destroyed on sign-in and recreated on logout, with its GSAP ticker callback removed during destruction. Chrome DevTools wheel events moved the page on the landing, dashboard and tracker and scrolled the workout panel after each settings dialog closed. The reduced-motion browser journey uses native scrolling.

Soft Amethyst uses #41384D canvas, #665873 surface, #DCCBEF accent and #FCF8FF primary text. Pearl Lavender uses #E8E1ED, #F5F0F7, #79618F and #382D43. Selected surfaces use tinted layers, directional reflection, 32px backdrop blur, saturation and inset/elevation shadows, with opaque fallback. Form controls and the timer remain solid. Screenshots were inspected locally. No supplied reference image was available in the attachment, so a direct comparison to that reference remains unverified.

Workout style and continue descriptions now sit below and are associated with their selectors. Audio and Player Settings close on a matching backdrop pointer-down and pointer-up and return focus to their triggering controls. The destructive end dialog remains separate. The music transport has a 14px gap. The Set List presents server sequence entries with their recovery and switch durations. Rest represents the existing recovery field, consistent with the three-state timer.

The instruction timeline is built from the existing exercise instructions. Speech synthesis start/end/cancel callbacks carry the associated set and instruction index. Only an actual start event highlights a sentence. Unsupported speech leaves readable static instructions. A finishing prior sentence is identified separately when the exercise changes. Audio and timer ownership stay in their existing controllers. The browser test uses simulated utterance events; voice event delivery varies between browsers. The shared duration formatter presents elapsed session seconds as M:SS or H:MM:SS. Missing and invalid values use a dash.

The full automated suite passed 56 tests. The existing recommendation benchmark remains applicable because recommendation.py and the backend scheduling code were not changed during V4.1. Chrome matrix and screenshot evidence are recorded in the checklist. Representative original assets and logo references were preserved. The cardio photograph license, actual browser autofill and assistive-technology review remain unresolved from V4.

The database SHA-256 observed during this revision was 26E269BF201773E9BD34588F7E34D8E124723560E2170C477066C61F2D7BE8F7. It differs from the preceding V4 report's 045184D3CAF5EF1AAC5F8C76F4143A7FEAC85C2393363899DF0DB710871E3315. No new intake hash was taken before this revision's work, so the time and cause of that change cannot be established. The automated and Chrome tests use temporary databases.


### V4.1 resume verification

The interrupted screenshot run completed successfully. Desktop and mobile Player Settings, Audio Settings, both dashboard themes, Set List, speech highlight and mobile workout screenshots were inspected under screenshots/v41-*. Both settings dialogs passed real Escape and focus-return checks in Chrome's viewport matrix. Normal and reduced-motion runs passed real wheel tests and six-width, two-theme horizontal-overflow checks. These tests do not establish complete WCAG conformance.

A speech error or watchdog timeout previously used the same callback as normal speech completion, so it could mark a sentence as completed. static/workout-audio.js now reports the error separately. Chrome simulated start, completion, error and a stale callback and verified the instruction highlight. This does not establish real-device speech-event reliability or listening quality. The final two-profile browser regression passed eight scheduled sets, and the complete Python suite passed 56 tests.

The V4.1 resume intake and final database SHA-256 were 26E269BF201773E9BD34588F7E34D8E124723560E2170C477066C61F2D7BE8F7. This verifies this resume turn only. The discrepancy with the earlier V4 report remains unexplained as documented above. Recommendation and scheduling code did not change during V4.1, so the previous benchmark was retained. Real browser autofill, exhaustive assistive-technology and component contrast checks, physical devices and the original reference image remain unverified.


The duration presentation audit also converted exercise hold, work, movement and prescribed rest labels to the same clock formatter. Planned minutes remain labeled as estimates. One subsequent Chrome run timed out while reopening a saved workout. An immediate retry of the same two-profile journey passed. The cause of that intermittent timeout was not established, so resume reliability remains a regression risk requiring further investigation. No recommendation benchmark was rerun.


A subsequent inspection found a possible close-transition race behind the intermittent reopen timeout. The workout sheet now tracks whether it is actually closing before accepting a transition-end event. A targeted Chrome regression dispatched a delayed transform transition event immediately after reopening and verified that the sheet stayed visible. The full two-profile journey then passed. The original timeout was intermittent, so this is a tested preventive fix rather than a confirmed reproduction of its exact cause.

## V4.2 work in progress

Chrome reproduced a specific Auto-progression blocker: `runClock` waited for the current speech sentence (or its watchdog) before starting a workout timer. The new browser assertion withheld the speech completion event and failed on the original code. The timer now starts independently while speech continues using the existing audio lifecycle; the two-profile browser journey passed with the updated assertion. This establishes one cause, not that every reported progression problem has been found. Speech events in this check are simulated.

The existing scheduler uses `rest_seconds` or a 15-second fallback and conditionally omits recovery for certain distinct, low-demand adjacent exercises. No scheduling code has been changed in this checkpoint. Recovery classification, optional rest, server-authoritative controls, duration and saved-session handling remain to be implemented and tested together; avoid removing prescribed recovery to meet a time target.

Navigation uses consistent inline outline icons with shared geometry and explicit hover colors. Equipment icons inherit their rendered chip foreground. The existing Chrome viewport matrix passed 12 width/theme combinations for landing, authentication, dashboard, plan, settings, player, recap, tracker and library; it checks overflow and selected interactions, not all icon contrast, hover and visual requirements. Profile, account preferences, rest controls, glass previews and material approval remain outstanding.

The Python suite passed 56 tests. V4.2 database intake SHA-256 was 0362023799B25B0285156399E3B33338DD5DA4392EBE96420F827F595308AAF9. Read-only SQLite integrity returned `ok` and foreign-key check returned zero violations. No migration was performed. The prior historical checksum discrepancy remains unexplained. The browser tests use temporary databases. No recommendation benchmark was rerun because scheduling code is unchanged.

At this checkpoint the same database SHA-256 was observed, `git diff --check` passed with a line-ending advisory and the staging area was empty. The Auto-mode speech assertion passed in a fresh two-profile Chrome run, which also captured screenshots. `screenshots/v42dashboard.png` and `screenshots/v42dashboard-light.png` were visually inspected; they show the revised desktop sidebar in both themes. The complete V4.2 task and the material approval checkpoint have not been reached.

### V4.2 resume — implementation and material checkpoint

The existing 15-second generic fallback was applied before adjacent movement context was considered. `recommendation.build_sequence` now keeps prescribed rest and conservative recovery for repeated movements, shared body areas and advanced work, while grouping eligible routine breaks after approximately three completed steps. `recovery_kind` distinguishes required recovery from optional rest; five-second preparation remains separate. Existing saved version-2 sequences are not silently rebuilt. The estimates use the resulting sequence. The benchmark timing assertion was changed to check these new classifications and arithmetic, retaining its other independent constraint checks.

The active-workout PUT contract accepts revision-checked `rest_action` values. Skip is offered only for optional rest and rejected for required recovery; Extend adds 15 seconds. Stored `rest_events` record extensions and the elapsed/skipped portions and adjust the session estimate. `clock.after` identifies the completed set across out-of-order selections; older saved clocks use the previous-step fallback. The Set List uses server steps and recorded events. The general clock checkpoint API remains client supplied, and the timeline does not separately record actual time spent in every unplanned pause. Chrome exercised required and optional rest, extension, a real refresh, duplicate Skip, stale revisions and a delayed set-save acknowledgment. Audio continued through the exercised transitions; speech events in tests were simulated. `screenshots/v42-review-optional-rest.png` was inspected.

The Profile combines actual account identity and stored creation timestamp, deterministic username initials, equipment and workout defaults, soundtrack and appearance controls, and logout. New accounts are not assigned a goal. Preferences use authenticated, account-keyed JSON rows in the existing `app_settings` table; there was no schema migration. This storage assumes that table exists: an installation initialized with an externally supplied signing key and no `app_settings` table would need a protected migration before preferences could be saved. Two-account HTTP and Chrome switch/login tests checked isolation, invalid values, reload persistence, planner prefill and a temporary override. Profile audio controls share the existing audio controller, and production no longer uses the unscoped audio localStorage cache. Theme still has a device-level startup cache, so a theme change may briefly be visible before the newly signed-in account's preference loads.

The equipment icon inherits its chip foreground, sidebar links use matching outline SVGs with stable padding and explicit hover colors, and color transitions that could briefly obscure labels are disabled. The Dark library search field and icon now use theme-aware colors. Audio transport and exercise-dialog close controls use outline SVGs. Chrome checked Profile navigation/hover geometry and all equipment checked/unchecked icon colors at 320, 390, 768, 1024, 1440 and 1920 pixels in both themes. It checked search text/icon and transport icon contrast in both themes. Inspected screenshots: `screenshots/v42-profile-light.png`, `v42-profile-dark.png`, `v42-profile-mobile.png` and `v42-audit-audio.png`. This is targeted coverage, not exhaustive component or disabled-state contrast testing.

Three isolated CSS material comparisons are in `static/glass-preview.html`. The inspected browser captures are `screenshots/v42-glass-a-light.png`, `v42-glass-a-dark.png`, `v42-glass-b-light.png`, `v42-glass-b-dark.png`, `v42-glass-c-light.png` and `v42-glass-c-dark.png`. A uses deeper diffusion, B uses more pronounced translucent reflections, and C combines B's floating treatment with more opaque satin content. They approximate optical effects in CSS; they are not physically accurate refraction. At that historical checkpoint no new material had been applied; Sample B was subsequently approved and applied as recorded below.

The final Python suite passed 59 tests. The complete two-profile Chrome journey passed eight sets plus two-account switching, delayed acknowledgment, duplicate completion, rest controls, music and saved history. A separate Chrome run passed extended-rest browser refresh and duplicate Skip. The full revised recommendation benchmark passed 129,024 plans / 258,048 sequences with zero measured violations; mean 1.182 ms, maximum 45.614 ms. Tests used temporary databases. The real database intake and final SHA-256 were both 0362023799B25B0285156399E3B33338DD5DA4392EBE96420F827F595308AAF9; read-only integrity check returned `ok`, foreign-key check returned zero violations, and no migration occurred. `git diff --check` passed with the existing line-ending advisory; staging was empty.

The final Chrome run also measured the goal-selector icon in enabled and disabled states and the exercise-dialog close icon against their rendered backgrounds in both themes. This supplements, but does not turn, the targeted icon review into an exhaustive accessibility audit.

Remaining limitations are listed individually in the acceptance checkpoint. In particular, physical-device speech/listening, browser-managed autofill, comprehensive assistive-technology/contrast coverage and the inherited cardio-image license have not been established. Current HEAD contains neither `3a58a8f` nor `1e54f8f` as an ancestor; the former's LockIn capitalization is present in the working tree, but ancestry alone cannot prove the full earlier manual integration. No Git mutation or deployment was performed.

### V4.2 final acceptance — approved Sample B

The user explicitly approved Sample B Liquid Glass, superseding the earlier Hybrid direction. `static/app.css` now applies its translucent tint, directional reflection, 17px diffusion, saturation and inset/elevation shadows to major panels, Profile, navigation and dialogs. Secondary cards use a restrained surface without nested blur; inputs, timer and destructive controls retain solid backgrounds. The background uses static soft lighting, and an opaque fallback remains for browsers without backdrop-filter. This is a CSS approximation, not physical refraction. The original LockIn logo, colors, typography and references were not changed.

Production screenshots were visually compared with `screenshots/v42-glass-b-light.png` and `v42-glass-b-dark.png`. Inspected captures include `screenshots/v42-accepted-dashboard-light.png`, `v42-accepted-dashboard.png`, `v42-profile-light.png`, `v42-profile-dark.png`, `v42-profile-mobile.png`, `v42-accepted-plan.png`, `v42-accepted-player.png`, `v42-accepted-setlist.png`, `v42-accepted-optional-rest.png`, `v42-accepted-audio.png`, `v42-accepted-settings-desktop.png`, `v42-accepted-settings-mobile.png`, `v42-accepted-recap.png`, `v42-accepted-history.png`, `v42-accepted-tracker.png`, `v42-accepted-landing.png`, `v42-auth-final-login-typed.png` and `v42-auth-final-signup.png`. The initial CSS cascade left primary panels opaque; it was fixed and the fresh captures show the approved reflections and diffusion. The Sign Up capture also exposed a focused Dark input whose inset shadow was overridden, so the actual typed-text fill and white background are now explicitly retained on focus and autofill. `test_browser.py` checks the actual text-fill color rather than only the CSS color.

The requested mobile dashboard was separately captured and inspected at `screenshots/v42-liquid-mobile-dashboard.png`. A Profile screenshot initially captured during rapid theme changes showed an incomplete repaint; the capture helper now waits for rendered frames and the refreshed Light, Dark and mobile captures were inspected.

The final automated suite passed 59 tests. Chrome passed the normal two-profile/two-account eight-set journey, material assertions, rest controls, timer, simulated speech/audio, theme changes and saved history. A reduced-motion Chrome journey passed. The six-width/two-theme matrix passed the listed landing, authentication, dashboard, plan, workout, dialogs, recap, tracker and library states, including real wheel and dialog Escape/focus checks. The separate Profile matrix checked navigation, equipment and hover at the same widths. Sampled secondary text against pixels from the rendered dashboard panels measured 4.77–5.90:1 in Dark and 7.45–7.59:1 in Light; this is not a complete component contrast or WCAG audit.

No recommendation or scheduling code changed in this material application stage, so the prior 129,024-plan / 258,048-sequence benchmark with zero measured violations was reused. Automated/browser tests used temporary databases. The real database intake and final SHA-256 were 0362023799B25B0285156399E3B33338DD5DA4392EBE96420F827F595308AAF9; SQLite integrity returned `ok` and foreign-key check found zero violations. No migration occurred. Git diff checking passed with the existing line-ending advisory and the staging area was empty. Changes made during this stage are in `static/app.css`, `test_browser.py`, `test_v42_profile.cjs`, screenshots, and these revision documents.

Final acceptance is complete for the approved material application and the stated local tests, with partial limitations: native browser autofill, comprehensive assistive-technology/contrast and physical-device speech/performance were not verified; unplanned pauses are not separately itemized in the timeline; and the teammate cardio image license remains unverified for public distribution. The older unexplained database checksum discrepancy and the existing `app_settings` compatibility limitation remain as documented above. No deployment or Git mutation was performed.

### V4.2 visual defect correction

Dark Library chips inherited light text while retaining a legacy pale background; Profile checkbox labels used flex sizing that let cards shrink to their contents; and the Save button retained the browser's 2px outset border. `static/app.css` now gives filters explicit theme-aware states and equal-width, container-responsive Profile equipment cards. `static/app.js` adds a selection indicator, distinct Bar and Dumbbells icons, and Save loading/error handling without applying defaults after a failed save. Existing account persistence is retained.

Before and after captures include `screenshots/v42-before-library-dark-1440.png`, `v42-after-library-dark-1440.png`, `v42-before-profile-dark-1440.png`, `v42-after-profile-dark-1440.png`, and `v42-after-profile-dark-390.png`; Light, tablet, hover and keyboard-focus captures and computed measurements are alongside them. Chrome checked selected/unselected filters and equipment, actual hover and keyboard focus at 320, 390, 768 and 1440 pixels in both themes; measured minimum ratios were 4.97:1 Dark and at least 9.8:1 Light for the tested controls. This is targeted coverage, not comprehensive WCAG verification.

The full suite passed 59 tests and the Chrome two-profile workout/account journey passed, including multi-filter behavior and simulated preference-save failure. Tests used temporary databases. Recommendation and scheduling code were unchanged, so the earlier benchmark was reused. This correction's database intake and final SHA-256 were 94E384B572093621A87154EAC6B65C1D192487462599ACDECFAD9E85613B1116; integrity was `ok` and the foreign-key check found zero violations. This differs from the previous revision's checksum; the intervening cause is unknown. Diff check passed with the existing line-ending advisory and staging was empty. The prior physical-device, native autofill, comprehensive accessibility and cardio-image-license limitations remain.

### Publication checkpoint

The private backup was moved outside the repository to the user's Documents/LockIn-Private-Backups folder; both files matched their pre-move SHA-256 values. The previously unverified cardio photo was replaced in the landing page and cardio goal picker by `static/workout-focus/cardio-original.svg`, an original local abstract illustration. The old photo remains in the working tree and in shared commit b4754b0 and must be excluded from the final tree before publication; no history rewrite is requested.

A further photo audit found that `static/workout-focus/lower-body.jpg` contains the embedded notice “Copyright 2019. All rights reserved.” `mobility.jpg` identifies an artist, and the remaining teammate goal photographs do not have verified redistribution terms in the inspected metadata or repository documentation. Permission or replacement must be established before public distribution. The teammate files are preserved; no merge, commit or push has been performed at this checkpoint. The user has authorized an automatic Render deployment that may result from a push; the actual service configuration remains unverified.

### Publication authorization follow-up

All 14 unverified goal photographs were replaced by original locally authored abstract SVGs and removed from the local working tree after checking the private backup. The prior versions remain in shared commit b4754b0. The goal mappings and landing page now use the original SVGs, whose redistribution provenance is documented in README.md. No third-party images were used as references for these replacements.

The broader asset audit also found 69 currently mapped user-provided exercise media entries whose metadata says their reuse license is unknown, including 66 GIFs and two MP4s. RepDB's published free-tier terms distinguish use inside applications from redistribution as a dataset or API, and distinguish paid-tier preview animations; the repository's bundled assets and exercise API require a further license determination. Do not publish until this is resolved without falsely depicting movements or losing required workout guidance. No merge, commit or push has been performed in this follow-up.

### Isolated Git integration checkpoint

The user authorized source publication to the public repository and normal automatic Render deployment, while requiring confirmed redistribution restrictions to be respected. Fetch confirmed origin/main at 1e54f8f. An isolated worktree `.lockin-integration` was created at that commit; the original `main` working tree and private SQLite database were not overwritten. An initial three-way reconciliation was attempted there, preferring the explicitly requested V4.2 timing and revision model in overlapping regions; it is a provisional result, not a verified integration. Untracked runtime assets and tests were copied into that checkout, excluding screenshots, databases, backups and internal reports.

The provisional combined suite ran 42 tests: two failed and one test module failed to import. The remote recommendation tests require `MAX_SETS_PER_EXERCISE`, repetition ranges and timing behavior absent from the V4.2 engine; one remote test expects progress writes without revision, while V4.2 rejects them. These are unresolved test/behavior conflicts, not a passing integration. No files were staged, no commit or push occurred, and the isolated worktree should be reviewed before resuming. The original application database SHA-256 after these tests was 1C2A72F5F64C5E06B7FEA9E0B7994AB1F4C7B903B1B5E2F078C11C9618E360.

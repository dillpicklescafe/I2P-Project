# LockIn

LockIn is a Flask and SQLite workout planner. An account stores your name, unfinished workout and history. Choose a goal, a maximum difficulty, equipment, a time budget and a set order. Start the previewed plan, follow each scheduled set and save the completed workout. Sign in again to resume on another browser connected to the same server.

## Profile photos

Signed-in users can change or remove their photo from Profile. The server saves a
384 × 384 WebP in `.lockin-profile-photos` next to the SQLite database by default.
Set `LOCKIN_PROFILE_PHOTO_DIR` to use another private, writable directory outside
the static tree. On a hosted instance, include the database and photo directory
on persistent storage and back them up together.

## Coach V5 Beta

Sign in and open **LockIn Coach** on the HTTPS site. Choose Push-up, Squat or Plank, start the camera, and select **Begin practice**. Coach shows observed movement cycles or hold time. Camera frames and landmarks stay in the browser. Saved sessions contain counts, durations, manual adjustments and optional notes.

Camera behavior and movement detection accuracy are still being tested on laptops and mobile devices. Technique-specific corrections are disabled. Higgsfield portraits, voice recordings and lip-sync clips are pending. Coach displays text feedback when those assets are unavailable.

Coach adds an account-owned SQLite table when its records endpoint is first used. Keep using the service's configured persistent SQLite location. The V4.2 rollback reference is `66372fcac2132fba2be7fcf9c9282a9855ebd89d`.

The browser runtime is MediaPipe Tasks Vision 0.10.22-rc.20250304 under Apache 2.0. The bundled Pose Landmarker Lite float16 model is Google's version 1 build (SHA-256 `59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a`). Its Apache 2.0 terms are identified in the [BlazePose model card](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20BlazePose%20GHUM%203D.pdf). The license text is included under `static/coach/runtime/`.

## Following a plan

Choose **Same Exercise** for consecutive sets or **Alternate Exercises** to switch between movements. Open **Your Plan** or **About Your Plan** for details. **Swap** looks for a replacement that fits your goal, equipment, difficulty and time.

Focus Mode shows the exercise, instructions, timer and next step. Auto advances through scheduled work, recovery and preparation from one Start, then saves the recap. The recap accepts optional feedback after saving. For repetition sets the timer uses an estimated pace and history records the timed interval. Manual keeps the user's controls for repetition confirmation and continuation. A restored timer opens paused at its latest saved checkpoint.

Use **Add rest +15s** to pause the current work interval for timed rest. **Skip set** advances the schedule and records the skip separately from performed sets. Required recovery stays in the schedule. Open Set list to review the sequence.

Open **Audio** for Guided, Minimal or Off, music playback and sound effects. Guided uses the exercise catalog’s instructions. Use **Replay instructions** or open **Instructions** on screen. **Settings** holds continuation mode, wake lock and keyboard shortcuts. Fullscreen depends on browser support.

The planner considers selected equipment and tries to include three distinct movements per item within the selected goal, difficulty and time. Low Bar is the sturdy low bar used in the inverted-row instructions. Library filters match any selected equipment and display every item an exercise requires. Search, target, difficulty and goal narrow those results.


## Local music

Morning Steps, Easy Current and Night Walk are original synthesized instrumentals included with this project. Python generated each track directly as 16 kHz mono PCM using sine-wave melody, bass and sustained chords. The compositions use locally authored note and chord patterns. No samples, recordings, third-party compositions or downloaded music were used. The three generated files are supplied for use and redistribution with LockIn. Their filenames are `static/music/morning-steps.wav`, `static/music/easy-current.wav` and `static/music/night-walk.wav`.

To add a track you have permission to distribute, place the file under `static/music/` and add its title and local path to `workoutTracks` in `static/workout-audio.js`. Keep its source and distribution terms with the project.

## Saving and switching workouts

Closing the workout sheet or choosing **Save and clear** moves the current session into **Saved unfinished workouts** in the tracker. Resume it there to return to its saved set. Creating another plan or redoing a completed workout prompts for confirmation when unfinished work exists. **End Workout** lets you keep working, save an unfinished session, or end it without saving. When every set is saved, use **Finish workout** on the completion screen to add one record to history.

The tracker shows daily totals for the selected week or monthly activity for the current year to date.

## Run locally

From this directory in PowerShell:

```powershell
py -m pip install -r requirements.txt
py app.py
```

Open http://127.0.0.1:8000. The default database is the existing `fitness_tracker.db` beside the source files. To select a different **existing database** or start a separate installation, set its absolute path before launching. The parent directory must exist.

```powershell
$env:LOCKIN_DATABASE = (Join-Path (Get-Location) 'fitness_tracker.db')
py app.py
```

Local development stores a generated signing key in the selected database. For HTTPS hosting, set a stable secret through the host's environment manager. Share the application URL across devices. Each device signs in separately.

## Verify locally

```powershell
py -m unittest discover -v
py test_browser.py
py benchmark.py
```

The unit and integration tests use temporary databases. The optional browser test uses installed Chrome with temporary profiles. Set `CHROME_BIN` to the executable's full path if needed. The benchmark prints JSON and uses the catalog directly. The repository requires no additional Python package for these checks beyond the application requirements.

The [member guide](MEMBER1_GUIDE.md) describes the planner. Local media credits remain in [RepDB attribution](REPDB_ATTRIBUTION.md).


## Interface assets

Manrope is stored locally in `static/vendor/manrope.ttf` under the SIL Open Font License in `static/vendor/manrope-OFL.txt`. The interface uses local copies of GSAP and ScrollTrigger 3.13.0 and Motion 12.23.12. The Motion license is in the same folder. GSAP's source header identifies its standard license at https://gsap.com/standard-license.

The public page uses native scrolling. Its silent opening uses Canvas 2D (`static/liquid.js`) and CSS, with local orbital and aurora artwork. It plays on each visit or refresh, then scrolls once to the interactive previews. Skip the opening or interrupt the scroll with manual input. Reduced motion skips both. The landing page always uses the dark palette. Dashboard theme preferences are applied after login.

The 14 goal cards use `static/workout-focus/*-original.svg`, original abstract illustrations authored locally for LockIn and provided for redistribution with the project. They use no external image or source asset. The replaced teammate photographs remain in shared Git history (commit b4754b0). History was not rewritten. REPDB_ATTRIBUTION.md covers RepDB assets separately.

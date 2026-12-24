# LOCKIN V5 — INTELLIGENT FORM COACH, COMPUTER VISION & CHARACTER SYSTEM

## MASTER PRODUCT SPECIFICATION AND IMPLEMENTATION DIRECTIVE

Act as a senior full-stack software engineer, computer vision engineer, interaction designer, database architect, QA engineer, and technical product lead.

Your task is to develop LockIn V5, a substantial extension of the existing verified LockIn V4.2 university Introduction to Programming project.

Build a genuinely functional, explainable, reliable, polished, and maintainable computer vision coaching system.

Do not create a superficial webcam demonstration, hardcoded tracking interface, fake analytics dashboard, or disconnected visual prototype.

The implementation must demonstrate meaningful programming concepts that the project team can explain during technical evaluation.

---

# SECTION 1 — EXISTING PROJECT AND STABLE BASELINE

Project name: LockIn

Current technology stack:

- Python
- Flask
- SQLite
- HTML
- CSS
- Vanilla JavaScript
- Existing GSAP, Motion, and Lenis integrations
- Locally bundled application assets

Project directory:

D:\Jesslyn\NTHU COLLEGE\1st Semester\Introduction to Programming\I2P PROJECT

Stable V4.2 commit:

66372fcac2132fba2be7fcf9c9282a9855ebd89d

Existing verified baseline:

- 63 passing automated tests.
- Passing Chrome workout regression.
- Server-authoritative workout scheduling.
- Revision-checked progress updates.
- Stale-update rejection.
- Idempotent workout completion.
- Persistent account-specific workout storage.
- Recommendation engine with history-aware planning.
- Existing benchmark of 129,024 plans with zero measured violations.
- Approved Sample B Liquid Glass.
- Soft Amethyst Dark theme.
- Pearl Lavender Light theme.
- Manrope typography.
- Existing Voice Coach and background music.
- Account-specific Profile preferences.
- 155 active exercise mappings.
- 285 existing exercise media files.

Exercise media inventory:

- 121 GIF files.
- 8 MP4 files.
- 127 WebP files.
- 28 JPG files.
- 1 PNG file.

All 285 exercise media files were previously verified as byte-identical between the private backup, local working directory, and published V4.2 commit.

All 69 user-provided media entries were preserved.

The original LockIn brand is implemented through HTML and CSS. Preserve its existing appearance, typography, capitalization, proportions, colors, and markup.

The 14 decorative workout goal photographs have already been replaced with original SVG illustrations. Do not reverse this decision or repeat the historical licensing audit.

Existing unresolved media licensing limitations must remain documented. Do not assume redistribution permission or modify unrelated historical assets.

The verified private backup and safeguard stash already exist.

Do not apply, drop, or modify the safeguard stash.

Do not delete the existing private backup, screenshots, revision documents, or isolated integration checkout.

Inspect the actual repository before implementation. Do not assume that proposed filenames, database structures, or existing functions match the current code.

---

# SECTION 2 — DEVELOPMENT AND GIT POLICY

The user has explicitly selected development directly on local main.

Therefore:

- Develop V5 in the existing local working directory.
- Do not create a new feature branch unless explicitly authorized later.
- Preserve the published V4.2 stable commit.
- Do not stage, commit, push, merge, pull, rebase, reset, clean, or deploy during V5 implementation.
- Keep V5 changes local and unstaged.
- Do not overwrite unrelated local changes.
- Do not modify GitHub or Render configuration.

Before implementation:

1. Inspect the current working tree.
2. Verify the current baseline commit.
3. Identify existing untracked and ignored files.
4. Record the initial database checksum and integrity.
5. Confirm the existing backup remains accessible.
6. Create a development checklist and implementation report.

Use existing verified backups instead of unnecessarily duplicating large media collections.

If a new consistent database backup becomes necessary before an additive schema migration, create and verify it outside the repository.

Never expose private database records or credentials.

---

# SECTION 3 — PRODUCT IDENTITY

The user-facing feature name is:

LockIn Coach

Do not name the feature AI Coach, LockIn Vision, or AI Fitness.

Core experience:

Learn movements at your own pace with live camera tracking, understandable feedback, and optional character-based coaching.

The experience should feel like an original part of LockIn rather than a separate application embedded inside it.

Navigation entry points:

1. Dedicated LockIn Coach item in the existing sidebar and mobile navigation system.
2. Contextual Learn with Coach entry points for supported movements in the Exercise Library.

Do not introduce camera controls for unsupported exercises.

The original workout player must remain fully usable without camera access.

Existing workout functionality must not depend on the availability of the computer vision model.

---

# SECTION 4 — SUPPORTED MOVEMENTS

V5 initially supports:

- Push-up
- Squat
- Plank

Use explicit mappings to the existing exercise database.

Inspect the actual exercise identifiers and variants.

Do not accidentally connect a different exercise variant to an incompatible movement analyzer.

Manual exercise selection is authoritative in V5.

Automatic exercise recognition is deferred to V5.1.

Do not attempt to support all 155 exercises during this implementation.

The three analyzers must use a shared movement analysis interface while retaining exercise-specific state and evaluation logic.

---

# SECTION 5 — PRODUCT MODULES

LockIn Coach consists of:

1. Coach Home.
2. Learn Mode.
3. Exercise Mode.
4. Coach Character Gallery.
5. Camera Setup Wizard.
6. Live Coaching Workspace.
7. Vision Inspector.
8. Session Summary.
9. My Sessions.
10. My Progress.
11. Saved Session Configurations.
12. Coach Settings.
13. Clearly labeled technical demonstration mode.

Each module must have a real purpose.

Do not create placeholder buttons that imply functionality which has not been implemented.

Clearly mark unavailable optional features.

---

# SECTION 6 — COACH HOME

Build an editorial, camera-oriented landing page inside the existing authenticated LockIn application.

Include:

- A clear LockIn Coach introduction.
- Learn Mode entry.
- Exercise Mode entry.
- Current favorite coach.
- Supported movements.
- Saved session configurations, when available.
- Recent Coach session summary, when available.
- My Sessions and My Progress navigation.
- An accessible explanation of camera privacy.

Use actual account data.

Do not invent usage statistics, recent sessions, progress records, or achievements.

Provide intentional empty states for new users.

Avoid clutter, repetitive cards, excessive explanatory text, and generic marketing language.

---

# SECTION 7 — LEARN MODE

Learn Mode is intended for users who want to understand a selected movement before using it in an exercise session.

Learning flow:

1. Select Push-up, Squat, or Plank.
2. View the existing exercise demonstration.
3. Read the relevant instructions.
4. Listen to available prerecorded spoken instructions.
5. Select a coach persona.
6. Complete camera setup.
7. Validate framing and tracking availability.
8. Enter guided practice.
9. Review observed movement events and feedback.
10. Save or discard the session.

Use hybrid navigation:

- Technical readiness checks may complete automatically.
- The user explicitly controls when practice begins.
- The user can go back, pause, rest, or end practice.
- Do not force progression based on pose recognition.
- Do not require a fixed repetition count, exercise duration, or joint angle to finish Learn Mode.

Use existing verified exercise media without modifying them.

Do not create replacement demonstrations merely because camera tracking is being added.

If camera access is unavailable, the learning experience must remain useful through existing demonstrations and instructions.

---

# SECTION 8 — EXERCISE MODE

Implement three session configuration options:

## Single Exercise

Choose one supported movement.

## Mixed Session

Allow users to combine the supported movements in a custom sequence.

## Saved Configurations

Allow users to save, name, reuse, edit, and delete their own session configurations.

Mixed Session requirements:

- Add supported exercises to a session.
- Remove exercises.
- Reorder exercises using drag-and-drop where appropriate.
- Provide accessible Move Up and Move Down controls.
- Review the sequence before starting.
- Select a coach persona.
- Configure optional session preferences without prescriptive exercise targets.

Session flow must preserve user-controlled rest, pause, and completion.

Do not create mechanisms that pressure users to reach exercise targets, continue through discomfort, or maintain a pose after they want to stop.

Set completion is explicitly user-controlled.

After ending a set, provide appropriate options:

- Rest.
- Continue when ready.
- Finish the current exercise.
- End the session.

Preserve necessary recovery behavior.

Camera tracking must not be used as a substitute for the existing recovery safeguards.

Saved configurations are separate from the existing recommendation engine unless a carefully reviewed integration is implemented later.

---

# SECTION 9 — CAMERA SETUP WIZARD

Create a polished camera setup experience that works on mobile and desktop.

Required flow:

1. Explain camera processing and privacy.
2. Request camera access only after an explicit user action.
3. Initialize a camera preview.
4. Allow camera device selection.
5. Display framing guidance.
6. Evaluate landmark visibility.
7. Perform initial camera calibration.
8. Report tracking readiness.
9. Allow the user to begin.

Support:

- Laptop webcams.
- External webcams.
- Android front and rear cameras.
- iPhone front and rear cameras.
- Portrait orientation.
- Landscape orientation.
- Responsive camera layout.

Enumerate available camera devices when browser permission and capability allow.

Support camera switching without leaving the previous camera stream active.

Handle browsers that do not expose full device names or device selection.

Provide graceful error states for:

- Permission denied.
- Permission dismissed.
- No available camera.
- Camera in use by another application.
- Unsupported browser.
- Insecure browser context.
- Model loading failure.
- Camera interruption.
- Orientation changes.
- Insufficient landmark visibility.

Explain these errors in simple English.

Never automatically activate the camera when opening the Coach page.

Always provide an obvious Stop Camera control.

---

# SECTION 10 — COMPUTER VISION LIBRARY EVALUATION

Evaluate suitable browser-based pose estimation libraries.

Primary candidate:

MediaPipe Pose Landmarker.

Secondary candidate:

TensorFlow.js pose detection.

Compare only the relevant factors:

- Landmark availability.
- Browser compatibility.
- Mobile performance.
- Model size.
- Initialization latency.
- Local processing capabilities.
- Worker compatibility.
- Licensing.
- Implementation complexity.

Prefer MediaPipe if it satisfies the actual project requirements.

Do not spend excessive development time building complete parallel implementations for both libraries.

Verify current official documentation and supported package versions.

Pin the selected dependency version.

Prefer local-first dependency and model loading.

Include required license notices for newly introduced libraries and models.

Do not depend on an unpinned latest CDN version.

Do not claim offline compatibility until it has actually been verified.

---

# SECTION 11 — COMPUTER VISION ARCHITECTURE

Use a modular pipeline:

Camera Input
→ Frame Scheduler
→ Pose Estimation
→ Landmark Confidence Evaluation
→ Coordinate Processing
→ Calibration and Smoothing
→ Geometry Engine
→ Movement State Machine
→ Rule Evaluation
→ Feedback Event Engine
→ Voice and Visual Presentation
→ Session Summary

Keep camera processing separate from:

- Rendering.
- Voice playback.
- Database persistence.
- Existing workout scheduling.
- Existing recommendation logic.

Use pure functions where appropriate so geometry, state transitions, filtering, and rule evaluation can be independently tested.

Do not place all V5 functionality inside static/app.js.

Avoid unnecessary framework migrations or complete application rewrites.

---

# SECTION 12 — ADAPTIVE VISION ENGINE

Mobile and desktop are equally important.

Implement adaptive processing based on measured device performance, not merely device type.

Measure:

- Actual inference latency.
- Processed frames per second.
- Dropped frames.
- Model initialization time.
- Recent processing consistency.

Use Web Workers where supported and beneficial.

Provide a compatible main-thread fallback when worker-based inference is unavailable.

Prevent unbounded processing queues.

If inference is still busy, drop obsolete incoming frames instead of allowing latency to accumulate.

Adapt processing load when necessary.

Use controlled quality changes to avoid constant oscillation between performance settings.

Do not claim a specific FPS or inference latency before measuring it.

Record actual performance on available devices.

Do not prioritize high frame rates at the expense of browser responsiveness or reliable tracking.

Pause processing when the application is no longer actively using the camera.

---

# SECTION 13 — GEOMETRY ENGINE

Build a reusable mathematical geometry module.

Responsibilities:

- Process landmark coordinates.
- Calculate geometric distances.
- Calculate angles between landmark vectors.
- Handle coordinate transformations.
- Correct for display aspect ratio and mirroring where appropriate.
- Reject invalid or degenerate measurements.
- Return measurement availability and confidence information.

Use mathematically correct vector operations.

For angle calculation:

u = A - B

v = C - B

theta = arccos((u dot v) / (|u| × |v|))

Handle:

- Zero-length vectors.
- Missing landmarks.
- Non-finite values.
- Floating-point rounding.
- Numerical clamping.
- Degrees versus radians.
- Camera coordinate conventions.

Separate mathematical correctness from exercise technique evaluation.

Do not treat an accurately calculated angle as proof that a person's movement is correct or safe.

Explain the formulas and limitations in developer documentation.

---

# SECTION 14 — CALIBRATION AND TRACKING RELIABILITY

Implement:

- Initial camera calibration.
- Landmark visibility checks.
- Temporal smoothing.
- Temporal consistency checks.
- Confidence-based measurement gating.
- Camera orientation handling.
- Calibration invalidation when relevant camera conditions change.

Calibration should establish usable tracking conditions and coordinate interpretation.

Do not define a universal ideal body shape.

Do not require the user to force their body into an exact angle to satisfy calibration.

When relevant landmarks are unreliable:

- Pause movement evaluation.
- Do not generate technique corrections.
- Do not increment evaluated movement counters.
- Show an understandable tracking message.
- Provide framing guidance.
- Resume analysis only when tracking is sufficiently stable.

If the camera position or subject configuration changes substantially, require an appropriate recheck.

Use configurable, documented technical confidence parameters.

Validate parameter choices against sample data and actual observations.

Do not invent claims of clinical or biomechanical accuracy.

---

# SECTION 15 — SINGLE-SUBJECT TRACKING

Track one intended participant.

Handle additional people entering the camera frame.

Where supported by the selected pose model, detect subject ambiguity.

Avoid automatically switching tracking from the original subject to another person.

If the subject becomes ambiguous:

- Suspend movement evaluation.
- Prevent incorrect counter increments.
- Display a simple message requesting an unambiguous camera view.
- Resume after tracking conditions are restored.

Do not use facial recognition.

Do not create biometric identity profiles.

Do not identify or store information about bystanders.

---

# SECTION 16 — MOVEMENT ANALYSIS ENGINE

Create separate analyzer modules for Push-up, Squat, and Plank.

Each analyzer should expose a consistent interface for:

- Initialization.
- Relevant landmark selection.
- Measurement availability.
- Geometric measurements.
- Current movement state.
- State transition events.
- Tracking uncertainty.
- Diagnostic output.
- Reset and cleanup.

Use temporal state machines rather than making decisions independently from every frame.

Prevent repeated event counting caused by noise or jitter.

Differentiate:

- Observable movement events.
- Events that cannot be evaluated reliably.
- User-entered corrections.
- Static observation periods.
- Tracking interruptions.

Keep movement analysis independent from persona selection.

For Plank, support elapsed observation time and landmark stability information without enforcing a required holding duration.

Do not implement universal correct-versus-incorrect exercise judgments based on arbitrary angle thresholds.

---

# SECTION 17 — TECHNIQUE RULE VALIDATION

The approved development approach is diagnostics first, validated technique feedback second.

Implement a versioned exercise-specific rule framework.

Each technique rule should contain:

- Rule identifier.
- Supported movement.
- Required landmarks.
- Applicable camera conditions.
- Measurement requirements.
- Confidence requirements.
- Supporting reference.
- Review status.
- Known limitations.
- Associated feedback event.

Technique-specific correction rules remain disabled until supported by credible references and appropriate review by a qualified exercise instructor.

Do not generate unsupported exercise prescriptions.

Do not provide universal target joint angles.

Do not claim that the camera can diagnose injuries, identify pain, guarantee proper form, or prevent injuries.

Do not award a numerical body or form score.

When no validated rule is available, provide tracking diagnostics and descriptive observations instead.

Examples of supported neutral feedback:

- Your landmarks are visible.
- Movement detected.
- Tracking is temporarily unavailable.
- Please adjust the camera framing.
- This movement could not be evaluated.
- Resume whenever you are ready.

The application must remain usable and honest even when some technique rules have not been validated.

---

# SECTION 18 — MOVEMENT AND SET TRACKING

Implement a transparent movement event counter.

Requirements:

- Count observable movement cycles under appropriate tracking conditions.
- Distinguish evaluated events from uncertain or unassessed events.
- Prevent duplicate events.
- Handle temporary camera loss.
- Preserve existing counts when pausing.
- Support explicit manual correction when the camera count is inaccurate.
- Distinguish manually entered values from camera observations.
- Allow the user to end a set manually.
- Track completed sets without requiring a fixed target.

Do not label all detected movement cycles as successful or correct repetitions.

Do not fabricate events during camera interruptions.

Do not reconstruct unknown movements from elapsed time.

Provide a clear summary of the difference between detected activity and user-entered activity.

---

# SECTION 19 — SESSION STATE MACHINE

Create an explicit Coach session lifecycle.

Suggested states, adapted to the actual architecture:

- IDLE
- SETUP
- CALIBRATING
- READY
- ACTIVE
- TRACKING_UNAVAILABLE
- PAUSED
- RESTING
- CAMERA_RECONNECTING
- SUMMARY
- SAVED
- DISCARDED
- ENDED

Keep camera state, session state, movement state, and audio state logically separate where necessary.

Specify permitted transitions.

Prevent:

- Duplicate session completion.
- Duplicate saves.
- Stale camera callbacks.
- Invalid movement events.
- Repeated voice events.
- Background camera leaks.
- Resume races.
- Counters incrementing during pause or rest.
- Stale requests overwriting newer state.

Use the existing V4.2 revision-checking and idempotency principles for persistent Coach session updates.

Do not modify the established normal workout state machine unnecessarily.

---

# SECTION 20 — CAMERA INTERRUPTIONS AND RECOVERY

Handle:

- Temporary tracking loss.
- Camera permission changes.
- Device disconnection.
- Browser refresh.
- Mobile application switching.
- Screen locking.
- Browser backgrounding.
- Orientation changes.
- Camera switching.
- Model failure.

When necessary:

1. Suspend movement analysis.
2. Preserve the current session state.
3. Cancel obsolete processing callbacks.
4. Stop camera tracks.
5. Offer Retry, Resume, or Continue Without Camera.
6. Request permission again where necessary.
7. Revalidate framing and calibration.

Do not silently restart camera access.

Do not require the user to repeat the entire session after a recoverable failure.

On logout, page exit, or session termination, release camera resources reliably.

---

# SECTION 21 — LIVE COACHING WORKSPACE

Design a dedicated camera-first workspace.

Desktop layout:

- Main camera viewport.
- Coach character and current feedback.
- Movement/session information.
- Accessible control bar.
- Optional Vision Inspector side panel.

Mobile layout:

- Camera viewport as the primary focus.
- Compact coach feedback panel.
- Clearly readable session information.
- Sticky controls that respect mobile safe areas.
- Expandable Vision Inspector bottom sheet.
- Portrait and landscape adaptation.

Support:

- Skeleton overlay toggle.
- Joint measurement visibility toggle.
- Camera switching.
- Mirrored preview where appropriate.
- Tracking status.
- Current feedback.
- Session timer.
- Observed movement counter.
- Current set.
- Pause.
- Resume.
- Rest.
- End Session.
- Voice settings.

Do not let overlays obscure essential camera framing.

Keep displayed landmarks aligned with the actual camera image when resizing, rotating, mirroring, or cropping.

Use consistent status colors accompanied by text or icons.

Do not rely solely on red and green.

---

# SECTION 22 — COACH PERSONAS

Create a six-character Coach system.

All personas use the same validated underlying feedback engine.

Personas differ in:

- Voice.
- Intonation.
- Personality.
- Dialogue style.
- Reaction.
- Visual expression.

Personas must not change:

- Tracking thresholds.
- Technique standards.
- Movement counting logic.
- Recovery safeguards.
- Data accuracy.
- User privacy.

Final roster:

## Blaze — The Strict Coach

Personality:

- Assertive.
- Direct.
- Energetic.
- Slightly dramatic.
- Disciplined.

Example:

"Attention. Let's get that camera ready."

Never insulting, humiliating, aggressive toward the user's body, or coercive.

## Luna — The Patient Coach

Personality:

- Gentle.
- Warm.
- Patient.
- Reassuring.
- Beginner-friendly.

Example:

"Take your time. We can continue whenever you're ready."

## Alex — The Classic Coach

Personality:

- Natural.
- Balanced.
- Friendly.
- Clear.
- Professional.

Example:

"Tracking is ready."

## Ziggy — The Chaotic Coach

Personality:

- Playful.
- Absurd.
- Unpredictable.
- Humorous.
- Expressive.

Example:

"Plot twist! The camera lost its main character."

## Nova — The Scientist

Personality:

- Analytical.
- Curious.
- Precise.
- Technical but understandable.

Example:

"Interesting. Our tracking signal is stable again."

## Mochi — The Sleepy Coach

Personality:

- Relaxed.
- Sleepy.
- Calm.
- Lighthearted.
- Occasionally amusing.

Example:

"A break? Wonderful idea."

Implement the first three complete characters initially:

- Blaze.
- Luna.
- Alex.

Design the architecture for all six.

Add Ziggy, Nova, and Mochi after the initial voice and animation pipeline is working.

Do not mark characters as available if their required assets are missing.

Do not fabricate audio or video assets.

---

# SECTION 23 — CHARACTER ART DIRECTION

All characters should use original stylized 3D animated visual identities.

Use a consistent art direction across the roster.

Differentiate characters through:

- Silhouette.
- Clothing.
- Color.
- Facial expression.
- Accessories.
- Personality.

Avoid unrealistic body ideals, appearance-based comparison, or shaming imagery.

Do not imitate celebrities, copyrighted franchise characters, or real people without appropriate permission.

Prepare consistent character asset specifications for Higgsfield.

Recommended character assets:

- Character portrait.
- Idle visual or loop.
- Speaking clips.
- Optional reaction clips.
- Gallery preview.

Do not let character visuals dominate the camera workspace.

Character animation must remain optional or reduced when device performance is insufficient.

---

# SECTION 24 — HIGGSFIELD VOICE PRODUCTION

The approved voice production method is Higgsfield pre-generated audio.

Do not use browser SpeechSynthesis for the new LockIn Coach voices.

Do not use system TTS voices as if they were completed natural character voices.

Do not generate new cloud audio during live camera tracking.

The team may provide access to an existing Higgsfield account if authorized.

Do not:

- Assume account access is available.
- Access a teammate's account without permission.
- Request credentials unnecessarily.
- Purchase subscriptions or additional credits.
- Embed API keys in the application.
- Automate unsupported external workflows.

Verify the actual Higgsfield tools, export capabilities, and applicable usage terms.

Prepare a complete production package so the team can generate and import assets manually if direct access is unavailable.

Create:

- Character design prompts.
- Voice personality specifications.
- English dialogue scripts.
- Feedback event inventory.
- Clip naming conventions.
- Lip-sync generation prompts.
- Asset manifest.
- Asset import instructions.
- Asset validation script.
- Provenance and usage-rights documentation.

Every voice clip must correspond to an actual feedback event.

Do not block development of the camera engine merely because Higgsfield assets have not yet been produced.

If external asset generation is unavailable, implement the complete asset pipeline and provide clearly labeled text-only fallback.

Mark voice asset production as pending rather than claiming completion.

---

# SECTION 25 — LIP-SYNC VIDEO SYSTEM

The approved character animation style is pre-generated lip-synced talking video.

Use Higgsfield or another explicitly approved production workflow to generate short speaking clips for character dialogue.

Prefer local prerecorded assets for runtime playback.

Do not send user camera frames to Higgsfield.

Do not generate character videos dynamically during live sessions.

Architecture should support:

- Idle presentation.
- Character-specific speaking clips.
- Synchronized audio and video.
- Captions.
- Optional reaction clips.
- Static portrait fallback.
- Reduced-motion behavior.
- Low-performance fallback.

Use efficient web-compatible media formats selected after browser compatibility testing.

Load only the assets needed for the current character and context.

Do not preload all videos for all six characters.

Prevent duplicate audio playback from separate audio and video sources.

If the video contains the authoritative voice track, avoid independently playing the corresponding audio at the same time.

If video playback fails, use the approved audio-only version where available.

If audio is unavailable, display the corresponding text feedback.

Preserve the selected persona identity during fallbacks.

---

# SECTION 26 — VOICE EVENT INVENTORY

Create a centralized feedback event catalog.

Include appropriate events for:

- Coach welcome.
- Exercise selection.
- Learning introduction.
- Camera setup.
- Camera ready.
- Permission failure.
- User out of frame.
- Insufficient landmark visibility.
- Ambiguous subject.
- Tracking lost.
- Tracking recovered.
- Calibration required.
- Calibration complete.
- Movement observed.
- Movement cannot be evaluated.
- Set completed by user.
- Session paused.
- Rest started.
- Session resumed.
- Exercise transition.
- Session ended.
- Session saved.
- Optional validated technique feedback.

Each event should have:

- Stable event identifier.
- Plain-English canonical meaning.
- Priority.
- Repetition policy.
- Expiration policy.
- Persona-specific dialogue variants.
- Audio asset references.
- Video asset references.
- Caption.
- Availability state.

Keep the meaning of an event consistent across every persona.

Do not include medical claims, body judgments, insults, threats, or pressure to exercise.

---

# SECTION 27 — CONTEXT-AWARE PERSONALITY ENGINE

Implement a personality engine that selects the appropriate prerecorded dialogue.

Inputs may include:

- Selected coach.
- Current exercise.
- Current session mode.
- Current session state.
- Tracking status.
- Feedback event.
- Recently played messages.
- Voice intensity setting.
- Asset availability.

Output:

- Selected dialogue variant.
- Corresponding audio.
- Corresponding video.
- Caption.
- Event metadata.

Avoid repeatedly selecting the same dialogue when multiple suitable alternatives exist.

Context-sensitive variations must not alter the factual meaning of the feedback.

Use a deterministic test mode for verifying selection logic.

Provide a clearly documented fallback hierarchy for unavailable assets.

The personality engine is not a generative language model.

Do not add external LLM dependencies merely to choose between prerecorded feedback messages.

---

# SECTION 28 — VOICE PLAYBACK AND AUDIO ORCHESTRATION

Reuse the existing V4.2 audio and music architecture wherever practical.

Do not create competing music controllers.

Support:

- Guided voice mode.
- Minimal voice mode.
- Off mode.
- Voice volume.
- Voice preview.
- Existing music controls.
- Existing shuffle behavior.
- Music ducking during coach speech.
- Smooth music restoration.

Implement:

- Event deduplication.
- Feedback priority.
- Cooldown policies.
- Stale feedback cancellation.
- Playback lifecycle management.
- Browser autoplay handling.
- Error handling.
- Session-specific cancellation.
- Character switching synchronization.

Never allow multiple coaches to speak simultaneously.

Do not play obsolete feedback after an exercise transition or camera interruption.

Do not let spoken feedback block camera analysis, session controls, or recovery.

Allow character switching before a session or while the session is paused.

When switching characters:

- Stop or safely finish relevant existing playback.
- Clear obsolete queued feedback.
- Update the active persona.
- Load appropriate assets.
- Prevent mixed-persona playback.

Voice preview must never unexpectedly restart an active session.

Do not automatically start speech merely because the character gallery is opened.

---

# SECTION 29 — CHARACTER GALLERY

Create a polished Coach Gallery.

Each available character card should include:

- Original visual.
- Character name.
- Personality title.
- Concise description.
- Sample dialogue.
- Voice preview.
- Video preview where available.
- Select Coach action.
- Favorite indicator.

Provide:

- Favorite coach preference.
- Random coach option.
- Clear selected state.
- Accessible keyboard navigation.
- Mobile-friendly browsing.

Random selection must choose only available characters with usable assets.

The initial character roster should remain discoverable without pretending incomplete characters are ready.

Do not make unavailable characters selectable for a session that requires their missing assets.

Persist the selected favorite coach per account.

---

# SECTION 30 — VISION INSPECTOR

The Vision Inspector button must always be accessible within the live Coach workspace.

The detailed panel opens only when explicitly selected.

Desktop:

Side panel.

Mobile:

Expandable bottom sheet.

Opening or closing the Inspector must not interrupt tracking.

The Inspector should expose actual runtime information:

- Selected pose model.
- Model initialization status.
- Active camera configuration.
- Processing backend.
- Inference latency.
- Processed frames per second.
- Dropped frames.
- Adaptive processing settings.
- Landmark availability.
- Relevant landmark coordinates.
- Current geometric measurements.
- Measurement confidence.
- Calibration state.
- Current movement state.
- State transition history.
- Rule evaluation results.
- Feedback event trace.
- Voice selection decisions.
- Reasons an event was suppressed.

Distinguish unavailable measurements from zero-valued measurements.

Do not display hardcoded successful tracking statistics.

Use a bounded diagnostic event buffer.

Do not allow continuous logging to consume unlimited memory.

Raw coordinates may be shown transiently during live analysis but must not be persisted or exported.

Use simple user-facing language outside the Inspector.

Technical terminology is acceptable inside the Inspector.

---

# SECTION 31 — DIAGNOSTIC EXPORT

Implement export of a sanitized diagnostic summary.

Potential contents:

- Application version.
- Pose model version.
- Processing configuration.
- Aggregated latency measurements.
- Aggregated processing rates.
- Tracking availability.
- Error categories.
- State transition counts.
- Feedback event counts.
- Active rule version.
- Browser capability information, minimized to what is necessary.

Exclude:

- Camera images.
- Video recordings.
- Raw personal landmarks.
- Personal geometric histories.
- Faces.
- Account credentials.
- User identifiers.
- Unnecessary device identifiers.
- Private notes.
- Precise timestamps when unnecessary.

Do not call an export anonymous merely because the username is absent.

Minimize information that could identify a person or device.

Allow the user to review the exported information.

---

# SECTION 32 — TECHNICAL DEMONSTRATION MODE

Implement a clearly labeled sample-data demonstration mode.

Purpose:

- Technical presentations.
- Algorithm explanation.
- Automated regression testing.
- Camera-unavailable demonstrations.

Use synthetic or appropriately authorized non-personal landmark fixtures.

Replay sample events through the actual geometry, movement, feedback, and Inspector pipeline.

Provide suitable playback controls.

Clearly distinguish:

LIVE CAMERA

from

SAMPLE DATA DEMO

Do not pretend sample data is a live camera feed.

Do not insert sample sessions into the user's real progress history.

Do not manipulate demo data merely to present artificially perfect results.

---

# SECTION 33 — DATABASE AND ACCOUNT ARCHITECTURE

Login is required to access LockIn Coach.

Reuse the existing LockIn authentication system.

Use the existing SQLite database with logically separate Coach tables.

Suggested entities:

- coach_sessions
- coach_session_items
- coach_session_drafts
- coach_presets
- coach_preferences

Adapt the schema to the actual project architecture.

Use additive, idempotent migrations.

Do not drop or recreate existing user, workout, or history tables.

Before a necessary schema migration:

- Verify existing database integrity.
- Create a consistent private backup if required.
- Record the migration.
- Test against temporary databases and representative existing schema fixtures.

Use:

- Foreign keys.
- Parameterized SQL.
- Account ownership validation.
- Input validation.
- Transactions.
- Appropriate unique constraints.
- Revision checks where necessary.
- Idempotent save and completion operations.

Do not trust account identifiers supplied by the client.

Do not store raw camera frames or personal landmark streams.

Do not modify normal workout history merely to store Coach sessions.

Database changes must be limited to approved Coach requirements and carefully justified integration needs.

---

# SECTION 34 — DRAFT RECOVERY

Implement account-specific session draft recovery.

Save minimal session metadata needed to recover:

- Selected mode.
- Selected exercise or sequence.
- Current session item.
- User-entered configuration.
- Observed event counts.
- Manual adjustments.
- Completed sets.
- Session timing metadata.
- Selected coach.
- Relevant preferences.

Do not save video frames or raw landmarks.

When the user returns:

- Show a Resume or Discard option.
- Restore the saved session state.
- Require explicit camera activation.
- Recheck tracking readiness.
- Recalibrate if necessary.

Do not resume exercise analysis automatically on page load.

Prevent duplicate history records when a draft is resumed and saved.

Use bounded autosave behavior rather than writing to SQLite on every camera frame.

---

# SECTION 35 — SESSION SUMMARY

After a Coach session ends, provide a clear summary.

Include relevant actual information:

- Session mode.
- Selected movements.
- Session duration.
- Observed movement events.
- User-entered adjustments.
- Completed sets.
- Tracking availability.
- Unassessed activity.
- Relevant feedback categories.
- User-written learning notes.

Explain what each metric means.

Tracking availability is a technical measure, not a measure of fitness, effort, or movement correctness.

Provide explicit Save and Discard actions.

Autosaved drafts do not count as completed history until the user saves the session.

Avoid grades, body scores, fitness rankings, punitive streaks, and pressure-based recommendations.

---

# SECTION 36 — MY SESSIONS

Build a separate Coach session history.

Provide:

- Chronological session list.
- Learn and Exercise Mode filters.
- Exercise filters.
- Date filters.
- Session detail view.
- Individual deletion.
- Clear Coach History with confirmation.

Deleting Coach history must not delete existing normal workout history or the user's account.

Use actual saved records.

Provide proper empty states.

Ensure users cannot access another account's session history through manipulated requests.

---

# SECTION 37 — MY PROGRESS

Build a user-friendly personal learning dashboard.

Support:

- Daily view.
- Weekly view.
- Monthly view.
- Session activity.
- Exercise breakdown.
- Interactive charts.
- Calendar history.
- Exercise filters.
- Personal learning notes.
- Technical tracking reliability trends.

Distinguish user-entered and camera-observed information.

Use real persisted session data.

Do not fabricate improvements.

Do not interpret increased movement counts or longer observation periods as automatically better health or performance.

Do not encourage excessive exercise.

Focus on learning history, participation, useful feedback, and technical tracking availability.

Handle missing data correctly.

Charts must remain readable and responsive in both themes.

---

# SECTION 38 — VISUAL DESIGN SYSTEM

Preserve the approved V4.2 design identity.

Dark theme:

- Soft Amethyst background: #41384D
- Surface: #665873
- Accent: #DCCBEF
- Text: #FCF8FF

Light theme:

- Pearl Lavender background: #E8E1ED
- Surface: #F5F0F7
- Accent: #79618F
- Text: #382D43

Reuse the existing semantic design tokens where appropriate.

Preserve:

- Approved Sample B Liquid Glass.
- Manrope.
- Original LockIn logo.
- Existing outline icon language.
- Responsive navigation.
- Existing motion libraries.
- Existing accessibility-related focus behavior.

Design Coach as a premium camera-first interface.

Avoid:

- Decorative white borders on every surface.
- Generic gradients and excessive glow.
- Overly translucent unreadable controls.
- Oversized headings.
- Unnecessary nested cards.
- Broken icons.
- Inconsistent button dimensions.
- Invisible labels.
- Content clipping.
- Excessive animation.
- Horizontal mobile overflow.

Use solid readable surfaces where glass interferes with camera visibility, counters, forms, or destructive actions.

Respect reduced-motion preferences.

Do not let Lenis, animation, or glass effects interfere with scrolling, pointer events, camera interaction, or keyboard navigation.

---

# SECTION 39 — USER-FACING LANGUAGE

Use natural, simple English throughout LockIn Coach.

Voice language is English only.

Avoid unnecessary AI marketing terminology.

Avoid phrases such as:

- AI-certified form.
- AI fitness score.
- Perfect body alignment.
- Guaranteed correct posture.
- Injury-proof workout.
- Advanced neural intelligence analysis.

Prefer:

- Camera ready.
- Tracking available.
- Movement detected.
- Adjust your camera.
- Tracking paused.
- Session saved.
- Review your practice.
- Unable to evaluate this movement.

Use technical language inside Vision Inspector and developer documentation only where useful.

Maintain a friendly and supportive product tone.

---

# SECTION 40 — PRIVACY AND SECURITY

Camera privacy is mandatory.

Process camera frames locally on the user's device.

Never:

- Upload frames to Flask.
- Send camera video to Render.
- Send user camera data to Higgsfield.
- Record sessions secretly.
- Store camera screenshots.
- Store raw landmark histories.
- Perform facial recognition.
- Request microphone access without a separate approved requirement.
- Expose private data in logs.
- Include credentials in source code.

Request camera access through an explicit user action.

Release every camera track when no longer needed.

Handle page visibility and navigation safely.

Review network requests during testing.

Verify that camera data is not included in API payloads.

Apply account authorization to all Coach persistence endpoints.

Keep user data separate between accounts.

Respect applicable browser security constraints.

Provide understandable explanations when HTTPS or browser permission requirements prevent camera access.

---

# SECTION 41 — PROPOSED MODULE STRUCTURE

Inspect the actual repository and adapt this structure where appropriate.

Python:

- coach_storage.py
- coach_sessions.py
- Coach-specific tests

Frontend:

static/coach/

- coach.css
- coach-app.js
- camera-manager.js
- pose-engine.js
- pose-worker.js
- frame-scheduler.js
- geometry.js
- calibration.js
- movement-engine.js
- session-controller.js
- feedback-engine.js
- persona-engine.js
- voice-engine.js
- vision-inspector.js
- progress.js

Movement analyzers:

static/coach/movements/

- pushup.js
- squat.js
- plank.js

Assets:

static/coach/

- characters/
- voices/
- videos/
- models/
- manifests/
- demo-data/

Documentation:

- V5 implementation checklist.
- V5 architecture documentation.
- V5 implementation report.
- Coach character production guide.
- Voice script inventory.
- Asset manifest and provenance guide.
- Camera testing guide.
- Technical presentation guide.

Do not introduce unnecessary abstraction.

Keep modules understandable for an introductory programming project team.

Document the important functions, inputs, outputs, state transitions, and algorithms.

---

# SECTION 42 — TESTING STRATEGY

Use layered testing.

## A. Existing V4.2 regression

Run the existing 63-test suite.

Preserve meaningful coverage.

If tests need modification due to a legitimate integration change, document why.

Do not delete or weaken assertions simply to obtain passing results.

Verify:

- Authentication.
- Account isolation.
- Recommendation functionality.
- Normal workout scheduling.
- Auto and Manual progression.
- Rest and recovery behavior.
- Audio.
- Session persistence.
- Workout history.
- Profile preferences.

## B. Geometry tests

Test:

- Known mathematical angle cases.
- Invalid coordinates.
- Missing landmarks.
- Degenerate vectors.
- Floating-point edge cases.
- Coordinate transformations.
- Mirrored presentation.
- Aspect ratio handling.

## C. Tracking engine tests

Test:

- Model initialization.
- Camera initialization failure.
- Temporary confidence loss.
- Occluded landmarks.
- Invalid inference results.
- Noise filtering.
- Stable tracking recovery.
- Frame dropping.
- Worker failure.
- Camera switching.
- Orientation changes.
- Cleanup.

## D. Movement engine tests

Use synthetic landmark sequences and appropriately authorized test fixtures.

Test:

- Valid state transitions.
- Repeated frames.
- Partial observation.
- Uncertain movement events.
- Duplicate prevention.
- Paused state.
- Tracking interruptions.
- Manual count adjustment.
- Reset between exercises.

Do not claim these fixtures prove correct real-world exercise technique.

## E. Voice tests

Test:

- Correct event-to-dialogue mapping.
- Persona-specific variants.
- Priority handling.
- Duplicate suppression.
- Stale event cancellation.
- Missing audio.
- Missing video.
- Video-to-audio fallback.
- Music ducking.
- Voice mode changes.
- Character switching.
- Session termination.
- Playback errors.

## F. Persistence tests

Test:

- Authentication requirements.
- Account ownership.
- Draft creation.
- Draft recovery.
- Session saving.
- Duplicate save prevention.
- Session deletion.
- History clearing.
- Preset management.
- Preference persistence.
- Database migration idempotency.
- Isolation from normal workout history.

## G. Privacy tests

Verify:

- No camera data in network requests.
- No unauthorized camera activation.
- Camera track cleanup.
- Diagnostic export sanitization.
- No raw landmark persistence.
- No cross-account access.

## H. Browser tests

Test available desktop browsers:

- Chrome.
- Edge.

Test available mobile browsers:

- Android Chrome.
- iOS Safari.

Use actual physical devices when available.

Browser emulation and simulated camera streams are useful but do not substitute for physical-device testing.

If physical devices are unavailable, provide a clear manual test checklist and mark those tests as not verified.

## I. Visual tests

Test representative widths:

- 320px.
- 390px.
- 768px.
- 1024px.
- 1440px.
- 1920px.

Test both themes.

Test portrait and landscape where applicable.

Inspect actual screenshots.

Verify:

- Readable text.
- Correct camera overlay alignment.
- Responsive controls.
- Character gallery.
- Camera setup.
- Live workspace.
- Inspector side panel and bottom sheet.
- Session summary.
- History.
- Progress dashboard.
- Settings.
- Focus states.
- Reduced motion.

## J. Performance tests

Record:

- Model load time.
- Measured inference latency.
- Processed frame rate.
- Processing consistency.
- Dropped frames.
- UI responsiveness.
- Adaptive quality behavior.

Use measured results.

Do not invent performance targets as achieved results.

---

# SECTION 43 — ASSET PROTECTION

Before and after V5 implementation, verify existing exercise media preservation.

Expected original inventory:

- 121 GIFs.
- 8 MP4s.
- 127 WebPs.
- 28 JPGs.
- 1 PNG.

Total:

285 exercise media files.

Verify:

- Filenames.
- File sizes.
- SHA-256 hashes.
- Existing active exercise references.

Preserve all existing 155 active exercise mappings unless an unrelated confirmed bug requires a separately documented correction.

Do not replace, delete, regenerate, rename, or modify existing exercise demonstration media.

Do not repeat the historical asset audit.

Verify newly introduced Coach assets separately.

Document their provenance and applicable usage rights.

Keep model, character, voice, and talking-video assets separate from the existing exercise media collection.

---

# SECTION 44 — IMPLEMENTATION MILESTONES

Target development window: 5–7 days.

This is a planning target, not permission to skip testing or fabricate completion.

Follow sequential milestones.

## MILESTONE 0 — Baseline Inspection

- Inspect repository.
- Verify existing architecture.
- Record baseline hashes and database state.
- Create V5 checklist.
- Confirm implementation strategy.
- Identify external asset dependencies.

Deliverable:

Documented V5 implementation plan based on actual code.

## MILESTONE 1 — Camera and Vision Foundation

- Add authenticated Coach navigation.
- Build camera manager.
- Evaluate and select pose library.
- Pin and integrate dependencies.
- Implement camera permission flow.
- Implement model loading.
- Implement live skeleton overlay.
- Implement camera switching.
- Implement responsive camera preview.
- Establish processing and cleanup lifecycle.

Acceptance:

Real camera input can be processed, displayed, and stopped reliably on available devices.

## MILESTONE 2 — Geometry and Movement Analysis

- Implement geometry module.
- Implement confidence filtering.
- Implement calibration.
- Implement smoothing.
- Implement adaptive inference foundation.
- Implement three movement analyzer modules.
- Implement observable movement events.
- Implement uncertainty handling.

Acceptance:

The actual pipeline produces explainable measurements and state transitions without treating uncertain data as valid results.

## MILESTONE 3 — Learn Mode and Inspector

- Build Learn Mode.
- Integrate existing exercise demonstrations.
- Build guided camera setup.
- Implement live workspace.
- Implement Vision Inspector.
- Implement sample-data demo.
- Add technical diagnostics.

Acceptance:

A complete learning flow works without requiring external voice assets.

## MILESTONE 4 — Character and Voice Engine

- Implement six-character architecture.
- Build character gallery.
- Implement personality engine.
- Implement audio scheduling.
- Integrate existing music controller.
- Implement lip-sync playback architecture.
- Prepare Higgsfield production package.
- Integrate available authorized character assets.
- Complete initial Blaze, Luna, and Alex assets if production access is available.

Acceptance:

Feedback events select the correct persona dialogue and playback works with supplied assets.

If assets are unavailable, the pipeline and clearly labeled fallback must work, but character production remains pending.

## MILESTONE 5 — Exercise Mode

- Implement Single Exercise.
- Implement Mixed Session.
- Implement reorder controls.
- Implement set completion.
- Implement movement count adjustment.
- Implement session controls.
- Implement camera interruption recovery.

Acceptance:

Users can create, manage, pause, and end a camera-assisted session without losing data or compromising recovery safeguards.

## MILESTONE 6 — Persistence and Progress

- Implement Coach database tables.
- Implement drafts.
- Implement session summaries.
- Implement presets.
- Implement account preferences.
- Implement My Sessions.
- Implement My Progress.
- Implement deletion controls.

Acceptance:

Coach session data persists correctly and remains isolated between accounts and from normal workout history.

## MILESTONE 7 — Polish and Final Verification

- Complete responsive styling.
- Finish accessibility checks.
- Test available real cameras.
- Test supported browsers.
- Verify audio behavior.
- Verify privacy.
- Verify all existing exercise media hashes.
- Run complete regression tests.
- Prepare screenshots.
- Prepare technical documentation.
- Record remaining limitations.

Acceptance:

All implemented features meet their documented acceptance criteria, and unverified requirements remain explicitly identified.

---

# SECTION 45 — PRIORITY AND SCOPE MANAGEMENT

If the full specification cannot be completed within the available development window, prioritize working functionality over feature count.

P0 — Core MVP:

- Camera setup.
- Live pose tracking.
- Three movement analyzer modules.
- Confidence-aware diagnostics.
- Learn Mode.
- Functional Vision Inspector.
- Reliable camera cleanup.
- Mobile and desktop usability.
- Voice event architecture and available voice playback.
- Existing V4.2 protection.

P1 — Full V5 target:

- Single and Mixed Exercise Mode.
- Movement and set tracking.
- Coach gallery.
- Initial three complete personas.
- Lip-synced character playback.
- Session persistence.
- Saved configurations.
- History and progress.
- Draft recovery.
- Adaptive processing.
- Sample-data demonstration.

P2 — Additional enhancements:

- Complete remaining three personas.
- Expanded dialogue variants.
- Additional reaction clips.
- Additional diagnostic visualizations.

V5.1:

- Automatic exercise recognition.
- Additional supported movements.
- Advanced analytics.
- Expanded camera viewpoint support.
- Potential adoption of the new voice system by the normal workout player.

Do not let P2 work prevent completion of P0.

Do not expand the number of supported movements.

Do not implement automatic exercise recognition prematurely.

---

# SECTION 46 — TECHNICAL PRESENTATION AND DOCUMENTATION

Prepare technical documentation understandable by university Introduction to Programming students.

Explain:

- Why the pose estimation model is used.
- What the model provides.
- What algorithms the team implemented.
- How geometric calculations work.
- How confidence filtering works.
- How temporal smoothing works.
- How movement states are represented.
- How duplicate events are prevented.
- How feedback events are generated.
- How persona selection changes dialogue.
- How camera processing is optimized.
- How data is persisted.
- How account isolation is enforced.
- How privacy is maintained.
- What the system cannot reliably determine.

Distinguish third-party model functionality from original LockIn implementation.

Do not claim the team trained its own pose estimation model if it did not.

Provide a concise demonstration sequence:

1. Open LockIn Coach.
2. Select a character.
3. Choose Learn Mode and a supported movement.
4. Open the camera setup wizard.
5. Demonstrate live tracking.
6. Open Vision Inspector.
7. Explain the actual mathematical and algorithmic pipeline.
8. Demonstrate a tracking interruption and recovery.
9. Show a character feedback event.
10. Review a session summary.

Provide sample-data mode as a transparent backup for unavailable camera access.

---

# SECTION 47 — DEFINITION OF DONE

Do not mark V5 complete merely because pages render.

Required verification includes:

- Existing V4.2 functionality preserved.
- Existing 63-test baseline passes or justified coverage changes are documented.
- 285 original exercise media files remain byte-identical.
- Existing exercise mappings remain available.
- Original LockIn logo preserved.
- Approved Liquid Glass design preserved.
- Camera access is explicit and reliable.
- Camera resources are released.
- Camera processing remains local.
- Geometry calculations are tested.
- Movement analyzers handle uncertain observations.
- Session state transitions are tested.
- Feedback events reflect actual engine output.
- Vision Inspector displays real measured information.
- Coach persona architecture is functional.
- Available voice assets play correctly.
- Lip-sync clips play correctly where available.
- Missing assets have honest fallback behavior.
- Session persistence and deletion are account-isolated.
- Actual mobile and desktop testing is documented.
- No fake progress data is presented.
- No unsupported technique or safety claims are made.
- No private camera data is stored or transmitted.
- No Git push or deployment occurs.

Any uncompleted criterion must remain explicitly identified.

---

# SECTION 48 — CREDIT AND DEVELOPMENT EFFICIENCY

Balance development quality with Codex credit consumption.

Reuse:

- Existing components.
- Existing audio infrastructure.
- Existing database helpers.
- Existing design tokens.
- Existing media.
- Existing test utilities.
- Existing verified backup.

Do not unnecessarily:

- Rewrite working modules.
- Reinstall unchanged dependencies.
- Recreate large backups.
- Run expensive recommendation benchmarks after unrelated frontend changes.
- Regenerate exercise media.
- Repeat historical licensing audits.
- Redesign completed V4.2 pages.
- Implement multiple competing computer vision architectures.

Run focused tests during each milestone.

Run the complete regression suite after meaningful integration points and final verification.

Rerun the 129,024-plan benchmark only if recommendation or scheduling behavior has actually changed.

If interrupted by a usage limit, maintain an exact checkpoint so work can resume without restarting completed milestones.

---

# SECTION 49 — REPORTING REQUIREMENTS

Maintain an implementation checklist with statuses:

- NOT STARTED
- IN PROGRESS
- IMPLEMENTED
- VERIFIED
- PARTIAL
- BLOCKED
- DEFERRED
- EXTERNAL ASSET REQUIRED
- PHYSICAL DEVICE VERIFICATION REQUIRED

For every milestone, record:

- Implemented features.
- Changed files.
- Tests executed.
- Actual results.
- Performance measurements.
- Screenshots.
- Remaining limitations.
- External dependencies.
- Next prioritized task.

Do not describe unexecuted tests as passed.

Do not describe unavailable Higgsfield assets as generated.

Do not claim complete mobile compatibility from viewport emulation alone.

If a blocker occurs, continue with independent tasks where possible rather than abandoning the entire implementation.

---

# SECTION 50 — START IMPLEMENTATION

Begin with Milestone 0.

Inspect the actual current LockIn V4.2 codebase and establish the development baseline.

Then proceed sequentially through the approved milestones.

Make reasonable implementation decisions consistent with this specification.

Do not request approval for every minor naming, styling, or implementation decision.

Ask for user input only when a materially significant decision cannot safely be resolved, such as:

- Authorized Higgsfield account access.
- External spending.
- Missing required character assets.
- Qualified review of technique rules.
- A genuine destructive database change.
- A serious architectural conflict.
- A privacy or security concern.

Keep independent implementation work progressing even when external assets are unavailable.

Produce the Higgsfield asset production package while the computer vision and application modules are developed.

Prioritize a working and demonstrable camera pipeline before advanced character animation.

Do not begin V5.1.

Do not commit, push, or deploy.

Build a real, reliable, explainable LockIn Coach implementation that preserves the verified V4.2 application and demonstrates meaningful original programming work.
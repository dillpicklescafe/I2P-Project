
<div align="center">

# LOCKIN

### Your best self starts when you lock in.

**Intelligent Training · Personalized Workouts · Meaningful Progress**

An AI-powered exercise coaching and fitness tracking platform designed to make every workout count.

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-101322?style=for-the-badge&logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-60A5FA?style=for-the-badge&logo=sqlite&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-A78BFA?style=for-the-badge&logo=javascript&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-67E8F9?style=for-the-badge&logoColor=black)

*Every drop of sweat is an investment in yourself.*

[Overview](#overview) · [Features](#core-features) · [Technology](#technology-stack) · [Installation](#getting-started) · [Testing](#testing-and-validation)

</div>

---

## Overview

**LockIn** is an intelligent fitness platform that combines personalized workout planning, computer vision-assisted exercise coaching, interactive workout guidance, and progress tracking into one unified experience.

Built with Python, Flask, SQLite, and modern web technologies, LockIn transforms traditional workout routines into personalized, structured, and engaging fitness experiences.

Rather than simply recording workouts, LockIn helps users plan, perform, manage, and reflect on their fitness journey.

### Our Mission

To make structured fitness more accessible, personalized, engaging, and sustainable through intelligent technology and thoughtful user experience design.

### Why LockIn?

- Personalized instead of generic.
- Interactive instead of passive.
- Integrated instead of fragmented.
- Experience-driven instead of purely functional.

---

## Core Features

| Feature | Description |
|---|---|
| Intelligent Workout Planner | Generates structured workout plans based on individual preferences and constraints. |
| LockIn Coach V5 Beta | Camera-based movement counting and hold-time tracking using computer vision. |
| Interactive Focus Mode | Guided workout sessions with timers, instructions, recovery periods, and exercise transitions. |
| Exercise Library | Searchable exercise catalog with equipment, target, difficulty, and goal filters. |
| Workout Management | Save, resume, swap, and repeat workout sessions. |
| Progress Analytics | Weekly and monthly workout activity visualization. |
| Workout Audio | Guided instructions, music playback, and sound effects. |
| Personalized Profiles | Account-based workout history, preferences, and profile photos. |
| Immersive UI/UX | Futuristic glassmorphism interfaces, animated backgrounds, and customizable themes. |
| LockIn Mascot | A dedicated brand character that strengthens the platform's visual identity. |

---

## Intelligent Workout Planning

LockIn generates personalized workout routines using Python-based planning logic.

### Personalization Parameters

Users can customize their workouts according to:

- Fitness goals.
- Maximum exercise difficulty.
- Available equipment.
- Workout duration.
- Exercise sequence preferences.

### Planning Logic

The workout planner evaluates exercise compatibility based on the selected constraints and constructs a structured workout schedule.

The system:

1. Collects user preferences.
2. Filters compatible exercises from the catalog.
3. Evaluates equipment, difficulty, goal, and time constraints.
4. Attempts to include three distinct movements per selected equipment item when feasible.
5. Organizes exercises into sets and recovery intervals.
6. Generates a preview before the workout begins.

Users can select between two exercise sequencing strategies:

- **Same Exercise:** Complete consecutive sets of the same movement.
- **Alternate Exercises:** Switch between movements throughout the workout.

The intelligent **Swap** feature searches for alternative exercises that remain compatible with the original workout requirements.

---

## LockIn Coach V5 Beta

LockIn Coach introduces computer vision-assisted exercise practice directly within the browser.

### Supported Exercises

| Exercise | Tracking Method |
|---|---|
| Push-up | Observed movement cycles |
| Squat | Observed movement cycles |
| Plank | Hold duration |

### How It Works

1. Sign in to LockIn on an HTTPS-enabled instance.
2. Open LockIn Coach.
3. Select an exercise.
4. Enable camera access.
5. Begin practice.
6. Review observed movement counts or hold duration.
7. Save the session with optional adjustments and notes.

### Computer Vision

LockIn Coach uses MediaPipe Tasks Vision and the Pose Landmarker Lite model to process body landmarks and observe exercise movements.

Camera frames and pose landmarks remain within the browser, rather than being uploaded to the server.

Saved coaching records contain:

- Movement counts.
- Exercise durations.
- Manual adjustments.
- Optional user notes.

### Beta Limitations

Coach V5 is currently under active development.

- Movement detection accuracy is still being evaluated.
- Camera compatibility is being tested across desktop and mobile devices.
- Technique-specific corrections are currently disabled.
- Higgsfield portraits, recorded voices, and lip-sync assets are pending.
- Text feedback is displayed when additional coaching assets are unavailable.

LockIn Coach is a fitness assistance feature, not a replacement for professional exercise instruction.

---

## Interactive Workout Experience

LockIn provides an immersive workout environment designed to reduce distractions and simplify exercise guidance.

### Focus Mode

Focus Mode displays:

- Current exercise.
- Exercise instructions.
- Active set and timer.
- Recovery intervals.
- Preparation stages.
- Upcoming workout steps.

### Workout Continuation

**Automatic Mode**

Automatically progresses through scheduled exercise, recovery, and preparation intervals.

**Manual Mode**

Allows users to control repetition confirmation and workout continuation.

### Interactive Controls

- Add additional rest time.
- Skip an exercise set.
- Review the complete set list.
- Replay exercise instructions.
- Pause and resume workout sessions.
- Enable fullscreen where supported.
- Configure keyboard shortcuts.
- Enable wake lock where supported.

Skipped sets are recorded separately from performed sets. Required recovery intervals remain part of the workout schedule.

For repetition-based exercises, automatic timing uses an estimated pace. Timed intervals should not be interpreted as independently verified repetition counts.

---

## Workout Management and Persistence

LockIn supports flexible workout continuation across sessions.

Users can:

- Save unfinished workouts.
- Resume previously saved sessions.
- Continue from the latest saved checkpoint.
- Repeat completed workout routines.
- Review historical workout records.
- End workouts with or without saving.
- Submit optional post-workout feedback.

Restored workout timers open in a paused state.

Account-owned data is stored persistently using SQLite, allowing users to sign in from another browser connected to the same server and access their saved information.

Completed workouts are recorded in history through the workout completion flow.

---

## Progress Analytics

LockIn transforms saved workout activity into understandable visual summaries.

### Available Views

- Daily workout totals.
- Weekly activity.
- Monthly activity.
- Year-to-date workout activity.
- Completed workout history.
- Saved unfinished workouts.

The tracker helps users understand their workout consistency and review their fitness activity over time.

---

## Exercise Library

The exercise library provides a structured collection of exercises with customizable filtering.

### Filtering Options

- Exercise search.
- Fitness goal.
- Target area.
- Exercise difficulty.
- Available equipment.

Equipment filters match exercises using any selected equipment item and display the complete equipment requirements for each movement.

The Low Bar equipment option refers to the sturdy low bar used for inverted-row exercises.

---

## Immersive Audio Experience

LockIn integrates workout audio to create a more engaging training environment.

### Audio Features

- Guided audio instructions.
- Minimal audio mode.
- Silent mode.
- Background music playback.
- Workout sound effects.
- Replayable exercise instructions.

Guided audio uses instructions from the exercise catalog.

### Original Soundtracks

LockIn includes three original synthesized instrumental tracks:

| Track | File |
|---|---|
| Morning Steps | `static/music/morning-steps.wav` |
| Easy Current | `static/music/easy-current.wav` |
| Night Walk | `static/music/night-walk.wav` |

The tracks were generated using Python with locally authored melody, bass, and chord patterns.

Audio is produced as 16 kHz mono PCM without third-party samples, recordings, or downloaded compositions.

These original tracks are provided for use and redistribution with LockIn.

Additional music can be added under `static/music/` and registered in the `workoutTracks` configuration inside `static/workout-audio.js`.

Only distribute music for which appropriate permissions are available.

---

## UI/UX Design Philosophy

LockIn combines fitness functionality with a premium, futuristic visual experience.

### Visual Identity

The design system incorporates:

- Glassmorphism and liquid-glass-inspired interfaces.
- Translucent panels and layered surfaces.
- Aurora-inspired backgrounds.
- Futuristic visual elements.
- Metallic-inspired branding.
- Rounded interface components.
- Modern typography.
- A dedicated LockIn mascot.
- Consistent visual hierarchy.

### Immersive Landing Page

The public landing page features:

- A cinematic opening experience.
- Canvas-based visual effects.
- Animated orbital artwork.
- Aurora backgrounds.
- Scroll-driven interactions.
- Interactive product previews.
- Native scrolling.

The opening can be skipped, and manual input can interrupt automatic scrolling.

Reduced-motion preferences disable the opening and automatic scroll behavior.

### Personalized Themes

The public landing page maintains a consistent dark visual identity.

After signing in, users can personalize their dashboard through available light and dark themes.

### Animation Technologies

- GSAP.
- ScrollTrigger.
- Motion.
- Canvas 2D.
- CSS animations and transitions.

The interface uses locally hosted Manrope typography.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python, Flask |
| Database | SQLite |
| Frontend | HTML, CSS, JavaScript |
| Computer Vision | MediaPipe Tasks Vision |
| Pose Estimation | Pose Landmarker Lite |
| Animation | GSAP, ScrollTrigger, Motion |
| Visual Effects | Canvas 2D, CSS |
| Audio Generation | Python-generated PCM audio |
| Typography | Manrope |
| Testing | Python unittest, Chrome browser testing |
| Version Control | Git, GitHub |

---

## System Architecture

```mermaid
flowchart TD
    A[User Interface] --> B[Flask Application]
    B --> C[Python Workout Planner]
    C --> D[Exercise Catalog]
    C --> E[Personalized Workout Schedule]
    E --> F[Interactive Workout Session]
    F --> G[Workout Records]
    G --> H[(SQLite Database)]
    H --> I[Progress Analytics]

    A --> J[LockIn Coach]
    J --> K[Browser Camera]
    K --> L[MediaPipe Pose Landmarker]
    L --> M[Movement Counts and Hold Time]
    M --> B

    A --> N[Audio and Visual Experience]
```

The architecture separates workout planning, user interaction, browser-based movement processing, persistent storage, and progress visualization.

Camera processing occurs locally in the browser. Saved coaching results are sent to the application for account-owned storage.

---

## Data Storage and Privacy

LockIn uses SQLite for persistent application data.

Account-associated information includes:

- User profile information.
- Workout sessions.
- Saved unfinished workouts.
- Completed workout history.
- Coaching session records.

### Profile Photos

Signed-in users can change or remove their profile photos.

Uploaded photos are stored as 384 × 384 WebP images in:

```text
.lockin-profile-photos/
```

The default directory is located beside the SQLite database.

A different private, writable directory can be configured using:

```text
LOCKIN_PROFILE_PHOTO_DIR
```

Profile photos should remain outside the public static directory.

### Camera Privacy

- Camera frames remain in the browser.
- Pose landmarks remain in the browser.
- Saved coaching records contain exercise results and optional notes.

For hosted deployments, the database and profile photo directory should use persistent storage and be backed up together.

---

## Getting Started

### Prerequisites

- Python.
- Git.
- A modern web browser.
- Chrome for optional browser testing.
- A camera for LockIn Coach.

### 1. Clone the Repository

```powershell
git clone https://github.com/dillpicklescafe/I2P-Project.git
cd I2P-Project
```

### 2. Install Dependencies

```powershell
py -m pip install -r requirements.txt
```

### 3. Start the Application

```powershell
py app.py
```

### 4. Open LockIn

Visit:

http://127.0.0.1:8000

Create an account or sign in to begin your workout journey.

For hosted camera-based coaching, use an HTTPS-enabled deployment.

---

## Database Configuration

The default database is:

```text
fitness_tracker.db
```

To use a different database location, configure the environment variable before starting the application.

```powershell
$env:LOCKIN_DATABASE = (Join-Path (Get-Location) 'fitness_tracker.db')
py app.py
```

The database's parent directory must exist.

Local development stores a generated signing key in the selected database.

For hosted deployments:

- Configure a stable signing secret through the hosting environment.
- Enable HTTPS.
- Use persistent database storage.
- Preserve the private profile photo directory.
- Back up application data regularly.

---

## Testing and Validation

LockIn includes automated testing and benchmarking tools.

### Unit and Integration Tests

```powershell
py -m unittest discover -v
```

### Browser Testing

```powershell
py test_browser.py
```

### Performance Benchmark

```powershell
py benchmark.py
```

Unit and integration tests use temporary databases.

The optional browser test uses Chrome with temporary browser profiles. If required, configure `CHROME_BIN` with the full path to the Chrome executable.

The benchmark uses the exercise catalog directly and outputs JSON results.

No additional Python packages beyond the application requirements are needed for these checks.

---

## Future Development

LockIn is designed as an evolving fitness technology platform.

Potential development directions include:

- Improved computer vision accuracy.
- Exercise technique feedback.
- Enhanced personalized workout recommendations.
- Expanded exercise recognition.
- More advanced progress analytics.
- Adaptive workout audio.
- Additional mascot interactions.
- Improved mobile optimization.
- Wearable device integration.
- Community fitness challenges.

These items represent future development opportunities and are not necessarily implemented in the current release.

---

## Credits and Licensing

### Computer Vision

LockIn Coach uses:

- MediaPipe Tasks Vision `0.10.22-rc.20250304`.
- Google Pose Landmarker Lite float16, version 1.

MediaPipe is distributed under Apache 2.0.

The bundled model SHA-256 checksum is:

```text
59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a
```

Model information:

[BlazePose GHUM 3D Model Card](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20BlazePose%20GHUM%203D.pdf)

Relevant license files are included under:

```text
static/coach/runtime/
```

### Interface Assets

- Manrope — SIL Open Font License.
- GSAP and ScrollTrigger — version 3.13.0.
- Motion — version 12.23.12.

[GSAP Standard License](https://gsap.com/standard-license)

Manrope and Motion licensing information is included alongside their local assets.

### Original Artwork

The 14 workout goal illustrations are original abstract SVG artwork authored for LockIn and supplied for redistribution with the project.

They are located under:

```text
static/workout-focus/
```

Previously replaced teammate photographs remain in shared Git history under commit `b4754b0`. Repository history was not rewritten.

### Exercise Media

Exercise media attribution is available in:

[RepDB Attribution](REPDB_ATTRIBUTION.md)

### Original Music

The three bundled instrumental tracks are original Python-generated compositions created for LockIn.

Third-party assets remain subject to their respective licensing terms.

---

## Developer Documentation

- [Workout Planner Member Guide](MEMBER1_GUIDE.md)
- [Exercise Media Attribution](REPDB_ATTRIBUTION.md)

Coach V5 creates its account-owned SQLite table when its records endpoint is first accessed.

Continue using the configured persistent SQLite database when updating the application.

Coach V4.2 rollback reference:

```text
66372fcac2132fba2be7fcf9c9282a9855ebd89d
```

---

## About the Project

LockIn was developed as an Introduction to Programming team project at **National Tsing Hua University (NTHU)**.

The project brings together:

- Python programming.
- Algorithmic workout planning.
- Database management.
- Full-stack web development.
- Computer vision.
- Human-computer interaction.
- UI/UX design.
- Audio programming.
- Software testing.
- Collaborative software engineering.

LockIn explores how intelligent software and thoughtful design can make everyday fitness more accessible and engaging.

---

<div align="center">

# DON'T JUST WORK OUT. LOCK IN.

**Smarter training. Stronger habits. A better you.**

Built with purpose, powered by technology, designed for progress.

**LOCKIN © 2026**

</div>

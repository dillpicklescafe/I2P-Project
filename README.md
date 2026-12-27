
<div align="center">

# LOCKIN

### Your best self starts when you lock in.

**Python-Powered Fitness Intelligence**

Personalized Training · Intelligent Algorithms · Interactive Coaching

![Python](https://img.shields.io/badge/PYTHON-POWERED-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Algorithms](https://img.shields.io/badge/ALGORITHMS-PERSONALIZATION-A78BFA?style=for-the-badge)
![Computer Vision](https://img.shields.io/badge/COMPUTER_VISION-COACHING-67E8F9?style=for-the-badge)
![UI/UX](https://img.shields.io/badge/UI%2FUX-GLASSMORPHISM-818CF8?style=for-the-badge)

*Every drop of sweat is an investment in yourself.*

</div>

---

## Overview

**LockIn** is a Python-powered intelligent fitness platform that combines algorithmic workout generation, personalized exercise recommendations, computer vision-assisted coaching, interactive workout guidance, and progress analytics.

Developed as an Introduction to Programming project at National Tsing Hua University, LockIn demonstrates how fundamental programming concepts and computational problem-solving can be applied to real-world fitness challenges.

Our goal is to transform user preferences into structured, personalized, and engaging workout experiences through intelligent programming logic.

---

For judging, see the [demo account setup guide](JUDGE_DEMO.md).

## The Problem

Traditional fitness applications often present several challenges:

- Generic workout routines.
- Limited personalization.
- Difficulty maintaining consistency.
- Complicated workout planning.
- Fragmented exercise tracking.
- Lack of interactive guidance.

LockIn addresses these challenges by combining intelligent algorithms with an intuitive and immersive user experience.

---

## Core Features

| Feature | Description |
|---|---|
| Intelligent Workout Generator | Python-based personalized workout generation. |
| Exercise Recommendation | Constraint-based exercise filtering and selection. |
| Smart Exercise Swap | Compatible exercise replacement logic. |
| LockIn Coach V5 Beta | Computer vision-assisted movement tracking. |
| Interactive Focus Mode | Structured workout execution and recovery management. |
| Workout Persistence | Save, resume, and repeat workout sessions. |
| Progress Analytics | Weekly and monthly workout activity summaries. |
| Workout Audio | Guided instructions, music, and sound effects. |
| Personalized Profiles | Individual accounts, profile photos, and workout history. |
| Immersive UI/UX | Futuristic glassmorphism and interactive animations. |
| LockIn Mascot | A distinctive character representing the LockIn brand. |

---

## Python Programming and Algorithms

Python serves as the computational foundation of LockIn.

The project applies programming fundamentals to exercise selection, personalized planning, workout scheduling, session management, data processing, and audio generation.

### 1. Constraint-Based Workout Generation

The workout generator constructs personalized exercise routines according to user-defined constraints.

**Input parameters:**

- Fitness goal.
- Maximum difficulty.
- Available equipment.
- Workout duration.
- Preferred exercise sequence.

**Algorithmic process:**

1. Receive user preferences.
2. Retrieve exercises from the exercise catalog.
3. Filter incompatible exercises.
4. Evaluate equipment and difficulty requirements.
5. Consider workout goals and time constraints.
6. Select suitable exercises.
7. Construct a structured workout schedule.
8. Return the personalized workout plan.

The planner attempts to include three distinct movements per selected equipment item when feasible.

### 2. Exercise Filtering and Recommendation

The recommendation logic narrows the exercise catalog according to:

- Equipment compatibility.
- Exercise difficulty.
- Fitness objectives.
- Target areas.
- Search criteria.
- Available workout time.

This demonstrates the practical application of conditional logic, iteration, collections, and constraint-based selection.

### 3. Exercise Sequencing

LockIn supports two workout sequencing strategies:

**Same Exercise**

Complete consecutive sets of the same exercise before continuing to another movement.

**Alternate Exercises**

Switch between movements throughout the workout schedule.

The sequencing logic organizes exercises, sets, preparation periods, and recovery intervals into a structured training experience.

### 4. Intelligent Exercise Replacement

The Smart Swap feature searches for alternative exercises that remain compatible with the original workout constraints.

The replacement process considers:

- Fitness goal.
- Equipment availability.
- Maximum difficulty.
- Time budget.

This allows users to modify their workouts without rebuilding the entire plan.

### 5. Workout Session Management

LockIn manages workout information throughout the session lifecycle.

Supported operations include:

- Creating workout sessions.
- Saving workout progress.
- Restoring unfinished sessions.
- Recording completed workouts.
- Repeating previous routines.
- Managing historical workout information.

Saved sessions allow users to continue their workouts from the latest recorded checkpoint.

### 6. Workout Data Processing

Workout information is processed into meaningful activity summaries.

Available analytics include:

- Daily workout totals.
- Weekly activity.
- Monthly activity.
- Year-to-date activity.
- Completed workout history.

These features demonstrate data organization, aggregation, and transformation into user-friendly information.

### 7. Python Audio Generation

LockIn includes three original instrumental soundtracks generated entirely using Python:

- Morning Steps.
- Easy Current.
- Night Walk.

The compositions were generated using:

- Sine-wave synthesis.
- Locally authored note sequences.
- Melody and bass patterns.
- Sustained chords.
- PCM audio generation.

Each track uses 16 kHz mono PCM audio.

No external samples, downloaded compositions, or third-party recordings were used.

This demonstrates an additional application of Python in computational audio generation.

---

## Programming Concepts Applied

| Programming Concept | Application in LockIn |
|---|---|
| Variables and Data Types | Workout preferences, durations, exercise information, and session data. |
| Conditional Statements | Exercise eligibility and constraint evaluation. |
| Loops and Iteration | Catalog filtering and workout construction. |
| Functions | Reusable planning and data-processing operations. |
| Lists and Dictionaries | Exercise collections and structured workout information. |
| Algorithms | Exercise recommendation, selection, and sequencing. |
| Data Persistence | Saving user information and workout records. |
| Data Aggregation | Weekly and monthly activity summaries. |
| Modular Programming | Separation of planning, session management, and application functionality. |
| Automated Testing | Verification of application behavior and algorithm correctness. |
| Computational Audio | Original synthesized music generation. |

---

## Computational Workflow

```mermaid
flowchart TD
    A[User Preferences] --> B[Python Workout Logic]
    B --> C[Exercise Catalog]
    C --> D[Constraint-Based Filtering]
    D --> E[Exercise Selection]
    E --> F[Workout Sequencing]
    F --> G[Personalized Workout Plan]
    G --> H[Interactive Workout Session]
    H --> I[Workout Records]
    I --> J[Data Processing]
    J --> K[Progress Analytics]
```

The system transforms individual preferences into personalized workout schedules and converts recorded activity into meaningful fitness insights.

---

## LockIn Coach V5 Beta

LockIn Coach introduces computer vision-assisted exercise practice.

### Supported Exercises

| Exercise | Tracking Method |
|---|---|
| Push-up | Observed movement cycles |
| Squat | Observed movement cycles |
| Plank | Hold duration |

The coaching system uses MediaPipe Pose Landmarker to observe body landmarks and track exercise movement.

### Privacy

Camera frames and pose landmarks are processed locally within the browser.

Saved coaching sessions contain movement counts, durations, manual adjustments, and optional notes.

### Current Limitations

- Movement detection accuracy is still being tested.
- Camera compatibility is under evaluation.
- Technique-specific corrections are currently disabled.
- Additional voice and visual coaching assets are pending.
- Text feedback is available when additional assets are unavailable.

Computer vision processing runs in the browser and complements the Python-powered workout planning system.

---

## Interactive Workout Experience

LockIn transforms generated workout plans into interactive training sessions.

### Focus Mode

- Exercise demonstrations and instructions.
- Set and repetition information.
- Workout timers.
- Recovery intervals.
- Preparation stages.
- Upcoming exercise previews.

### Workout Controls

- Automatic and manual continuation.
- Pause and resume.
- Additional rest intervals.
- Recovery skipping, including required recovery periods.
- Set skipping.
- Exercise replacement.
- Workout sequence overview.
- Replayable instructions.
- Fullscreen and wake lock where supported.

Skipped sets are recorded separately from performed sets.
Skipping an added recovery interval returns to the interrupted set.

Automatic repetition-based timing uses an estimated pace rather than independently verified repetition counts.

---

## Workout Management

Users can:

- Save unfinished workouts.
- Resume from saved checkpoints.
- Repeat previous workout routines.
- Review completed workout history.
- End workouts with or without saving.
- Provide optional workout feedback.
- Access saved information from another browser connected to the same server.

Restored workout timers open in a paused state.

---

## Progress Analytics

LockIn organizes workout information into accessible visual summaries.

The analytics interface provides:

- Daily activity totals.
- Weekly workout summaries.
- Monthly activity visualization.
- Year-to-date activity.
- Completed workout history.
- Saved unfinished sessions.

The objective is to help users understand their activity patterns and maintain consistent exercise habits.

---

## Immersive Audio Experience

LockIn supports:

- Guided audio instructions.
- Minimal audio mode.
- Silent mode.
- Background music.
- Workout sound effects.
- Replayable exercise instructions.

The original Python-generated instrumental tracks are stored under `static/music/`.

Additional authorized tracks can be registered through `workoutTracks` in `static/workout-audio.js`.

---

## UI/UX Design

LockIn combines computational functionality with a futuristic and immersive visual identity.

### Design System

- Glassmorphism and liquid-glass aesthetics.
- Translucent interface components.
- Aurora-inspired backgrounds.
- Metallic visual elements.
- Modern typography.
- Rounded glass panels.
- Layered visual depth.
- Consistent visual hierarchy.
- LockIn mascot and brand identity.

### Landing Page

- Cinematic opening animation.
- Canvas-based visual effects.
- Animated orbital elements.
- Aurora artwork.
- Interactive product previews.
- Scroll-driven animations.
- Native scrolling.
- Reduced-motion accessibility support.

### Personalized Experience

- Light and dark dashboard themes.
- Personalized user profiles.
- Profile photo customization.
- Interactive workout controls.
- Distraction-reduced Focus Mode.

The public landing page maintains a consistent dark visual identity, while dashboard theme preferences are applied after signing in.

---

## Technologies

### Core Programming

- Python.
- Algorithmic problem-solving.
- Constraint-based exercise selection.
- Structured data processing.
- Persistent workout management.
- Computational audio synthesis.
- Automated software testing.

### Supporting Technologies

- HTML.
- CSS.
- JavaScript.
- MediaPipe Tasks Vision.
- GSAP and ScrollTrigger.
- Motion.
- Canvas 2D.

Python provides the core workout planning and application logic, while supporting web technologies deliver the interactive user experience.

---

## Getting Started

### 1. Clone the Repository

```powershell
git clone https://github.com/dillpicklescafe/I2P-Project.git
cd I2P-Project
```

### 2. Install Python Dependencies

```powershell
py -m pip install -r requirements.txt
```

### 3. Run the Python Application

```powershell
py app.py
```

### 4. Open LockIn

Visit:

http://127.0.0.1:8000

Create an account or sign in to start your fitness journey.

Hosted camera-based coaching requires an HTTPS-enabled instance.

---

## Testing and Validation

LockIn includes automated Python tests to verify application functionality and workout planning behavior.

### Unit and Integration Testing

```powershell
py -m unittest discover -v
```

### Browser Testing

```powershell
py test_browser.py
```

### Algorithm Benchmarking

```powershell
py benchmark.py
```

The benchmark evaluates the exercise catalog directly and outputs results in JSON format.

Automated tests use temporary data storage to avoid modifying existing user information.

The optional browser test uses Chrome with temporary browser profiles.

---

## Future Development

Potential future improvements include:

- More advanced personalization algorithms.
- Expanded exercise recognition.
- Improved movement detection accuracy.
- Exercise technique feedback.
- Adaptive workout audio.
- Enhanced progress analytics.
- Additional mascot interactions.
- Wearable device integration.
- Community fitness challenges.

These represent future development opportunities rather than guaranteed current functionality.

---

## Credits and Attribution

LockIn includes locally authored artwork, original Python-generated music, and third-party technologies.

### Computer Vision

- MediaPipe Tasks Vision 0.10.22-rc.20250304.
- Google Pose Landmarker Lite float16, version 1.
- Apache 2.0 licensing information is included under `static/coach/runtime/`.

[BlazePose Model Card](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20BlazePose%20GHUM%203D.pdf)

### Interface

- Manrope — SIL Open Font License.
- GSAP and ScrollTrigger 3.13.0.
- Motion 12.23.12.

[GSAP Standard License](https://gsap.com/standard-license)

### Original Assets

- Fourteen original workout goal illustrations.
- Three original Python-generated instrumental soundtracks.

Third-party assets remain subject to their respective licensing terms.

### Additional Documentation

- [Workout Planner Member Guide](MEMBER1_GUIDE.md)
- [Exercise Media Attribution](REPDB_ATTRIBUTION.md)

---

## Academic Project

**National Tsing Hua University**

Introduction to Programming — Final Team Project

LockIn demonstrates the practical application of:

- Python programming fundamentals.
- Algorithm development.
- Computational thinking.
- Structured problem-solving.
- Data processing.
- Software engineering.
- Automated testing.
- Human-computer interaction.
- Collaborative development.

Through LockIn, we aim to demonstrate that Python is not limited to solving textbook programming exercises. It can also serve as the foundation of an intelligent, interactive, and meaningful real-world product.

---

<div align="center">

# DON'T JUST WORK OUT. LOCK IN.

**Smarter training. Stronger habits. A better you.**

Powered by Python. Designed for progress.

**LOCKIN © 2026**

</div>

## Exercise search and workout review

The Exercise Library keeps name matches first and shows related matches when
available. In Workout History, expand **Review workout history** to compare
a date range with the immediately preceding range of the same length.
Open a saved workout's exercises to compare it with another saved workout.

### Offline verification

From the project directory:

```text
python catalog_quality.py
python catalog_quality.py --compare previous-catalog-report.json
python check_lockin_integrity.py audit --sqlite workout-copy.sqlite
python check_lockin_integrity.py manifest workout-copy.sqlite
python check_lockin_integrity.py verify workout-copy.sqlite --manifest backup-manifest.json
python check_lockin_integrity.py compare --before-sqlite before.sqlite --after-sqlite after.sqlite
```

Redirect the catalog and manifest commands to a file to save their JSON output.
Use standalone SQLite backups for checksum verification. For PostgreSQL, set an
explicit loopback URL for a disposable database in an environment variable and
pass its name with `audit --postgres-env VARIABLE`. The comparison command also
accepts `--before-postgres-env` and `--after-postgres-env`. These commands read
records and report findings or aggregate differences. Exit status 1 indicates
findings under the selected policy or a comparison difference. Exit status 2
indicates an unavailable input or verification error.

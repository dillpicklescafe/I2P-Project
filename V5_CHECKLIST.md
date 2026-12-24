# LockIn V5 checkpoint
Authority: V5_MASTER_SPEC.md (50 sections). Local main, unstaged. No physical camera has been activated by the development tests.

| Milestone | Status | Implemented and checked | Outstanding acceptance |
|---|---|---|---|
| 0 Baseline | VERIFIED | Stable release HEAD, accessible backup, initial SQLite checks and verified V4.2 media baseline. | None. |
| 1 Camera | V5.1 FIELD RETEST PENDING | Authenticated navigation and Library preview links, explicit camera controls, devices, local pinned model, skeleton overlay, worker and fallback. Chrome and Edge processed synthetic video with actual inference and passed the focused mute, stall, resume and restart regression. Chrome verified fallback from a stalled worker without losing the stream. | Earlier native-only endings remain recorded in V5_PROGRESS.md. The user subsequently reported successful camera capture and movement counting, with interruptions during scrolling. Retest the revised workspace on the same device. Android/iOS and external-device checks remain open. |
| 2 Analysis | PARTIAL | Push-up elbow and squat knee relative cycles, plank timed observation, calibration, smoothing, single-subject gating, interruption handling. Geometry tests pass. Two animated cycles reached the counter using actual inference in Chrome worker and Edge main-thread tests. Event diagnostics distinguish missing joints, confidence, calibration, session phase and observed reversals. | Qualitative trials on consenting participants with varied framing and motion; tune technical thresholds using results. No technique rules approved. |
| 3 Learn / Inspector | IMPLEMENTED | Three existing lessons, explicit practice, live/sample distinction, model and timing diagnostics, bounded trace, sanitized export and compact readout with opt-in coordinates. Desktop inference and sample through browser. | Field validation and assistive-technology review. |
| 4 Characters | EXTERNAL ASSET REQUIRED | Six persona definitions, three text coaches, recorded-only random selection and favorite recovery verified with fixtures. Shot list, pilot manifest, import instructions and validator complete. | Obtain authorized portraits, recordings and lip-synced exports; complete audiovisual review with real assets. |
| 5 Exercise | IMPLEMENTED | Explicit Single and Mixed modes, preset reuse, keyboard reorder, manual adjustment, pause/rest and user-completed sets verified in headless browsers, including an interrupted open set restored from a draft. | Physical interruption/recovery testing. |
| 6 Persistence | IMPLEMENTED | Additive account-owned SQLite records, revisions, immutable completion, presets, preferences, recoverable drafts, summary notes, history filters, calendar and daily activity visualization. | Long-duration and multi-device usability evaluation. Camera-free vs unavailable legacy metrics are distinguished. |
| 7 Final acceptance | PARTIAL | 68 Python tests at the previous full regression, 5 focused Coach tests and JS diagnostics on resume, plus Chrome and Edge acceptance. V4.2 workout browser regression passed. Verified media, DB checksum and empty staging area. | See device checklist and character production dependencies. V5 is not fully accepted. |

## Final requirement and evidence map

| Spec section | Status | Evidence or remaining requirement |
|---|---|---|
| 1–4, 43 | VERIFIED | V4.2 baseline and local-only changes. Existing assets and all 155 mappings verified in the earlier run. Manual movement configuration uses supported exercise IDs. |
| 5–8, 18–21 | VERIFIED in synthetic browser runs | Coach entry, lessons, sample practice, explicit Single/Mixed, preset reuse, cycle observations, adjustments, manual set end, pause, interrupt, restart, review and save. Physical interruption, real human counting and overlay alignment on devices remain open. |
| 9–16 | PARTIAL | Local model, camera lifecycle, geometry, confidence, calibration, worker, adaptive scheduling and fallback verified with fixtures. Physical webcam tests, Android Chrome, iOS Safari, sustained measurements and physical movement accuracy remain open. |
| 17 | IMPLEMENTED gating / BLOCKED technique validation | Diagnostic rules and explicit disabled technique-feedback flag. Expert review and supporting evidence required for prescriptive corrections. |
| 22–29 | IMPLEMENTED transport / EXTERNAL ASSET REQUIRED | Six definitions, favorite, recorded-only random, text baseline, preview and voice modes. Synthetic video, real WAV fallback and duck/restore exercised. Authorized recordings, portraits and actual lip-sync review pending. |
| 30–32, 39–41 | VERIFIED in desktop fixture runs | Inspector timings, readiness, decision trace, sanitized export and sample player. Camera permission is explicit. Test payloads contained aggregates and no landmarks. Screen-reader field review remains open. |
| 33–37 | VERIFIED in focused software tests | Account ownership, revision protection, preset reuse, recovery and notes, single deletion, history clearing and selectable UTC calendar periods. |
| 38, 42, 44–50 | PARTIAL | 12 width/theme combinations in headless browser. Existing V4.2 regression evidence reused. Device and production acceptance remain open. Expanded exercise recognition remains deferred. |

Physical-device execution and issue format are in V5_DEVICE_ACCEPTANCE.md. Production order and import instructions are in COACH_PRODUCTION.md, with exact paths and scripts in COACH_SHOT_LIST.csv and a copyable COACH_PILOT_MANIFEST.example.json.

## V5.1 camera workspace

| Requirement | Status | Verification |
|---|---|---|
| Stable preview and automatic recovery | VERIFIED in browser fixtures | Same video element, MediaStream and track through wheel scrolling, Settings, Inspector and resizing. Temporary loss recovers automatically. Explicit Pause, track ending and privacy shutdown keep their separate controls. |
| Live workspace and responsive panels | VERIFIED in browser fixtures | Large observed counter or Plank hold time, set and timer, three active controls, collapsed Inspector and shortened Settings. Light/dark desktop and mobile screenshots inspected. Active workspace checked at 1440×900, 390×844, 844×390 and 320×568. |
| Practice and privacy | VERIFIED in browser fixtures | Observations, manual adjustment, set completion and history survive an interruption. Background cleanup releases the track. Test database writes contain aggregates and no media. |
| Physical V5.1 acceptance | PENDING | Retest physical camera continuity through scrolling, panel interactions, brief pose loss and device backgrounding on the affected device. |

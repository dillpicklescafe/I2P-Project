# LockIn rule engine V3

Baseline from commit 18f7e80. Existing Python suite passed 113 tests and four subtests before edits. The full benchmark was started on the unmodified tracked source in an isolated workspace. All database activity in this audit uses temporary fixtures.

## Rule preservation inventory

| Rule | Source and conditions | Baseline behavior and coverage | Disposition |
|---|---|---|---|
| Input and aliases | app.build_recommendation, recommendation.normalize_equipment | Published goals, levels, 15–180 minute UI in 15-minute steps; duplicate equipment collapses; contradictory none rejected; bar is Low Bar. Recommendation and API suites. | Consolidated |
| Catalog validity | recommendation.valid_metadata, exercises.py, exercise_media.py | Positive prescriptions and known equipment; independent media map and fallback. Recommendation, app and catalog coverage. | Extended |
| Main suitability | recommendation.filter_exercises | Exact goal and level ceiling, all listed equipment required. Recommendation suite and benchmark. | Preserved |
| Accessibility | recommendation.suitable_phase, recommendation picker, app Swap | Exact goal for generated main, seated support preference. The existing Swap path also permits compatible Accessibility goal overlap. Reported cards covered by test_app. | Preserved with shared named rule |
| Warm-up and cooldown | recommendation.suitable_phase | Beginner march and mobility plus catalog exception 23 for warm-up; beginner stretch for cooldown. Benchmark and recommendation suite. | Preserved |
| Exercise diversity | recommendation.compatible and movement families | Unique IDs, no near-equivalent family or linked variation in the same plan. Benchmark. | Preserved |
| History and variety | recommendation picker and workout_storage.recent_counts | Last five completed workouts, history penalty, seeded choice and stable unshuffled mode. Recommendation and storage suites. | Preserved |
| Coverage priority | recommendation.coverage_targets, equipment_prefixes, repair_coverage, short_plan_repair | Prefer equipment, retain bonus aspiration of three when compatible, bounded search and actual duration checks. Benchmark. | Extended |
| Prescriptions and durations | recommendation.timing, plan_cost, fits_schedule | Preserve catalog sets, repetitions, timed work, duration ceilings and opening allowance. Recommendation/revision suites and benchmark. | Preserved |
| Advanced balance | recommendation.order_main, trim_advanced_fill, picker | Appropriate harder exercises, established ordering and progression, duration allowing. Recommendation suite and benchmark. | Preserved |
| Optional rest and Get Ready | recommendation.build_sequence and app timer state | Existing optional cadence, five-second transitions, no trailing rest, auto opening Get Ready. Revision and browser tests. | Preserved |
| Mandatory recovery | recommendation.recovery_required | Explicit catalog rest, repeated resistance work and demanding advanced same-area work. Revision and benchmark. | Preserved |
| Block ordering | recommendation.build_sequence | Consecutive sets for each exercise, stable phase order. Existing tests. | Preserved |
| Stagger ordering | recommendation.build_sequence | Set-number round robin, can bunch uneven counts at the end. Exact IDs and unchanged prescriptions verified by benchmark. | Corrected |
| Preview Swap | app.build_recommendation, /api/recommendations | Same level and phase, compatibility, duration, movement and history ranking; signed cookie contains entire latest plan. Existing per-card and repeated Swap tests. | Extended |
| Revision and ownership | app active routes and workout_storage | Server-owned active JSON, optimistic revisions and ownership; Browser and revision tests. | Extended to previews |
| Save and resume | workout_storage pause/resume, app.prepare_workout | Preserve active/saved sequence and clock; legacy missing schedule uses blocks. Existing persistence and browser tests. | Preserved |
| Auto/Manual and audio | static/app.js timer and audio handlers | Existing timer uses Python step order; completion keys, rest and audio follow current step. Browser tests. | Preserved |
| Feedback | app.plan_limitation, static/app.js | Equipment and existing level/size/body-area notices. App and browser tests. | Extended |
| History, library and unrelated features | Existing routes, services and rendering | Coach, music, progress, user data and themes have separate existing consumers. Existing suite. | Preserved |

## Reproduction

Seed 3 at Accessibility, Beginner, 15 minutes, Low Bar returned Ankle Circles, Weight Shift Side-to-Side, Low-impact Squat and Reach, and Seated Hamstring Stretch, all bodyweight. The only catalog exercise requiring Low Bar is Intermediate Inverted Row for upper-body strength. There are no eligible Beginner Low Bar exercises in the existing catalog. The two reported cards each had individual alternatives in baseline seed 3. A replay that included an already-swapped original card returned “This preview has changed.” The standard browser sends one ID each time. Preview snapshots use a client cookie and have no independent server revision. No catalog substitutions are authorized by the evidence.

Representative baseline stagger order was 149:1, 127:1, 161:1, 127:2, 161:2, 143:1, 143:2. The last two sets are intentionally in their own cooldown phase.

## Implementation and evidence

The inventory has 20 rule groups. Thirteen were preserved, five extended, one consolidated, and one corrected. No rules were removed. No out-of-scope conflicts required approval. For staggered phases, a round-robin tail formerly produced adjacent repeats when counts were uneven. The scheduler keeps an optimal round-robin order and repairs avoidable repetitions using a remaining-count lower bound. For example, A3/B1/C1 changes from A B C A A to A B A C A. A5/B1 retains three unavoidable A–A pairs, and three sets of one exercise remain together. The existing sequence builder assigns recovery, transitions, stable keys, and work duration after ordering. Block order and saved sequences retain their existing semantics.

The planner still uses the existing seeded picker, variation rules, progression, history, and short-plan repairs. The coverage ordering considers distinct equipment types before the minimum and the existing three-exercise bonus. The additional bounded search tests complete plans in both scheduling styles, including compatible equipment in support phases. For full-coverage tests, one piece targets two distinct exercises and multiple pieces target one each. Equipment outcomes include a per-item count, target, eligible count, and reason. The audit found 155 accepted recommendation records with zero metadata rejections. For the reported plan the count remains zero of two because eligibility rejects the only Low Bar record on the difficulty ceiling and its main-work goal. The successful bodyweight plan now explains that outcome. No exercise records or media were changed.

Swap evaluates the entire schedule, preserves equipment minimums and unrelated cards, and uses movement, equipment, level, history, and coverage to rank alternatives. A saved draft contains an account, seed, and revision. SQLite compare-and-swap updates accept one concurrent edit against a given revision. Start checks the same revision within the active-workout write transaction. Browser storage retains a draft reference in the current tab, and loading the form retrieves the saved server state. Legacy active workouts keep their stored sequence. A legacy draft cookie remains readable during the transition.

### Benchmarks

The original benchmark covered 14 goals × 3 levels × 128 equipment subsets × 12 durations × 2 seeds. It validated Block and Stagger for each recommendation. The supplemental benchmark used those goals and levels with nine equipment choices (none, seven singles, all), three durations (15, 60, 180), and seed 3. It attempted every card in the 15-minute plans. Latencies are local measurements and include run-to-run variation.

| Metric | Before | After |
| --- | ---: | ---: |
| Valid plans in full benchmark | 129,024 / 129,024 | 129,024 / 129,024 |
| Recorded full-benchmark constraint violations | 0 | 0 |
| Full-benchmark recommendation mean / max | 1.05 / 724.36 ms | 1.18 / 541.66 ms |
| Supplemental recommendation median / p95 | 1.07 / 2.05 ms | 1.18 / 2.65 ms |
| Full, partial, zero equipment plans in supplemental sample | 204 / 282 / 522 | 264 / 249 / 495 |
| Zero-equipped supplemental plans with an eligible catalog candidate | 27 | 0 |
| Successful swaps out of 2,772 | 2,001 | 2,278 |
| Swaps reducing any selected equipment count | 276 | 100 |
| Swaps eliminating an equipment type | 84 | 0 |
| Swap mean / p95 / max | 1.17 / 2.67 / 6.91 ms | 2.51 / 4.66 / 14.69 ms |
| Scheduling mean / p95 / max | 0.072 / 0.120 / 0.855 ms | 0.084 / 0.152 / 1.554 ms |
| Staggered adjacent identical sets | 1,210 | 1,143 |
| Phase-local lower bound for those adjacent pairs | 1,143 | 1,143 |
| Block adjacent identical sets | 7,791 | 7,791 |
| Mean staggered repeat spacing | 4.551 | 4.590 |
| Invalid Swap results, missing sets, and duplicate sets in sample | 0 / 0 / 0 | 0 / 0 / 0 |

The 100 coverage reductions remained at or above the original per-type minimum, and no equipment type disappeared. The 494 declined swaps include slots without a policy-compatible replacement. The benchmarks do not independently prove global optimality of partial multi-equipment plans. The bounded repair reports an inconclusive search when it has neither a witness nor proof of infeasibility. Run `py rule_engine_audit.py --catalog catalog.csv` to export candidate availability for 16,128 goal, level, equipment-set, and phase rows, including exercise categories and equipment counts.

### Tests and source distribution

The installed repository passed 120 tests and four subtests, including the original 113 tests. New tests cover the exact Low Bar request and every card, registry rejection, independent phase coverage, the preserved only-equipment slot, 125 independent exact small scheduling cases, saved sequence and explicit rest, and concurrent revision, ownership, restore, and start checks. The optional original Chrome harness timed out starting its browser journey. Targeted Playwright runs covered the real form, repeated Swap, draft refresh, manual set completion, player refresh, and saved workout resume. The second run confirmed the equipment-preserving no-alternative message, Block ordering, automatic Get Ready and work progression, and dispatch of the current exercise's speech cues through an instrumented speech interface.

For seed 3, the browser confirmed the same four original bodyweight cards in the reported configuration. The successive card swaps were Ankle Circles → Arm Circles, Weight Shift Side-to-Side → Tandem Stance, Low-impact Squat and Reach → Bodyweight Squat, and Seated Hamstring Stretch → Cross-body Shoulder Stretch. The repeated swap changed only its target card. The browser reloaded the exact server-issued execution keys from the revised plan after refresh and after saving and resuming. A separate upper-body Intermediate request included Inverted Row with Low Bar and preserved it when Swap could not keep equipment coverage.

| Local file-byte estimate | Before | After |
| --- | ---: | ---: |
| Python non-test, including tools | 382,532 | 405,169 |
| Python test and check scripts | 217,491 | 225,825 |
| JavaScript including MJS/CJS and vendor files | 1,238,743 | 1,241,124 |
| CSS | 238,813 | 238,813 |
| HTML | 86,433 | 86,433 |
| Overall Python among those source types | 27.73% | 28.72% |
| Authored production Python | 35.02% | 35.89% |

Counts use LF-normalized source bytes. Authored production excludes tests, validation and benchmark scripts, the vendored frontend bundles, and the vendored Coach runtime. These are local estimates, so the 50% target remains unmet on both measured bases. Python now owns shared rules, fallback classification, preview edits, and execution optimization. Browser code owns inputs, display, storage of a draft reference, network feedback, and the existing timer and audio presentation.

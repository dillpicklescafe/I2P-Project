# LockIn planner guide

Each exercise record describes one movement. A request supplies a goal, difficulty ceiling, available equipment and minutes. With the same records, the planner can construct different sessions by changing the budget, equipment, recent history or seed.

```python
from recommendation import build_sequence, calculate_workout_duration, recommend_workout

plan = recommend_workout("upper_body_strength", "advanced", ["dumbbells", "bench"],
                         30, random_seed=17)
for exercise in plan:
    print(exercise["phase"], exercise["level"], exercise["name"], exercise["sets"])
for step in build_sequence(plan):
    print(step["key"], step["work_seconds"], step["recovery_seconds"])
print("Estimated minutes", calculate_workout_duration(plan))
```

1. Validate the catalog and input. `get_available_goals`, `get_available_levels` and `get_available_equipment` supply the options. Flask offers 15 through 180 minutes in 15-minute steps. The Python helper accepts positive whole minutes and returns an empty list for invalid or infeasible requests.
2. Reserve time for two supporting movements and select a goal-relevant main movement. Beginner preparation uses gentle marching, mobility or Step Touch. Beginner stretches provide cooldown. The movement type and beginner ceiling both matter. Aim for at most one eighth of the requested time per supporting phase, with room for its cheapest compatible option.
3. Add compatible main movements while time remains, up to six distinct main movements. Keep the catalog set counts. Use intermediate targets to provide entry and exit around advanced movements when available. Order main work by difficulty and move a second intermediate movement to the end when available. Difficulty labels are editorial categories.
4. Score feasible choices. Matching the current difficulty target earns 8 points, matching the goal earns 3, a fresh movement pattern earns 4, a new body area earns 3 and selected equipment earns 2. Repeating a movement type with identical body-area metadata costs 3. Supporting exercises gain 4 for overlapping the main anchor's body areas and 3 for seated preparation or recovery on accessibility requests. Each of the last five completed account workouts containing an exercise costs it 3 points, up to 15. A direct easier/harder variation conflict excludes the candidate. Five small groups of closely related presses, push-ups, rows and lunges also exclude near-equivalent alternatives. Compound movements retain their own identity.
5. Draw from candidates within five points of the best. The weight is six plus the candidate's score minus the best score. A local random generator makes a seed reproducible with the same inputs and history. Setting `shuffle=False` chooses the best score deterministically. The planner checks the final duration, equipment, goal, difficulty, phase eligibility and variation constraints.
6. Schedule sets by rounds within adjacent groups of the same phase and difficulty. In block mode, finish all sets of each movement in order. Each emitted key pairs an exercise ID with its one-based set number. The active workout returns these steps directly to the browser.

The catalog duration supplies a conservative selection budget. The playable sequence separately totals work, scheduled rest and any exercise switch. Timed and hold prescriptions supply their own work seconds, repetitions use three seconds each, and continuous movements use their share of the catalog allowance. A switch has five preparation seconds. Within a mixed round, different body areas can alternate without default rest. Explicit rest, overlapping body areas, advanced movements and round boundaries retain rest. The last entry ends after work. The history estimate sums the actual slots for the selected style. Elapsed time includes user pauses.

The automated tests cover planner schedules and workout state.

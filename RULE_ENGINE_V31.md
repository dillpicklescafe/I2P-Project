# LockIn V3.1 workout feedback

## Python rules and API

| Outcome | Evidence and presentation |
| --- | --- |
| Equipment unavailable | Every missing type has zero eligible catalog entries. The plan uses actual prescribed equipment, and a valid bodyweight fallback displays a warning above the cards. |
| Partial equipment match | The plan used some requested equipment types. The notice names equipment used and explains each remaining limitation. |
| Limited equipment coverage | An eligible exercise exists, but the minimum required work, transitions, and explicit recovery already exceed the available time. For a missing type, even one exercise must fail this lower bound before reporting a duration limitation. |
| Search inconclusive | A bounded search returned a plan without the type, and the available evidence proves neither catalog absence nor a duration limitation. The notice does not imply that all eligible exercises were exhausted. |
| Complete or incidental target shortfall | When all requested types appear, no equipment banner is needed. The detail object still reports per-type counts, targets, and any shortfall, including the case where only one suitable exercise exists. |
| No matching workout found | The planner returned no valid plan. Flask returns HTTP 422 with an edit-preferences action and does not save an empty draft. The form retains the previous selections. |
| No suitable alternative available | The existing Swap algorithm found no candidate that satisfies its constraints. Its error carries a typed reason and leaves the draft and sequence unchanged. |
| Stale revision, invalid configuration, or server failure | Flask returns separate status codes in the feedback object. The browser refreshes a stale draft from the server and applies it only when its revision is newer. Connection and response-format failures keep the visible cards. |

`workout_feedback.py` owns titles, messages, severity, reasons, recoverability, and suggested actions. `recommendation.py` extends its existing equipment evidence and raises typed Swap outcomes. It still owns candidate eligibility, bounded equipment search, and the Swap decision. The recommendation POST and draft GET return `feedback` alongside `equipment_coverage`, exercises, and sequences. Errors retain the legacy `error` text for consumers that still use it. Active start, reload, and saved-workout resume derive the notice for the response without changing the persisted sequence or clock.

The UI uses one plan banner and attaches Swap feedback to the card that initiated the request. It clears stale notices on form changes, avoids replacing the old cards on a failed response, and restores loading and button state. The empty state links back to the existing form. The plan list and empty-state toggle use selectors scoped to the workout section because the landing page also has an element named `journey`.

## Verification

The baseline was 120 passing tests and four subtests. The V3.1 suite added 10 unit and integration tests for feedback classification, duration proof, inconclusive search, conflicting inputs, true empty results, stale and failed swaps, and saved workout compatibility. No catalog entries, scoring rules, workout ordering, timer, recovery, music, or Coach behaviors were altered. The planner uses the same equipment optimization and the same server-owned sequence.

Accessibility + Beginner + 15 minutes + Low Bar still returns a valid bodyweight plan. The only catalog movement requiring Low Bar is Intermediate Inverted Row. Starting the fallback remains available. Other cases that are unproven remain marked inconclusive because the bounded search is not an exhaustive feasibility proof.

The targeted Playwright session verified the actual Low Bar fallback and its placement, partial coverage, a quiet plan with one suitable equipment exercise, the card-local no-alternative response, and button recovery after interrupted and malformed Swap requests. It verified stale-revision synchronization, warning removal after preference changes, and compact rendering in both themes at 390 px. Duration limits and the no-plan state were exercised through controlled Flask fixtures. The Edit workout preferences button returned focus to the existing goal picker without clearing the selections.

## Python distribution

Measurements use LF-normalized bytes from the LockIn application repository, including the V3 working-tree changes. The overall denominator includes Python, JavaScript (including MJS/CJS), CSS, and HTML. The authored production view excludes tests, validation and benchmark scripts, vendored frontend bundles, and the vendored Coach runtime.

| Measurement | V3 | V3.1 |
| --- | ---: | ---: |
| Python production and utility bytes excluding tests | 405,169 | 412,136 |
| Python test and check bytes | 225,825 | 236,298 |
| Overall Python | 28.72% | 29.21% |
| Authored production Python | 35.89% | 36.13% |

The browser code uses the server's status and message instead of inferring candidate shortages from text, revision HTTP status, or the selected equipment. It owns response shape checks, rendering, focus, request state, and browser transport failures. These local measurements do not establish GitHub Linguist percentages.

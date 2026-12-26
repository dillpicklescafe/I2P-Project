from datetime import datetime, timezone
import unittest

from coach_reports import period_start, report


class CoachReportTests(unittest.TestCase):
    now = datetime(2026, 12, 24, 12, tzinfo=timezone.utc)

    def record(self, key, kind="session", updated="2026-12-24 00:00:00", **changes):
        data = dict(mode="Exercise", sequence=[11, 4, 17], targets={"sets": 2},
                    items=[dict(count=5, adjust=-1, sets=2), dict(count=7, adjust=1, sets=2),
                           dict(count=60, adjust=3, sets=2, observed=32450, ms=91000)])
        data.update(changes)
        return dict(id=key, revision=2, kind=kind, updated=updated, data=data)

    def test_adjustments_and_hold_time(self):
        data = report([self.record("learn", mode="Learn")], self.now)["reports"]["Learn"]["7"]
        self.assertEqual(data["totals"], [12, 6])
        self.assertEqual([(b["reps"], b["hold"]) for b in data["bars"]], [(4,0),(8,0),(0,32450)])
        self.assertTrue(data["bars"][2]["measured"])

    def test_legacy_completion_and_range_filters(self):
        records = [self.record("a"), self.record("b", completed=False), self.record("c", "draft"),
                   self.record("d", autoProgression=False), self.record("e", targets={}),
                   self.record("f", items=[dict(sets=2)]), self.record("g", updated="2026-02-30 01:01:00"),
                   self.record("h", updated="2026-12-17 23:59:59"), self.record("i", "preset")]
        data = report(records, self.now)
        train = data["reports"]["Train"]
        self.assertEqual(train["all"]["totals"], [3,5])
        self.assertEqual(train["7"]["bars"], [dict(name="2026-12-24", completed=1, unfinished=5)])
        self.assertEqual(train["30"]["totals"], [2,5])
        self.assertIsNone(data["rows"][-1]["day"])

    def test_calendar_boundaries(self):
        for period, expected in [("3m","2026-09-25"), ("1y","2025-12-25"), ("7","2026-12-18")]:
            self.assertEqual(period_start(period, self.now).date().isoformat(), expected)
        data = report([self.record("midnight", startedAt="2026-12-23T23:59:59.123Z")], self.now)
        self.assertEqual(data["reports"]["Train"]["7"]["bars"][0]["name"], "2026-12-23")
        self.assertEqual(data["reports"]["Learn"]["all"]["totals"], [0,0])

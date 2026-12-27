import io
import json
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from catalog_quality import catalog_report, compare_findings, compare_inventory, main
from exercises import exercises


def exercise(exercise_id, name, **fields):
    return {**exercises[0], "id": exercise_id, "name": name, "equipment": [],
            "easier_variation": None, "harder_variation": None, **fields}


def image(path="reps/example.gif", **fields):
    return dict(lockin_name="A", media_path=path, media_type="gif",
                source_provider="test fixture", **fields)


class CatalogQualityTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.a = exercise(801, "A")
        self.b = exercise(802, "B")
        self.c = exercise(803, "C")

    def file(self, path, data):
        location = self.root / path
        location.parent.mkdir(parents=True, exist_ok=True)
        location.write_bytes(data)

    def report(self, curated=None, source=None, registry=None, fallback=None):
        return catalog_report([self.a] if curated is None else curated,
                              [self.a] if source is None else source,
                              {} if registry is None else registry,
                              self.root, (lambda _: None) if fallback is None else fallback)

    def codes(self, report):
        return Counter(f["code"] for f in report["findings"])

    def test_direct_media_is_checked_and_report_is_repeatable(self):
        self.file("reps/example.gif", b"GIF89aFixture")
        registry = {801: image()}
        first = self.report(registry=registry)
        second = self.report(registry=registry)
        self.assertEqual(first, second)
        self.assertEqual(first["counts"]["direct"], 1)
        self.assertFalse(first["findings"])
        self.assertEqual(registry[801]["media_path"], "reps/example.gif")

    def test_unmapped_and_broken_direct_media_have_distinct_outcomes(self):
        self.file("reps/fallback.gif", b"GIF87aFixture")
        fallback = image("reps/fallback.gif")
        report = self.report(registry={801: image()}, fallback=lambda _: fallback)
        self.assertEqual(report["counts"]["broken_direct"], 1)
        self.assertEqual(report["counts"]["fallback"], 1)
        self.assertEqual(report["counts"]["instructions_only"], 0)
        self.assertEqual(self.codes(report), Counter(media_file_missing=1))
        report = self.report()
        self.assertEqual(report["counts"]["instructions_only"], 1)
        self.assertEqual(self.codes(report), Counter(media_unmapped=1))

    def test_extension_and_signature_have_independent_checks(self):
        self.file("reps/example.gif", b"\xff\xd8\xff")
        report = self.report(registry={801: image()})
        self.assertEqual(self.codes(report), Counter(media_header_mismatch=1))
        report = self.report(registry={801: dict(image(), media_type="jpg")})
        self.assertEqual(self.codes(report), Counter(media_extension_mismatch=1))

    def test_bad_paths_never_attempt_to_read_an_outside_file(self):
        for path in ("../example.gif", r"..\example.gif", "/example.gif", "C:/example.gif", "https://asset.test/x.gif"):
            with self.subTest(path=path):
                report = self.report(registry={801: image(path)})
                self.assertEqual(self.codes(report), Counter(media_path_invalid=1))

    def test_provenance_and_title_drift_are_reported_together(self):
        self.file("reps/example.gif", b"GIF89a")
        fixture = dict(image(), lockin_name="Different", source_provider="", attribution_required=True,
                       source_url="file:///tmp/local")
        self.assertEqual(self.codes(self.report(registry={801: fixture})),
                         Counter(media_credit_missing=1, media_title_mismatch=1,
                                 media_provider_missing=1, media_url_invalid=1))

    def test_media_formats_use_registered_file_signatures(self):
        fixtures = {
            "png": b"\x89PNG\r\n\x1a\n", "jpg": b"\xff\xd8\xff\xe0",
            "mp4": b"\0\0\0\x18ftypmp42", "webp": b"RIFF\x12\0\0\0WEBP",
        }
        for kind, data in fixtures.items():
            with self.subTest(kind=kind):
                path = f"reps/example.{kind}"
                self.file(path, data)
                report = self.report(registry={801: dict(image(path), media_type=kind)})
                self.assertEqual(report["counts"]["direct"], 1)
                self.assertEqual(report["counts"]["errors"], 0)

    def test_invalid_media_entries_do_not_break_the_report(self):
        report = self.report(registry={801: dict(image(), media_type=["gif"]), "unknown": None})
        self.assertEqual(self.codes(report), Counter(media_type_unknown=1, media_record_invalid=1))

    def test_reused_asset_is_informational(self):
        self.file("reps/example.gif", b"GIF89a")
        registry = {801: image(), 802: dict(image(), lockin_name="B")}
        report = self.report([self.a, self.b], [self.a, self.b], registry)
        self.assertEqual(self.codes(report), Counter(media_reused=1))

    def test_curated_duplicate_and_absent_source_are_separate_findings(self):
        report = self.report([self.a, self.a.copy(), self.b], [self.a])
        self.assertEqual(report["counts"]["rejected"], 2)
        self.assertEqual(self.codes(report), Counter(duplicate_id=1, curated_source_missing=1, media_unmapped=1))

    def test_references_resolve_to_uncurated_source_entries(self):
        a = dict(self.a, harder_variation="  B ")
        report = self.report([a], [a, self.b])
        self.assertEqual(report["variation"], dict(links=1, resolved=1, catalog_only=1, cycles=0))
        self.assertEqual(self.codes(report), Counter(media_unmapped=1))

    def test_variation_cycle_excludes_descendants(self):
        a = dict(self.a, harder_variation="B", easier_variation="B")
        b = dict(self.b, harder_variation="C")
        report = self.report([a], [a,b,self.c])
        cycles = [row["subject"] for row in report["findings"] if row["code"] == "variation_cycle"]
        self.assertEqual(cycles, ["801,802"])

    def test_ambiguous_missing_and_self_links_do_not_join_the_graph(self):
        item = dict(self.a, harder_variation="B", easier_variation="A")
        b = dict(self.b, harder_variation="Absent")
        report = self.report([item], [item,b,dict(self.c,name=" b ")])
        self.assertEqual(report["variation"]["resolved"], 0)
        self.assertEqual(self.codes(report), Counter(ambiguous_title=1, variation_missing=1,
                         variation_ambiguous=1, variation_self_link=1, media_unmapped=1))

    def test_equipment_inventory_counts_only_declared_requirements(self):
        e = exercise(801, "A", equipment=["bench", "dumbbells"])
        report = self.report([e], [e])
        group = report["inventory"]["equipment"]
        self.assertEqual(group["bench"][e["level"]], 1)
        self.assertEqual(group["dumbbells"][e["level"]], 1)
        self.assertEqual(group["bodyweight"][e["level"]], 0)

    def test_compare_tracks_identity_not_wording(self):
        baseline = self.report()
        updated = json.loads(json.dumps(baseline))
        updated["findings"][0]["message"] = "Different text"
        self.assertEqual(compare_findings(baseline,updated), dict(added=[],resolved=[]))
        self.file("reps/example.gif", b"GIF89a")
        fixed = self.report(registry={801:image()})
        changes = compare_findings(baseline,fixed)
        self.assertEqual(changes["resolved"][0]["code"], "media_unmapped")
        self.assertFalse(changes["added"])
        with self.assertRaises(ValueError):
            compare_findings({"version":2}, fixed)

    def test_inventory_drift_is_reported_without_requiring_a_new_finding(self):
        original = self.report()
        revised = json.loads(json.dumps(original))
        revised["inventory"]["equipment"]["bar"]["beginner"] = 2
        revised["counts"]["fallback"] = 1
        changed = compare_inventory(original, revised)
        self.assertEqual(changed, [
            dict(group="counts",label="fallback",level=None,before=0,after=1,delta=1),
            dict(group="equipment",label="bar",level="beginner",before=0,after=2,delta=2),
        ])
        self.assertEqual(compare_findings(original,revised),dict(added=[],resolved=[]))
        self.assertEqual(compare_inventory(original,original),[])

    def test_invalid_inventory_files_are_rejected(self):
        for values in ([], {"goals": []}, {"equipment": {"bar": "unknown"}},
                       {"goals": {"balance":{"beginner":False}}}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                compare_inventory({"version":1,"inventory":values},self.report())

    def test_cli_comparison_reports_drift_and_original_paths(self):
        fixture = self.root / "previous.json"
        baseline = self.report()
        fixture.write_text(json.dumps(baseline),encoding="utf-8")
        revised = self.report([self.a,self.b],[self.a,self.b])
        output = io.StringIO()
        with patch("catalog_quality.catalog_report",return_value=revised),redirect_stdout(output):
            self.assertEqual(main(["--compare",str(fixture)]),0)
        report=json.loads(output.getvalue())
        self.assertTrue(any(row["label"]=="curated" and row["delta"]==1 for row in report["inventory_changes"]))
        self.assertTrue(any(row["subject"]=="802" for row in report["changes"]["added"]))

    def test_cli_outputs_json_and_optional_failure_status(self):
        report = self.report(registry={801:image()})
        output = io.StringIO()
        with patch("catalog_quality.catalog_report", return_value=report), redirect_stdout(output):
            self.assertEqual(main(["--fail-on","error"]), 1)
        self.assertEqual(json.loads(output.getvalue()), report)

    def test_real_catalog_is_measured_without_changing_planner_validation(self):
        report = catalog_report()
        self.assertEqual(report["counts"]["curated"], len(exercises))
        self.assertEqual(report["counts"]["rejected"], 0)
        self.assertGreater(report["counts"]["direct"], 0)

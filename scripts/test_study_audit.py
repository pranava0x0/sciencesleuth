"""Exercise evidence checks and the CLI using known answers."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from study_audit import (
    claim_scope, contrast_support, count_partition, equivalence_support,
    evidence_timing, null_tail, printed_numbers, retention_gap, run, unit_overlap,
)

ROOT = Path(__file__).resolve().parents[1]


class Checks(unittest.TestCase):
    def test_partition_distinguishes_omission_from_a_bad_total(self):
        visible_gap = count_partition(10, {"known": 8, "unsearched": 2}, ["known"])
        self.assertEqual(visible_gap["metrics"]["omitted"], {"unsearched": 2})
        self.assertEqual(visible_gap["status"], "flag")
        self.assertEqual(count_partition(10, {"known": 9})["status"], "flag")
        self.assertEqual(count_partition(10, {"known": 10, "unsearched": 0}, ["known"])["status"], "pass")
        with self.assertRaises(ValueError):
            count_partition(2, {"known": 2}, ["known", "known"])
        with self.assertRaises(ValueError):
            count_partition(1, {"known": True})

    def test_unit_overlap_counts_units_instead_of_rows(self):
        result = unit_overlap({"train": ["a", "a", "b"], "test": ["b", "c"]})
        self.assertEqual(result["metrics"]["distinct_units"], 3)
        self.assertEqual(result["metrics"]["rows"], 5)
        self.assertEqual(result["metrics"]["pairwise_overlaps"][0]["shared"], 1)
        self.assertEqual(result["status"], "flag")
        self.assertEqual(unit_overlap({"train": [], "test": ["a"]})["status"], "unresolved")

    def test_timing_checks_calendar_boundary_and_missing_days(self):
        date_pair = {"label": "case", "available": "2026-03-14", "boundary": "2026-03-14"}
        self.assertEqual(evidence_timing([date_pair])["status"], "flag")
        self.assertEqual(evidence_timing([date_pair], allow_same_day=True)["status"], "pass")
        self.assertEqual(evidence_timing([dict(date_pair, available=None)])["status"], "unresolved")

    def test_scope_does_not_infer_missing_facts(self):
        wanted = {"population": "group_a", "endpoint": "survival"}
        self.assertEqual(claim_scope(wanted, wanted)["status"], "pass")
        result = claim_scope(wanted, {"population": "group_b"})
        self.assertEqual(result["metrics"]["missing"], ["endpoint"])
        self.assertEqual(result["metrics"]["differences"]["population"]["evidence"], "group_b")
        self.assertEqual(claim_scope(wanted, {"population": "group_a"})["status"], "unresolved")

    def test_printed_numbers_distinguish_rounding_from_adjacent_printed_values(self):
        self.assertEqual(printed_numbers({"upper": "1.5"}, {"upper": "1.47"})["status"], "pass")
        self.assertEqual(printed_numbers({"lower": "0.10"}, {"lower": "0.11"})["status"], "flag")
        self.assertEqual(printed_numbers({"lower": "0.10"}, {"lower": None})["status"], "unresolved")
        self.assertEqual(printed_numbers({"lower": "-0.10"}, {"lower": "-0.0991"})["status"], "pass")
        with self.assertRaises(ValueError):
            printed_numbers({"lower": "0.10"}, {"lower": "Infinity"})

    def test_null_ties_and_empty_comparisons(self):
        result = null_tail(4, [1, 2, 4, 5], 0.25)
        self.assertEqual(result["metrics"]["exceedances"], 2)
        self.assertEqual(result["status"], "flag")
        self.assertEqual(null_tail(4, [], 0.25)["status"], "unresolved")

    def test_direct_contrast_and_equivalence_have_different_criteria(self):
        for labels in [(None, None), ("", " "), ("A vs B", None), (" ", "A vs B")]:
            self.assertEqual(contrast_support(*labels, 0.001)["status"], "unresolved")
        self.assertEqual(contrast_support("A vs B", "A vs C", 0.001)["status"], "flag")
        self.assertEqual(contrast_support("A vs B", "A vs B", 0.05)["status"], "flag")
        self.assertEqual(contrast_support("A vs B", "A vs B", 0.049)["status"], "pass")
        self.assertEqual(equivalence_support([0.86, 1.10], 0.15, null=1)["status"], "pass")
        self.assertEqual(equivalence_support([0.80, 1.10], 0.15, null=1)["status"], "flag")
        self.assertEqual(equivalence_support([0.80, 1.10], null=1)["status"], "unresolved")

    def test_retention_gap_handles_equal_threshold_and_missing_group(self):
        groups = {"A": {"retained": 65, "eligible": 100}, "B": {"retained": 60, "eligible": 100}}
        self.assertEqual(retention_gap(groups, 0.05)["status"], "pass")
        self.assertEqual(retention_gap(groups, 0.04)["status"], "flag")
        groups["B"] = {"retained": 0, "eligible": 0}
        self.assertEqual(retention_gap(groups, 0.05)["status"], "unresolved")

    def test_invalid_kind_is_a_configuration_error(self):
        with self.assertRaisesRegex(ValueError, "unknown check"):
            run([{"id": "bad", "sources": ["source"], "checks": [{"kind": "guess"}]}])


class Command(unittest.TestCase):
    def execute(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/study_audit.py"), *args],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    def test_project_suite_reads_canonical_artifacts(self):
        result = self.execute("--suite", "project", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        cases = {case["id"]: case for case in json.loads(result.stdout)["cases"]}
        counts = cases["dc-contract-and-payment-counts"]["checks"][0]["metrics"]
        self.assertEqual(counts["omitted"], {})
        folds = cases["antarctic-clock-regional-holdout"]["measurements"]["folds"]
        self.assertEqual(sum(f["held_out_sites"] for f in folds), 11)
        self.assertTrue(all(c["status"] == "pass" for c in cases["antarctic-clock-regional-holdout"]["checks"]))
        fjord = cases["fjord-event-time-availability"]["measurements"]
        self.assertEqual(fjord["earlier_reference_scorable_site_pairs"], 2)
        self.assertEqual(fjord["earlier_reference_pair_crossings"], 0)

    def test_papers_suite_and_intentional_flag_exit(self):
        result = self.execute("--suite", "papers", "--json", "--fail-on-flag")
        self.assertEqual(result.returncode, 1, result.stderr)
        cases = {case["id"]: case for case in json.loads(result.stdout)["cases"]}
        record = cases["gluten-fructan-symptoms"]
        scope = next(c for c in record["checks"] if "current registry" in c["question"])
        self.assertEqual(set(scope["metrics"]["differences"]), {"population", "primary_endpoint"})


if __name__ == "__main__":
    unittest.main()

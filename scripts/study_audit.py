"""Run evidence checks on saved investigations and source-coded published studies."""
import argparse
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from itertools import combinations
import json
import math
from pathlib import Path

from study_audit_projects import project_cases

ROOT = Path(__file__).resolve().parents[1]
PAPERS = ROOT / "data/evidence/study-audit-papers.json"


def outcome(status, summary, **metrics):
    return {"status": status, "summary": summary, "metrics": metrics}


def count_partition(total, buckets, displayed=None):
    if not buckets or any(type(n) is not int or n < 0 for n in [total, *buckets.values()]):
        raise ValueError("partition requires nonnegative integer counts")
    reported = list(buckets) if displayed is None else displayed
    if len(set(reported)) != len(reported) or set(reported) - buckets.keys():
        raise ValueError("displayed partition labels must be unique, known buckets")
    counted = sum(buckets.values())
    displayed_total = sum(buckets[k] for k in reported)
    omitted = {k: n for k, n in buckets.items() if k not in reported and n}
    if counted != total:
        status, summary = "flag", f"Buckets sum to {counted:,}, with a stated total of {total:,}."
    elif omitted:
        status, summary = "flag", f"Displayed buckets cover {displayed_total:,} of {total:,}."
    else:
        status, summary = "pass", f"All {total:,} units reconcile across the stated buckets."
    return outcome(status, summary, stated_total=total, bucket_total=counted,
                   displayed_total=displayed_total, buckets=buckets, omitted=omitted)


def unit_overlap(groups, allowed=0):
    if type(allowed) is not int or allowed < 0:
        raise ValueError("allowed overlap must be a nonnegative integer")
    if len(groups) < 2 or any(not units for units in groups.values()):
        return outcome("unresolved", "Two or more nonempty groups are needed to test overlap.")
    if any(not isinstance(unit, str) or not unit.strip()
           for units in groups.values() for unit in units):
        raise ValueError("unit identifiers must be nonempty strings")
    units = {name: set(values) for name, values in groups.items()}
    overlaps = [
        {"left": left, "right": right, "shared": len(units[left] & units[right])}
        for left, right in combinations(units, 2)
    ]
    rows = sum(map(len, groups.values()))
    distinct = len(set().union(*units.values()))
    worst = max(pair["shared"] for pair in overlaps)
    status = "flag" if worst > allowed else "pass"
    unit_noun = "unit" if distinct == 1 else "units"
    return outcome(status, f"{rows:,} rows refer to {distinct:,} distinct {unit_noun}. Largest pair overlap: {worst:,}.",
                   rows=rows, distinct_units=distinct, allowed=allowed,
                   group_counts={k: len(v) for k, v in units.items()}, pairwise_overlaps=overlaps)


def evidence_timing(rows, allow_same_day=False):
    """Compare availability with the event or decision boundary, using calendar dates."""
    counts = dict(before=0, same_day=0, after=0, unknown=0)
    late = []
    for row in rows:
        availability = row.get("available")
        boundary = row.get("boundary")
        if availability is None or boundary is None:
            counts["unknown"] += 1
            continue
        a, b = date.fromisoformat(availability), date.fromisoformat(boundary)
        relation = "before" if a < b else "after" if a > b else "same_day"
        counts[relation] += 1
        if a > b or (a == b and not allow_same_day):
            late.append(row["label"])
    summary = (
        f"{counts['before']} before, {counts['same_day']} on the boundary, "
        f"{counts['after']} after, {counts['unknown']} unknown."
    )
    status = "flag" if late else "unresolved" if not rows or counts["unknown"] else "pass"
    return outcome(status, summary, **counts, late=late, allow_same_day=allow_same_day)


def claim_scope(question, evidence):
    """Compare source-coded fields. Missing values never count as agreement."""
    if not question:
        raise ValueError("claim scope requires at least one requested field")
    if any(not isinstance(value, str) or not value.strip() for value in question.values()):
        raise ValueError("requested scope values must be nonempty strings")
    missing = sorted(key for key in question if evidence.get(key) in (None, ""))
    differences = {
        key: {"requested": value, "evidence": evidence[key]}
        for key, value in question.items()
        if key not in missing and value != evidence[key]
    }
    status = "flag" if differences else "unresolved" if missing else "pass"
    return outcome(status, f"{len(differences)} scope differences, {len(missing)} fields without evidence.",
                   differences=differences, missing=missing)


def printed_numbers(left, right):
    """Compare the same quantities, using trailing digits to represent rounding precision."""
    if not left or left.keys() != right.keys():
        raise ValueError("printed-number comparisons need matching, nonempty fields")
    differences = {}
    missing = []
    for field, left_text in left.items():
        right_text = right[field]
        values = []
        for reported in (left_text, right_text):
            if reported is None:
                continue
            try:
                value = Decimal(reported) if isinstance(reported, str) else Decimal("NaN")
            except InvalidOperation as error:
                raise ValueError("use decimal strings for printed values") from error
            if not value.is_finite():
                raise ValueError("use finite decimal strings for printed values")
            values.append(value)
        if len(values) < 2:
            missing.append(field)
            continue
        a, b = values
        rounding_radius = sum(Decimal("0.5").scaleb(value.as_tuple().exponent) for value in values)
        if abs(a - b) >= rounding_radius:
            differences[field] = {"left": left_text, "right": right_text}
    status = "flag" if differences else "unresolved" if missing else "pass"
    return outcome(status, f"{len(differences)} fields conflict at printed precision, {len(missing)} unavailable.",
                   left=left, right=right, differences=differences, missing=missing)


def null_tail(observed, comparison, max_fraction):
    """Count equally strong comparisons. These may share data with the observed statistic."""
    if not math.isfinite(observed) or not 0 <= max_fraction <= 1:
        raise ValueError("null check requires a finite score and a fraction between zero and one")
    if not comparison:
        return outcome("unresolved", "The comparison scans are unavailable.", observed=observed)
    if any(not math.isfinite(value) for value in comparison):
        raise ValueError("comparison scores must be finite")
    exceedances = sum(value >= observed for value in comparison)
    fraction = exceedances / len(comparison)
    status = "flag" if fraction > max_fraction else "pass"
    return outcome(status, f"{exceedances} of {len(comparison)} comparisons matched or exceeded the observation.",
                   observed=observed, trials=len(comparison), exceedances=exceedances,
                   empirical_fraction=fraction, comparison_threshold=max_fraction)


def contrast_support(target_comparison, reported_comparison, p_value=None, alpha=0.05):
    """Check a named superiority contrast. A non-rejection leaves equivalence open."""
    if not 0 < alpha < 1 or p_value is not None and not 0 <= p_value <= 1:
        raise ValueError("contrast probabilities must be between zero and one")
    if any(not isinstance(label, str) or not label.strip()
           for label in (target_comparison, reported_comparison)):
        status, summary = "unresolved", "Both comparisons need a label."
    elif target_comparison.strip() != reported_comparison.strip():
        status, summary = "flag", "The cited test compares a different pair of groups."
    elif p_value is None:
        status, summary = "unresolved", "A p-value for the named contrast was unavailable."
    elif p_value >= alpha:
        status, summary = "flag", f"The named superiority test did not cross alpha ({p_value:g} ≥ {alpha:g})."
    else:
        status, summary = "pass", f"The named superiority test crossed alpha ({p_value:g} < {alpha:g})."
    return outcome(status, summary, requested=target_comparison, reported=reported_comparison,
                   p_value=p_value, alpha=alpha)


def retention_gap(groups, max_gap):
    """Compare coverage between groups at the same stage of the evidence flow."""
    if len(groups) < 2 or not 0 <= max_gap <= 1:
        raise ValueError("retention check requires at least two groups and a gap from zero to one")
    rates = {}
    for name, counts in groups.items():
        retained, eligible = counts["retained"], counts["eligible"]
        if type(retained) is not int or type(eligible) is not int or not 0 <= retained <= eligible:
            raise ValueError("retention counts must be nonnegative integers with retained at most eligible")
        if eligible == 0:
            return outcome("unresolved", f"{name} has no eligible units.", group_counts=groups)
        rates[name] = retained / eligible
    gap = max(rates.values()) - min(rates.values())
    status = "flag" if gap > max_gap and not math.isclose(gap, max_gap, rel_tol=0, abs_tol=1e-12) else "pass"
    return outcome(status, f"Group coverage differs by {gap * 100:.2f} percentage points.",
                   group_counts=groups, rates=rates, gap_percentage_points=gap * 100,
                   review_threshold_percentage_points=max_gap * 100)


def equivalence_support(interval=None, margin=None, null=0):
    """Require both a named margin and an interval for the same contrast."""
    if margin is None or interval is None:
        missing = [name for name, value in (("contrast interval", interval), ("prespecified margin", margin))
                   if value is None]
        return outcome("unresolved", f"Missing {' and '.join(missing)}.",
                       interval=interval, margin=margin, null=null)
    lower, upper = interval
    if not all(math.isfinite(x) for x in (lower, upper, margin, null)) or lower > upper or margin <= 0:
        raise ValueError("equivalence requires an ordered finite interval and a positive finite margin")
    inside = null - margin < lower <= upper < null + margin
    status = "pass" if inside else "flag"
    return outcome(status, f"The interval [{lower:g}, {upper:g}] "
                   f"{'fits within' if inside else 'extends to or beyond'} the ±{margin:g} margin around {null:g}.",
                   interval=interval, margin=margin, null=null)


CHECKS = {
    "count_partition": count_partition,
    "unit_overlap": unit_overlap,
    "evidence_timing": evidence_timing,
    "claim_scope": claim_scope,
    "printed_numbers": printed_numbers,
    "null_tail": null_tail,
    "contrast_support": contrast_support,
    "retention_gap": retention_gap,
    "equivalence_support": equivalence_support,
}


def run(cases):
    results = []
    seen = set()
    for case in cases:
        case_id = case["id"]
        if case_id in seen or not case["sources"] or not case["checks"]:
            raise ValueError(f"{case_id}: duplicate ID, missing sources, or missing checks")
        seen.add(case_id)
        checks = []
        for check in case["checks"]:
            kind = check["kind"]
            if kind not in CHECKS:
                raise ValueError(f"{case_id}: unknown check {kind}")
            try:
                result = CHECKS[kind](**check["inputs"])
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"{case_id}/{kind}: {error}") from error
            checks.append({"kind": kind, "question": check["question"], **result})
        results.append({**case, "checks": checks})
    counts = Counter(check["status"] for case in results for check in case["checks"])
    return {"cases": results, "counts": dict(sorted(counts.items()))}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("project", "papers", "all"), default="all")
    parser.add_argument("--paper-inputs", type=Path, default=PAPERS)
    parser.add_argument("--json", action="store_true", help="write machine-readable results to stdout")
    parser.add_argument("--fail-on-flag", action="store_true", help="exit 1 on a flagged check")
    args = parser.parse_args(argv)
    try:
        cases = project_cases(ROOT) if args.suite != "papers" else []
        if args.suite != "project":
            cases += json.loads(args.paper_inputs.read_text())
        report = run(cases)
        serialized = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) if args.json else None
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"Audit could not run: {error}\n")
    if serialized is not None:
        print(serialized)
    else:
        for case in report["cases"]:
            print(f'{case["id"]} — {case["title"]}')
            for check in case["checks"]:
                print(f'  {check["status"]:10} {check["question"]} {check["summary"]}')
    return int(args.fail_on_flag and bool(report["counts"].get("flag")))


if __name__ == "__main__":
    raise SystemExit(main())

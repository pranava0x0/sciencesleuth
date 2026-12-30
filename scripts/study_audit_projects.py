"""Adapt saved Science Sleuth investigation receipts to the evidence checks."""
from collections import Counter
from datetime import date, datetime, timedelta
import json
import re
from statistics import median

import antarctic_clock
import cherry_bloom
import fjord_waves
import superior_tide


def read(root, path):
    return json.loads((root / path).read_text())


def check(kind, prompt, **inputs):
    return {"kind": kind, "question": prompt, "inputs": inputs}


def spending_cases(root):
    contract = "docs/data/detectors/2026-12-20/contract_spend.json"
    result = read(root, contract)["result"]
    patterns = {
        "names the contract": r"names the contract number in [\d,]+",
        "names the vendor only": r"names only the vendor in [\d,]+",
        "none found": r"none was found for [\d,]+",
        "not searched": r"[\d,]+ (?:cases |contract-years )?(?:were )?not searched|not searched in [\d,]+",
    }
    displayed = [name for name, pattern in patterns.items() if re.search(pattern, result["summary"])]
    payment = "docs/data/dc-historical-payment-coverage.json"
    history = read(root, payment)
    payment_counts = history["payment_coverage"]
    by_year = payment_counts["rows_by_calendar_year"]
    yield {
        "id": "dc-contract-and-payment-counts",
        "title": "DC purchasing summaries and payment coverage",
        "sources": [contract, payment],
        "checks": [
            check("count_partition", "Does the Council filing summary display its full denominator?",
                  total=result["flag_count"], buckets=result["council_counts"], displayed=displayed),
            check("count_partition", "Do saved payment rows reconcile to the year counts?",
                  total=payment_counts["returned_rows"],
                  buckets={**by_year, "invalid_dates": payment_counts["invalid_dates_count"]}),
            check("count_partition", "Do repeated response identifiers reconcile to the row count?",
                  total=payment_counts["returned_rows"],
                  buckets={"distinct_response_ids": payment_counts["distinct_response_ids"],
                           "rows_beyond_first": history["payment_identity_quality"]["rows_beyond_first_per_id"]}),
        ],
    }


def bloom_case(root):
    path = "docs/data/cherry-bloom.json"
    data = read(root, path)
    held_out = [row for row in data["predictions"] if row["year"] >= cherry_bloom.CUT]
    event_days = {
        row["year"]: (date(2001, 1, 1) + timedelta(days=row["actual"] - 1)).replace(year=row["year"])
        for row in held_out
    }

    def timeline(month, day):
        return [
            {"label": str(year), "available": date(year, month, day).isoformat(),
             "boundary": peak.isoformat()}
            for year, peak in event_days.items()
        ]

    strictly_before = sum((peak.month, peak.day) < (3, 31) for peak in event_days.values())
    return {
        "id": "dc-bloom-forecast-time",
        "title": "Cherry-blossom weather availability",
        "sources": [path, "docs/cherry-bloom.html"],
        "checks": [
            check("evidence_timing", "Was the complete March 14 weather available before peak?",
                  rows=timeline(3, 14)),
            check("evidence_timing", "Was the complete March 31 weather available before peak?",
                  rows=timeline(3, 31)),
            check("claim_scope", "Does the published before-March-31 count use a strict boundary?",
                  question={"strictly_before_count": str(strictly_before)},
                  evidence={"strictly_before_count": str(data["coverage"]["test_bloom_before_31_march"])}),
        ],
    }


def stellar_cases(root):
    sectors = (104, 105, 106, 107)
    paths = {
        sector: f"data/research/planet-search-{sector}-{'fresh' if sector < 106 else 'expanded'}.json"
        for sector in sectors
    }
    members = {
        f"sector_{sector}": [str(row["tic"]) for row in read(root, path)["ranked"]]
        for sector, path in paths.items()
    }
    yield {
        "id": "tess-holdout-membership",
        "title": "TESS target independence across sector splits",
        "sources": list(paths.values()),
        "checks": [
            check("unit_overlap", "Would the four sector files form a disjoint unseen-star split?",
                  groups=members),
            check("unit_overlap", "Were the fresh and earlier campaign targets disjoint?",
                  groups={"fresh": sorted(set(members["sector_104"] + members["sector_105"])),
                          "earlier": sorted(set(members["sector_106"] + members["sector_107"]))}),
        ],
        "interpretation": "The search used repeat targets for corroboration. The first check tests a hypothetical unseen-star split.",
    }
    phase = "docs/data/kepler-phase-null.json"
    follow_up = "docs/data/kepler-tess-check.json"
    null = read(root, phase)
    events = read(root, follow_up)["events"]
    signal_to_error = max(
        (event["expected_276ppm_signal_to_formal_error"] for event in events), default=None
    )
    yield {
        "id": "kepler-search-and-followup",
        "title": "Kepler selected peak and independent follow-up",
        "sources": [phase, follow_up],
        "checks": [
            check("null_tail", "Does the selected dip beat 95% of same-pipeline comparison scans?",
                  observed=null["real_scan"]["max_z"],
                  comparison=[row["max_z"] for row in null["trials"]], max_fraction=0.05),
            check("claim_scope", "Can a covered TESS event reach three formal errors at the expected depth?",
                  question={"expected_depth_testability": "at least three formal errors"},
                  evidence={"expected_depth_testability": None if signal_to_error is None
                            else f"{signal_to_error:.3f} expected signal per formal error"
                            if signal_to_error < 3 else "at least three formal errors"}),
        ],
        "interpretation": "Comparison scans reuse the same Kepler light curve. The three-error check is a sensitivity diagnostic, not a detection rule.",
    }


def roman_case(root):
    publication = "docs/data/roman-kepler-field.json"
    recheck = "data/research/roman-source-recheck.json"
    source = read(root, recheck)
    input_files = [row["file"] for row in read(root, publication)["inputs"]]
    planned = set(input_files)
    status = {row["file"]: row["status"] for row in source["requests"]}
    remaining = {row["file"]: "not_retrieved" for row in source["not_retrieved"]}
    if (len(planned) != len(input_files)
            or len(status) != len(source["requests"])
            or len(remaining) != len(source["not_retrieved"])
            or status.keys() & remaining.keys()
            or status.keys() | remaining.keys() != planned):
        raise ValueError("Roman recheck files do not reconcile to the original input list")
    counts = dict(sorted(Counter({**status, **remaining}.values()).items()))
    return {
        "id": "roman-reproduction-coverage",
        "title": "Roman image-analysis input coverage",
        "sources": [publication, recheck],
        "checks": [
            check("count_partition", "Do the source-recheck outcomes cover every original input?",
                  total=len(planned), buckets=counts),
            check("claim_scope", "Do the recovered inputs support a full input-level reproduction?",
                  question={"matching_source_files": str(len(planned))},
                  evidence={"matching_source_files": str(counts.get("matches_published_hash", 0))}),
        ],
    }


def document_case(root):
    path = "docs/data/shredded.json"
    data = read(root, path)
    return {
        "id": "shred-known-answer",
        "title": "Document reconstruction benchmark",
        "sources": [path],
        "checks": [
            check("count_partition", "Do scored and excluded strips reconcile to the source scan?",
                  total=data["scanned_strips"],
                  buckets={"scored": data["scored_strips"], "excluded": len(data["excluded_ids"])}),
            check("claim_scope", "Could reference-assisted registration establish a blind reconstruction?",
                  question={"registration_inputs": "fragments only"},
                  evidence={"registration_inputs": "known original and fragments"}),
        ],
        "measurements": {"correct_edge_only_neighbors": data["correct_best_neighbors"],
                         "testable_neighbors": data["total_testable_neighbors"]},
    }


def antarctic_case():
    """Choose a clock on 2019 stations outside each region and test 2022 inside it."""
    data, _, runs = antarctic_clock.verify()
    sites = data["stations"]
    candidate_hours = (12, 13, 14, 15, 16)
    eligible = sorted(set(runs["2019"]["paired"]) & set(runs["2022"]["paired"]))
    regions = {}
    for code in eligible:
        sites_longitude = sites[code]["position"][1]
        region = int((antarctic_clock.wrap(sites_longitude) + 180) // 90)
        regions.setdefault(region, []).append(code)

    def error(year, code, hour):
        peak = runs[year]["values"][code]["summer"]["peak"]
        lon = sites[code]["position"][1]
        return antarctic_clock.error(15 * (hour - peak), lon)

    folds, checks = [], []
    for region, held in sorted(regions.items()):
        training = [code for code in eligible if code not in held]
        hour = min(candidate_hours, key=lambda value: (
            median(error("2019", code, value) for code in training), value
        ))
        fitted = [error("2022", code, hour) for code in held]
        fixed = [error("2022", code, 14) for code in held]
        folds.append({
            "longitude_region": region, "train_sites": len(training), "held_out_sites": len(held),
            "selected_warm_peak_hour": hour,
            "selected_hour_hits_within_30_degrees": sum(value <= 30 for value in fitted),
            "fixed_14h_hits_within_30_degrees": sum(value <= 30 for value in fixed),
            "selected_hour_errors_degrees": [round(value, 4) for value in fitted],
            "fixed_14h_errors_degrees": [round(value, 4) for value in fixed],
        })
        checks.append(check("unit_overlap", f"Are training and evaluation sites disjoint in region {region}?",
                            groups={"training_2019": training, "holdout_2022": held}))
    return {
        "id": "antarctic-clock-regional-holdout",
        "title": "Antarctic clock calibration across longitude regions",
        "sources": ["data/research/antarctic-clock.json", "data/research/antarctic-clock-plan.md"],
        "checks": checks,
        "measurements": {"candidate_hours": list(candidate_hours), "folds": folds},
        "interpretation": "Retrospective use of two already inspected years. Regions are fixed 90° longitude bins. Calibration minimizes median training error, with ties going to the earlier hour.",
    }


def superior_case():
    fit, holdout, _ = superior_tide.load()
    results = {
        pair: superior_tide.analyze(fit["pairs"][pair], holdout["pairs"][pair])
        for pair in holdout["pairs"]
    }
    checks = [
        check("null_tail", f"Does the frozen lunar wave beat every planned control for the {pair} pair?",
              observed=result["scores"]["lunar"],
              comparison=[value for name, value in result["scores"].items() if name != "lunar"],
              max_fraction=0)
        for pair, result in results.items()
    ]
    checks.append(
        check("claim_scope", "Does the tested baseline match a real-time lake-level forecast?",
              question={"observational_baseline": "available before forecast"},
              evidence={"observational_baseline": "mean of the entire observed UTC day"})
    )
    return {
        "id": "superior-lunar-holdout",
        "title": "Lake Superior lunar clock versus frozen controls",
        "sources": ["data/research/superior-tide-plan.md", "data/research/superior-tide-fit.json",
                    "data/research/superior-tide-holdout.json"],
        "checks": checks,
        "measurements": {
            pair: {"lunar_improvement_fraction": result["scores"]["lunar"],
                   "best_control": result["best_control"],
                   "best_control_improvement_fraction": result["scores"][result["best_control"]]}
            for pair, result in results.items()
        },
        "interpretation": "Control ranks are descriptive. The two gauge pairs measure the same lake in the same holdout year.",
    }


def oxygen_case(root):
    path = "docs/data/anacostia-oxygen-monitoring.json"
    data = read(root, path)
    checks = []
    for interval in data["primary"]:
        years = [row for row in data["yearly"] if row["interval"] == interval["interval"]]
        name = interval["interval"]
        checks.append(check("count_partition", f"Do the {name} events reconcile across years?",
                            total=interval["event_days"],
                            buckets={str(row["year"]): row["events"] for row in years}))
    severe = next(row for row in data["sensitivity_timing"] if row["threshold_mg_l"] == 2)
    support = "at least 20 events in at least three years"
    for row in severe["results"]:
        name = row["interval"]
        enough = row["event_days"] >= 20 and row["event_years"] >= 3
        coverage = support if enough else f'{row["event_days"]} events in {row["event_years"]} years'
        checks.append(
            check("claim_scope", f"Does the stricter 2 mg/L analysis in the {name} interval meet the original count gate?",
                  question={"minimum_support": support},
                  evidence={"minimum_support": coverage})
        )
    return {
        "id": "riverdale-oxygen-count-and-threshold",
        "title": "Riverdale oxygen surveillance sample and threshold",
        "sources": [path],
        "checks": checks,
        "measurements": {"primary": data["primary"], "stricter_threshold": severe["results"]},
        "interpretation": "A count gate qualified for 5 mg/L does not imply a comparable estimate at 2 mg/L.",
    }


def fjord_case(root):
    prefix = "data/evidence/fjord-waves/sensor-rerun"
    _, published = fjord_waves.rerun()
    available_counts = Counter()
    alarm_count = 0
    for site, reference in fjord_waves.SITES.items():
        slide = read(root, f"{prefix}/{reference}.json")
        reference_time = datetime.fromisoformat(slide["time"].replace("Z", "+00:00"))
        reference_days = [
            (reference_time + timedelta(days=row["day"], hours=4), row)
            for row in slide["days"]
        ]
        for event in read(root, f"{prefix}/quakes-{site}.json"):
            if not event["strong"]:
                continue
            origin = datetime.fromisoformat(event["time"].replace("Z", "+00:00"))
            earlier = [row for end, row in reference_days if end <= origin]
            flags = fjord_waves.crossings(event, earlier)
            relevant = [flags[minute] for minute in fjord_waves.CHECKS if minute <= 30]
            available_counts["at_least_one_comparable_checkpoint" if any(v is not None for v in relevant)
                             else "no_comparable_checkpoint"] += 1
            alarm_count += any(value is True for value in relevant)
    comparable = available_counts["at_least_one_comparable_checkpoint"]
    return {
        "id": "fjord-event-time-availability",
        "title": "Fjord sensor benchmark with later comparison days removed",
        "sources": [f"{prefix}/summary.json", "data/evidence/fjord-waves/README.md"],
        "checks": [
            check("count_partition", "Do the earlier-reference coverage buckets reconcile?",
                  total=published["strong_site_pairs"], buckets=dict(available_counts)),
            check("claim_scope", "Can all site–earthquake pairs be rescored using only earlier reference days?",
                  question={"scorable_site_event_pairs": str(published["strong_site_pairs"])},
                  evidence={"scorable_site_event_pairs": str(comparable)}),
        ],
        "measurements": {
            "original_distinct_events": published["strong_earthquakes"],
            "original_distinct_event_alarms": published["earthquakes_alarmed"],
            "earlier_reference_scorable_site_pairs": comparable,
            "earlier_reference_pair_crossings": alarm_count,
        },
        "interpretation": "A reference must finish its four-hour archive window by the earthquake origin. A score needs at least one earlier comparison. This availability diagnostic cannot remove future information that was already used to calculate archived scores.",
    }


def project_cases(root):
    return [
        *spending_cases(root), bloom_case(root), *stellar_cases(root),
        roman_case(root), document_case(root), oxygen_case(root),
        superior_case(), antarctic_case(), fjord_case(root),
    ]

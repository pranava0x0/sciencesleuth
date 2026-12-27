"""Recompute public display values from reviewed aggregate inputs, offline.

Run python3 scripts/evidence_updates.py. The published aggregates start after
satellite/profile processing and order linkage, so this is a display and
simulation rerun rather than a raw-input pipeline.
"""
import json
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "docs/data/evidence-updates.json"


def amery_summary(data):
    interval = date.fromisoformat(data["remaLow"]) - date.fromisoformat(data["lastHigh"])
    volume = data["groundAreaM2"] * data["meanLoweringM"]
    print(f"Amery: {interval.days} days; geometric deficit {volume / 1e6:.2f} million m³")
    for row in data["laser"]:
        print(f"{row['beam']}: laser {row['changeM']:.2f} m, terrain {row['remaPredictionM']:.2f} m")
    for name, distance in data["historicalPointDistanceM"].items():
        print(f"{name} point: {distance / 1000:.2f} km")
    print(f"Trusel contour: {data['contourGapM'] / 1000:.2f} km")


def stingray_summary(data):
    bound = data["controlBound"]
    misses = 0
    near_counts = {}
    for line in data["lines"]:
        earlier, later = (wing["red"] - wing["blue"] for wing in line["visitWingMeans"])
        checks = line["detectorChecks"]
        nominal = [pred for _, early, late, smooth, pred, _ in checks
                   if early == late == 0 and smooth == 45]
        misses += sum(abs(pred) >= bound for _, _, _, _, pred, _ in checks)
        for pair, early, late, smooth, predicted, observed in checks:
            if abs(predicted - observed) <= bound:
                key = (pair, early, late, smooth)
                near_counts[key] = near_counts.get(key, 0) + 1
        controls = ", ".join(f"{value:+.4f}" for value in nominal)
        print(f"{line['wavelength']:.3f} Å: {earlier:.4f} → {later:.4f}, "
              f"change {later - earlier:+.4f}; nominal controls {controls}")
    matches = sum(count == len(data["lines"]) for count in near_counts.values())
    print(f"Controls: {misses} absolute-bound misses, {matches} settings match both lines")


def delivery_summary(data):
    pairs = data["narrowCohortCounts"]["strictBalanced"]
    authorized = data["simulatedAuthorizedBilledCertified"]
    # Each comparison row met all four ledger checks by selection.
    ledger_alerts = 0
    for counted in data["simulatedIndependentCounts"]:
        print(f"{counted} simulated units: ledger {ledger_alerts}/{pairs}, "
              f"independent count {pairs * (counted < authorized)}/{pairs}")


if __name__ == "__main__":
    evidence = json.loads(DATA.read_text())
    amery_summary(evidence["amery"])
    stingray_summary(evidence["stingray"])
    delivery_summary(evidence["dc"])

"""Shared settings for the purchase-order (PASS) layer detectors."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dc_dates import order_between  # noqa: E402

START, END = '2022-01-01', '2026-01-01'


def universe(p):
    """Orders dated in the window, with an agency. The layer repeats every DYRS order with a blank
    agency, so blank-agency rows are left out. Orders with a zero total (1,911 in 2022-2025, most of them
    second versions) are left out too. The layer keeps only the latest version of each order. Its
    timestamps carry the Eastern offset twice, so the window starts and ends at 05:00 New York time on
    the published clock, which is local midnight (scripts/dc_dates.py)."""
    return f"{order_between('ORDEREDDATE', p['start'], p['end'])} AND AGENCY_ACRONYM IS NOT NULL AND POTOTAL > 0"

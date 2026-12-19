"""Shared settings for the purchase-order (PASS) layer detectors."""
from .common import between

START, END = '2022-01-01', '2026-01-01'


def universe(p):
    """Orders dated in the window, with an agency. The layer repeats every DYRS order with a blank
    agency, so blank-agency rows are left out. Orders with a zero total (1,911 in 2022-2025, most of them
    second versions) are left out too. The layer keeps only the latest version of each order, and dates
    are read in the layer's time zone (America/New_York)."""
    return f"{between('ORDEREDDATE', p['start'], p['end'])} AND AGENCY_ACRONYM IS NOT NULL AND POTOTAL > 0"

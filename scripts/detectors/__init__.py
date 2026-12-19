"""DC spending detectors. Each module checks one category from the review's list of problems."""
from . import (card_bunching, card_identical, card_merchant_categories, card_over_limit, card_splits, order_labels,
               order_revisions, repeat_findings, vendor_share, weekend_holiday)

ALL = [card_bunching, card_splits, card_over_limit, card_identical, card_merchant_categories, weekend_holiday, repeat_findings,
       order_revisions, order_labels, vendor_share]

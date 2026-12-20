"""DC spending detectors. Each module checks one category from the review's list of problems."""
from . import (card_awards, card_bunching, card_cap, card_food, card_identical, card_merchant_categories, card_over_limit,
               card_splits, order_council, order_labels, order_revisions, repeat_findings, vendor_share, weekend_holiday)

ALL = [card_bunching, card_splits, card_over_limit, card_cap, card_identical, card_merchant_categories, card_food, card_awards,
       weekend_holiday, repeat_findings, order_revisions, order_council, order_labels, vendor_share]

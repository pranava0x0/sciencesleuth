"""Dates for DC purchase-order (PASS layer) timestamps.

The layer's ORDEREDDATE carries the Eastern offset twice: read in America/New_York, as the layer's
metadata says, the hours of day peak from 12:00 to 21:00 and run four hours late in summer and five
in winter. Shifting each timestamp back by the Eastern offset once more puts the peak at 8:00 to 17:00
in both seasons and moves Saturday orders to Friday (checked on the 1,268 orders frozen for the $1
million page; scripts/test_dc_dates.py). About 5% of orders change date.

Card transaction dates are not affected: they come back as midnight UTC of the transaction day.
Standard library only."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo('America/New_York')
UTC = ZoneInfo('UTC')


def order_time(ms):
    """Corrected local time of an order timestamp (milliseconds since 1970, as the layer returns it)."""
    shown = datetime.fromtimestamp(ms / 1000, NY)
    return shown.replace(tzinfo=UTC).astimezone(NY)


def order_day(ms):
    """Corrected order date as YYYY-MM-DD."""
    return order_time(ms).date().isoformat()


def published_ms(day):
    """The timestamp the layer would publish for an order placed at local midnight on `day`."""
    y, m, d = map(int, day.split('-'))
    true = datetime(y, m, d, tzinfo=NY)
    off = int(-true.utcoffset().total_seconds() // 3600)   # 5 in winter, 4 in summer
    return int((true + timedelta(hours=off)).timestamp() * 1000)


def order_bound(day):
    """SQL timestamp literal, read by the layer in its own time zone, for local midnight on `day`."""
    y, m, d = map(int, day.split('-'))
    off = int(-datetime(y, m, d, tzinfo=NY).utcoffset().total_seconds() // 3600)
    return f"TIMESTAMP '{day} {off:02d}:00:00'"


def order_between(column, start, end):
    """Orders placed from local midnight on `start` up to local midnight on `end`."""
    return f'{column} >= {order_bound(start)} AND {column} < {order_bound(end)}'


def in_years(ms, first, last):
    """Corrected order date falls in calendar years first..last."""
    y = order_time(ms).year
    return first <= y <= last

# Antarctic temperature clock · Exploratory sensitivity

27 December 2026 · Follow-up to the [temperature clock](antarctic-clock.md)

The original [plan](antarctic-clock-plan.md) fixed the warm peak at 14:00 local mean solar time. Moving just that assumption to 13:00 shifts every estimated longitude 15° west. Holding the same station selection, date coverage and 30° tolerance fixed, summer hits fall from **11/11 to 7/11 in both 2019 and 2022**. Neumayer, Halley, Syowa and Vostok fall outside the tolerance in both years. This is a post hoc sensitivity proposed after seeing the original results. It shows dependence on the assumed hour without changing the original scores or establishing a preferred calibration.

Offline replay from the repository root, using the original pinned records.

```sh
PYTHONPATH=scripts python3 -B - <<'PY'
import antarctic_clock as c
data, _, runs = c.verify()
for year, run in runs.items():
    for hour in (14, 13):
        misses = []
        for code in run['paired']:
            peak = run['values'][code]['summer']['peak']
            site = data['stations'][code]
            if c.error(15*(hour-peak), site['position'][1]) > 30:
                misses.append(site['name'])
        print(year, hour, len(run['paired'])-len(misses), len(run['paired']), misses)
PY
```

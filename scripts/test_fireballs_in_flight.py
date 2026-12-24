"""Checks of the fireballs-in-flight page against its saved picture crops (standard library only)."""
import math
import re
import unittest

import fireballs_in_flight as f


def scene(moving, columns=30, rows=30, step=28.):
    """Flat dark frames with a few bright pixels (column, row, extra counts) in the middle one."""
    base = [100 + (7 * k) % 3 for k in range(columns * rows)]
    event = list(base)
    for i, j, extra in moving:
        event[j * columns + i] += extra
    frame = lambda counts: dict(counts=counts, columns=columns, step=step, x0=0., y0=0., flagged=[])
    return dict(before=frame(base), event=frame(event), after=frame(base))


class Method(unittest.TestCase):
    def test_spot_position_and_empty_scene(self):
        spot, = f.find_spots(scene([(10, 12, 50), (11, 12, 50)]))
        self.assertAlmostEqual(spot['x'], 10.5 * 28, delta=2)
        self.assertAlmostEqual(spot['y'], -12 * 28, delta=2)
        self.assertEqual(f.find_spots(scene([])), [])

    def test_spot_that_stays_is_ignored(self):
        still = scene([(10, 12, 50)])
        still['after'] = still['event']
        self.assertEqual(f.find_spots(still), [])

    def test_spot_on_himawari_scale(self):
        flipped = scene([(10, 12, -50)])
        self.assertEqual(f.find_spots(flipped), [])
        flipped['event']['counts_fall_with_brightness'] = True
        self.assertEqual(len(f.find_spots(flipped)), 1)

    def test_touching_spots_can_be_separated(self):
        pair = scene([(10, 12, 90), (11, 12, 30), (12, 12, 60)])
        self.assertEqual(len(f.find_spots(pair)), 1)
        self.assertEqual([round(s['x'] / 28) for s in f.find_spots(pair, separate_peaks=True)], [10, 12])

    def test_line_recovers_a_known_speed(self):
        times = [0, .3, .6, 1.]
        spots = [dict(x=5 + 100 * t, y=-200 * t, error=7.) for t in times]
        fit = f.straight_line(times, spots)
        self.assertAlmostEqual(fit['velocity'][0], 100)
        self.assertAlmostEqual(fit['velocity'][1], -200)
        self.assertAlmostEqual(fit['chi2'], 0)

    def test_geometry_round_trip(self):
        for sweep, other in (('x', 'y'), ('y', 'x')):
            target = f.position(-47.5, 172.6, 28.)
            one = f.line_of_sight(*f.scan_angles(-47.5, 172.6, 28., -137., sweep), -137., sweep)
            two = f.line_of_sight(*f.scan_angles(-47.5, 172.6, 28., 140.7, other), 140.7, other)
            point, gap = f.meeting_point(f.satellite_position(-137.), one, f.satellite_position(140.7), two)
            self.assertLess(gap, 1e-6)
            self.assertLess(math.dist(point, target), 1e-5)
            latitude, longitude, height = f.place(point)
            self.assertAlmostEqual(latitude, -47.5)
            self.assertAlmostEqual(longitude, 172.6)
            self.assertAlmostEqual(height, 28.)


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outputs = f.outputs()
        cls.found, cls.saved = f.results()

    def test_saved_files_are_current(self):
        for path, text in self.outputs.items():
            self.assertEqual(path.read_text(encoding='utf-8'), text, path.name)

    def test_every_spot_is_absent_ten_minutes_before_and_after(self):
        """Compare only the two neighboring frames, so a lasting spot would show up."""
        for key, event in f.EVENTS.items():
            zero = [1e6 * a for a in f.scan_angles(event['latitude'], event['longitude'], event['listed_height_km'], event['satellite_longitude'])]
            for band, record in self.found[key]['spots'].items():
                here = record['head'] or (record['all'] or [None])[0]
                if not here:
                    continue
                frames = self.saved[key]['bands'][band]
                for frame, other in (('before', 'after'), ('after', 'before')):
                    for spot in f.find_spots(dict(event=frames[frame], before=frames[other], after=frames[other])):
                        self.assertGreater(math.hypot(spot['x'] - zero[0] - here['x'], spot['y'] - zero[1] - here['y']), 60, (key, band, frame))

    def test_true_band_order_fits_best(self):
        for key, event in self.found.items():
            self.assertEqual(event['orders_fitting_as_well'], 1, key)
            self.assertGreater(event['second_best_chi2'], event['fit_chi2'])

    def test_text_matches_measurements(self):
        html = self.outputs[f.DOCS / 'fireballs-in-flight.html']
        speeds = [round(e['speed_across_view_km_s']) for e in self.found.values()]
        self.assertTrue(6 <= speeds[0] <= 11)
        self.assertIn(f'6 to 11 kilometers per second in 2020, about {speeds[1]} in 2021 and about {speeds[2]} in 2025', html)
        self.assertIn(f'between about 6 and {max(speeds)} km per second', (f.DOCS / 'index.html').read_text(encoding='utf-8'))
        self.assertEqual(len(self.found['2020']['bands_with_spot']), 16)
        for tag in ('details', 'table', 'figure', 'p', 'td'):
            self.assertEqual(len(re.findall(f'<{tag}[ >]', html)), html.count(f'</{tag}>'), tag)


if __name__ == '__main__':
    unittest.main()

"""Synthetic checks for the dip-position fit; needs NumPy and SciPy, no network."""
import unittest
import numpy as np
import dip_position as dp


class DipPosition(unittest.TestCase):
    def series(self, dimmer, events=12):
        """Two stars at (5.6, 4.9) and (6.0, 6.0); one of them dims by 3 percent."""
        rng = np.random.default_rng(5)
        time = np.arange(0, events * 1.0, 2 / 1440)
        y, x = np.indices((11, 11))
        stars = [dp.spot((x, y), 400, 5.6, 4.9, .7, 0), dp.spot((x, y), 150, 6, 6, .7, 0)]
        phase = abs((time - .5 + .5) % 1 - .5) * 24
        dip = np.where(phase < .5, .97, 1)[:, None, None]
        flux = sum(star * (dip if i == dimmer else 1) for i, star in enumerate(stars)) + 20
        drift = 1 + .01 * np.sin(time / 3)[:, None, None]
        return time, flux * drift + rng.normal(0, 1, flux.shape)

    def offset(self, dimmer, damage=None):
        time, flux = self.series(dimmer)
        if damage:
            damage(flux)
        differences, events = dp.event_differences(time, flux, 1, .5, 1)
        self.assertGreaterEqual(len(events), 10)
        found = dp.locate(differences, resamples=40)
        offset = np.hypot(*(found['xy'] - np.array([5.6, 4.9])))
        return dp.verdict(offset, np.hypot(*found['error']), found['peak_score'])

    def test_neighbor_dip_is_not_blamed_on_the_star(self):
        self.assertEqual(self.offset(1), 'not from this star')

    def test_dip_on_the_star_stays_on_the_star(self):
        self.assertEqual(self.offset(0), 'consistent with this star')

    def test_missing_pixel_does_not_discard_the_event(self):
        def damage(flux):
            flux[:, 0, 0] = np.nan
            flux[::50, 5, 5] = np.nan
        self.assertEqual(self.offset(1, damage), 'not from this star')

    def test_few_events_give_no_position(self):
        self.assertIsNone(dp.locate(np.ones((dp.MIN_EVENTS - 1, 11, 11))))

    def test_weak_dip_is_not_placed(self):
        self.assertEqual(dp.verdict(3.9, .1, 4), 'too weak to place')


if __name__ == '__main__':
    unittest.main()

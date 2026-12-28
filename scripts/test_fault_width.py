"""Offline regressions for the San Andreas spatial prediction test."""
import json
import math
from hashlib import sha256
import unittest
from unittest.mock import patch

import fault_width as fw


class FaultTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(fw.REPORT.read_text())
        self.parts = self.data["sections"]

    def test_pins(self):
        self.assertEqual(sha256(fw.PLAN.read_bytes()).hexdigest(), self.data["plan"])
        self.assertEqual(self.data["sha256"], fw.PIN)
        self.assertEqual(sha256(fw.REPORT.read_bytes()).hexdigest(),
                         "a578d007a8c3edcee0ed669fd72eecf834416d71e5062dbd9191161624ccac7f")
        with patch.object(fw.subprocess, "check_output", return_value=b"partial"):
            with self.assertRaises(ValueError):
                fw.retrieve()

    def test_input(self):
        header = ["Version: 1.0"] + [""]*12 + ["lon lat Ve Vn Se Sn Ren"]
        row = "240 36 -1 3 1 1 0"
        def source(last):
            return "\n".join(header + [row]*4978 + [last]).encode()
        self.assertEqual(fw.parse(source(row))[0][:2], (-120, 36))
        for bad in ("", row+" 3", row[:-1]+"1.5", row.replace("-1", "nan"), row.replace("3 1", "3 -1")):
            with self.assertRaises(ValueError):
                fw.parse(source(bad))

    def test_northeast_and_northwest_signs(self):
        line = ((1, -1), (-1, 1))
        length, pts = fw.project(line, [(0.1, 0.1, -1, 1), (1, 1, 0, 0), (2, -2, 1, 2)])
        self.assertEqual(len(pts), 1)
        x, s, v, p = pts[0]
        self.assertAlmostEqual(x, 11.1195*math.sqrt(2))
        self.assertAlmostEqual(s, length/2)
        self.assertAlmostEqual(v, math.sqrt(2))
        self.assertAlmostEqual(p, 0)

    def test_grid_floor_medians_and_fold_boundary(self):
        pts = [(-.1, 1, 3, 1), (.1, 1, 6, 1), (.3, 3, 2, 3), (4, 8, 5, 1)]
        self.assertEqual(fw.pool(pts, 4, 8), [(-.1, 0, 3, 1), (.2, 1, 4, 2), (4, 3, 5, 1)])
        self.assertEqual(len(fw.pool(pts, 0, 8)), 4)

    def test_coverage(self):
        for points in ([], [(i+1, i%4, i, 0) for i in range(30)],
                       [(i-14, int(i>14), i, 0) for i in range(30)],
                       [(i-14, 0 if i<15 else i%4, i, 0) for i in range(30)]):
            self.assertFalse(fw.compare(points, "narrow")["eligible"])

    def test_no_leakage(self):
        cells = self.parts["Carrizo"]["cells"]
        for central in (True, False):
            changed = [(x, f, v+500*(abs(x)<=10 if central else f==0), p) for x,f,v,p in cells]
            a, b = [fw.fit(c, 15, central=central)["fits"][0] for c in (cells, changed)]
            self.assertEqual(a[:2], b[:2])
            self.assertGreater(b[2], 490)

    def test_correct_slope_required(self):
        wrong = [(x, f, math.atan(x), 0) for x,f,*_ in self.parts["Creeping"]["cells"]]
        result = fw.compare(wrong, "narrow")
        self.assertTrue(result["beats_line"])
        self.assertFalse(result["falling"])
        self.assertFalse(result["passed"])

    def test_replay_and_directional_control(self):
        for k, n, f, test, winner in [("Creeping",29,[9,7,6,7],14,"narrow"),
                                      ("Carrizo",47,[13,10,14,10],25,"broad")]:
            part = self.parts[k]
            fw.check_display(part)
            self.assertEqual(part["primary"]["n"], n)
            self.assertEqual(part["primary"]["folds"], f)
            self.assertEqual(part["exploratory"]["held_inside_10km"], test)
            self.assertEqual(part["component_sd_over_two"], 0)
            for label in ("primary", "unpooled", "coarse"):
                self.assertTrue(part[label]["passed"])
            models = part["primary"]["models"]
            for i in range(4):
                self.assertEqual(min(models, key=lambda m: models[m]["fits"][i][2]), winner)
            for side in ("SW","NE"):
                self.assertGreater(part["controls"][side][winner], models[winner]["mae"])
            d = part["controls"]["perpendicular"]
            self.assertLess(d["broad"], d["narrow"])

    def test_tamper(self):
        part = self.parts["Creeping"]
        part["primary"]["models"]["broad"]["fits"][0][2] += .2
        with self.assertRaises(ValueError):
            fw.check_display(part)

    def test_page(self):
        page = (fw.ROOT / "docs/fault-width.html").read_text()
        for k, part in self.parts.items():
            for m in ("narrow","broad","linear"):
                self.assertIn("%.2f" % part["primary"]["models"][m]["mae"], page)
                if m != "linear":
                    self.assertIn("%.2f" % part["exploratory"]["fits"][m][2], page)
            self.assertIn("%.0f%%" % (100*part["primary"]["reduction"]), page)
        self.assertIn('10.5066/P9MXY6RC',page)


if __name__ == "__main__":
    unittest.main()

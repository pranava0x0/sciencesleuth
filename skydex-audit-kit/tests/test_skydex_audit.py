import json, pathlib, subprocess, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import skydex_audit as s


def names(meta, text=""):
    return [c for c, _ in s.flags_for(meta, text)]


class Flags(unittest.TestCase):
    def test_product_of_p_values(self):
        self.assertEqual(names({}, "joint = p_LAT × p_XRT × p_GBM"), ["p_product"])
        self.assertEqual(names({}, "p_LAT × p_XRT × p_GBM, combined with Fisher's method"), [])

    def test_prior_work_record(self):
        self.assertEqual(names({"claim": "A new planet"}), ["no_known_check"])
        self.assertEqual(names({"claim": "A new planet", "known_check": "SIMBAD could not be reached"}), ["lookup_failed"])
        self.assertEqual(names({"claim": "A new planet", "known_check": "SIMBAD, VSX: no match"}), [])
        for failed in ("SIMBAD: HTTP 503", "TNS not reachable", "SIMBAD offline", "not queried: VSX"):
            self.assertEqual(names({"claim": "A new planet", "known_check": failed}), ["lookup_failed"], failed)
        self.assertEqual(names({"claim": "Not a new planet"}), [])
        self.assertEqual(names({"claim": "Recovery of a known eclipse"}), [])


class Blind(unittest.TestCase):
    def test_hides_author_and_outcome(self):
        t = s.blind_text({"id": "x", "discoverer": "Jo (@jo)", "status": "withdrawn", "claim": "A star by @jo"},
                         "Body https://skydex.org/x https://github.com/jo/x\n## Corrections\nRefuted.\n## Data\nTESS")
        for w in ("Jo", "@jo", "withdrawn", "Refuted", "skydex.org", "github.com"):
            self.assertNotIn(w, t)
        self.assertIn("TESS", t)

    def test_hides_names_ids_and_paths_in_the_body(self):
        t = s.blind_text({"id": "star-7", "discoverer": "Ann Lee (@annl); with an AI tool", "claim": "c"},
                         "**Author:** Ann Lee (ORCID 0)\nSee findings/code/star-7/run.py, github.com/annl/x and 10.5281/zenodo.123.\n"
                         "Annl and Ann Lee found star-7 with TESS")
        for w in ("Ann", "annl", "star-7", "zenodo", "ORCID"):
            self.assertNotIn(w.lower(), t.lower())
        self.assertIn("TESS", t)

    def test_hides_surnames_initials_single_and_accented_names(self):
        for finder, text in (("Ann Lee (@annl)", "submitted by A. Lee"), ("Hendrik (@Gin)", "Hendrik directed the search"),
                             ("\u00c1lvaro Menj\u00f3n (@am)", "\u00c1lvaro Menj\u00f3n directed the search")):
            t = s.blind_text({"discoverer": finder, "claim": "c"}, text)
            for w in ("Lee", "Hendrik", "\u00c1lvaro", "Menj\u00f3n"):
                self.assertNotIn(w, t)
        self.assertIn("found with Claude in Gaia", s.blind_text({"discoverer": "Ann Lee with Claude", "claim": "c"}, "found with Claude in Gaia"))

    def test_says_when_text_is_cut(self):
        self.assertIn("cut here", s.blind_text({"claim": "c"}, "x" * 99, limit=50))


class Fisher(unittest.TestCase):
    def test_known_values(self):
        self.assertAlmostEqual(s.fisher_greater(4, 6, 0, 10), 0.0433, 4)
        self.assertAlmostEqual(s.fisher_greater(3, 3, 1, 7), 0.1748, 4)
        self.assertEqual(s.fisher_greater(0, 10, 0, 10), 1)


class WholeRun(unittest.TestCase):
    def cli(self, *a):
        return subprocess.run([sys.executable, str(ROOT / "skydex_audit.py"), *map(str, a)], capture_output=True, text=True)

    def test_blind_draw_tally(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d); f = d / "repo/findings"; (f / "followups/e00").mkdir(parents=True); o = d / "out"
            for i in range(45):
                (f / f"e{i:02d}.md").write_text(f"---\nid: e{i:02d}\nclaim_type: candidate\nclaim: c{i}\n---\n" + "x " * 900)
            self.assertNotEqual(self.cli("blind", "--repo", d / "repo", "--out", o, "--n", 45).returncode, 0)  # e00 was reviewed
            self.assertEqual(self.cli("blind", "--repo", d / "repo", "--out", o, "--n", 44).returncode, 0)
            key = json.loads((o / "key.json").read_text())
            self.assertNotIn("e00", key.values())
            self.assertIn("run the readers first", self.cli("draw", "--out", o).stderr)
            self.assertIn("not found", self.cli("draw", "--out", d / "typo").stderr)
            for bad in ([{"entry": "N001", "p_fail": "35"}], [{"entry": "N001", "p_fail": 3}] * 2):
                (o / "read1/scores_set01.json").write_text(json.dumps(bad))
                self.assertRegex(self.cli("draw", "--out", o).stderr, "not a number|already scored")
            for rd in ("read1", "read2"):
                self.assertEqual(sum(p.read_text().count("ENTRY N") for p in (o / rd).glob("set*.md")), 44)
                (o / rd / "scores_set01.json").write_text(json.dumps([{"entry": n, "p_fail": int(n[1:])} for n in key]))
            self.assertEqual(self.cli("draw", "--out", o).returncode, 0)
            self.assertNotEqual(self.cli("draw", "--out", o).returncode, 0)  # cannot redraw
            self.assertIn("verdicts.json not found", self.cli("tally", "--out", o).stderr)
            g = json.loads((o / "groups_SEALED.json").read_text()); ids = json.loads((o / "audit_list.json").read_text())
            self.assertEqual({e for e in g if g[e] == "riskiest"}, {key[f"N{n:03d}"] for n in range(35, 45)})
            self.assertEqual(len(set(ids.values())), 20)
            v = {a: "not supported" if g[e] == "riskiest" else "supported" for a, e in ids.items()}
            (o / "verdicts.json").write_text(json.dumps({**v, "A01": "fine"}))
            self.assertNotEqual(self.cli("tally", "--out", o).returncode, 0)  # unknown verdict
            (o / "verdicts.json").write_text(json.dumps(v))
            self.assertIn("10 of 10 against 0 of 10", self.cli("tally", "--out", o).stdout)
            (o / "verdicts.json").write_text(json.dumps({a: v[a] if g[e] == "riskiest" else "undecided" for a, e in ids.items()}))
            r = self.cli("tally", "--out", o).stdout
            self.assertIn("10 of 10 against 0 of 0", r)
            self.assertIn("no comparison", r)
            (o / "groups_SEALED.json").write_text(json.dumps({e: "random" if x == "riskiest" else "riskiest" for e, x in g.items()}))
            r = self.cli("tally", "--out", o)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("groups_SEALED.json is missing or has changed", r.stderr)


if __name__ == "__main__":
    unittest.main()

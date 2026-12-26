import io
import json
from contextlib import redirect_stdout
from unittest.mock import patch

import source_documents
import re
import unittest

from source_documents import FOLDER, ROOT, load, problems, render


class SourceDocuments(unittest.TestCase):
    def setUp(self):
        self.register = load()
        self.items = self.register["documents"]

    def test_every_document_has_a_public_link_and_directions(self):
        for item in self.items:
            self.assertTrue(item["url"].startswith("https://"), item["title"])
            self.assertTrue(item["directions"].strip(), item["title"])
            self.assertTrue(item["original_sha256"] is None or re.fullmatch(r"[0-9a-f]{64}", item["original_sha256"]))
            self.assertTrue(item.get("copy") or item.get("note"), "no copy and no reason: " + item["title"])

    def test_copies_exist_and_match(self):
        self.assertEqual(problems(self.register), [])

    def test_unpinned_or_unreviewed_copies_fail(self):
        copies = [r for r in self.items if r.get("copy")]
        self.assertEqual(len(copies), 34)
        self.assertEqual(sum(bool(r.get("transformation")) for r in copies), 8)
        copies[0].pop("copy_sha256")
        copies[1]["copy_sha256"] = "0"*64
        self.assertEqual(len(problems(self.register)), 2)

    def test_cli_reports_missing_checksum_without_rendering(self):
        item = next(r for r in self.items if r.get("copy"))
        del item["copy_sha256"]
        for args in (["tool","--check"], ["tool"]):
            out = io.StringIO()
            with patch("sys.argv",args), patch.object(source_documents,"load",return_value=self.register), \
                    patch.object(source_documents,"render",side_effect=AssertionError), redirect_stdout(out):
                self.assertEqual(source_documents.main(),1)
            self.assertEqual(out.getvalue().strip(), "missing copy checksum: "+item["copy"])

    def test_epa_downloads_and_originals_are_distinct(self):
        sources = json.loads((ROOT/"docs/data/federal-epa-lab.json").read_text())["document_sources"]
        self.assertEqual(len(sources),5)
        for source in sources:
            item, = [r for r in self.items if r.get("copy") == "docs/"+source["local"]]
            self.assertEqual(item["original_sha256"], source["sha256"])
            self.assertEqual(item["copy_sha256"], source["copy_sha256"])
            self.assertNotEqual(source["sha256"],source["copy_sha256"])
            if source["local"].endswith("-rfq.pdf"):
                self.assertRegex(item["prior_copy_sha256"], r"^[a-f0-9]{64}$")
                self.assertNotIn(item["prior_copy_sha256"],[source["sha256"],source["copy_sha256"]])

    def test_epa_redactions(self):
        try:
            import epa_rfq_redaction as pdf
        except ModuleNotFoundError:
            self.skipTest("PDF audit dependencies unavailable")
        for item in pdf.records():
            pdf.check((ROOT/item["copy"]).read_bytes())
        with pdf.fitz.open() as doc:
            doc.new_page().insert_text((50,50),"@")
            with self.assertRaisesRegex(ValueError,"contact"):
                pdf.check(doc.tobytes())
        with pdf.fitz.open() as doc:
            doc.new_page()
            doc.set_metadata({"author":"test"})
            with self.assertRaisesRegex(ValueError,"metadata"):
                pdf.check(doc.tobytes())

    def test_no_file_in_the_folder_is_unlisted(self):
        listed = {item["copy"] for item in self.items if "copy" in item}
        saved = {str(p.relative_to(ROOT)) for p in FOLDER.iterdir()} - {
            str((FOLDER / n).relative_to(ROOT)) for n in ("README.md", "register.json")}
        self.assertEqual(saved - listed, set())

    def test_every_captured_school_source_is_listed(self):
        manifest = json.loads((ROOT / "docs/data/dc-school-source-manifest.json").read_text())
        listed = {item["original_sha256"] for item in self.items}
        captured = {s["original_sha256"] for s in manifest["sources"] if "original_sha256" in s}
        self.assertEqual(captured - listed, set())

    def test_readable_list_is_current(self):
        self.assertEqual((FOLDER / "README.md").read_text(), render(self.register))

    def test_no_page_points_to_a_deleted_download(self):
        deleted = ("17461416523", "17463587218", "17467995936")
        for folder in ("docs", "scripts", "data/evidence/dc-school-reconciliation"):
            for path in (ROOT / folder).rglob("*"):
                if path.suffix in {".html", ".json", ".md", ".py"} and path.name != "test_source_documents.py":
                    text = path.read_text(errors="ignore")
                    self.assertFalse([d for d in deleted if d in text], path)


if __name__ == "__main__":
    unittest.main()

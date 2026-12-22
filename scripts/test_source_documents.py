import json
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

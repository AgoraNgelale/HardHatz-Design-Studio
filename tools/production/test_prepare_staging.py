import tempfile
import unittest
from pathlib import Path
from prepare_staging import build, PREVIEWS

class StagingTests(unittest.TestCase):
    def test_every_current_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ids = sorted(p.name for p in PREVIEWS.iterdir() if (p / "index.html").is_file())
            self.assertTrue(ids)
            for preview_id in ids:
                with self.subTest(preview_id=preview_id):
                    output = base / preview_id
                    report = build(preview_id, output)
                    self.assertEqual(report["status"], "STAGING_ONLY")
                    self.assertIn("/", report["pages"])
                    self.assertTrue((output / "index.html").is_file())
                    self.assertIn("Disallow: /", (output / "robots.txt").read_text())
                    for f in output.rglob("*.html"):
                        html = f.read_text()
                        self.assertIn("noindex,nofollow", html)
                        self.assertIn("form-action 'none'", html)
                    self.assertFalse((output / "assets" / "previews" / preview_id).exists())
    def test_invalid_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ["../backflow", "missing-client-1234"]:
                with self.assertRaises(ValueError):
                    build(bad, Path(tmp) / "out")
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build("3k-backflow-testing-llc-b25e0cd1", tmp)

if __name__ == "__main__":
    unittest.main()

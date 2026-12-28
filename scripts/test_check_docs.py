"""Run with: python3 -m unittest discover -s scripts"""

import unittest
from pathlib import Path

from check_docs import index_errors, pr_body_errors

ROOT = Path(__file__).resolve().parent.parent


class IndexTest(unittest.TestCase):
    def test_complete_index_passes(self):
        self.assertEqual(index_errors("- [A](docs/a.md) `intent` — A.", {"docs/a.md"}), [])

    def test_unindexed_page_fails(self):
        self.assertIn("docs/b.md is not listed", index_errors("", {"docs/b.md"})[0])

    def test_broken_link_fails(self):
        self.assertIn("not a page", index_errors("- [A](docs/a.md) `intent` — A.", set())[0])

    def test_missing_or_unknown_tier_fails(self):
        for entry in ("- [A](a.md) — A.", "- [A](a.md) `draft` — A."):
            with self.subTest(entry):
                self.assertIn("needs a tier", index_errors(entry, {"a.md"})[0])

    def test_duplicate_and_malformed_entries_fail(self):
        entry = "- [A](a.md) `intent` — A."
        self.assertIn("listed twice", index_errors(f"{entry}\n{entry}", {"a.md"})[0])
        self.assertIn("expected", index_errors("- a.md", set())[0])


class PullRequestBodyTest(unittest.TestCase):
    def test_filled_line_passes(self):
        for body in ("Docs: no impact, tests only", "```text\r\nDocs:          updated README.md\r\nNext: x\r\n```"):
            with self.subTest(body):
                self.assertEqual(pr_body_errors(body), [])

    def test_empty_missing_or_commented_line_fails(self):
        for body in ("", "Docs:\nDeviations: none", "Docs:   \r\nNext: x", "<!-- Docs: say something -->"):
            with self.subTest(body):
                self.assertEqual(len(pr_body_errors(body)), 1)

    def test_unfilled_template_fails(self):
        template = (ROOT / ".github/pull_request_template.md").read_text(encoding="utf-8")
        self.assertIn("\nDocs:", template)
        self.assertEqual(len(pr_body_errors(template)), 1)


if __name__ == "__main__":
    unittest.main()

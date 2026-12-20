"""Content-level regression tests for DeepSeek Papers."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_content import REQUIRED_EIGHT, load_content, validate_content  # noqa: E402


class ContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_content()

    def test_content_validates(self):
        errors = validate_content(self.data)
        self.assertEqual(errors, [], "\n".join(errors))

    def test_required_eight_papers_present(self):
        slugs = {p["slug"] for p in self.data["papers"]}
        for s in REQUIRED_EIGHT:
            self.assertIn(s, slugs)

    def test_later_research_included(self):
        slugs = {p["slug"] for p in self.data["papers"]}
        for s in ("nsa", "deepseek-v3.2", "mhc", "engram", "deepseek-v4", "deepseek-v4.1-flash"):
            self.assertIn(s, slugs)

    def test_sample_is_deepseek_v2(self):
        samples = [p for p in self.data["papers"] if p.get("status") == "sample"]
        self.assertEqual([p["slug"] for p in samples], ["deepseek-v2"])

    def test_v2_reader_has_aligned_bilingual_paragraphs(self):
        reader = self.data["reader"]
        paragraphs = [p for s in reader["sections"] for p in s["paragraphs"]]
        self.assertGreaterEqual(len(paragraphs), 15)
        ids = [p["id"] for p in paragraphs]
        self.assertEqual(len(ids), len(set(ids)))
        for p in paragraphs:
            self.assertTrue(p["en"].strip())
            self.assertTrue(p["zh"].strip())
            self.assertTrue(p["note"].strip())
            self.assertNotEqual(p["en"].strip(), p["zh"].strip())

    def test_reader_keeps_math_delimiters_balanced(self):
        for sec in self.data["reader"]["sections"]:
            for p in sec["paragraphs"]:
                self.assertEqual(p["en"].count("$") % 2, 0, p["id"])
                self.assertEqual(p["zh"].count("$") % 2, 0, p["id"])

    def test_formulae_have_derivations_and_numeric_examples(self):
        for f in self.data["formulas"]:
            self.assertGreaterEqual(len(f.get("derivation", [])), 3, f["id"])
            self.assertIn("numeric", f)
            self.assertIn("code", f)

    def test_graph_edges_have_evidence(self):
        g = self.data["graph"]
        self.assertGreaterEqual(len(g["edges"]), 10)
        for e in g["edges"]:
            self.assertTrue(e.get("evidence"), e)
            self.assertIn(e["from"], g["nodes"])
            self.assertIn(e["to"], g["nodes"])

    def test_v2_numbers_appear_in_content(self):
        text = json.dumps(self.data["reader"], ensure_ascii=False)
        for needle in ("93.3%", "42.5%", "5.76", "236B", "21B", "128K"):
            self.assertIn(needle, text)

    def test_all_glossary_terms_have_required_fields(self):
        for t in self.data["glossary"]:
            for field in ("en", "zh", "one", "analogy", "definition", "how", "math", "example"):
                self.assertTrue(str(t.get(field, "")).strip(), f"{t.get('slug')} missing {field}")


if __name__ == "__main__":
    unittest.main()

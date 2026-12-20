"""Small unit tests for the ingest parser and the KV-cache teaching calculator."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from ingest_arxiv import normalize_id, parse_atom  # noqa: E402
from lab_kv_cache import KVConfig, kv_elements, per_token_per_layer  # noqa: E402


ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>arXiv Query</title>
  <entry>
    <id>http://arxiv.org/abs/9999.12345v2</id>
    <title> A  Toy   Paper </title>
    <summary>Line one.
    Line two.</summary>
    <published>2024-01-02T03:04:05Z</published>
    <updated>2024-02-03T04:05:06Z</updated>
    <author><name>A. Author</name></author>
    <author><name>B. Author</name></author>
  </entry>
</feed>
"""


class PipelineTests(unittest.TestCase):
    def test_normalize_id_from_url_with_version(self):
        self.assertEqual(normalize_id("https://arxiv.org/abs/2405.04434v5"), "2405.04434")
        self.assertEqual(normalize_id("2401.02954"), "2401.02954")

    def test_normalize_id_rejects_garbage(self):
        with self.assertRaises(ValueError):
            normalize_id("not an arxiv paper")

    def test_parse_atom(self):
        m = parse_atom(ATOM, "9999.12345")
        self.assertEqual(m["title"], "A Toy Paper")
        self.assertEqual(m["summary"], "Line one. Line two.")
        self.assertEqual(m["published"], "2024-01-02")
        self.assertEqual(m["authors"], ["A. Author", "B. Author"])
        self.assertEqual(m["status"], "draft")
        self.assertIn("pdfUrl", m)

    def test_kv_cache_v2_numbers(self):
        cfg = KVConfig(**{"layers": 60, "heads": 128, "head_dim": 128, "groups": 8, "d_c": 512, "d_rope": 64})
        self.assertEqual(per_token_per_layer("mha", cfg), 32768)
        self.assertEqual(per_token_per_layer("gqa", cfg), 2048)
        self.assertEqual(per_token_per_layer("mqa", cfg), 256)
        self.assertEqual(per_token_per_layer("mla", cfg), 576)
        self.assertEqual(kv_elements("mla", 128 * 1024, cfg=cfg), 34560 * 128 * 1024)

    def test_mla_equals_2_25_gqa_groups(self):
        cfg = KVConfig(**{"layers": 60, "heads": 128, "head_dim": 128, "groups": 8, "d_c": 512, "d_rope": 64})
        self.assertEqual(per_token_per_layer("mla", cfg), 2 * 2.25 * cfg.head_dim)


if __name__ == "__main__":
    unittest.main()

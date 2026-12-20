"""Build and link regression tests for the static DeepSeek Papers site."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LinkCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k in ("href", "src") and v:
                self.links.append((tag, v))


class SiteBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="deepseek-papers-test-")
        cls.out = Path(cls.tmp.name) / "dist"
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "build_site.py"), "--out", str(cls.out), "--public"],
            cwd=str(ROOT), capture_output=True, text=True,
        )
        if result.returncode != 0:
            raise AssertionError("build failed:\n" + result.stdout + "\n" + result.stderr)
        cls.htmls = list(cls.out.rglob("*.html"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def test_pages_built(self):
        self.assertGreaterEqual(len(self.htmls), 70)
        for rel in ("index.html", "read/deepseek-v2.html", "papers/deepseek-v2.html",
                    "glossary.html", "glossary/mla.html", "graph.html", "paths.html",
                    "lab.html", "me.html", "formulas.html", "about.html", "404.html",
                    "assets/app.js", "assets/data.js", "assets/styles.css",
                    "assets/vendor/katex/katex.min.js"):
            self.assertTrue((self.out / rel).is_file(), rel)

    def test_public_build_omits_pdfs(self):
        self.assertFalse((self.out / "pdfs").exists())

    def test_internal_links_resolve(self):
        broken = []
        for file in self.htmls:
            parser = LinkCollector()
            parser.feed(file.read_text(encoding="utf-8"))
            for tag, href in parser.links:
                if href.startswith(("http://", "https://", "mailto:", "javascript:", "data:")):
                    continue
                if href.startswith("#"):
                    continue
                # External protocol-relative / absolute paths are not used by this site.
                clean = href.split("#")[0].split("?")[0]
                if not clean:
                    continue
                target = (file.parent / clean).resolve()
                if not target.exists():
                    broken.append((str(file.relative_to(self.out)), href))
        self.assertEqual(broken, [], broken[:20])

    def test_graph_page_draws_every_node_and_edge(self):
        graph = json.loads((ROOT / "content" / "graph.json").read_text(encoding="utf-8"))
        h = self.read("graph.html")
        self.assertEqual(h.count('class="graph-node'), len(graph["nodes"]))
        self.assertEqual(h.count('class="graph-edge '), len(graph["edges"]))
        self.assertIn('<g id="graphEdges"><g class="graph-edge', h)
        self.assertIn('<g id="graphNodes"><a class="graph-node', h)
        self.assertNotIn('<g id="graphEdges"></g>', h)
        self.assertNotIn('<g id="graphNodes"></g>', h)
        for edge in graph["edges"]:
            self.assertIn(f'data-from="{edge["from"]}" data-to="{edge["to"]}"', h)

    def test_home_lists_all_papers(self):
        h = self.read("index.html")
        self.assertEqual(h.count('class="paper-card'), 25)

    def test_reader_has_six_views_and_22_pairs(self):
        h = self.read("read/deepseek-v2.html")
        for view in ("l1", "l2", "l3", "l4", "bilingual", "quiz"):
            self.assertIn(f'id="{view}"', h)
        self.assertEqual(h.count('data-fav-toggle='), 22)
        self.assertIn("中英双语", h)
        self.assertIn("AI 阅读解读", h)
        self.assertIn("解读旁批", h)

    def test_no_unresolved_template_placeholder(self):
        for file in self.htmls:
            self.assertNotIn("{root}", file.read_text(encoding="utf-8"), file)

    def test_visible_interpretation_and_bilingual_are_distinct(self):
        h = self.read("read/deepseek-v2.html")
        self.assertIn("EN · 论文原文", h)
        self.assertIn("ZH · AI 译文", h)
        self.assertIn("AI 阅读解读 · 非论文原文", h)

    def test_selected_required_content_sections(self):
        h = self.read("read/deepseek-v2.html")
        for needle in ("5 分钟速读", "30 分钟理解", "逐节精读", "工程复现", "KV cache 估算器"):
            if needle == "KV cache 估算器":
                self.assertIn(needle, self.read("lab.html"))
            else:
                self.assertIn(needle, h)


if __name__ == "__main__":
    unittest.main()

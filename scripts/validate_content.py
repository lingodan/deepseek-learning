#!/usr/bin/env python3
"""Validate DeepSeek Papers content before building.

This is deliberately dependency-free (stdlib only) so it can run anywhere.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"

REQUIRED_EIGHT = [
    "deepseek-llm", "deepseek-coder", "deepseek-moe", "deepseek-math",
    "deepseek-v2", "deepseek-coder-v2", "deepseek-v3", "deepseek-r1",
]
REQUIRED_GLOSSARY = [
    "token", "embedding", "transformer", "attention", "self-attention",
    "multi-head-attention", "kv-cache", "moe", "mla", "mtp", "sft",
    "rlhf", "ppo", "grpo", "reward-model", "distillation", "fp8", "scaling-law",
]
REL_TYPES = {"inherits", "extends", "base", "method", "adopted", "related", "lineages", "continues"}


def load_content(content_dir: Path | None = None) -> dict:
    base = content_dir or CONTENT
    data = {
        "papers": json.loads((base / "papers.json").read_text(encoding="utf-8")),
        "categories": json.loads((base / "categories.json").read_text(encoding="utf-8")),
        "glossary": json.loads((base / "glossary.json").read_text(encoding="utf-8")),
        "formulas": json.loads((base / "formulas.json").read_text(encoding="utf-8")),
        "paths": json.loads((base / "paths.json").read_text(encoding="utf-8")),
        "graph": json.loads((base / "graph.json").read_text(encoding="utf-8")),
        "reader": json.loads((base / "deepseek-v2" / "reader.json").read_text(encoding="utf-8")),
        "quiz": json.loads((base / "deepseek-v2" / "quiz.json").read_text(encoding="utf-8")),
    }
    return data


def validate_content(data: dict) -> list[str]:
    errors: list[str] = []
    err = errors.append

    papers = data["papers"]
    cats = data["categories"]
    glossary = data["glossary"]
    formulas = data["formulas"]
    paths = data["paths"]
    graph = data["graph"]
    reader = data["reader"]
    quiz = data["quiz"]

    # --- papers ---------------------------------------------------------
    paper_slugs = [p.get("slug") for p in papers]
    if len(paper_slugs) != len(set(paper_slugs)):
        err("papers: duplicate slugs")
    pset = set(paper_slugs)
    cset = {c["slug"] for c in cats}
    for sc in REQUIRED_EIGHT:
        if sc not in pset:
            err(f"papers: missing required paper {sc}")
    for p in papers:
        slug = p.get("slug", "?")
        for field in ("slug", "short", "title", "zh", "date", "authors", "arxiv",
                      "absUrl", "pdfUrl", "cats", "difficulty", "minutes", "one",
                      "contrib", "versionNote"):
            if field not in p or p[field] in (None, "", []):
                err(f"papers/{slug}: missing field {field}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(p.get("date", ""))):
            err(f"papers/{slug}: invalid date {p.get('date')!r}")
        if not re.fullmatch(r"\d{4}\.\d{4,5}", str(p.get("arxiv", ""))):
            err(f"papers/{slug}: suspicious arXiv id {p.get('arxiv')!r}")
        for uf in ("absUrl", "pdfUrl"):
            if not str(p.get(uf, "")).startswith("https://"):
                err(f"papers/{slug}: {uf} must be https")
        if p.get("arxiv") and str(p.get("arxiv")) not in str(p.get("absUrl")):
            err(f"papers/{slug}: absUrl does not contain arxiv id")
        for c in p.get("cats", []):
            if c not in cset:
                err(f"papers/{slug}: unknown category {c}")
        if not (1 <= int(p.get("difficulty", 0)) <= 5):
            err(f"papers/{slug}: difficulty must be 1..5")
        if not (5 <= int(p.get("minutes", 0)) <= 400):
            err(f"papers/{slug}: read minutes suspicious")
        for s in p.get("prior", []) + p.get("next", []):
            if s not in pset:
                err(f"papers/{slug}: unknown related paper {s}")
        if p.get("codeUrl") and not str(p["codeUrl"]).startswith("https://github.com/"):
            err(f"papers/{slug}: codeUrl should point to github")
    if sum(1 for p in papers if p.get("status") == "sample") != 1:
        err("papers: exactly one sample should be marked complete this sprint")

    # --- glossary -------------------------------------------------------
    gslugs = [t.get("slug") for t in glossary]
    if len(gslugs) != len(set(gslugs)):
        err("glossary: duplicate slugs")
    gset = set(gslugs)
    for s in REQUIRED_GLOSSARY:
        if s not in gset:
            err(f"glossary: missing required term {s}")
    for t in glossary:
        slug = t.get("slug", "?")
        for field in ("slug", "en", "zh", "one", "analogy", "definition", "how",
                      "math", "example", "related", "papers"):
            if field not in t or t[field] in (None, ""):
                err(f"glossary/{slug}: missing field {field}")
        for s in t.get("related", []):
            if s not in gset:
                err(f"glossary/{slug}: related term missing: {s}")
        for s in t.get("papers", []):
            if s not in pset:
                err(f"glossary/{slug}: paper missing: {s}")
    for p in papers:
        for t in p.get("prereq", []):
            if t not in gset:
                err(f"papers/{p['slug']}: prereq term missing from glossary: {t}")

    # --- reader ---------------------------------------------------------
    sec_ids, para_ids = set(), set()
    for sec in reader.get("sections", []):
        sid = sec.get("id")
        if not sid:
            err("reader: section missing id")
        if sid in sec_ids:
            err(f"reader: duplicate section id {sid}")
        sec_ids.add(sid)
        if not sec.get("titleZh") or not sec.get("titleEn"):
            err(f"reader/{sid}: missing title")
        for p in sec.get("paragraphs", []):
            pid = p.get("id")
            if not pid or pid in para_ids:
                err(f"reader/{sid}: missing or duplicate paragraph id {pid}")
            para_ids.add(pid)
            for f in ("en", "zh", "note"):
                if not str(p.get(f, "")).strip():
                    err(f"reader/{pid}: missing {f}")
            # quick math-delimiter sanity: count of $ must be even
            if str(p.get("en", "")).count("$") % 2:
                err(f"reader/{pid}: odd number of $ in English text")
            if str(p.get("zh", "")).count("$") % 2:
                err(f"reader/{pid}: odd number of $ in Chinese text")
    if len(para_ids) < 15:
        err("reader: too few bilingual paragraphs for the Sprint 1 sample")
    if len(sec_ids) < 8:
        err("reader: too few reader sections")

    # --- formulas -------------------------------------------------------
    fids = set()
    for f in formulas:
        fid = f.get("id")
        if not fid or fid in fids:
            err(f"formulas: missing/duplicate id {fid}")
        fids.add(fid)
        for field in ("title", "tex", "purpose", "numeric", "code", "intuition", "caveat"):
            if not str(f.get(field, "")).strip():
                err(f"formulas/{fid}: missing {field}")
        if not f.get("symbols"):
            err(f"formulas/{fid}: no symbols")
        for s in f.get("related", []):
            if s not in gset:
                err(f"formulas/{fid}: unknown related term {s}")
        if f.get("paper") not in pset:
            err(f"formulas/{fid}: unknown paper {f.get('paper')}")
    if len(formulas) < 3:
        err("formulas: expected at least 3 formula explainers")

    # --- graph ----------------------------------------------------------
    nodes = set(graph.get("nodes", []))
    for n in nodes:
        if n not in pset:
            err(f"graph: node not in paper library: {n}")
    for e in graph.get("edges", []):
        for k in ("from", "to"):
            if e.get(k) not in nodes:
                err(f"graph: edge endpoint not in nodes: {e.get(k)}")
        if e.get("type") not in REL_TYPES:
            err(f"graph: unknown relation type: {e.get('type')}")
        if not e.get("label") or not e.get("evidence"):
            err(f"graph: edge missing label/evidence: {e}")
    if len(graph.get("edges", [])) < 10:
        err("graph: expected at least 10 evidenced edges")

    # --- paths ----------------------------------------------------------
    pids = set()
    for path in paths:
        pid = path.get("id")
        if not pid or pid in pids:
            err(f"paths: duplicate/missing id {pid}")
        pids.add(pid)
        for item in path.get("items", []):
            if item.get("paper") not in pset:
                err(f"paths/{pid}: unknown paper {item.get('paper')}")
        if not path.get("checks"):
            err(f"paths/{pid}: missing mastery checks")

    # --- quiz -----------------------------------------------------------
    if len(quiz) < 4:
        err("quiz: expected at least 4 questions")
    for q in quiz:
        if not q.get("q") or not q.get("a"):
            err("quiz: a question is missing q or a")

    return errors


def main() -> int:
    data = load_content()
    errors = validate_content(data)
    if errors:
        print("VALIDATION FAILED")
        for e in errors:
            print(" -", e)
        return 1
    print("VALIDATION OK")
    print(f"papers={len(data['papers'])} glossary={len(data['glossary'])} "
          f"formulas={len(data['formulas'])} paths={len(data['paths'])} "
          f"graph_edges={len(data['graph']['edges'])} "
          f"reader_sections={len(data['reader']['sections'])} "
          f"quiz={len(data['quiz'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

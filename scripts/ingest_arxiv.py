#!/usr/bin/env python3
"""Ingest a new arXiv paper into a *draft* metadata file.

This is the narrow, reliable first step of the Sprint 2 production pipeline:

    arXiv ID / URL
        → metadata from arXiv API
        → optional local PDF download
        → content/incoming/<id>.json draft
        → manual review + translation / interpretation (human-in-the-loop)
        → validate_content.py + build_site.py

It does NOT auto-generate translations or interpretations. The project keeps
those as reviewed content files so no unverified AI text silently enters the
library.

Example:
    python3 scripts/ingest_arxiv.py 2405.04434 --download
    python3 scripts/ingest_arxiv.py https://arxiv.org/abs/2405.04434v5
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCOMING = ROOT / "content" / "incoming"
API = "https://export.arxiv.org/api/query"


def normalize_id(text: str) -> str:
    m = re.search(r"(\d{4}\.\d{4,5})(?:v\d+)?", text.strip())
    if not m:
        raise ValueError(f"Could not find an arXiv id in: {text!r}")
    return m.group(1)


def fetch_atom(arxiv_id: str) -> str:
    url = API + "?" + urllib.parse.urlencode({"id_list": arxiv_id})
    req = urllib.request.Request(url, headers={"User-Agent": "DeepSeek-Papers-learning-project/1.0"})
    with urllib.request.urlopen(req, timeout=60) as res:
        return res.read().decode("utf-8")


def parse_atom(xml_text: str, arxiv_id: str) -> dict:
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(xml_text)
    entries = root.findall("a:entry", ns)
    if not entries:
        raise ValueError("arXiv API returned no entries")
    e = entries[0]
    get = lambda tag: (e.find("a:" + tag, ns).text if e.find("a:" + tag, ns) is not None else "")
    title = " ".join((e.find("a:title", ns).text or "").split())
    summary = " ".join((e.find("a:summary", ns).text or "").split())
    authors = [a.find("a:name", ns).text for a in e.findall("a:author", ns) if a.find("a:name", ns) is not None]
    published = get("published")[:10]
    updated = get("updated")[:10]
    return {
        "arxivId": arxiv_id,
        "title": title,
        "summary": summary,
        "authors": authors,
        "published": published,
        "updated": updated,
        "absUrl": f"https://arxiv.org/abs/{arxiv_id}",
        "pdfUrl": f"https://arxiv.org/pdf/{arxiv_id}",
        "status": "draft",
        "ingested_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "next_steps": [
            "check official code/link and license on the arXiv page",
            "choose slug/categories/difficulty",
            "translate + annotate selected paragraphs in a reviewed content file",
            "run scripts/validate_content.py and scripts/build_site.py",
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arxiv", help="arXiv id or URL")
    ap.add_argument("--download", action="store_true", help="also download the PDF into public/pdfs/")
    ap.add_argument("--out", default=str(INCOMING))
    args = ap.parse_args()
    try:
        arxiv_id = normalize_id(args.arxiv)
        xml_text = fetch_atom(arxiv_id)
        meta = parse_atom(xml_text, arxiv_id)
    except Exception as exc:  # noqa: BLE001
        print(f"Ingest failed: {exc}", file=sys.stderr)
        print("Tip: arXiv API may rate-limit; retry later, or add metadata manually.", file=sys.stderr)
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    draft = out / f"{arxiv_id}.json"
    if draft.exists():
        print(f"Draft already exists, leaving it untouched: {draft}")
    else:
        draft.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote draft: {draft}")
    print(f"{meta['published']} · {meta['title']}")
    print(f"Authors: {', '.join(meta['authors'][:6])}{' …' if len(meta['authors']) > 6 else ''}")
    if args.download:
        sys.path.insert(0, str(ROOT / "scripts"))
        from download_papers import download  # type: ignore
        dest = ROOT / "public" / "pdfs" / f"{arxiv_id}.pdf"
        info = download(meta["pdfUrl"], dest)
        print(f"PDF: {dest} ({info['status']}, {info['bytes']:,} bytes)")
    print("This is a draft only. Translation/interpretation must be reviewed before marking anything complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

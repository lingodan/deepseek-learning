#!/usr/bin/env python3
"""Download the original PDFs listed in content/papers.json into a local folder.

The public GitHub Pages build does NOT ship these PDFs. They are for your
local reading only; see docs/COPYRIGHT.md.

Examples:
    python3 scripts/download_papers.py --all
    python3 scripts/download_papers.py --slugs deepseek-v2,deepseek-v3
    python3 scripts/download_papers.py --all --force

The manifest records source URL, arXiv ID, retrieval date, byte size and SHA-256.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPERS = ROOT / "content" / "papers.json"
DEFAULT_OUT = ROOT / "public" / "pdfs"
USER_AGENT = "DeepSeek-Papers-learning-project/1.0 (local reading; respects arXiv access)"
MAX_ATTEMPTS = 3


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: Path, force: bool = False) -> dict:
    if dest.exists() and dest.stat().st_size > 10_000 and not force:
        return {"status": "cached", "bytes": dest.stat().st_size, "sha256": sha256_file(dest), "fetched_at": None}
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    last_err: Exception | None = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"})
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = resp.read()
            if len(data) < 10_000 or not data.startswith(b"%PDF"):
                raise ValueError(f"response is not a PDF ({len(data)} bytes)")
            tmp.write_bytes(data)
            tmp.replace(dest)
            return {"status": "downloaded", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "fetched_at": utc_now()}
        except Exception as exc:  # noqa: BLE001 - keep retry info
            last_err = exc
            print(f"  attempt {attempt + 1}/{MAX_ATTEMPTS} failed: {exc}", file=sys.stderr)
            time.sleep(2 + attempt * 3)
    raise RuntimeError(f"could not download {url}: {last_err}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="download every paper in content/papers.json")
    ap.add_argument("--slugs", default="", help="comma separated slugs (uses metadata to resolve)")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if not args.all and not args.slugs:
        ap.print_help()
        print("\nNothing requested: use --all or --slugs a,b", file=sys.stderr)
        return 2
    papers = json.loads(PAPERS.read_text(encoding="utf-8"))
    by_slug = {p["slug"]: p for p in papers}
    chosen = papers if args.all else [by_slug[s.strip()] for s in args.slugs.split(",") if s.strip()]
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        manifest = {"generated_by": "scripts/download_papers.py", "papers": {}}
    manifest["updated_at"] = utc_now()
    manifest["note"] = "Local reading only. Do not redistribute full PDFs/translations without permission."
    manifest.setdefault("papers", {})
    failures = []
    for p in chosen:
        slug = p["slug"]
        dest = out / f"{slug}.pdf"
        print(f"[{slug}] {p['pdfUrl']} -> {dest}")
        try:
            info = download(p["pdfUrl"], dest, force=args.force)
            manifest["papers"][slug] = {
                "title": p["title"],
                "arxiv": p["arxiv"],
                "version": p.get("versionNote", ""),
                "source": p["pdfUrl"],
                "local_filename": dest.name,
                "license_note": "arXiv non-exclusive distribution license by default — verify per paper before redistribution",
                **info,
            }
            print(f"  {info['status']}: {info['bytes']:,} bytes")
        except Exception as exc:  # noqa: BLE001
            failures.append(slug)
            print(f"  FAILED: {exc}", file=sys.stderr)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nManifest: {manifest_path}")
    print(f"Downloaded OK: {len(chosen) - len(failures)}/{len(chosen)}")
    if failures:
        print("Failed: " + ", ".join(failures), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

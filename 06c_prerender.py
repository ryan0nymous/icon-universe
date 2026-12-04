#!/usr/bin/env python3
"""
06c_prerender.py
Pre-converts all SVGs in the layout manifest to PNG using Inkscape's
batch shell mode — much faster than spawning one process per file.

Run this ONCE before 06_layout.py --render-only.
PNGs are cached in data/png_cache/ and reused across render runs.

Usage:
    python 06c_prerender.py
    python 06c_prerender.py --limit 500    # test run
    python 06c_prerender.py --workers 4    # parallel Inkscape processes
"""

import json
import subprocess
import argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

BASE_DIR     = Path(__file__).parent
LAYOUT_FILE  = BASE_DIR / "data" / "layout.json"
PNG_DIR      = BASE_DIR / "data" / "png_cache"
INKSCAPE     = r"C:\Program Files\Inkscape\bin\inkscape.exe"
PNG_SIZE     = 136  # pixels — 4x the 34pt icon size

print_lock = threading.Lock()

def convert_one(slug, svg_path, png_path, size=PNG_SIZE):
    """Convert a single SVG to PNG. Returns (slug, ok)."""
    if png_path.exists() and png_path.stat().st_size > 0:
        return (slug, True, "cached")
    try:
        result = subprocess.run([
            INKSCAPE,
            svg_path,
            f"--export-filename={png_path}",
            f"--export-width={size}",
            f"--export-height={size}",
            "--export-background-opacity=0",
        ], capture_output=True, timeout=20)
        ok = png_path.exists() and png_path.stat().st_size > 0
        return (slug, ok, "ok" if ok else "empty")
    except Exception as e:
        return (slug, False, str(e)[:60])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit',   type=int, default=0)
    parser.add_argument('--workers', type=int, default=4,
                        help="Parallel Inkscape processes (default 4)")
    parser.add_argument('--size',    type=int, default=PNG_SIZE)
    args = parser.parse_args()

    if not Path(INKSCAPE).exists():
        print(f"ERROR: Inkscape not found at {INKSCAPE}")
        return

    if not LAYOUT_FILE.exists():
        print("Run 06_layout.py --manifest-only first.")
        return

    print(f"Loading manifest: {LAYOUT_FILE}")
    with open(LAYOUT_FILE) as f:
        manifest = json.load(f)

    # Collect unique icons from manifest
    seen = set()
    tasks = []
    for page in manifest['pages']:
        for row in page:
            for icon in row:
                if icon and icon['slug'] not in seen:
                    seen.add(icon['slug'])
                    tasks.append((icon['slug'], icon['path']))

    if args.limit:
        tasks = tasks[:args.limit]

    total = len(tasks)
    print(f"Icons to convert: {total:,}")
    print(f"Workers:          {args.workers}")
    print(f"PNG size:         {args.size}px")
    print(f"Cache dir:        {PNG_DIR}")
    print()

    PNG_DIR.mkdir(parents=True, exist_ok=True)

    done = 0
    passed = 0
    failed = 0
    cached = 0

    def progress():
        pct = done / total * 100
        print(f"  {done:,}/{total:,} ({pct:.0f}%)  "
              f"ok={passed:,}  cached={cached:,}  fail={failed:,}",
              end='\r', flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(
                convert_one,
                slug,
                svg_path,
                PNG_DIR / f"{slug}.png",
                args.size
            ): slug
            for slug, svg_path in tasks
        }

        for future in as_completed(futures):
            slug, ok, reason = future.result()
            done += 1
            if ok and reason == "cached":
                cached += 1
                passed += 1
            elif ok:
                passed += 1
            else:
                failed += 1
                if failed <= 10:
                    with print_lock:
                        print(f"\n  FAIL {slug}: {reason}")
            progress()

    print()
    print()
    print("=" * 55)
    print(f"  Total:   {total:,}")
    print(f"  Passed:  {passed:,}  ({passed/total*100:.1f}%)")
    print(f"  Cached:  {cached:,}")
    print(f"  Failed:  {failed:,}")
    print()
    print(f"  PNGs in: {PNG_DIR}")
    print()
    print("  Next: python 06_layout.py --render-only")

if __name__ == '__main__':
    main()

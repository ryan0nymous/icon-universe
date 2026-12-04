#!/usr/bin/env python3
"""
06b_pretest.py
Tests every icon in icons.jsonl against svglib to find which ones
actually render. Outputs data/renderable.jsonl — only icons that pass.

Run this BEFORE 06_layout.py so the layout pool is clean.

Usage:
    python 06b_pretest.py
    python 06b_pretest.py --limit 1000   # test run
"""

import json
import sys
import io
import logging
from pathlib import Path

# Suppress svglib/reportlab noise
logging.disable(logging.CRITICAL)

BASE_DIR       = Path(__file__).parent
ICONS_FILE     = BASE_DIR / "data" / "icons.jsonl"
RENDERABLE_FILE= BASE_DIR / "data" / "renderable.jsonl"

def test_icon(svg_path):
    """Return True if svglib can produce a non-empty drawing from this SVG."""
    try:
        from svglib.svglib import svg2rlg
        drawing = svg2rlg(svg_path)
        return (
            drawing is not None and
            drawing.width is not None and
            drawing.height is not None and
            drawing.width > 0 and
            drawing.height > 0
        )
    except Exception:
        return False

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=0)
    args = parser.parse_args()

    if not ICONS_FILE.exists():
        print("Run 02_parse.py first.")
        return

    print("Loading icons...")
    icons = []
    with open(ICONS_FILE) as f:
        for line in f:
            line = line.strip()
            if line:
                icons.append(json.loads(line))

    if args.limit:
        icons = icons[:args.limit]

    total = len(icons)
    print(f"Testing {total:,} icons against svglib...\n")

    passed  = 0
    failed  = 0
    fail_collections = {}

    RENDERABLE_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(RENDERABLE_FILE, 'w') as out:
        for i, ic in enumerate(icons):
            if i % 1000 == 0 and i > 0:
                pct = passed / i * 100
                print(f"  {i:,}/{total:,} tested  |  {passed:,} pass ({pct:.0f}%)  |  {failed:,} fail",
                      flush=True)

            ok = test_icon(ic['path'])
            if ok:
                out.write(json.dumps(ic) + '\n')
                passed += 1
            else:
                failed += 1
                coll = ic.get('collection', 'unknown')
                fail_collections[coll] = fail_collections.get(coll, 0) + 1

    print()
    print("=" * 55)
    print(f"  Total tested:   {total:,}")
    print(f"  Passed:         {passed:,}  ({passed/total*100:.1f}%)")
    print(f"  Failed:         {failed:,}  ({failed/total*100:.1f}%)")
    print()
    print("  Failures by collection:")
    for coll, count in sorted(fail_collections.items(), key=lambda x: -x[1]):
        print(f"    {coll:<30} {count:>5,}")
    print()
    print(f"  Output: {RENDERABLE_FILE}")
    print()
    print("  Next: update 06_layout.py to load renderable.jsonl instead of icons.jsonl")

if __name__ == '__main__':
    main()

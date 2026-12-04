#!/usr/bin/env python3
"""
07_render_pages.py
Renders each page of the layout as a single flat composite PNG.
Each page = one PNG file. No embedded sub-images — fully composited.
Output: data/pages/page_001.png, page_002.png, etc.

Usage:
    python 07_render_pages.py                    # all pages
    python 07_render_pages.py --preview 10       # first 10 pages
    python 07_render_pages.py --start 51 --end 103  # range
    python 07_render_pages.py --dpi 300          # default 300dpi
"""

import json
import argparse
from pathlib import Path
from PIL import Image

BASE_DIR    = Path(__file__).parent
LAYOUT_FILE = BASE_DIR / "data" / "layout.json"
PNG_DIR     = BASE_DIR / "data" / "png_cache"
OUT_DIR     = BASE_DIR / "data" / "pages"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--preview', type=int, default=0)
    parser.add_argument('--start',   type=int, default=1,
                        help="Start page human-numbered")
    parser.add_argument('--end',     type=int, default=0,
                        help="End page inclusive human-numbered (0=all)")
    parser.add_argument('--dpi',     type=int, default=300)
    args = parser.parse_args()

    if not LAYOUT_FILE.exists():
        print("No layout.json. Run 06_layout.py --manifest-only first.")
        return

    with open(LAYOUT_FILE) as f:
        manifest = json.load(f)

    spec     = manifest['spec']
    isize_pt = spec['icon_size_pt']
    gap_pt   = spec['gap_pt']
    mt_pt    = spec['margin_top']
    mb_pt    = spec['margin_bot']
    mg_pt    = spec['margin_gutter']
    mo_pt    = spec['margin_outer']
    pw_pt    = spec['page_w_pt']
    ph_pt    = spec['page_h_pt']

    dpi   = args.dpi
    scale = dpi / 72.0

    pw_px = int(pw_pt  * scale)
    ph_px = int(ph_pt  * scale)
    isize = int(isize_pt * scale)
    gap   = max(1, int(gap_pt * scale))
    cell  = isize + gap
    mt    = int(mt_pt * scale)
    mb    = int(mb_pt * scale)
    mg    = int(mg_pt * scale)
    mo    = int(mo_pt * scale)

    # Opener pages: icons bottom-aligned, blank space at top
    opener_rows     = spec.get('opener_rows', 11)
    opener_h_px     = opener_rows * cell
    opener_offset   = ph_px - mt - mb - opener_h_px  # blank space height

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    pages = manifest['pages']
    start_idx = args.start - 1
    end_idx   = (args.end - 1) if args.end else len(pages) - 1
    if args.preview:
        start_idx = 0
        end_idx   = args.preview - 1

    total = end_idx - start_idx + 1
    print(f"Rendering pages {start_idx+1} to {end_idx+1} ({total} pages) at {dpi}dpi")
    print(f"Output: {OUT_DIR}")
    print()

    icon_cache = {}  # slug -> PIL Image

    def load_icon(slug):
        if slug in icon_cache:
            return icon_cache[slug]
        png = PNG_DIR / f"{slug}.png"
        if not png.exists() or png.stat().st_size == 0:
            return None
        try:
            img = Image.open(png).convert("RGBA")
            img = img.resize((isize, isize), Image.LANCZOS)
            icon_cache[slug] = img
            return img
        except Exception:
            return None

    for page_data in pages[start_idx:end_idx+1]:
        p_idx     = page_data['page_idx']
        is_right  = (p_idx % 2 == 0)
        is_opener = page_data['is_opener']
        ml        = mg if is_right else mo

        print(f"  Page {p_idx+1}/{len(pages)}...", flush=True)

        # White background
        page_img = Image.new("RGBA", (pw_px, ph_px), (255, 255, 255, 255))

        # Icon grid top position
        if is_opener:
            # Bottom-aligned — blank space at top for chapter header
            icon_top = ph_px - mb - opener_h_px
        else:
            icon_top = mt

        for icon in page_data['icons']:
            if icon is None:
                continue

            row = icon['row']
            col = icon['col']
            x   = ml + col * cell
            y   = icon_top + row * cell

            # Light gray background for white icons
            if icon.get('has_white'):
                bg = Image.new("RGBA", (isize, isize), (240, 240, 240, 255))
                page_img.paste(bg, (x, y))

            img = load_icon(icon['slug'])
            if img:
                page_img.alpha_composite(img, (x, y))

        # Save as RGB PNG (no alpha — white background)
        out_path = OUT_DIR / f"page_{p_idx+1:03d}.png"
        page_img.convert("RGB").save(out_path, "PNG", dpi=(dpi, dpi))

    print()
    print(f"Done. {total} pages saved to {OUT_DIR}")

if __name__ == '__main__':
    main()

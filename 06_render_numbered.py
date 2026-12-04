#!/usr/bin/env python3
"""
06_render_numbered.py
Renders the layout PDF with large page numbers at the bottom of each page.
Use this for navigation/review — not for final KDP submission.

Usage:
    python 06_render_numbered.py
    python 06_render_numbered.py --preview 10
"""

import json
import argparse
from pathlib import Path

BASE_DIR    = Path(__file__).parent
LAYOUT_FILE = BASE_DIR / "data" / "layout.json"
PNG_DIR     = BASE_DIR / "data" / "png_cache"
OUT_PDF     = BASE_DIR / "data" / "theone_numbered.pdf"

PAGE_W        = 6   * 72
PAGE_H        = 9   * 72
MARGIN_TOP    = 0.25 * 72
MARGIN_BOT    = 0.25 * 72
MARGIN_GUTTER = 0.375 * 72
MARGIN_OUTER  = 0.25 * 72
ICON_SIZE     = 36.375
GAP           = 2
CELL          = ICON_SIZE + GAP
COLS          = 10
ROWS          = 16

# Page number style
NUM_FONT_SIZE = 48          # very large — readable at thumbnail
NUM_COLOR     = (0, 0, 0)   # black


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--preview', type=int, default=0)
    args = parser.parse_args()

    try:
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfbase import pdfmetrics
    except ImportError:
        print("Run: pip install reportlab")
        return

    if not LAYOUT_FILE.exists():
        print("No layout.json found. Run 06_layout.py --manifest-only first.")
        return

    with open(LAYOUT_FILE) as f:
        manifest = json.load(f)

    pages = manifest['pages']
    if args.preview:
        pages = pages[:args.preview]

    out = OUT_PDF
    if args.preview:
        out = BASE_DIR / "data" / f"theone_numbered_preview_{args.preview}p.pdf"

    c = rl_canvas.Canvas(str(out), pagesize=(PAGE_W, PAGE_H))

    total = len(pages)
    for p_idx, page_data in enumerate(pages):
        book_page = p_idx + 1
        print(f"  Page {book_page}/{total}...", flush=True)

        is_right    = (p_idx % 2 == 0)
        margin_left = MARGIN_GUTTER if is_right else MARGIN_OUTER

        # White background
        c.setFillColorRGB(1, 1, 1)
        c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

        # Icons — shift up slightly to make room for page number
        num_area = NUM_FONT_SIZE + 8
        y_offset = num_area  # push grid up by number height

        for r_idx, row in enumerate(page_data):
            for col_idx, icon in enumerate(row):
                if icon is None:
                    continue

                x   = margin_left + col_idx * CELL
                y   = PAGE_H - MARGIN_TOP - (r_idx + 1) * CELL + GAP + y_offset

                slug = icon.get('slug', '')

                if icon.get('has_white'):
                    c.setFillColorRGB(0.94, 0.94, 0.94)
                    c.rect(x, y, ICON_SIZE, ICON_SIZE, fill=1, stroke=0)

                png = PNG_DIR / f"{slug}.png"
                if not png.exists() or png.stat().st_size == 0:
                    continue

                try:
                    img = ImageReader(str(png))
                    c.drawImage(img, x, y,
                                width=ICON_SIZE, height=ICON_SIZE,
                                mask='auto',
                                preserveAspectRatio=True)
                except Exception:
                    pass

        # Large page number centered at bottom
        c.setFillColorRGB(*[v/255 for v in NUM_COLOR])
        c.setFont("Helvetica-Bold", NUM_FONT_SIZE)
        c.drawCentredString(PAGE_W / 2, 10, str(book_page))

        c.showPage()

    c.save()
    print(f"\n  Saved: {out}")


if __name__ == '__main__':
    main()

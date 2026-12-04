#!/usr/bin/env python3
"""
02_parse.py
Walks all SVG files in the collections directory and extracts
objective, verifiable attributes from each file.
Outputs: data/icons.jsonl (one JSON record per icon)

Usage:
    python 02_parse.py [--collections collections] [--out data/icons.jsonl]
    python 02_parse.py --limit 500   # test run
"""

import os
import re
import sys
import json
import math
import hashlib
import argparse
from pathlib import Path
from lxml import etree

# ─── Config ───────────────────────────────────────────────────────────────────

BASE_DIR    = Path(__file__).parent
COLLECTIONS = BASE_DIR / "collections"
OUT_FILE    = BASE_DIR / "data" / "icons.jsonl"

SVG_NS = "http://www.w3.org/2000/svg"

# HSL range definitions for colour category detection
COLOUR_RANGES = {
    "red":    [(0, 15), (345, 360)],
    "orange": [(15, 45)],
    "yellow": [(45, 70)],
    "green":  [(70, 165)],
    "cyan":   [(165, 195)],
    "blue":   [(195, 255)],
    "purple": [(255, 315)],
    "pink":   [(315, 345)],
}

# ─── Colour utilities ─────────────────────────────────────────────────────────

def hex_to_rgb(h):
    h = h.lstrip('#')
    if len(h) == 3:
        h = ''.join(c*2 for c in h)
    if len(h) != 6:
        return None
    try:
        return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4))
    except ValueError:
        return None

def rgb_to_hsl(r, g, b):
    mx = max(r, g, b)
    mn = min(r, g, b)
    l  = (mx + mn) / 2
    if mx == mn:
        return (0.0, 0.0, l)
    d = mx - mn
    s = d / (2 - mx - mn) if l > 0.5 else d / (mx + mn)
    if mx == r:
        h = (g - b) / d + (6 if g < b else 0)
    elif mx == g:
        h = (b - r) / d + 2
    else:
        h = (r - g) / d + 4
    return (h * 60, s, l)

def colour_name(hex_val):
    rgb = hex_to_rgb(hex_val)
    if not rgb:
        return "unknown"
    h, s, l = rgb_to_hsl(*rgb)
    if l < 0.08:
        return "black"
    if l > 0.92:
        return "white"
    if s < 0.12:
        return "gray"
    for name, ranges in COLOUR_RANGES.items():
        for lo, hi in ranges:
            if lo <= h <= hi:
                return name
    return "other"

def extract_colours(tree):
    """Extract all unique colour values used in fill/stroke attributes."""
    colours = set()
    colour_attrs = ['fill', 'stroke', 'stop-color']

    # From attributes
    for el in tree.iter():
        if not isinstance(el.tag, str):
            continue
        for attr in colour_attrs:
            val = (el.get(attr) or '').strip().lower()
            if val and val not in ('none', 'inherit', 'currentcolor', 'transparent', ''):
                if val.startswith('#'):
                    colours.add(val)
                elif val.startswith('rgb'):
                    # normalise rgb(...) to hex
                    nums = re.findall(r'\d+', val)
                    if len(nums) == 3:
                        r, g, b = [int(x) for x in nums]
                        colours.add(f'#{r:02x}{g:02x}{b:02x}')

        # From style attribute
        style = (el.get('style') or '')
        for match in re.finditer(r'(?:fill|stroke|stop-color)\s*:\s*([^;]+)', style):
            val = match.group(1).strip().lower()
            if val.startswith('#'):
                colours.add(val)
            elif val.startswith('rgb'):
                nums = re.findall(r'\d+', val)
                if len(nums) == 3:
                    r, g, b = [int(x) for x in nums]
                    colours.add(f'#{r:02x}{g:02x}{b:02x}')

    return colours

# ─── SVG attribute extractor ──────────────────────────────────────────────────

def parse_svg(path: Path) -> dict | None:
    """Parse a single SVG file and return an attribute dict, or None on error."""
    try:
        tree = etree.parse(str(path), parser=etree.XMLParser(recover=True))
    except Exception:
        return None

    root = tree.getroot()
    if root is None:
        return None

    # Strip namespace for tag comparison
    tag = root.tag.split('}')[-1] if '}' in root.tag else root.tag
    if tag != 'svg':
        return None

    # ── Viewbox / dimensions ──────────────────────────────────────────────────
    viewbox = root.get('viewBox', '')
    vb_parts = viewbox.strip().split() if viewbox else []
    vb_w, vb_h = None, None
    if len(vb_parts) == 4:
        try:
            vb_w = float(vb_parts[2])
            vb_h = float(vb_parts[3])
        except ValueError:
            pass

    aspect = None
    aspect_label = None
    if vb_w and vb_h and vb_h > 0:
        aspect = round(vb_w / vb_h, 4)
        if abs(aspect - 1.0) < 0.02:
            aspect_label = "square"
        elif aspect > 1.02:
            aspect_label = "landscape"
        else:
            aspect_label = "portrait"

    # ── Element inventory ─────────────────────────────────────────────────────
    all_tags = [el.tag.split('}')[-1] for el in tree.iter() if isinstance(el.tag, str)]

    tag_counts = {}
    for t in all_tags:
        tag_counts[t] = tag_counts.get(t, 0) + 1

    path_count     = tag_counts.get('path', 0)
    circle_count   = tag_counts.get('circle', 0)
    ellipse_count  = tag_counts.get('ellipse', 0)
    rect_count     = tag_counts.get('rect', 0)
    polygon_count  = tag_counts.get('polygon', 0) + tag_counts.get('polyline', 0)
    line_count     = tag_counts.get('line', 0)
    text_count     = tag_counts.get('text', 0) + tag_counts.get('tspan', 0)
    use_count      = tag_counts.get('use', 0)
    symbol_count   = tag_counts.get('symbol', 0)
    mask_count     = tag_counts.get('mask', 0)
    clip_count     = tag_counts.get('clipPath', 0)
    filter_count   = tag_counts.get('filter', 0)
    image_count    = tag_counts.get('image', 0)

    has_gradient = (
        tag_counts.get('linearGradient', 0) > 0 or
        tag_counts.get('radialGradient', 0) > 0
    )
    has_linear_gradient  = tag_counts.get('linearGradient', 0) > 0
    has_radial_gradient  = tag_counts.get('radialGradient', 0) > 0
    has_text             = text_count > 0
    has_clip             = clip_count > 0
    has_mask             = mask_count > 0
    has_filter           = filter_count > 0
    has_image            = image_count > 0
    has_use              = use_count > 0
    has_symbol           = symbol_count > 0
    has_circles          = (circle_count + ellipse_count) > 0
    has_rects            = rect_count > 0
    has_polygons         = polygon_count > 0
    has_lines            = line_count > 0

    total_shape_elements = (
        path_count + circle_count + ellipse_count +
        rect_count + polygon_count + line_count
    )

    # ── Opacity / transparency ────────────────────────────────────────────────
    has_opacity = False
    for el in tree.iter():
        if not isinstance(el.tag, str):
            continue
        opacity = (el.get('opacity') or '1').strip()
        fill_opacity = (el.get('fill-opacity') or '1').strip()
        style = (el.get('style') or '')
        try:
            if float(opacity) < 1.0:
                has_opacity = True
                break
            if float(fill_opacity) < 1.0:
                has_opacity = True
                break
        except ValueError:
            pass
        if re.search(r'opacity\s*:\s*0*\.?\d+', style):
            m = re.search(r'opacity\s*:\s*([\d.]+)', style)
            if m and float(m.group(1)) < 1.0:
                has_opacity = True
                break

    # ── Colours ───────────────────────────────────────────────────────────────
    colours = extract_colours(tree)
    colour_count = len(colours)
    colour_names = list(set(colour_name(c) for c in colours))

    is_monochrome = colour_count <= 1
    is_multicolour = colour_count >= 3
    is_duotone = colour_count == 2

    # Check if uses currentColor (style-inheriting icons)
    uses_current_color = False
    for el in tree.iter():
        if not isinstance(el.tag, str):
            continue
        for attr in ['fill', 'stroke']:
            if (el.get(attr) or '').strip().lower() == 'currentcolor':
                uses_current_color = True
                break
        style = (el.get('style') or '')
        if 'currentcolor' in style.lower():
            uses_current_color = True

    # ── Stroke vs fill ────────────────────────────────────────────────────────
    has_stroke_style = False
    has_fill_style   = False
    for el in tree.iter():
        if not isinstance(el.tag, str):
            continue
        stroke = (el.get('stroke') or '').strip().lower()
        fill   = (el.get('fill')   or '').strip().lower()
        style  = (el.get('style')  or '').lower()
        if stroke and stroke not in ('none', ''):
            has_stroke_style = True
        if fill and fill not in ('none', ''):
            has_fill_style = True
        if 'stroke' in style and 'stroke:none' not in style:
            has_stroke_style = True
        if 'fill' in style and 'fill:none' not in style:
            has_fill_style = True

    # ── File size ─────────────────────────────────────────────────────────────
    file_size_bytes = path.stat().st_size

    # ── Collection / source ───────────────────────────────────────────────────
    # Infer from path — parent of collections dir
    parts = path.parts
    try:
        coll_idx = next(i for i, p in enumerate(parts) if p == 'collections')
        collection = parts[coll_idx + 1]
    except (StopIteration, IndexError):
        collection = "unknown"

    # ── Content hash (for deduplication) ─────────────────────────────────────
    try:
        content = path.read_bytes()
        content_hash = hashlib.md5(content).hexdigest()
    except Exception:
        content_hash = None

    return {
        # Identity
        "id":               content_hash,
        "filename":         path.name,
        "slug":             path.stem,
        "collection":       collection,
        "path":             str(path),
        "file_size_bytes":  file_size_bytes,

        # Dimensions
        "viewbox_w":        vb_w,
        "viewbox_h":        vb_h,
        "aspect_ratio":     aspect,
        "aspect_label":     aspect_label,     # square / landscape / portrait / null

        # Element counts
        "path_count":           path_count,
        "circle_count":         circle_count,
        "ellipse_count":        ellipse_count,
        "rect_count":           rect_count,
        "polygon_count":        polygon_count,
        "line_count":           line_count,
        "text_count":           text_count,
        "total_shape_elements": total_shape_elements,

        # Boolean structural features
        "has_gradient":         has_gradient,
        "has_linear_gradient":  has_linear_gradient,
        "has_radial_gradient":  has_radial_gradient,
        "has_text":             has_text,
        "has_clip":             has_clip,
        "has_mask":             has_mask,
        "has_filter":           has_filter,
        "has_image":            has_image,
        "has_use":              has_use,
        "has_symbol":           has_symbol,
        "has_circles":          has_circles,
        "has_rects":            has_rects,
        "has_polygons":         has_polygons,
        "has_lines":            has_lines,
        "has_opacity":          has_opacity,
        "has_stroke_style":     has_stroke_style,
        "has_fill_style":       has_fill_style,
        "uses_current_color":   uses_current_color,

        # Colour
        "colour_count":     colour_count,
        "colour_names":     colour_names,      # list of named colours present
        "is_monochrome":    is_monochrome,
        "is_duotone":       is_duotone,
        "is_multicolour":   is_multicolour,
        "has_red":          "red" in colour_names,
        "has_blue":         "blue" in colour_names,
        "has_green":        "green" in colour_names,
        "has_yellow":       "yellow" in colour_names,
        "has_orange":       "orange" in colour_names,
        "has_purple":       "purple" in colour_names,
        "has_pink":         "pink" in colour_names,
        "has_black":        "black" in colour_names,
        "has_white":        "white" in colour_names,
        "has_gray":         "gray" in colour_names,
    }

# ─── Walker ───────────────────────────────────────────────────────────────────

def find_svgs(root: Path):
    """Yield all .svg files under root, skipping hidden dirs."""
    for dirpath, dirnames, filenames in os.walk(root):
        # Skip hidden directories
        dirnames[:] = [d for d in dirnames if not d.startswith('.')]
        for fn in filenames:
            if fn.lower().endswith('.svg'):
                yield Path(dirpath) / fn

# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Parse SVG icon collections")
    parser.add_argument('--collections', type=Path, default=COLLECTIONS)
    parser.add_argument('--out',         type=Path, default=OUT_FILE)
    parser.add_argument('--limit',       type=int,  default=0,
                        help="Stop after N icons (0 = no limit, for testing)")
    args = parser.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)

    if not args.collections.exists():
        print(f"ERROR: collections directory not found: {args.collections}")
        print("Run 01_collect.sh first.")
        sys.exit(1)

    print(f"Scanning: {args.collections}")
    print(f"Output:   {args.out}")
    if args.limit:
        print(f"Limit:    {args.limit} icons (test mode)")
    print()

    seen_hashes = set()
    seen_slugs  = set()
    total       = 0
    skipped_err = 0
    skipped_dup = 0
    per_coll    = {}

    with open(args.out, 'w') as fh:
        for svg_path in find_svgs(args.collections):
            if args.limit and total >= args.limit:
                break

            record = parse_svg(svg_path)
            if record is None:
                skipped_err += 1
                continue

            # Deduplicate by content hash — disabled to allow colour variants
            # with renamed slugs (e.g. openmoji-color) through alongside originals
            # h = record.get('id')
            # if h and h in seen_hashes:
            #     skipped_dup += 1
            #     continue
            # if h:
            #     seen_hashes.add(h)

            # Deduplicate by slug (same icon name in multiple collections)
            # We keep the first occurrence — earlier collections take priority
            slug = record['slug'].lower()
            if slug in seen_slugs:
                skipped_dup += 1
                continue
            seen_slugs.add(slug)

            fh.write(json.dumps(record) + '\n')
            total += 1

            coll = record['collection']
            per_coll[coll] = per_coll.get(coll, 0) + 1

            if total % 1000 == 0:
                print(f"  {total:,} icons parsed...", flush=True)

    print()
    print("═" * 50)
    print(f"  Total parsed:     {total:,}")
    print(f"  Skipped (error):  {skipped_err:,}")
    print(f"  Skipped (dup):    {skipped_dup:,}")
    print()
    print("  Per collection:")
    for coll, count in sorted(per_coll.items(), key=lambda x: -x[1]):
        print(f"    {coll:<30} {count:>6,}")
    print()
    print(f"  Output: {args.out}")
    print(f"  Next step: python 03_analyse.py")

if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""
05_viewer.py
Generates an HTML file that renders the top candidate icons inline,
grouped by collection, with their key attributes shown.

Usage:
    python 05_viewer.py
    python 05_viewer.py --top 100
    python 05_viewer.py --collection game-icons
"""

import json
import base64
import argparse
from pathlib import Path

BASE_DIR   = Path(__file__).parent
ICONS_FILE = BASE_DIR / "data" / "icons.jsonl"
CANDS_FILE = BASE_DIR / "data" / "candidates.jsonl"
ANAL_FILE  = BASE_DIR / "data" / "analysis.json"
OUT_HTML   = BASE_DIR / "data" / "candidates_viewer.html"

def load_jsonl(path):
    records = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records

def svg_to_datauri(path_str):
    try:
        content = Path(path_str).read_bytes()
        b64 = base64.b64encode(content).decode()
        return f"data:image/svg+xml;base64,{b64}"
    except Exception:
        return None

def attr_badges(ic):
    badges = []
    if ic.get('is_multicolour'):   badges.append(('multicolour', '#e8a838'))
    if ic.get('is_duotone'):       badges.append(('duotone', '#7b6fcc'))
    if ic.get('is_monochrome'):    badges.append(('mono', '#888'))
    if ic.get('has_gradient'):     badges.append(('gradient', '#d95f5f'))
    if ic.get('has_opacity'):      badges.append(('opacity', '#5f9dd9'))
    if ic.get('has_circles'):      badges.append(('circles', '#4aaa6f'))
    if ic.get('has_rects'):        badges.append(('rects', '#4aaa6f'))
    if ic.get('has_lines'):        badges.append(('lines', '#4aaa6f'))
    if ic.get('has_polygons'):     badges.append(('polygons', '#4aaa6f'))
    if ic.get('has_stroke_style'): badges.append(('stroke', '#999'))
    colours = ic.get('colour_names', [])
    for c in ['red','blue','green','yellow','orange','purple','pink','black','white']:
        if c in colours:
            col_map = {
                'red':'#e05','blue':'#36c','green':'#4a4',
                'yellow':'#aa0','orange':'#e80','purple':'#82c',
                'pink':'#e6a','black':'#222','white':'#bbb'
            }
            badges.append((c, col_map.get(c,'#999')))
    return badges

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--top',        type=int, default=200)
    parser.add_argument('--collection', type=str, default=None,
                        help="Filter to a specific collection")
    args = parser.parse_args()

    if not ICONS_FILE.exists():
        print("Run 02_parse.py first.")
        return

    print("Loading icons...")
    all_icons = load_jsonl(ICONS_FILE)
    icon_by_slug = {ic['slug']: ic for ic in all_icons}

    if not CANDS_FILE.exists():
        print("Run 03_analyse.py first.")
        return

    candidates = load_jsonl(CANDS_FILE)

    # Also load full set sorted by rarity for broader browsing
    # Re-score from icons.jsonl using stored _rarity_score if present
    # Otherwise use all icons sorted by colour_count desc as proxy
    if not any('_rarity_score' in ic for ic in candidates):
        candidates = sorted(all_icons, key=lambda x: -(x.get('colour_count', 0)))

    if args.collection:
        candidates = [ic for ic in all_icons
                      if ic.get('collection') == args.collection]
        candidates = sorted(candidates, key=lambda x: -(x.get('colour_count', 0) * 10 +
                                                         x.get('total_shape_elements', 0)))

    candidates = candidates[:args.top]

    print(f"Rendering {len(candidates)} candidates...")

    # Group by collection
    by_coll = {}
    for ic in candidates:
        c = ic.get('collection', 'unknown')
        by_coll.setdefault(c, []).append(ic)

    # Build HTML
    cards_html = []
    loaded = 0
    failed = 0

    for coll, icons in sorted(by_coll.items()):
        cards_html.append(f'<h2 class="coll-header">{coll} <span class="coll-count">({len(icons)})</span></h2>')
        cards_html.append('<div class="grid">')
        for ic in icons:
            uri = svg_to_datauri(ic['path'])
            if not uri:
                failed += 1
                continue
            loaded += 1

            slug = ic['slug']
            rarity = ic.get('_rarity_score', '')
            rarity_str = f'rarity: {rarity}' if rarity else ''
            paths = ic.get('path_count', 0)
            shapes = ic.get('total_shape_elements', 0)
            colours = ic.get('colour_count', 0)

            badges = attr_badges(ic)
            badge_html = ' '.join(
                f'<span class="badge" style="background:{col}">{name}</span>'
                for name, col in badges[:6]
            )

            cards_html.append(f'''
<div class="card" title="{slug}">
  <div class="icon-wrap">
    <img src="{uri}" alt="{slug}" loading="lazy">
  </div>
  <div class="slug">{slug}</div>
  <div class="stats">{colours} colours · {shapes} shapes</div>
  <div class="badges">{badge_html}</div>
</div>''')
        cards_html.append('</div>')

    cards_body = '\n'.join(cards_html)

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Icon Candidates Viewer</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: system-ui, sans-serif; background: #f5f5f3; color: #222; padding: 1.5rem; }}
  h1 {{ font-size: 1.4rem; font-weight: 500; margin-bottom: 0.5rem; }}
  .meta {{ font-size: 13px; color: #666; margin-bottom: 2rem; }}
  .coll-header {{ font-size: 1rem; font-weight: 500; margin: 2rem 0 0.75rem;
                  padding-bottom: 0.4rem; border-bottom: 1px solid #ddd; }}
  .coll-count {{ font-weight: 400; color: #999; font-size: 0.85rem; }}
  .grid {{ display: flex; flex-wrap: wrap; gap: 10px; }}
  .card {{ background: white; border: 1px solid #e0e0e0; border-radius: 8px;
           padding: 10px; width: 130px; cursor: default; }}
  .card:hover {{ border-color: #aaa; }}
  .icon-wrap {{ width: 80px; height: 80px; margin: 0 auto 8px;
                display: flex; align-items: center; justify-content: center;
                background: #fafafa; border-radius: 6px; padding: 8px; }}
  .icon-wrap img {{ max-width: 100%; max-height: 100%; object-fit: contain; }}
  .slug {{ font-size: 11px; color: #444; word-break: break-all;
           text-align: center; margin-bottom: 3px; line-height: 1.3; }}
  .stats {{ font-size: 10px; color: #999; text-align: center; margin-bottom: 4px; }}
  .badges {{ display: flex; flex-wrap: wrap; gap: 3px; justify-content: center; }}
  .badge {{ font-size: 9px; color: white; padding: 1px 5px;
            border-radius: 3px; white-space: nowrap; }}
  .filter-bar {{ margin-bottom: 1.5rem; display: flex; gap: 8px; flex-wrap: wrap; }}
  .filter-btn {{ padding: 5px 12px; border: 1px solid #ccc; border-radius: 20px;
                 background: white; font-size: 12px; cursor: pointer; }}
  .filter-btn.active {{ background: #222; color: white; border-color: #222; }}
  input[type=text] {{ padding: 6px 12px; border: 1px solid #ccc; border-radius: 20px;
                      font-size: 12px; width: 200px; outline: none; }}
</style>
</head>
<body>
<h1>Icon Candidates</h1>
<p class="meta">Showing {loaded} icons · {failed} failed to load · sorted by rarity score</p>

<div class="filter-bar">
  <input type="text" id="search" placeholder="Filter by slug..." oninput="filterCards()">
</div>

{cards_body}

<script>
function filterCards() {{
  const q = document.getElementById('search').value.toLowerCase();
  document.querySelectorAll('.card').forEach(card => {{
    const slug = card.querySelector('.slug').textContent.toLowerCase();
    card.style.display = slug.includes(q) ? '' : 'none';
  }});
  document.querySelectorAll('.coll-header').forEach(h => {{
    const grid = h.nextElementSibling;
    const visible = grid ? [...grid.querySelectorAll('.card')].some(c => c.style.display !== 'none') : false;
    h.style.display = visible ? '' : 'none';
    if (grid) grid.style.display = visible ? '' : 'none';
  }});
}}
</script>
</body>
</html>'''

    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html, encoding='utf-8')
    print(f"\nDone. Loaded: {loaded}, Failed: {failed}")
    print(f"Open: {OUT_HTML}")

if __name__ == '__main__':
    main()

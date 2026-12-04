#!/usr/bin/env python3
"""
03_analyse.py
Reads data/icons.jsonl and produces:
  - Attribute distribution report (what % of icons have each attribute)
  - Clue viability scoring (which attributes make good elimination clues)
  - Answer icon candidates (icons at the rarest intersection of attributes)
  - data/analysis.json (machine-readable full report)
  - data/candidates.jsonl (top answer icon candidates)

Usage:
    python 03_analyse.py
    python 03_analyse.py --top 20          # show top 20 candidates
    python 03_analyse.py --min-icons 5000  # ignore tiny collections
"""

import json
import math
import argparse
from pathlib import Path
from collections import defaultdict, Counter

BASE_DIR   = Path(__file__).parent
ICONS_FILE = BASE_DIR / "data" / "icons.jsonl"
OUT_JSON   = BASE_DIR / "data" / "analysis.json"
OUT_CANDS  = BASE_DIR / "data" / "candidates.jsonl"

# ─── Attributes to analyse ────────────────────────────────────────────────────
# Each entry: (key, label, type)
# type: bool | int_bucket | str_list | str_single

BOOL_ATTRS = [
    ("has_gradient",        "Has any gradient"),
    ("has_linear_gradient", "Has linear gradient"),
    ("has_radial_gradient", "Has radial gradient"),
    ("has_text",            "Contains text/glyphs"),
    ("has_clip",            "Uses clipPath"),
    ("has_mask",            "Uses mask"),
    ("has_filter",          "Uses filter"),
    ("has_image",           "Contains embedded image"),
    ("has_use",             "Uses <use> element"),
    ("has_symbol",          "Defines <symbol>"),
    ("has_circles",         "Contains circles/ellipses"),
    ("has_rects",           "Contains rectangles"),
    ("has_polygons",        "Contains polygons/polylines"),
    ("has_lines",           "Contains line elements"),
    ("has_opacity",         "Uses opacity < 1"),
    ("has_stroke_style",    "Has stroke styling"),
    ("has_fill_style",      "Has fill styling"),
    ("uses_current_color",  "Uses currentColor"),
    ("is_monochrome",       "Monochrome (≤1 colour)"),
    ("is_duotone",          "Duotone (exactly 2 colours)"),
    ("is_multicolour",      "Multicolour (3+ colours)"),
    ("has_red",             "Contains red"),
    ("has_blue",            "Contains blue"),
    ("has_green",           "Contains green"),
    ("has_yellow",          "Contains yellow"),
    ("has_orange",          "Contains orange"),
    ("has_purple",          "Contains purple"),
    ("has_pink",            "Contains pink"),
    ("has_black",           "Contains black"),
    ("has_white",           "Contains white"),
    ("has_gray",            "Contains gray"),
]

STR_ATTRS = [
    ("aspect_label",    "Aspect ratio"),
    ("collection",      "Collection"),
]

# ─── Clue viability scoring ───────────────────────────────────────────────────

def clue_score(pct_true: float, total: int) -> dict:
    """
    Score how useful an attribute is as an elimination clue.
    
    Ideal clue: eliminates 20-40% of remaining pool per step.
    pct_true = fraction of icons where attribute == True
    
    Score is highest when pct_true is near 0.3 (eliminates 70%) or 0.7 (eliminates 30%)
    and lowest when near 0.0, 0.5, or 1.0.
    
    Returns: {score, verdict, eliminates_pct}
    """
    # Use pct_false if that's more useful (always state clue as NOT having the attribute)
    pct_false = 1.0 - pct_true
    # Pick whichever side gives better elimination
    elim = max(pct_true, pct_false)
    # Score: peak at elim=0.7 (eliminate 70%), falls off toward 0.5 and 1.0
    # Use a simple triangle: 0 at elim=0.5, 1 at elim=1.0, but penalise >0.95
    if elim < 0.5:
        score = 0.0
    elif elim > 0.98:
        score = 0.1  # almost useless — nearly all or none have it
    else:
        score = (elim - 0.5) / 0.5
        # Penalise extremes slightly
        if elim > 0.90:
            score *= 0.6

    if score > 0.7:
        verdict = "EXCELLENT"
    elif score > 0.5:
        verdict = "GOOD"
    elif score > 0.3:
        verdict = "FAIR"
    else:
        verdict = "WEAK"

    return {
        "score":        round(score, 3),
        "verdict":      verdict,
        "pct_true":     round(pct_true * 100, 1),
        "pct_false":    round(pct_false * 100, 1),
        "eliminates_pct": round(elim * 100, 1),
    }

# ─── Rarity scoring for answer icon candidates ────────────────────────────────

def rarity_score(record: dict, attr_stats: dict, good_attrs: list) -> float:
    """
    Score an icon as an answer candidate.
    Higher = more uniquely intersected = better answer icon.
    
    Picks attributes where this icon's value is the minority.
    """
    score = 0.0
    for key, _ in good_attrs:
        val  = record.get(key, False)
        stat = attr_stats.get(key, {})
        pct  = stat.get('pct_true', 50) / 100
        # Reward being on the rare side
        if val and pct < 0.5:
            score += (0.5 - pct)  # rarer = higher reward
        elif not val and pct > 0.5:
            score += (pct - 0.5)
    return round(score, 4)

# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input',     type=Path, default=ICONS_FILE)
    parser.add_argument('--top',       type=int,  default=10,
                        help="Number of answer candidates to show")
    parser.add_argument('--min-icons', type=int,  default=0,
                        help="Ignore collections with fewer than N icons")
    args = parser.parse_args()

    if not args.input.exists():
        print(f"ERROR: {args.input} not found. Run 02_parse.py first.")
        return

    print(f"Loading {args.input}...")
    icons = []
    with open(args.input) as f:
        for line in f:
            line = line.strip()
            if line:
                icons.append(json.loads(line))

    total = len(icons)
    print(f"Loaded {total:,} icons\n")

    if total == 0:
        print("No icons found.")
        return

    # ── Bool attribute distributions ──────────────────────────────────────────
    attr_stats = {}
    for key, label in BOOL_ATTRS:
        count_true = sum(1 for ic in icons if ic.get(key, False))
        pct        = count_true / total
        cs         = clue_score(pct, total)
        attr_stats[key] = {
            "label":        label,
            "count_true":   count_true,
            "count_false":  total - count_true,
            **cs
        }

    # ── String attribute distributions ────────────────────────────────────────
    str_stats = {}
    for key, label in STR_ATTRS:
        counter = Counter(ic.get(key) for ic in icons if ic.get(key))
        str_stats[key] = {
            "label":    label,
            "distribution": dict(counter.most_common(30))
        }

    # ── Path count buckets ────────────────────────────────────────────────────
    path_buckets = Counter()
    for ic in icons:
        pc = ic.get('path_count', 0)
        if pc == 0:
            path_buckets['0'] += 1
        elif pc == 1:
            path_buckets['1'] += 1
        elif pc <= 3:
            path_buckets['2-3'] += 1
        elif pc <= 5:
            path_buckets['4-5'] += 1
        elif pc <= 10:
            path_buckets['6-10'] += 1
        elif pc <= 20:
            path_buckets['11-20'] += 1
        else:
            path_buckets['21+'] += 1

    # ── Total shape element buckets ───────────────────────────────────────────
    shape_buckets = Counter()
    for ic in icons:
        n = ic.get('total_shape_elements', 0)
        if n <= 1:
            shape_buckets['0-1'] += 1
        elif n <= 3:
            shape_buckets['2-3'] += 1
        elif n <= 5:
            shape_buckets['4-5'] += 1
        elif n <= 10:
            shape_buckets['6-10'] += 1
        elif n <= 20:
            shape_buckets['11-20'] += 1
        else:
            shape_buckets['21+'] += 1

    # ── Good clue attributes (score >= 0.4) ───────────────────────────────────
    good_attrs = [
        (key, lbl) for key, lbl in BOOL_ATTRS
        if attr_stats[key]['score'] >= 0.4
    ]
    good_attrs.sort(key=lambda x: -attr_stats[x[0]]['score'])

    # ── Answer icon candidates ─────────────────────────────────────────────────
    for ic in icons:
        ic['_rarity_score'] = rarity_score(ic, attr_stats, good_attrs)

    candidates = sorted(icons, key=lambda x: -x['_rarity_score'])[:args.top * 5]

    # ── Print report ──────────────────────────────────────────────────────────
    W = 70
    print("═" * W)
    print("  ATTRIBUTE DISTRIBUTION REPORT")
    print("═" * W)
    print(f"  {'Attribute':<35} {'% True':>7}  {'Verdict':<10}  {'Elim%':>6}")
    print("─" * W)

    for key, label in BOOL_ATTRS:
        s = attr_stats[key]
        bar_len = int(s['pct_true'] / 2)
        bar = '█' * bar_len + '░' * (50 - bar_len)
        print(f"  {label:<35} {s['pct_true']:>6.1f}%  {s['verdict']:<10}  {s['eliminates_pct']:>5.1f}%")

    print()
    print("═" * W)
    print("  PATH COUNT DISTRIBUTION")
    print("─" * W)
    for bucket, count in sorted(path_buckets.items()):
        pct = count / total * 100
        print(f"  paths {bucket:<8} {count:>7,}  ({pct:>5.1f}%)")

    print()
    print("═" * W)
    print("  TOTAL SHAPE ELEMENTS DISTRIBUTION")
    print("─" * W)
    for bucket, count in sorted(shape_buckets.items()):
        pct = count / total * 100
        print(f"  shapes {bucket:<7} {count:>7,}  ({pct:>5.1f}%)")

    print()
    print("═" * W)
    print("  ASPECT RATIO")
    print("─" * W)
    for val, count in str_stats['aspect_label']['distribution'].items():
        pct = count / total * 100
        print(f"  {val:<20} {count:>7,}  ({pct:>5.1f}%)")

    print()
    print("═" * W)
    print("  COLLECTION BREAKDOWN")
    print("─" * W)
    for val, count in sorted(
        str_stats['collection']['distribution'].items(),
        key=lambda x: -x[1]
    ):
        pct = count / total * 100
        print(f"  {val:<30} {count:>7,}  ({pct:>5.1f}%)")

    print()
    print("═" * W)
    print(f"  TOP CLUE ATTRIBUTES (score ≥ 0.4) — best elimination dimensions")
    print("─" * W)
    for key, lbl in good_attrs:
        s = attr_stats[key]
        print(f"  [{s['score']:.2f}] {lbl}")
        print(f"         True: {s['count_true']:,} ({s['pct_true']}%)  |  "
              f"False: {s['count_false']:,} ({s['pct_false']}%)  |  "
              f"Eliminates: {s['eliminates_pct']}%")

    print()
    print("═" * W)
    print(f"  TOP {args.top} ANSWER ICON CANDIDATES (highest rarity score)")
    print("─" * W)
    for i, ic in enumerate(candidates[:args.top], 1):
        print(f"\n  #{i}  {ic['slug']}  [{ic['collection']}]")
        print(f"       rarity score: {ic['_rarity_score']}")
        print(f"       file: {Path(ic['path']).name}")
        # Show their rare attributes
        rare = []
        for key, lbl in good_attrs[:12]:
            val  = ic.get(key, False)
            stat = attr_stats[key]
            pct  = stat['pct_true']
            if val and pct < 40:
                rare.append(f"+{lbl} (only {pct}% have this)")
            elif not val and pct > 60:
                rare.append(f"-{lbl} ({100-pct:.0f}% also lack this)")
        for r in rare[:5]:
            print(f"       {r}")

    # ── Save outputs ──────────────────────────────────────────────────────────
    analysis = {
        "total_icons":   total,
        "bool_attrs":    attr_stats,
        "str_attrs":     str_stats,
        "path_buckets":  dict(path_buckets),
        "shape_buckets": dict(shape_buckets),
        "good_clue_attrs": [k for k, _ in good_attrs],
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, 'w') as f:
        json.dump(analysis, f, indent=2)

    with open(OUT_CANDS, 'w') as f:
        for ic in candidates[:args.top * 2]:
            f.write(json.dumps(ic) + '\n')

    print()
    print("═" * W)
    print(f"  Saved: {OUT_JSON}")
    print(f"  Saved: {OUT_CANDS}")
    print()
    print("  Next step: python 04_verify.py --answer <slug>")

if __name__ == '__main__':
    main()

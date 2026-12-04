#!/usr/bin/env python3
"""
04_verify.py
Given a chosen answer icon slug, verifies that:
  1. The icon exists in the dataset
  2. A viable clue chain can be constructed that eliminates all other icons
  3. The answer is the sole survivor

Usage:
    python 04_verify.py --answer <slug>
    python 04_verify.py --answer arrow-right-circle --verbose
    python 04_verify.py --list-candidates    # show top candidates again
"""

import json
import argparse
from pathlib import Path

BASE_DIR   = Path(__file__).parent
ICONS_FILE = BASE_DIR / "data" / "icons.jsonl"
ANAL_FILE  = BASE_DIR / "data" / "analysis.json"
CANDS_FILE = BASE_DIR / "data" / "candidates.jsonl"

def load_icons():
    icons = []
    with open(ICONS_FILE) as f:
        for line in f:
            line = line.strip()
            if line:
                icons.append(json.loads(line))
    return icons

def load_analysis():
    with open(ANAL_FILE) as f:
        return json.load(f)

def find_icon(icons, slug):
    slug = slug.lower().strip()
    matches = [ic for ic in icons if ic['slug'].lower() == slug]
    return matches[0] if matches else None

def build_clue_chain(answer, icons, analysis, verbose=False):
    """
    Greedily build a clue chain that:
    - Is true of the answer
    - Eliminates as many non-answer icons as possible
    - Is minimal (stops when only answer remains)
    
    Returns: list of clue dicts
    """
    good_attrs = analysis['good_clue_attrs']
    bool_attrs = {k: v for k, v in analysis['bool_attrs'].items()}

    remaining = [ic for ic in icons if ic['slug'] != answer['slug']]
    clues = []

    for key in good_attrs:
        if len(remaining) == 0:
            break

        answer_val = answer.get(key, False)
        label = bool_attrs[key]['label']

        # Count how many remaining icons this clue eliminates
        if answer_val:
            # Clue: "subject HAS this attribute" — eliminates all that don't
            eliminated = [ic for ic in remaining if not ic.get(key, False)]
            clue_text  = f"The subject has: {label}"
        else:
            # Clue: "subject does NOT have this attribute" — eliminates all that do
            eliminated = [ic for ic in remaining if ic.get(key, False)]
            clue_text  = f"The subject does NOT have: {label}"

        if len(eliminated) == 0:
            continue  # This clue doesn't help, skip

        pct_eliminated = len(eliminated) / len(remaining) * 100
        remaining = [ic for ic in remaining if ic not in eliminated]

        clue = {
            "attribute":     key,
            "label":         label,
            "answer_value":  answer_val,
            "clue_text":     clue_text,
            "eliminated":    len(eliminated),
            "remaining_after": len(remaining),
            "pct_eliminated": round(pct_eliminated, 1),
        }
        clues.append(clue)

        if verbose:
            print(f"  Clue: {clue_text}")
            print(f"        → Eliminated {len(eliminated):,} ({pct_eliminated:.1f}%)  "
                  f"Remaining: {len(remaining):,}")

    return clues, remaining

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--answer',           type=str, default=None)
    parser.add_argument('--verbose',          action='store_true')
    parser.add_argument('--list-candidates',  action='store_true')
    args = parser.parse_args()

    for f in [ICONS_FILE, ANAL_FILE]:
        if not f.exists():
            print(f"ERROR: {f} not found. Run 02_parse.py and 03_analyse.py first.")
            return

    if args.list_candidates:
        if CANDS_FILE.exists():
            print("Top answer candidates from last analysis run:\n")
            with open(CANDS_FILE) as f:
                for i, line in enumerate(f, 1):
                    ic = json.loads(line.strip())
                    print(f"  #{i:<3} {ic['slug']:<40} [{ic['collection']}]  "
                          f"rarity={ic.get('_rarity_score','?')}")
        else:
            print("No candidates file found. Run 03_analyse.py first.")
        return

    if not args.answer:
        parser.print_help()
        return

    print(f"Loading dataset...")
    icons    = load_icons()
    analysis = load_analysis()
    total    = len(icons)
    print(f"Loaded {total:,} icons\n")

    answer = find_icon(icons, args.answer)
    if not answer:
        print(f"ERROR: Icon '{args.answer}' not found in dataset.")
        print(f"       Check slug spelling — try --list-candidates")
        return

    print(f"Answer icon: {answer['slug']}")
    print(f"Collection:  {answer['collection']}")
    print(f"File:        {Path(answer['path']).name}")
    print()
    print(f"Answer icon attributes:")
    for key, _ in [(k, v) for k, v in analysis['bool_attrs'].items()]:
        val = answer.get(key, False)
        if val:
            print(f"  ✓ {analysis['bool_attrs'][key]['label']}")
    print()

    print("Building clue chain...")
    if args.verbose:
        print()
    clues, survivors = build_clue_chain(answer, icons, analysis, args.verbose)

    print()
    print("═" * 60)
    print("  CLUE CHAIN RESULT")
    print("═" * 60)
    print(f"  Clues used:      {len(clues)}")
    print(f"  Icons eliminated: {total - 1 - len(survivors):,} / {total - 1:,}")
    print(f"  Survivors:       {len(survivors)}")
    print()

    if len(survivors) == 0:
        print("  ✓ VALID: Clue chain uniquely identifies the answer icon.")
        print()
        print("  CLUE CHAIN SUMMARY:")
        print("─" * 60)
        for i, clue in enumerate(clues, 1):
            print(f"  {i:>2}. {clue['clue_text']}")
            print(f"      → -{clue['eliminated']:,} icons  "
                  f"({clue['remaining_after']:,} remaining)")
    else:
        print(f"  ✗ INCONCLUSIVE: {len(survivors)} icons survive all clues.")
        print()
        print("  Surviving icons (need more clues to eliminate):")
        for ic in survivors[:20]:
            print(f"    - {ic['slug']} [{ic['collection']}]")
        if len(survivors) > 20:
            print(f"    ... and {len(survivors) - 20} more")
        print()
        print("  Consider:")
        print("    - Adding more attribute dimensions to the clue set")
        print("    - Choosing a different answer icon with a rarer attribute profile")
        print("    - Running 03_analyse.py to find better candidates")

    print()
    print("  Run with --verbose to see each clue elimination step.")

if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""
06_layout.py
Builds a layout manifest and renders PDF for "The One" puzzle book.

Chapter structure:
  - 103 pages total, 10 chapters of 10 pages each
  - Chapter opener pages (1,11,21,...,91) have a header band at top
  - Header band occupies 5 rows worth of vertical space
  - Opener pages hold variable icons (110 base + up to 5 extra to use pool remainder)
  - Regular pages hold 160 icons (10x16)
  - Total icons: exactly 16,017 (full pool exhausted, no partial pages)

KDP spec: 6x9", minimum margins for <150 pages
  Gutter: 0.375", all others: 0.25"
"""

import json
import math
import random
import argparse
from pathlib import Path

BASE_DIR    = Path(__file__).parent
ICONS_FILE  = BASE_DIR / "data" / "icons.jsonl"
LAYOUT_FILE = BASE_DIR / "data" / "layout.json"
OUT_PDF     = BASE_DIR / "data" / "theone_interior.pdf"

# ─── Book spec ────────────────────────────────────────────────────────────────

PAGES        = 103
COLS         = 10
ROWS         = 16           # rows on regular pages
OPENER_ROWS  = 11           # rows on chapter opener pages (5 rows left blank at top)
OPENER_PARTIAL       = 6
OPENER_PARTIAL_PAGES = {20, 30, 40, 50, 60, 70}
CHAPTER_SIZE = 10
NUM_CHAPTERS = 10

CHAPTER_OPENER_PAGES = set(range(0, NUM_CHAPTERS * CHAPTER_SIZE, CHAPTER_SIZE))

# KDP dimensions
PAGE_W        = 6    * 72
PAGE_H        = 9    * 72
MARGIN_TOP    = 0.38 * 72
MARGIN_BOT    = 0.38 * 72
MARGIN_GUTTER = 0.38 * 72
MARGIN_OUTER  = 0.38 * 72

USABLE_W = PAGE_W - MARGIN_GUTTER - MARGIN_OUTER
USABLE_H = PAGE_H - MARGIN_TOP   - MARGIN_BOT

ICON_SIZE = (USABLE_H - (ROWS - 1) * 2) / ROWS     # 36.375pt
GAP       = 2
CELL      = ICON_SIZE + GAP

def page_capacity(p_idx):
    if p_idx in CHAPTER_OPENER_PAGES:
        base = OPENER_ROWS * COLS
        if p_idx in OPENER_PARTIAL_PAGES:
            return base + OPENER_PARTIAL
        return base
    return ROWS * COLS

def page_icon_rows(p_idx):
    cap = page_capacity(p_idx)
    return cap // COLS, cap % COLS

TOTAL_ICONS = sum(page_capacity(p) for p in range(PAGES))

# The answer icon and where it hides are chosen per book and passed on the
# command line (--answer, --answer-page, --answer-row, --answer-col).
ANSWER_SLUG = None
ANSWER_PAGE = 50
ANSWER_ROW  = 5
ANSWER_COL  = 5

SEEDS_FILE = BASE_DIR / "data" / "seeds.json"

# ─── Load icons ───────────────────────────────────────────────────────────────

def load_icons():
    icons = []
    with open(ICONS_FILE) as f:
        for line in f:
            line = line.strip()
            if line:
                icons.append(json.loads(line))
    return icons

# ─── Build manifest ───────────────────────────────────────────────────────────

def build_manifest(icons, answer_slug, preview_pages=0):
    icon_by_slug = {ic['slug']: ic for ic in icons}

    answer = icon_by_slug.get(answer_slug)
    if not answer:
        raise ValueError(f"Answer icon '{answer_slug}' not found.")

    EXCLUDE_COLLECTIONS = {
        "simple-icons", "devicons", "phosphor-icons", "tabler-icons",
        "bootstrap-icons", "lucide", "remixicon", "iconoir", "css-gg",
        "feather", "eva-icons", "bytesize-icons", "ikonate", "systemuicons",
        "heroicons", "unicons", "fluent-emoji", "openmoji", "material-symbols",
    }
    ALLOW_SLUGS = {
        'clock-fill', 'clock-history', 'clock', 'compass-fill', 'compass',
        'fire', 'hourglass-bottom', 'hourglass-split', 'hourglass-top',
        'hourglass', 'lightning-charge-fill', 'lightning-charge',
        'lightning-fill', 'lightning', 'rainbow', 'rocket-fill',
        'rocket-takeoff-fill', 'rocket-takeoff', 'rocket',
        'trophy-fill', 'trophy', 'cloud-lightning-fill',
        'cloud-lightning-rain-fill', 'cloud-lightning-rain',
        'cloud-lightning','umbrella-fill', 'bee', 'anchor',
        'app-indicator', 'flower1', 'flower2', 'flower3', 'leaf-fill', 'leaf',
        'piggy-bank-fill', 'piggy-bank', 'tree-fill', 'tree', 'location',
        'crown', 'duplicate', 'ghost-character', 'ghost', 'list-tree',
        'menu-hotdog', 'notifications', 'trees', 'document-duplicate',
        'identification', 'african-tree', 'app-notification', 'battery-indicator',
    }
    EXCLUDE_SLUGS = {
        'u2B1B-blacklargesquare-fx', 'u25AB-whitesmallsquare-fx',
        'purple_square_flat-flat', 'u2B1C-whitelargesquare-fx',
        'u25FB-whitemediumsquare-fx', 'white_medium-small_square_flat-flat',
        'u25FE-blackmediumsmallsquare-fx', 'orange_square_flat-flat',
        'black_medium-small_square_flat-flat', 'white_square_button_flat-flat',
        'brown_square_flat-flat', 'black_small_square_flat-flat',
        'u25AA-blacksmallsquare-fx', 'blue_square_flat-flat',
        'white_small_square_flat-flat', 'u25FC-blackmediumsquare-fx',
        'white_medium_square_flat-flat', 'green_square_flat-flat',
        'red_square_flat-flat', 'u25FD-whitemediumsmallsquare-fx',
        'black_large_square_flat-flat', 'black_medium_square_flat-flat',
        'white_large_square_flat-flat', 'yellow_square_flat-flat',
        'u1F533-whitesquarebutton-fx', 'u1F532-blacksquarebutton-fx',
        'large_blue_diamond_flat-flat', 'large_orange_diamond_flat-flat',
        'u1F170-negativesquaredlatincaptialA-fx',
        'u1F171-negativesquaredlatincaptialB-fx',
        'u1F17E-negativesquaredlatincaptialO-fx',
        'u1F17F-negativesquaredlatincapitalletterP-fx',
        'u1F18E-negativesquaredAB-fx',
        'u1F191-squaredCL-fx',
        'u1F192-squaredcool-fx',
        'u1F193-squaredfree-fx',
        'u1F194-squaredid-fx',
        'u1F195-squarednew-fx',
        'u1F196-squaredng-fx',
        'u1F197-squaredok-fx',
        'u1F198-squaredsos-fx',
        'u1F199-squaredup-fx',
        'u1F19A-squaredvs-fx',
        'u1F201-squaredkatakanakoko-fx',
        'u1F202-squaredkatakanasa-fx',
        'u274E-negativesquaredcrossmark-fx',
    }
    SKIN_TONES = {'1f3fb', '1f3fc', '1f3fd', '1f3fe', '1f3ff'}
    SKIN_TONE_WORDS = ['light skin', 'medium skin', 'dark skin', 'skin tone']

    pool = [
        ic for ic in icons
        if ic['slug'] != answer_slug
        and ic['slug'] not in EXCLUDE_SLUGS
        and (ic.get('collection') not in EXCLUDE_COLLECTIONS or ic['slug'] in ALLOW_SLUGS)
        and not (ic.get('has_white') and ic.get('is_monochrome'))
        and '.layer' not in ic['slug']
        and 'layer1' not in ic['slug']
        and 'layer2' not in ic['slug']
        and 'layer3' not in ic['slug']
        and 'wordmark' not in ic['slug']
        and not any(tone in ic['slug'] for tone in SKIN_TONES)
        and not any(w in ic['slug'] for w in SKIN_TONE_WORDS)
    ]

    pages_needed = preview_pages if preview_pages else PAGES
    total_slots  = sum(page_capacity(p) for p in range(pages_needed))

    print(f"  Pool after curation: {len(pool):,} icons")
    print(f"  Slots needed:        {total_slots:,}")
    if len(pool) < total_slots:
        print(f"  [WARN] Pool too small by {total_slots - len(pool):,} icons.")

    # Stratified sampling
    mono    = [ic for ic in pool if ic.get('is_monochrome') and not ic.get('is_multicolour')]
    multi   = [ic for ic in pool if ic.get('is_multicolour')]
    duotone = [ic for ic in pool if ic.get('is_duotone') and not ic.get('is_multicolour')]

    random.seed(42)
    random.shuffle(mono)
    random.shuffle(multi)
    random.shuffle(duotone)

    target_mono    = int(total_slots * 0.50)
    target_multi   = int(total_slots * 0.40)
    target_duotone = total_slots - target_mono - target_multi

    sample = (
        random.sample(mono,    min(target_mono,    len(mono)))    +
        random.sample(multi,   min(target_multi,   len(multi)))   +
        random.sample(duotone, min(target_duotone, len(duotone)))
    )
    random.shuffle(sample)

    print(f"  Sampled: "
          f"{sum(1 for i in sample if i.get('is_monochrome')):,} mono  "
          f"{sum(1 for i in sample if i.get('is_multicolour')):,} multi  "
          f"{sum(1 for i in sample if i.get('is_duotone') and not i.get('is_multicolour')):,} duotone")

    # Build per-page slot arrays
    # slots[p] = list of icon-or-None, length = page_capacity(p)
    slots = {}
    for p in range(pages_needed):
        slots[p] = [None] * page_capacity(p)

    def slot_idx_on_page(row, col):
        return row * COLS + col

    # Place answer
    if ANSWER_PAGE < pages_needed:
        cap = page_capacity(ANSWER_PAGE)
        idx = slot_idx_on_page(ANSWER_ROW, ANSWER_COL)
        if idx < cap:
            slots[ANSWER_PAGE][idx] = answer
        else:
            print(f"  [WARN] Answer row/col outside page capacity — adjusting to last slot")
            slots[ANSWER_PAGE][-1] = answer

    # Load seeds if present
    seeds_placed = 0
    reserved_slugs = {answer_slug}
    if SEEDS_FILE.exists():
        seeds = json.load(open(SEEDS_FILE))
        for seed in seeds:
            sp = seed['page'] - 1   # human -> 0-indexed
            sr = seed['row'] - 1    # human -> 0-indexed
            sc = seed['col'] - 1    # human -> 0-indexed
            ss = seed['slug']
            if sp >= pages_needed:
                continue
            ic = icon_by_slug.get(ss)
            if not ic:
                print(f"  [WARN] Seed slug '{ss}' not found in dataset")
                continue
            idx = slot_idx_on_page(sr, sc)
            if idx >= page_capacity(sp):
                print(f"  [WARN] Seed {ss} at page {sp+1} row {sr+1} col {sc+1} outside capacity")
                continue
            slots[sp][idx] = ic
            reserved_slugs.add(ss)
            seeds_placed += 1
        print(f"  Seeds placed: {seeds_placed}")

    # ─── Page/chapter exclusion rules ────────────────────────────────────────
    # Icons with these terms are forbidden from the listed pages
    # Format: {search_term: set_of_forbidden_page_0idx}
    PAGE_EXCLUSIONS = {}

    def _slug_matches(slug, term):
        return term in slug.lower()

    def _forbidden_pages_for(slug):
        forbidden = set()
        for term, pages_set in PAGE_EXCLUSIONS.items():
            if _slug_matches(slug, term):
                forbidden |= pages_set
        return forbidden

    # Build chapter page sets for exclusions
    ch_pages = {}
    for p in range(pages_needed):
        ch = p // CHAPTER_SIZE + 1
        if ch not in ch_pages:
            ch_pages[ch] = set()
        ch_pages[ch].add(p)

    # Coffin: only allowed in chapters 3,5,7,8,10
    coffin_allowed = ch_pages.get(3,set()) | ch_pages.get(5,set()) | ch_pages.get(7,set()) | ch_pages.get(8,set()) | ch_pages.get(10,set())
    coffin_forbidden = set(range(pages_needed)) - coffin_allowed
    for term in ['coffin','26b0']:
        PAGE_EXCLUSIONS[term] = coffin_forbidden

    # Butterfly: only allowed in chapters 3,6,7,8,9,10 (forbidden in 1,2,4,5)
    butterfly_allowed = ch_pages.get(3,set()) | ch_pages.get(6,set()) | ch_pages.get(7,set()) | ch_pages.get(8,set()) | ch_pages.get(9,set()) | ch_pages.get(10,set())
    butterfly_forbidden = set(range(pages_needed)) - butterfly_allowed
    for term in ['butterfly','1f98b']:
        PAGE_EXCLUSIONS[term] = butterfly_forbidden

    # Compass: forbidden within 12 pages of p67 (0-idx 66), p69 (68), p95 (94)
    compass_forbidden = set()
    for anchor_page in [66, 68, 94]:
        for p in range(max(0, anchor_page-12), min(pages_needed, anchor_page+13)):
            compass_forbidden.add(p)
    for term in ['compass','1f9ed']:
        PAGE_EXCLUSIONS[term] = compass_forbidden

    # Anchor: forbidden within 18 pages of p67
    # NOTE: anchor emoji slugs use Unicode codepoint '2693', not the word 'anchor'
    anchor_forbidden = set(range(max(0,66-18), min(pages_needed,66+19)))
    for term in ['anchor', '2693']:
        PAGE_EXCLUSIONS[term] = anchor_forbidden

    # Kite: only allowed on p67,p69,p95 (0-idx 66,68,94)
    kite_allowed = {66, 68, 94}
    kite_forbidden = set(range(pages_needed)) - kite_allowed
    for term in ['kite','1fa81']:
        PAGE_EXCLUSIONS[term] = kite_forbidden

    # Hourglass: forbidden on p67,p69,p95
    for term in ['hourglass','23f3']:
        PAGE_EXCLUSIONS[term] = {66, 68, 94}

    # Ghost: forbidden on p67,p69,p96
    for term in ['ghost','1f47b']:
        PAGE_EXCLUSIONS[term] = {66, 68, 95}

    # Billiards: forbidden on p67,p95,p96
    for term in ['billiard','1f3b1']:
        PAGE_EXCLUSIONS[term] = {66, 94, 95}

    # Skull: forbidden on p67
    PAGE_EXCLUSIONS['skull'] = {66}

    # Tornado: forbidden on p67, p69, p95 (key survivor pages)
    for term in ['tornado','1f32a']:
        PAGE_EXCLUSIONS[term] = {66, 68, 94}

    # Rainbow: must appear on p67,p69,p95 — handled by seeds, just prevent removal
    # No exclusion needed here

    def _icon_allowed_on_page(ic, page_0idx):
        slug = ic['slug']
        for term, forbidden in PAGE_EXCLUSIONS.items():
            if page_0idx in forbidden and term in slug.lower():
                return False
        return True

    # Fill remaining slots — original random sequential fill
    pool_iter = iter(ic for ic in sample if ic['slug'] not in reserved_slugs)
    for p in range(pages_needed):
        for i in range(len(slots[p])):
            if slots[p][i] is None:
                try:
                    slots[p][i] = next(pool_iter)
                except StopIteration:
                    slots[p][i] = None

    # Fill any remaining gaps from unused pool — exclusion aware
    used = {ic['slug'] for p in range(pages_needed) for ic in slots[p] if ic}
    unused = [ic for ic in pool if ic['slug'] not in used]
    random.shuffle(unused)
    gaps = 0
    for p in range(pages_needed):
        for i in range(len(slots[p])):
            if slots[p][i] is None:
                for ic in unused:
                    if ic['slug'] in used:
                        continue
                    if _icon_allowed_on_page(ic, p):
                        slots[p][i] = ic
                        used.add(ic['slug'])
                        gaps += 1
                        break
    if gaps:
        print(f"  Filled {gaps} gaps from unused pool")

    # Post-fill swap pass — fix any exclusion violations
    # Find violations, swap with a random icon from a page where it IS allowed
    print("  Running exclusion swap pass...")
    swaps = 0
    for p in range(pages_needed):
        for i in range(len(slots[p])):
            ic = slots[p][i]
            if ic is None:
                continue
            if _icon_allowed_on_page(ic, p):
                continue
            # This icon shouldn't be here — find a page where it can go
            # and swap with an icon from that page that can come here
            slug = ic['slug']
            swap_done = False
            # Try random pages until we find a valid swap partner
            candidate_pages = list(range(pages_needed))
            random.shuffle(candidate_pages)
            for p2 in candidate_pages:
                if p2 == p:
                    continue
                if not _icon_allowed_on_page(ic, p2):
                    continue
                # Find a slot on p2 whose icon is allowed on p
                candidate_slots = list(range(len(slots[p2])))
                random.shuffle(candidate_slots)
                for i2 in candidate_slots:
                    ic2 = slots[p2][i2]
                    if ic2 is None:
                        continue
                    if not _icon_allowed_on_page(ic2, p):
                        continue
                    # Valid swap
                    slots[p][i] = ic2
                    slots[p2][i2] = ic
                    swaps += 1
                    swap_done = True
                    break
                if swap_done:
                    break
    print(f"  Swap pass complete: {swaps} swap(s) made.")

    # Validate key constraints
    print("  Validating exclusions...")
    ok = True
    for term, forbidden in PAGE_EXCLUSIONS.items():
        for p in forbidden:
            if p >= pages_needed: continue
            for ic in slots[p]:
                if ic and term in ic['slug'].lower():
                    print(f"  [WARN] '{ic['slug']}' (term '{term}') found on forbidden page {p+1}")
                    ok = False
    if ok:
        print("  All exclusions satisfied.")

    # Build manifest
    manifest = {
        "spec": {
            "pages":            pages_needed,
            "cols":             COLS,
            "rows":             ROWS,
            "opener_rows":      OPENER_ROWS,
            "chapter_size":     CHAPTER_SIZE,
            "icon_size_pt":     round(ICON_SIZE, 3),
            "gap_pt":           GAP,
            "page_w_pt":        PAGE_W,
            "page_h_pt":        PAGE_H,
            "margin_top":       MARGIN_TOP,
            "margin_bot":       MARGIN_BOT,
            "margin_gutter":    MARGIN_GUTTER,
            "margin_outer":     MARGIN_OUTER,
        },
        "answer": {
            "slug":       answer_slug,
            "page":       ANSWER_PAGE,
            "row":        ANSWER_ROW,
            "col":        ANSWER_COL,
            "page_human": ANSWER_PAGE + 1,
        },
        "pages": []
    }

    for p in range(pages_needed):
        is_opener = p in CHAPTER_OPENER_PAGES
        chapter   = p // CHAPTER_SIZE + 1
        cap       = page_capacity(p)
        full_rows, remainder = page_icon_rows(p)

        page_data = {
            "page_idx":    p,
            "page_human":  p + 1,
            "chapter":     chapter,
            "is_opener":   is_opener,
            "capacity":    cap,
            "full_rows":   full_rows,
            "remainder":   remainder,
            "icons":       []
        }

        for i, ic in enumerate(slots[p]):
            if ic:
                if is_opener and p in OPENER_PARTIAL_PAGES:
                    if i < OPENER_PARTIAL:
                        row = 0
                        col = i + (COLS - OPENER_PARTIAL)  # right-aligned, cols 4-9
                    else:
                        adjusted = i - OPENER_PARTIAL
                        row = adjusted // COLS + 1
                        col = adjusted % COLS
                else:
                    row = i // COLS
                    col = i %  COLS
                page_data["icons"].append({
                    "slug":      ic['slug'],
                    "path":      ic['path'],
                    "has_white": ic.get('has_white', False),
                    "is_answer": ic['slug'] == answer_slug,
                    "row":       row,
                    "col":       col,
                })
            else:
                page_data["icons"].append(None)

        manifest["pages"].append(page_data)

    placed = sum(1 for p in manifest['pages'] for ic in p['icons'] if ic)
    print(f"  Total icons placed: {placed:,}")

    return manifest

# ─── PDF renderer ─────────────────────────────────────────────────────────────

INKSCAPE = r"C:\Program Files\Inkscape\bin\inkscape.exe"
PNG_SIZE  = 148     # slightly larger for the bigger icon size
PNG_DIR   = BASE_DIR / "data" / "png_cache"

def render_pdf(manifest, out_path, preview_pages=0, show_page_numbers=False):
    try:
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.utils import ImageReader
    except ImportError as e:
        print(f"Missing: {e}. Run: pip install reportlab")
        return

    if not PNG_DIR.exists() or not any(PNG_DIR.iterdir()):
        print("ERROR: No PNG cache. Run 06c_prerender.py first.")
        return

    spec  = manifest['spec']
    pw    = spec['page_w_pt']
    ph    = spec['page_h_pt']
    mt    = spec['margin_top']
    mb    = spec['margin_bot']
    mg    = spec['margin_gutter']
    mo    = spec['margin_outer']
    isize = spec['icon_size_pt']
    gap   = spec['gap_pt']
    cell  = isize + gap
    # Blank space at top of opener pages = 5 rows
    opener_offset = 5 * cell

    pages = manifest['pages']
    if preview_pages:
        pages = pages[:preview_pages]

    c = rl_canvas.Canvas(str(out_path), pagesize=(pw, ph))

    total = len(pages)
    for page_data in pages:
        p_idx    = page_data['page_idx']
        is_right = (p_idx % 2 == 0)
        ml       = mg if is_right else mo
        is_opener= page_data['is_opener']

        print(f"  Rendering page {p_idx+1}/{total}...", flush=True)

        # White background
        c.setFillColorRGB(1, 1, 1)
        c.rect(0, 0, pw, ph, fill=1, stroke=0)

        # On opener pages, align grid to bottom so blank space is at top
        # Regular pages: grid starts from top margin
        # Opener pages: grid anchored to bottom margin, blank space at top for header
        if is_opener:
            opener_rows = page_data.get('full_rows', 11) + (1 if page_data.get('remainder', 0) > 0 else 0)
            icon_top_y = mb + opener_rows * cell
        else:
            icon_top_y = ph - mt

        # Place icons
        for icon in page_data['icons']:
            if icon is None:
                continue

            row = icon['row']
            col = icon['col']
            x   = ml + col * cell
            y   = icon_top_y - (row + 1) * cell + gap

            if icon.get('has_white'):
                c.setFillColorRGB(0.94, 0.94, 0.94)
                c.rect(x, y, isize, isize, fill=1, stroke=0)

            png = PNG_DIR / f"{icon['slug']}.png"
            if not png.exists() or png.stat().st_size == 0:
                continue

            try:
                img = ImageReader(str(png))
                c.drawImage(img, x, y,
                            width=isize, height=isize,
                            mask='auto', preserveAspectRatio=True)
            except Exception:
                pass

        # Optional large page number for review
        if show_page_numbers:
            c.setFillColorRGB(0, 0, 0)
            c.setFont("Helvetica-Bold", 52)
            c.drawCentredString(pw / 2, 6, str(p_idx + 1))

        c.showPage()

    c.save()
    print(f"\n  PDF saved: {out_path}")

# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    global ANSWER_PAGE, ANSWER_ROW, ANSWER_COL
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest-only',   action='store_true')
    parser.add_argument('--render-only',     action='store_true')
    parser.add_argument('--preview',         type=int, default=0)
    parser.add_argument('--answer',          type=str, default=ANSWER_SLUG,
                        help="Slug of the answer icon (required unless --render-only)")
    parser.add_argument('--answer-page',     type=int, default=ANSWER_PAGE, help="0-based page index")
    parser.add_argument('--answer-row',      type=int, default=ANSWER_ROW)
    parser.add_argument('--answer-col',      type=int, default=ANSWER_COL)
    parser.add_argument('--seed',            type=int, default=42)
    parser.add_argument('--numbered',        action='store_true',
                        help="Add large page numbers to rendered PDF")
    args = parser.parse_args()
    if not args.render_only and not args.answer:
        parser.error("--answer <icon slug> is required (pick one with 03_analyse.py / 04_verify.py)")

    ANSWER_PAGE, ANSWER_ROW, ANSWER_COL = args.answer_page, args.answer_row, args.answer_col

    random.seed(args.seed)

    if not args.render_only:
        print("Loading icons...")
        icons = load_icons()
        print(f"Loaded {len(icons):,} icons\n")

        print("Building layout manifest...")
        manifest = build_manifest(icons, args.answer, args.preview)

        print(f"  Answer: {manifest['answer']['slug']} "
              f"-> page {manifest['answer']['page_human']}, "
              f"row {manifest['answer']['row']}, "
              f"col {manifest['answer']['col']}")

        LAYOUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LAYOUT_FILE, 'w') as f:
            json.dump(manifest, f)
        print(f"\n  Manifest saved: {LAYOUT_FILE}")
        print(f"  Pages: {len(manifest['pages'])}")

    else:
        print(f"Loading manifest: {LAYOUT_FILE}")
        with open(LAYOUT_FILE) as f:
            manifest = json.load(f)

    if not args.manifest_only:
        out = OUT_PDF
        if args.numbered:
            out = BASE_DIR / "data" / "theone_numbered.pdf"
        if args.preview:
            suffix = "_numbered" if args.numbered else ""
            out = BASE_DIR / "data" / f"theone_preview{suffix}_{args.preview}p.pdf"
        print(f"\nRendering PDF -> {out}")
        render_pdf(manifest, out, args.preview, show_page_numbers=args.numbered)

if __name__ == '__main__':
    main()

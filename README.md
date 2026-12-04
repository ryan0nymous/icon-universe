# Icon Universe

Tools to browse, search and curate a corpus of more than 100,000 SVG icons from 25+ open-source
icon libraries, and a Python pipeline that turns them into "find the one icon" puzzle books.

The pipeline parses every SVG and extracts about 35 objective attributes (stroke vs fill, path and
shape counts, symmetry, colour use, aspect ratio and so on). It then scores which attributes make
good elimination clues and **verifies that a chain of clues leaves exactly one icon standing**, so
every puzzle has a single provable answer.

![Searching every collection at once](screenshots/search-all.png)

![Browsing a collection](screenshots/browse-game-icons.png)

## What's here

| Path | What it does |
|---|---|
| `icon-viewer/` | Local web app (Vite front end + small Express API) to browse every collection, search across all of them, multi-select icons and curate them into named projects |
| `01_collect.sh` | Clones the icon libraries listed below into `collections/` |
| `02_parse.py` | Walks every SVG, de-duplicates by content hash and slug, and extracts ~35 attributes per icon into `data/icons.jsonl` |
| `03_analyse.py` | Attribute distribution report, clue viability scoring and answer candidates |
| `04_verify.py` | Confirms that a chosen answer icon is the sole survivor of a full clue chain |
| `05_viewer.py` | Writes an HTML page showing the top candidates with their key attributes |
| `06b_pretest.py` | Drops icons that don't render cleanly (svglib) |
| `06c_prerender.py` | Batch-converts the chosen icons to PNG with Inkscape, with caching |
| `06_layout.py` | Lays out the book (fixed grid per page, chapter openers) and renders the interior PDF |
| `06_render_numbered.py`, `07_render_pages.py` | Review PDF with large page numbers; flat per-page PNGs |

The icon libraries themselves, and everything the pipeline generates (`collections/`, `data/`), are
not in this repo. `01_collect.sh` downloads the libraries from their own repositories.

## How to run it

You need Git, Python 3.10+ and Node.js 18+. Inkscape is only needed for the PDF rendering steps.

```bash
# 1. Download the icon libraries (several GB; --shallow skips git history)
bash 01_collect.sh --shallow --resume

# 2. Browse them
cd icon-viewer
npm install
npm run dev            # opens the viewer at http://localhost:8844 (API on port 8845)
```

The viewer reads icons from `collections/` and keeps curation data in `v2_data/`, both next to the
scripts. Set `COLLECTIONS_ROOT` or `V2_DATA_DIR` to use other folders.

```bash
# 3. Build the attribute dataset and find a provable answer
pip install lxml svglib reportlab pillow
python 02_parse.py --limit 1000     # quick test run; drop --limit for everything
python 03_analyse.py --top 20
python 04_verify.py --answer <icon-slug> --verbose

# 4. Lay out a book around that answer
python 06b_pretest.py
python 06_layout.py --answer <icon-slug> --manifest-only
python 06c_prerender.py
python 06_layout.py --answer <icon-slug> --render-only
```

`06c_prerender.py` and `06_layout.py` expect Inkscape at `C:\Program Files\Inkscape\bin\inkscape.exe`;
change `INKSCAPE` at the top of each script if yours is elsewhere.

## Icon sources and licences

None of these icons are stored in this repo. They're downloaded by `01_collect.sh` (or added by
hand, where noted) and keep their own licences. If you publish anything made with them, follow each
library's terms; the CC BY sets need visible attribution.

| Library | Source | Licence |
|---|---|---|
| Tabler Icons | [tabler/tabler-icons](https://github.com/tabler/tabler-icons) | MIT |
| Phosphor Icons | [phosphor-icons/core](https://github.com/phosphor-icons/core) | MIT |
| Lucide | [lucide-icons/lucide](https://github.com/lucide-icons/lucide) | ISC |
| Bootstrap Icons | [twbs/icons](https://github.com/twbs/icons) | MIT |
| Heroicons | [tailwindlabs/heroicons](https://github.com/tailwindlabs/heroicons) | MIT |
| Remix Icon | [Remix-Design/RemixIcon](https://github.com/Remix-Design/RemixIcon) | Remix Icon License v1.0 (earlier releases Apache 2.0) |
| Feather | [feathericons/feather](https://github.com/feathericons/feather) | MIT |
| css.gg | [astrit/css.gg](https://github.com/astrit/css.gg) | CSS.GG license (MIT before v2.1.2) |
| Iconoir | [iconoir-icons/iconoir](https://github.com/iconoir-icons/iconoir) | MIT |
| Material Symbols | [marella/material-symbols](https://github.com/marella/material-symbols) | Apache 2.0 |
| flag-icons | [lipis/flag-icons](https://github.com/lipis/flag-icons) | MIT |
| Simple Icons | [simple-icons/simple-icons](https://github.com/simple-icons/simple-icons) | CC0 1.0 (the logos are trademarks of their owners) |
| Devicon | [devicons/devicon](https://github.com/devicons/devicon) | MIT (the logos are trademarks of their owners) |
| **game-icons.net** | [game-icons/icons](https://github.com/game-icons/icons) | **CC BY 3.0** (some CC0): credit the artists listed in its `license.txt` |
| Weather Icons | [erikflowers/weather-icons](https://github.com/erikflowers/weather-icons) | SIL OFL 1.1 (icons), MIT (code) |
| Eva Icons | [akveo/eva-icons](https://github.com/akveo/eva-icons) | MIT |
| Unicons | [Iconscout/unicons](https://github.com/Iconscout/unicons) | IconScout Simple License |
| Bytesize Icons | [danklammer/bytesize-icons](https://github.com/danklammer/bytesize-icons) | MIT |
| Ikonate | [mikolajdobrucki/ikonate](https://github.com/mikolajdobrucki/ikonate) | MIT |
| System UIcons | [CoreyGinnivan/system-uicons](https://github.com/CoreyGinnivan/system-uicons) | Unlicense (public domain) |
| Twemoji | [twitter/twemoji](https://github.com/twitter/twemoji) | CC BY 4.0 (graphics), MIT (code) |
| Noto Emoji | [googlefonts/noto-emoji](https://github.com/googlefonts/noto-emoji) | SIL OFL 1.1 (font), Apache 2.0 (tools and images) |
| OpenMoji | [hfg-gmuend/openmoji](https://github.com/hfg-gmuend/openmoji) | CC BY-SA 4.0 |
| Blobmoji (added by hand) | [C1710/blobmoji](https://github.com/C1710/blobmoji) | Apache 2.0 |
| Fluent Emoji (added by hand) | [microsoft/fluentui-emoji](https://github.com/microsoft/fluentui-emoji) | MIT |
| FxEmoji (added by hand) | [mozilla/fxemoji](https://github.com/mozilla/fxemoji) | Apache 2.0 |
| EmojiOne 2 (added by hand) | [joypixels/emojione](https://github.com/joypixels/emojione) (legacy free release) | CC BY 4.0 |

The screenshots above show icons from game-icons.net (CC BY 3.0, by Lorc, Delapouite and
contributors) and several of the libraries listed.

## Licence

My code: © RJ (ryan0nymous). All rights reserved. It's shared here to read and try; no licence to
reuse it is granted. Each icon library keeps its own licence, listed above.

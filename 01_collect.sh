#!/usr/bin/env bash
# 01_collect.sh
# Clones major MIT/Apache/CC0 licensed SVG icon libraries.
# Usage: bash 01_collect.sh [--shallow] [--resume]
#
# --shallow : faster clone, less history (recommended for large repos)
# --resume  : skip repos that already exist locally

set -euo pipefail

COLLECTIONS_DIR="$(cd "$(dirname "$0")" && pwd)/collections"
mkdir -p "$COLLECTIONS_DIR"

SHALLOW=0
RESUME=0
for arg in "$@"; do
  case $arg in
    --shallow) SHALLOW=1 ;;
    --resume)  RESUME=1  ;;
  esac
done

clone() {
  local name="$1"
  local url="$2"
  local dest="$COLLECTIONS_DIR/$name"

  if [[ -d "$dest" ]]; then
    if [[ $RESUME -eq 1 ]]; then
      echo "[SKIP] $name already exists"
      return 0
    else
      echo "[UPDATE] $name — pulling latest"
      git -C "$dest" pull --quiet
      return 0
    fi
  fi

  echo "[CLONE] $name"
  if [[ $SHALLOW -eq 1 ]]; then
    git clone --depth=1 --quiet "$url" "$dest"
  else
    git clone --quiet "$url" "$dest"
  fi
  echo "[OK]    $name"
}

clone_sparse() {
  local name="$1"
  local url="$2"
  local subdir="$3"
  local dest="$COLLECTIONS_DIR/$name"

  if [[ -d "$dest" ]]; then
    echo "[SKIP] $name already exists"
    return 0
  fi

  echo "[CLONE sparse] $name ($subdir only)"
  git clone --depth=1 --filter=blob:none --sparse --quiet "$url" "$dest"
  git -C "$dest" sparse-checkout set "$subdir"
  echo "[OK]    $name"
}

# ─── Tier 1: Large consistent sets ────────────────────────────────────────────
# These are the highest priority — large, MIT, single visual grammar each.

clone "tabler-icons"       "https://github.com/tabler/tabler-icons.git"
clone "phosphor-icons"     "https://github.com/phosphor-icons/core.git"
clone "lucide"             "https://github.com/lucide-icons/lucide.git"
clone "bootstrap-icons"    "https://github.com/twbs/icons.git"
clone "heroicons"          "https://github.com/tailwindlabs/heroicons.git"
clone "remixicon"          "https://github.com/Remix-Design/RemixIcon.git"
clone "feather"            "https://github.com/feathericons/feather.git"
clone "css-gg"             "https://github.com/astrit/css.gg.git"
clone "iconoir"            "https://github.com/iconoir-icons/iconoir.git"
clone "material-symbols"   "https://github.com/marella/material-symbols.git"

# ─── Tier 2: Specialised / themed sets ────────────────────────────────────────
# Adds concept diversity — flags, logos, animals, etc.

clone "flag-icons"         "https://github.com/lipis/flag-icons.git"
clone "simple-icons"       "https://github.com/simple-icons/simple-icons.git"
clone "devicons"           "https://github.com/devicons/devicon.git"
clone "game-icons"         "https://github.com/game-icons/icons.git"
clone "weather-icons"      "https://github.com/erikflowers/weather-icons.git"
clone "eva-icons"          "https://github.com/akveo/eva-icons.git"
clone "unicons"            "https://github.com/Iconscout/unicons.git"
clone "bytesize-icons"     "https://github.com/danklammer/bytesize-icons.git"
clone "ikonate"            "https://github.com/mikolajdobrucki/ikonate.git"
clone "systemuicons"       "https://github.com/CoreyGinnivan/system-uicons.git"

# ─── Tier 3: Illustrated / complex ────────────────────────────────────────────
# Adds stylistic diversity — these will have different attribute profiles.

clone "twemoji"            "https://github.com/twitter/twemoji.git"
clone "noto-emoji"         "https://github.com/googlefonts/noto-emoji.git"
clone "openmoji"           "https://github.com/hfg-gmuend/openmoji.git"

echo ""
echo "────────────────────────────────────────"
echo "Collection complete."
echo "Libraries cloned to: $COLLECTIONS_DIR"
echo ""
echo "Disk usage:"
du -sh "$COLLECTIONS_DIR"/*/  2>/dev/null | sort -h
echo ""
echo "Next step: python3 02_parse.py"

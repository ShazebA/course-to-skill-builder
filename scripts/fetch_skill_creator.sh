#!/usr/bin/env bash
# fetch_skill_creator.sh — One-time setup: downloads skill-creator vendor scripts
#
# Run once after cloning:
#   bash scripts/fetch_skill_creator.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENDOR_DIR="$(cd "$SCRIPT_DIR/.." && pwd)/vendor/skill-creator"
BASE_URL="https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/scripts"

mkdir -p "$VENDOR_DIR"

echo "==> Downloading skill-creator scripts to $VENDOR_DIR..."

curl -fsSL "$BASE_URL/quick_validate.py" -o "$VENDOR_DIR/quick_validate.py"
curl -fsSL "$BASE_URL/package_skill.py"  -o "$VENDOR_DIR/package_skill.py"
curl -fsSL "$BASE_URL/utils.py"          -o "$VENDOR_DIR/utils.py"

echo "==> Done. Files:"
ls "$VENDOR_DIR"

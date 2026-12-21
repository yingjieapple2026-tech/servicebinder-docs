#!/bin/sh
# Generate and verify the branch export consumed by GitHub Pages.
set -eu
cd "$(dirname "$0")/.."
node scripts/search-index.mjs
python3 scripts/qa_check.py

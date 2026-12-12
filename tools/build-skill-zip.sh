#!/usr/bin/env bash
# Builds dist/year-rewind.zip for uploading in claude.ai (Customize > Skills > Upload a skill).
# The zip's root is the skill folder, as claude.ai requires.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf dist && mkdir -p dist
( cd plugins/year-rewind/skills && find year-rewind -name __pycache__ -prune -exec rm -rf {} \; 2>/dev/null; zip -qr ../../../dist/year-rewind.zip year-rewind )
echo "built dist/year-rewind.zip"
unzip -l dist/year-rewind.zip | tail -1

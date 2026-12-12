#!/usr/bin/env bash
# End-to-end smoke test, no Claude needed: fake export -> stats -> topics -> cards.
# Needs python3 (3.9+) and Pillow. Usage: bash tests/smoke.sh [outdir]
set -euo pipefail
cd "$(dirname "$0")/.."
S=plugins/year-rewind/skills/year-rewind/scripts
OUT=${1:-tests/out}
rm -rf "$OUT" "$OUT-private" "$OUT-claude-code"
mkdir -p "$OUT"

python3 "$S/demo_export.py" --year 2026 --out "$OUT/demo_export.zip"
python3 "$S/analyze.py" "$OUT/demo_export.zip" --year 2026 --tz UTC --out "$OUT" --demo
cp tests/fixtures/topics.json tests/fixtures/insights.json "$OUT/"
python3 "$S/classify.py" --out "$OUT"
python3 "$S/render.py" --out "$OUT"

# private mode renders into its own folder
mkdir -p "$OUT-private"
cp "$OUT"/stats.json "$OUT"/insights.json "$OUT"/conversations.jsonl "$OUT-private/"
python3 "$S/render.py" --out "$OUT-private" --private

# Claude Code logs path: fake logs -> import -> stats -> topics -> cards
CC="$OUT-claude-code"
mkdir -p "$CC"
python3 tests/make_fake_claude_code_logs.py "$CC/projects" 2026
python3 "$S/import_claude_code.py" --src "$CC/projects" --out "$CC/claude_code.json"
python3 "$S/analyze.py" "$CC/claude_code.json" --year 2026 --tz UTC --out "$CC" --demo
cp tests/fixtures/topics_code.json "$CC/topics.json"
python3 "$S/classify.py" --out "$CC"
python3 "$S/render.py" --out "$CC"

python3 - "$OUT" "$OUT-private" "$CC" <<'PY'
import sys, glob, os
from PIL import Image
ok = True
for d in sys.argv[1:]:
    cards = sorted(glob.glob(os.path.join(d, "cards", "*.png")))
    story = [c for c in cards if "summary_square" not in c]
    if len(story) < 10:
        print(f"FAIL {d}: only {len(story)} story cards"); ok = False
    for c in story:
        if Image.open(c).size != (1080, 1920):
            print("FAIL size", c, Image.open(c).size); ok = False
    sq = os.path.join(d, "cards", "summary_square.png")
    if not os.path.exists(sq) or Image.open(sq).size != (1080, 1080):
        print("FAIL square summary missing or wrong size in", d); ok = False
    print(f"{d}: {len(story)} story cards + square summary checked")
sys.exit(0 if ok else 1)
PY
echo "SMOKE TEST PASSED -> open $OUT/contact_sheet.jpg"

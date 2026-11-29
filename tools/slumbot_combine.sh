#!/bin/bash
# Combine parallel Slumbot shards (issue #201).
#   PY=python tools/slumbot_combine.sh SHARDS_DIR OUT_DIR
# OUT_DIR/report.txt: slumbot_report.py over SHARDS_DIR/*/session-*.jsonl in sorted path order.
# OUT_DIR/summary.md: one line per shard (its hands and bb/100), then the first 12 report lines.
set -euo pipefail
: "${PY:?set PY to python}"
[ $# -eq 2 ] || { echo "usage: $0 SHARDS_DIR OUT_DIR" >&2; exit 2; }
SHARDS=$1 OUT=$2
shopt -s nullglob
logs=("$SHARDS"/*/session-*.jsonl)
[ ${#logs[@]} -gt 0 ] || { echo "no session logs in $SHARDS" >&2; exit 1; }
mkdir -p "$OUT"
"$PY" tools/slumbot_report.py "${logs[@]}" > "$OUT/report.txt"
{
  for d in "$SHARDS"/*/; do
    n=$(basename "$d")
    echo "$n: $(grep -h '^hands' "$d/report.txt" 2>/dev/null | head -n 1) $(grep -h '^bb/100' "$d/report.txt" 2>/dev/null | head -n 1 | cut -d' ' -f1-2)"
  done
  echo
  head -n 12 "$OUT/report.txt"
} > "$OUT/summary.md"

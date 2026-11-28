#!/bin/bash
# Slumbot session as CI runs it (issue #186). Run from the repo root.
#   PY=python tools/slumbot_ci.sh OUT HANDS SIMS SEED [SESSIONS]   (SESSIONS defaults to 1)
set -euo pipefail
: "${PY:?set PY to the python with pybind11, pokerkit, chipzen-bot}"
[ $# -ge 4 ] && [ $# -le 5 ] || { echo "usage: $0 OUT HANDS SIMS SEED [SESSIONS]" >&2; exit 2; }
OUT=$1 HANDS=$2 SIMS=$3 SEED=$4 SESSIONS=${5:-1}
for v in "$HANDS" "$SIMS" "$SEED" "$SESSIONS"; do
  [[ $v =~ ^[0-9]+$ ]] || { echo "not an integer: $v" >&2; exit 2; }
done
mkdir -p "$OUT"
tools/build_engine.sh
export PYTHONPATH=chipzen
"$PY" - "$OUT/build_info.txt" <<'P'
import subprocess, sys, pokercpp_engine
info = pokercpp_engine.build_info()
open(sys.argv[1], "w").write(f"{info}\n")
print(info)
sha = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
sys.exit(f"engine sha {info['git_sha']} != checkout {sha}") if info["git_sha"] != sha else None
P
# the session's exit code decides the run; the reports are written either way.
# SLUMBOT_SESSION_CMD replaces the session command in tests; it is split into words on purpose.
set +e
rc=0 rrc=0 logs=()  # rc: the first failed session; rrc: a failed report
for ((i = 1; i <= SESSIONS; i++)); do
  n=$(printf %02d "$i")
  ${SLUMBOT_SESSION_CMD:-"$PY" tools/slumbot.py} --hero bot --hands "$HANDS" --sims "$SIMS" \
    --seed $((SEED * 100 + i)) --log "$OUT/session-$n.jsonl" | tee "$OUT/run-$n.txt"
  src=${PIPESTATUS[0]}
  if [ -e "$OUT/session-$n.jsonl" ]; then
    logs+=("$OUT/session-$n.jsonl")
    "$PY" tools/slumbot_report.py "$OUT/session-$n.jsonl" > "$OUT/report-$n.txt" || rrc=$?
  fi
  [ "$src" -eq 0 ] || { rc=$src; break; }  # no further sessions after a failure
done
[ ${#logs[@]} -eq 0 ] || "$PY" tools/slumbot_report.py "${logs[@]}" > "$OUT/report.txt" || rrc=$?
exit $((rc ? rc : rrc))  # a failed session wins; a failed report still turns the run red

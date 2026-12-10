# No-play-change pin base, Linux, 15 bb shove line (#126)

Base commit: **76a8870** (`feat(engine): shove line 10 -> 15 bb (#126)`, branch yash/shove15-126; the play is that commit's, kPreflopRealization 0.85, shove line 15 bb). The capture ran on the next commit, which only changed .github/workflows/pins.yml to call capture.sh instead of check.sh; no code differs. The files are Pins run 48595305791's own capture (json, jsonl and txt only; the solver binary, build log and staging copy are not kept). `capture.sh` runs outside the repo, so commit fields read "unknown", as in the previous base.

## Why a new base
The shove line moved from 10 bb to 15 bb, an intended play change, so the previous Linux base (`../2026-11-29-pins-085-linux`) fails by design. Only the cells with stacks at or under 15 bb differ from it (the 15 bb bench and B4 cells, and september at 25 bb because blinds rise during a match); the 25 and 100 bb cells against aggro and reference, the match.py runs, the solver replies and paired.txt are unchanged.

## Platform
Same as the previous Linux base: GitHub Actions ubuntu-26.04, x86-64, Python 3.13, clang 21.1.8, numpy 2.5.5.

## Exemptions (unchanged)
- `meta.commit` and `meta.coerced` in every .json / .jsonl dump.
- The `engine_so_sha256` and `base_so_sha256` lines of engine.txt.
- `coerced ` lines in .txt stdout.

## Check a checkout
`tools/pins/check.sh` compares with this base by default:

    PY=/path/to/python tools/pins/check.sh <repo_checkout>

## Re-capture
    PY=/path/to/python tools/pins/capture.sh <repo_checkout> <empty_out_dir>
then copy the json, jsonl and txt files here.

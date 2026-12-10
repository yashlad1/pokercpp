# No-play-change pin base, Linux, value bet at 0.60 when checked to (#232)

Base commit: **13cfcaa** (`feat: value bet at 0.60 when checked to, v4.4.0 (#232)`, branch yash/value060-232; the play is that commit's: the value bet when checked to fires at shaded equity 0.60 instead of 0.62). The capture ran on a later commit that differs only in .github/workflows/pins.yml (calls capture.sh instead of check.sh); no play code differs. The files are Pins run 48665488803's own capture (json, jsonl and txt only; the solver binary, build log and staging copy are not kept). `capture.sh` runs outside the repo, so commit fields read "unknown", as in the previous base.

## Why a new base
The value-bet threshold moved from 0.62 to 0.60, an intended play change, so the previous Linux base (`../2026-12-10-pins-open45-linux`) fails by design. The file set is the same as the previous base.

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

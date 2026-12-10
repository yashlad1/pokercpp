# No-play-change pin base, Linux, open wider above 15 bb (#228)

Base commit: **4b32195** (`feat: open wider above 15 bb (kOpenEq 0.45 when stack > 15 bb), v4.3.0 (#228)`, branch yash/open45-228; the play is that commit's: the preflop open check uses equity 0.45 instead of kOpenEq 0.50 when the stack is above 15 bb, kPreflopRealization 0.85, shove line 15 bb). The capture ran on a later commit that differs only in .github/workflows/pins.yml (calls capture.sh instead of check.sh) and tools/mutants/catalogue.json; no play code differs. The files are Pins run 48641555624's own capture (json, jsonl and txt only; the solver binary, build log and staging copy are not kept). `capture.sh` runs outside the repo, so commit fields read "unknown", as in the previous base.

## Why a new base
The open threshold moved from 0.50 to 0.45 above 15 bb, an intended play change, so the previous Linux base (`../2026-12-10-pins-shove15-linux`) fails by design. The 100 bb and 25 bb cells that open from the small blind differ; the file set is the same as the previous base.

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

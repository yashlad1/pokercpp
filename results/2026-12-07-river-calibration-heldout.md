# River calibration screen: held-out replay of S=0.60 (7 Dec 2026)

Issue #190. One run, no reruns, no other grid points. Rule: [amendment](2026-12-07-river-calibration-amendment.md) (held-out is a direction check: GO if the scale net chips > 0, ci95 reported only). Choice and tuning half: [2026-12-07-river-calibration-tuning.md](2026-12-07-river-calibration-tuning.md). Preregistration: [2026-12-07-river-calibration-preregistration.md](2026-12-07-river-calibration-preregistration.md). Tool: `tools/river_cf.py` at f6e84f0. Rates fitted on sessions 01 to 17; scored on sessions 18 to 35 (18,000 hands).

## Result (scale key, S = 0.60, every river call facing a bet)
| | Value |
|---|---|
| Decisions scored | 2,573 (289 raises not scored) |
| Call to fold | 657 (25.5%) |
| Fold to call | 0 |
| Net chips | +82,300 |
| ci95 (bb/100 of scored hands) | -17.4 to +87.2 (point +32.0) |
| ≈ bb/100 over all hands (derived, net / 18,000 hands / 100) | +4.6 |

Calibration on river calls facing a bet:

| Actor | Predicted | Won | Gap (points) |
|---|---|---|---|
| Logged bot | 47.4% | 32.6% | +14.9 |
| S = 0.60 | 34.4% | 32.9% | +1.5 |

(The gap falls partly by construction: folding the worst calls raises the win rate of the calls that remain.)

## Verdict under the amended rule: **GO**
Net chips +82,300 > 0. The ci95 lower bound is below 0, which the amendment does not gate on. This is a direction check on a half that step 1 had partly seen; the strict test is the paired check on fresh hands. The tuning half gave +4.1 over the same measure for S=0.80 and +7.5 for S=0.60 over all hands; here +4.6.

Context only: the `full` and `river_only` variants (step-1 style board-aware model, bluff 0.33) were again negative on this half, net -30,106 and -48,016 chips.

## Command
```
D=/private/tmp/claude-501/s/637230358670/scratchpad/day1   # data/ holds the gunzipped session files
/usr/local/bin/python3 tools/river_cf.py --train $D/data/session-{01..17}.jsonl --score $D/data/session-{18..35}.jsonl \
  --seed 190 --scale 0.60 --out $D/runs/heldout-scale-0.60.json
```
(The files were passed as explicit lists, in session order.)

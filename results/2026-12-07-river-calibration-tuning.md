# River calibration screen: tuning half and the choice (7 Dec 2026)

Issues #190 (P3), #37. Rule and grid: [2026-12-07-river-calibration-preregistration.md](2026-12-07-river-calibration-preregistration.md) (committed before any run; this file does not change it). Tool: `tools/river_cf.py` at 8728b4d (`--scale`, `--bluff`). The tuning grid used sessions 01 to 17 only. The preregistered neutral check N1 read sessions 11 to 35 to reproduce step 1's published numbers; it did not feed the choice. Analysis only; no bot play change.

## Neutral checks (both passed)
- **N1:** `--train` 01-10, `--score` 11-35, `--seed 204`: 3,588 scored, 382 raises, 883 fold to call, 25 call to fold, net -37,302 chips. Step 1's numbers, exactly.
- **N2:** `--scale 1.0`, train and score 01-17: 2,443 scored, 0 switches, net 0.
- The F=1.0 check for (ii) was not run: (ii) was not built.

## (iii-b) river call-equity scale S
Logged bot on the same 2,443 decisions: predicted 46.1%, won 29.4%, **gap +16.7 points**. A call becomes a fold when `equity * S <= to_call / (pot + to_call)`; no fold becomes a call. ci95 is bb/100 of scored hands (bootstrap over hands, seed 190). The last column is derived: net chips / 17,000 hands / 100.

| S | Call to fold | Net chips | ci95 | Predicted | Won | Gap | ≈ bb/100 over all hands (derived) |
|---|---|---|---|---|---|---|---|
| 0.90 | 107 | +27,076 | -3.1 to +25.2 | 42.8% | 29.6% | +13.2 | +1.6 |
| 0.80 | 246 | +70,196 | +6.6 to +52.6 | 39.7% | 30.2% | +9.6 | +4.1 |
| 0.70 | 418 | +113,848 | +5.6 to +88.0 | 36.5% | 30.8% | +5.7 | +6.7 |
| 0.60 | 647 | +127,908 | -2.5 to +106.9 | 33.5% | 30.5% | +3.0 | +7.5 |

The gap falls as S falls partly by construction: folding the worst calls raises the win rate of the calls that remain.

## (i) bluff share B (analysis only, not eligible)
Full variant, same 2,443 decisions. Logged gap +16.7.

| B | Fold to call | Call to fold | Net chips | ci95 | Gap |
|---|---|---|---|---|---|
| 0.20 | 534 | 28 | -27,208 | -59.3 to +38.4 | +17.8 |
| 0.10 | 486 | 52 | -7,254 | -51.1 to +46.1 | +17.3 |
| 0.05 | 451 | 60 | -11,732 | -50.2 to +44.8 | +17.4 |

River-only variant: net -37,506 (0.20), -13,084 (0.10), -710 (0.05); gaps +14.1, +13.4, +12.9. Feeds river step 2.

## (ii) river-only call narrowing
Not built before this choice commit, so not eligible (as the preregistration says). No failure.

## The choice
By the preregistered rule (largest tuning-half net among eligible points): **S = 0.60, scope (iii-b), every river call facing a bet.**
- Its tuning ci95 includes 0 (-2.5 to +106.9). Only 0.80 and 0.70 have lower bounds above 0. The rule was fixed before the data, so the choice stands; the held-out GO (net > 0 and ci95[0] > 0 on sessions 18-35) decides.
- Net chips rise as S falls at every step, so the best value may lie below 0.60. Testing that needs a new preregistered round, not a second grid now.

## #190 P1: SD for the Day 3 A/B
`slumbot_luck.py` over all 35,000 hands: raw SD per hand 2,162.8 chips, street-adjusted 1,805.8, ratio 0.835. Session SD: raw 68.4 bb/100, street-adjusted 57.1.
- For a standard error of 10 bb/100 on an A/B difference that is about 65 sessions per arm, not the 54 the plan assumed. At 80% power this detects about 28 bb/100.
- The tuning-half effect of S=0.60 is about +7.5 bb/100 over all hands, far below what an unpaired 65-per-arm A/B can detect.

## Reproduce
Data: `cp results/slumbot-logs/2026-11-27-night/session-*.jsonl.gz <scratch>/data/; gunzip -k <scratch>/data/*.gz` (outside the repo). `PY=/usr/local/bin/python3`.
```
s() { for i in $(seq $1 $2); do printf "$D/data/session-%02d.jsonl " $i; done; }
# n.sh (neutral checks, run in parallel)
$PY tools/river_cf.py --train $(s 1 10) --score $(s 11 35) --seed 204 --out $D/runs/n1.json
$PY tools/river_cf.py --train $(s 1 17) --score $(s 1 17) --seed 190 --scale 1.0 --out $D/runs/n2.json
# grid.sh (each point once, in parallel)
for S in 0.90 0.80 0.70 0.60; do
  $PY tools/river_cf.py --train $(s 1 17) --score $(s 1 17) --seed 190 --scale $S --out $D/runs/scale-$S.json
done
for B in 0.20 0.10 0.05; do
  $PY tools/river_cf.py --train $(s 1 17) --score $(s 1 17) --seed 190 --bluff $B --out $D/runs/bluff-$B.json
done
# P1
PYTHONPATH=chipzen $PY tools/slumbot_luck.py <the 35 plain session files> --out luck.json
```

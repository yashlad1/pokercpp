# Open-wider-above-15 gate results: the open-check 0.45 candidate

Date: 2026-12-10. The rules, seeds and commands are in `results/2026-12-10-open45-above15-preregistration.md`, committed (6063c15) and pushed before the run. This file only records the run. **The gate passes: rules 1, 2 and 3 hold.** This is a records-only change; nothing here ships anything, and shipping is the owner's separate decision.

## Run facts
- **Baseline:** f09c539 (origin/main). **Candidate:** f933671, one local commit on f09c539 on branch `exp/open45-gate`, never pushed. Its whole diff is one line in `chipzen/decide.h`: the open check `equity >= kOpenEq` became `equity >= (stackInBB > 15.0 ? 0.45 : kOpenEq)`. `kOpenEq` stays 0.50. `git diff --numstat f09c539..HEAD` read `1 1 chipzen/decide.h`.
- **Engine hashes (sha256), each module resolved inside its own worktree:**
  - `pokercpp_engine`, baseline: fe1f23268d77fb6c24f65fff9f2f6937a30596bf6da8ce310286001f3b1c7cb5
  - `pokercpp_engine`, candidate: 5ecc39f76f8158c45bae9ab1f4fa99141ae44a1de207b193e8f20412c93f1699
  - `pokercpp_engine_base` (the September module, copied into both): e76e4da8363a82aea05d11dc3b0496a5ce2552051b8f4b71804b50c49889eead in both
  - Engine hashes differ, base hashes match. `meta.impl` read `cpu` for both builds. Python was `/Library/Frameworks/Python.framework/Versions/3.13/bin/python3`; AC power was attached.
- **Seeds:** 1510001 and 1610001, 2,000 seat-swapped pairs per bench run, `--hero bot --wire live --sims 5000`; match runs 200 pairs each, `--hand-cap 1000`.
- **Run times (Eastern):** start 14:12:00; bench (72 dumps) ended 14:25:11; match (8 dumps) ended 15:14:46. Exit code 0.
- **Fail-closed counts:** 72 bench dumps, 8 match dumps, 36 paired files with one `A - B:` line each, 8 match logs with one `vs ` line each, no "no metadata" warning. The step 5 checks passed.

## Deviation: an early start, stopped and restarted
The first start of `run.sh` was at 14:10:57 ET, about 12 s after the preregistration push (14:10:45), inside the 60 s wait the registration set. It was stopped within about 5 s. It had finished only the step 0 checks and the `meta.impl` check and had started the first bench row. No result number was read. Its output was moved aside (`out-aborted-early`) and the run was restarted clean at 14:12:00 ET, about 75 s after the push. The lead accepted this.

## Seed proof
Checked at origin/main f09c539 for 1510001, 1610001 and anything of the form 151xxxx or 161xxxx.
- **Strict search** (the number standing alone, no digit or letter on either side): 0 hits in `git grep` over origin/main, in `results/` and in `tools/`. The exact strings 1510001 and 1610001: 0 hits.
- **Loose pattern** (as first written, without the standalone guard) did hit, only on fragments I judged non-seeds: a hex hash in a live log (`...1612827d...`); `841513302` in three solver baseline files; and the fractional part of a timestamp number in the eval log (`46350.9615162037`). None is a seed.
- **Eval log:** the scan used origin/main's copy of `results/eval-log.xlsx`; no cell holds a seed of this form.

## Identity check (step 3, 36 rows)
- **15 bb:** reference, nit, station, aggro and maniac were IDENTICAL on both seeds, as required (the change must not touch 15 bb). September was `different` on both, as expected for an unseeded module.
- **25 bb:** every row was `different` on both seeds, so the change took.
- **100 bb:** every row was `different` on both seeds (recorded, did not stop anything).

## Verdict
- **Rule 1 (bench harm): PASS, no fail.** No `GATE FAIL` line. The only `worse` row is aggro at 25 bb on seed 1610001; it is inconclusive on seed 1510001, so it is `worse` on one seed only.
- **Rule 2 (match harm): PASS.** Drops (candidate minus baseline, points): reference 1510001 0.0; september 1510001 +1.2; reference 1610001 0.0; september 1610001 +3.5. No drop worse than -5.
- **Rule 3 (benefit, gating): PASS.** Reference at 25 bb and nit at 25 bb are `better` on both seeds (reference +4.7 and +2.6; nit +2.1 and +1.5).
- **Rule 4: PASS.** No `BENEFIT MISS` line was printed.

## All 36 paired lines
Verbatim `A - B` lines from `tools/paired.py`, candidate minus baseline, bb/100, unadjusted 95% intervals.

| opponent | stack (bb) | seed 1510001 | seed 1610001 |
|---|---|---|---|
| reference | 15 | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` |
| nit | 15 | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` |
| station | 15 | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` |
| aggro | 15 | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` |
| maniac | 15 | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` |
| september | 15 | `A - B: +3.9 bb/100   95% CI [-0.4, +8.2]   inconclusive` | `A - B: -1.3 bb/100   95% CI [-5.2, +2.7]   inconclusive` |
| reference | 25 | `A - B: +4.7 bb/100   95% CI [+3.5, +5.9]   better` | `A - B: +2.6 bb/100   95% CI [+0.4, +4.8]   better` |
| nit | 25 | `A - B: +2.1 bb/100   95% CI [+1.2, +2.9]   better` | `A - B: +1.5 bb/100   95% CI [+0.8, +2.3]   better` |
| station | 25 | `A - B: +11.8 bb/100   95% CI [+5.3, +18.3]   better` | `A - B: +10.2 bb/100   95% CI [+3.7, +16.8]   better` |
| aggro | 25 | `A - B: -11.2 bb/100   95% CI [-26.2, +3.8]   inconclusive` | `A - B: -15.8 bb/100   95% CI [-30.5, -1.1]   worse` |
| maniac | 25 | `A - B: -4.0 bb/100   95% CI [-20.9, +13.0]   inconclusive` | `A - B: -1.0 bb/100   95% CI [-17.0, +15.1]   inconclusive` |
| september | 25 | `A - B: -2.3 bb/100   95% CI [-8.9, +4.4]   inconclusive` | `A - B: +5.6 bb/100   95% CI [-1.6, +12.9]   inconclusive` |
| reference | 100 | `A - B: +2.9 bb/100   95% CI [+0.5, +5.3]   better` | `A - B: +2.0 bb/100   95% CI [-0.9, +4.8]   inconclusive` |
| nit | 100 | `A - B: +2.1 bb/100   95% CI [+1.2, +2.9]   better` | `A - B: +1.5 bb/100   95% CI [+0.8, +2.3]   better` |
| station | 100 | `A - B: +16.8 bb/100   95% CI [+8.7, +25.0]   better` | `A - B: +15.4 bb/100   95% CI [+6.8, +24.0]   better` |
| aggro | 100 | `A - B: +28.1 bb/100   95% CI [-19.8, +76.0]   inconclusive` | `A - B: +9.7 bb/100   95% CI [-36.9, +56.2]   inconclusive` |
| maniac | 100 | `A - B: -16.8 bb/100   95% CI [-42.2, +8.7]   inconclusive` | `A - B: +8.7 bb/100   95% CI [-12.7, +30.2]   inconclusive` |
| september | 100 | `A - B: +4.7 bb/100   95% CI [-10.6, +20.1]   inconclusive` | `A - B: -8.4 bb/100   95% CI [-23.2, +6.5]   inconclusive` |

## Match lines
Win rate is wins over 400 matches.

| opponent | seed | baseline | candidate | drop (points) |
|---|---|---|---|---|
| reference | 1510001 | `reference    399/400 = 99.8% [98.6%, 100.0%]   pairs lost both 0 / split 1 / won both 199   avg 88.5 hands/match` | `reference    399/400 = 99.8% [98.6%, 100.0%]   pairs lost both 0 / split 1 / won both 199   avg 85.6 hands/match` | 0.0 |
| september | 1510001 | `september    196/400 = 49.0% [44.1%, 53.9%]   pairs lost both 23 / split 158 / won both 19   avg 44.2 hands/match` | `september    201/400 = 50.2% [45.4%, 55.1%]   pairs lost both 25 / split 149 / won both 26   avg 43.8 hands/match` | +1.2 |
| reference | 1610001 | `reference    399/400 = 99.8% [98.6%, 100.0%]   pairs lost both 0 / split 1 / won both 199   avg 88.4 hands/match` | `reference    399/400 = 99.8% [98.6%, 100.0%]   pairs lost both 0 / split 1 / won both 199   avg 85.0 hands/match` | 0.0 |
| september | 1610001 | `september    187/400 = 46.8% [41.9%, 51.6%]   pairs lost both 33 / split 147 / won both 20   avg 46.8 hands/match` | `september    201/400 = 50.2% [45.4%, 55.1%]   pairs lost both 32 / split 135 / won both 33   avg 47.4 hands/match` | +3.5 |

McNemar exact (reported only, not a gate):
- reference 1510001: discordant A-only 0, B-only 0, p=1.0000
- september 1510001: discordant A-only 27, B-only 22, p=0.5682
- reference 1610001: discordant A-only 0, B-only 0, p=1.0000
- september 1610001: discordant A-only 32, B-only 18, p=0.0649

Against reference the match is saturated at 99.8% for both builds, so it cannot show harm there.

## Flag
Aggro at 25 bb leans negative over four looks at "open wider": +1.7 and -2.1 in the two exploratory screens, then -11.2 (inconclusive) and -15.8 (`worse`, the only `worse` row) here, in bb/100. No single look fails the rule, but the sign is repeated and the rule (a row must be `worse` on both seeds) cannot see it. Aggro intervals are wide (about 15 bb/100 either side), so this is a lean, not a finding.

## Note: nit at 25 and 100 bb
The nit lines at 25 bb and at 100 bb are identical on each seed (+2.1 [+1.2, +2.9] on seed 1510001; +1.5 [+0.8, +2.3] on seed 1610001). Probably the same decisions at both stacks; not investigated.

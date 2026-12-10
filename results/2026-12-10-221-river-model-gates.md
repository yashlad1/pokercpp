# River win model gates results: gate 1 passes, gate 2 GO

Date: 2026-12-10. Rules, seeds and commands: `results/2026-12-10-221-river-model-preregistration.md` (with its gate 2 addendum, 59dd699). Issue #221, PR #222. This is a records-only change; nothing here ships anything (rule 4).

## Gate 1: bench no-harm (PASS by rule)
- **Setup:** `exp/river-model-on` (d293f19 plus the one-line switch) against base 6f5c472, 10 rows (aggro, loosebluff0, loosebluff50, station, reference at 25 and 100 bb), seeds 1010001 and 1020001, 2,000 seat-swapped pairs, `--hero bot --wire live --sims 5000`. 20 paired lines (the preregistration says 40 dumps).
- **Rule:** FAIL only if a row is `worse` on both seeds. No row is `worse` on both seeds, so it passes.
- **Worth knowing:** aggro at 100 bb is `worse` on seed 1010001 (-47.5 [-80.9, -14.0]) and -11.8 (inconclusive) on 1020001. The lead's reading: the model folds river all-in calls that need 23% and win 50% against aggro; the pot-size term is the likely cause. Not tested here.
- **Neutral rows:** aggro 25 bb and station at both stacks read +0.0 on both seeds.

Verbatim `A - B` lines from `tools/paired.py`, candidate minus base, bb/100:

| row | seed 1010001 | seed 1020001 |
|---|---|---|
| aggro 25 bb | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` |
| aggro 100 bb | `A - B: -47.5 bb/100   95% CI [-80.9, -14.0]   worse` | `A - B: -11.8 bb/100   95% CI [-36.9, +13.2]   inconclusive` |
| loosebluff0 25 bb | `A - B: +0.0 bb/100   95% CI [-1.0, +1.1]   inconclusive` | `A - B: +0.2 bb/100   95% CI [-0.6, +1.1]   inconclusive` |
| loosebluff0 100 bb | `A - B: +0.3 bb/100   95% CI [-0.7, +1.2]   inconclusive` | `A - B: -0.3 bb/100   95% CI [-1.7, +1.1]   inconclusive` |
| loosebluff50 25 bb | `A - B: +4.0 bb/100   95% CI [-0.0, +8.1]   inconclusive` | `A - B: +3.9 bb/100   95% CI [-0.2, +8.1]   inconclusive` |
| loosebluff50 100 bb | `A - B: +1.5 bb/100   95% CI [-6.5, +9.6]   inconclusive` | `A - B: +1.5 bb/100   95% CI [-2.4, +5.3]   inconclusive` |
| reference 25 bb | `A - B: +0.1 bb/100   95% CI [-0.3, +0.5]   inconclusive` | `A - B: +0.2 bb/100   95% CI [-0.0, +0.5]   inconclusive` |
| reference 100 bb | `A - B: +0.1 bb/100   95% CI [-0.3, +0.5]   inconclusive` | `A - B: +0.2 bb/100   95% CI [-0.0, +0.5]   inconclusive` |
| station 25 bb | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` |
| station 100 bb | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` |

## Gate 2: Slumbot counterfactual (GO)
- **What went wrong with the plan, and the fix (addendum, 18:06 ET, before any gate-2 result was computed):** `slumbot.yml` plays `sessions` per shard (each job plays all of them; seed = run*100+shard, session i uses seed*100+i), so `sessions=52 parallel=4` is 208 sessions, not 13 per job. Runs 31 and 32 ran one after the other (concurrency group); run 31's shards 2-4 hit the 350-minute limit at 16:58.
- **Run 31:** 108 sessions completed (shard1 1-52, shard2 1-20, shard3 1-18, shard4 1-18). Three died mid-session and are dropped whole: shard2 s21, shard3 s19, shard4 s19. Gate 2 is the first 104 completed: shard1 1-52, shard2 1-20, shard3 1-18, shard4 1-14. Run 32 is outside gate 2.
- **Disclosure:** while counting, `report-01.txt` of each shard (4 sessions) was printed once. No aggregate or gate statistic was computed, and the 104-session rule left no choice those numbers could steer.
- **Tool:** `--paired-model` from tools/river_cf.py (commit 98963a4 of `tools/river-cf-model-221`, tests 8ef9efd), run from a detached worktree of that commit.
- **Command:** `python3 tools/river_cf.py --paired-model --seed 221 --score <the 104 session-NN.jsonl files>`
- **Output, verbatim:**

```
paired_model {"n_scored": 14716, "n_raises_skipped": 1589, "switch_call_where_live_folds": 430, "switch_fold_to_call": 1706, "net_chips": 838399.0, "net_bb_per_100": 56.971935308507746, "ci95": [23.61504484914379, 91.20114161456917], "check": {"mismatches": 0, "ambiguous": 3, "missing_river_p": 150, "missing_bot_hole": 0}}
```

- **Unit:** the tool's bb/100 is per 100 scored river decisions (one per scored hand): +57.0 [+23.6, +91.2]. Spread over all 104,000 hands it is about +8.1 bb/100 [+3.3, +12.9].
- **Rule:** GO needs net > 0 and the ci95 lower bound > 0: **GO**. Implementation check: 0 mismatches; 3 in the tie band (reported, not judged).
- **The 150 `missing_river_p` are not a STOP condition.** In `chipzen/decide.h` `riverP` is only set inside the model block, which is skipped for raise-worthy river hands (equity >= 0.75 with a legal raise); those go down the live path, so B takes the live action there. In `paired_model` such decisions are still scored (not dropped), but with B and live taking the same action they add zero to net chips, so counting or dropping them gives the same net. Only the check counter notes them.
- **Counts:** 430 spots where B calls and live folds; 1,706 where B folds and live calls.

## Eval log
`results/eval-log.xlsx`: 20 Runs rows for gate 1 (experiment `river-model-221-gate1`) and 1 for gate 2 (`river-model-221-gate2`).

## Next
Gate 1's aggro-100 loss and gate 2's gain point different ways. Before any ship: a combined no-harm check on v4.4.0 (the pot-size term first). Shipping stays a separate PR with the full merge bar.

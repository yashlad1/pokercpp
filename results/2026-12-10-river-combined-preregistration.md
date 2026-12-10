# River model pre-registration: the river win model on v4.4.0, gate R

Date: 2026-12-10. This is a one-line candidate tested with the runs, fail-closed checks and commands of `results/2026-12-10-value060-preregistration.md` (gate 9), changed only in the baseline, the candidate, the seeds, the rules and the identity check. The rules were fixed by the lead after a base-only calibration and before any gate run. This record is committed and pushed before any gate run. Nothing below was run for a result.

## Candidate and baseline
- **Change:** in `chipzen/decide.h`, line 75, `constexpr bool kRiverModel = false;` becomes `constexpr bool kRiverModel = true;`. The river win model from #222 (already in the code, switched off) is turned on.
- **Where it lives:** a local detached worktree, one commit on 18b447f with the message `exp: river model on (gate R, never pushed)`, changing only that line (`git diff --numstat 18b447f..HEAD` reads `1 1 chipzen/decide.h`). Never pushed. Nothing ships from this record.
- **Baseline:** commit **18b447f** (PR #233's head, v4.4.0), unmodified, in its own worktree. `tools/bench.py` at 18b447f passes `villain_bets` and `button` to the engine (checked).
- **Engine build:** both builds use `tools/build_engine.sh`'s default, no `--metal` (the CPU path the shipped image runs). Step 2 checks that `meta.impl` reads `cpu` in the first dump of each build.
- **Order:** the runs start at least 60 s after this record is pushed. The Mac must be on AC power.

## Seeds and looks
- **Gate seeds:** 2410001 and 2510001. Bench pair k uses seed0 + k (2410001 to 2412000, 2510001 to 2512000). Match pair m uses seed0 + m (2410001 to 2410200 or 2410400, likewise 2510001).
- **Fresh (checked 2026-12-10 at origin/main 0c43b08).** `git grep` over origin/main for each number standing alone, over `results/` and `tools/`: 0 hits; a plain substring grep: 0 hits; a scan of every XML part of `results/eval-log.xlsx` as on origin/main: 0 hits.
- **Calibration (not part of the gate).** Base only, vs aggro, 20 pairs (40 matches), seed 2690001, hand cap 1000: 26/40 = 65.0% [49.5%, 77.9%], 4 s wall. Seed 2690001 is never used for the gate. The 65% shows aggro matches are not saturated, so the known risk is gated as a match rule.
- **Looks counted.** Gate 1 (bench, seeds 1010001 and 1020001) and gate 2 (Slumbot) came before. This is the combined no-harm gate. Intervals are unadjusted 95% intervals.

## Runs
- **Bench, per build and seed set:** reference, nit, station, aggro, maniac and september, at 15, 25 and 100 bb. That is 18 runs. Each is 2,000 seat-swapped pairs (`--hands 4000`), `--hero bot --wire live --sims 5000`.
- **Match, per build and seed set:** reference and september, 200 pairs each (400 matches); aggro, 400 pairs (800 matches). All `--hand-cap 1000`, default schedule ("live Chipzen steps every 20 hands", 100 bb stack, big blind 100 stepping 100, 150, 200, 300, 400, 600, 800), `--hero bot --wire live --sims 5000`.
- **Totals:** 72 bench dumps (18 runs x 2 builds x 2 seeds) and 12 match dumps.

## Decision rules (fixed now)
Every comparison is candidate minus baseline on the same deals. The candidate dump goes first, so `tools/paired.py`'s `A - B` line is candidate minus baseline. The verdict word is `better` when the 95% interval is entirely above 0, `worse` when entirely below 0, else `inconclusive`.

1. **Bench harm.** A row is one (opponent, stack) pair. A row that is `worse` on both seed sets parks the candidate.
2. **Match harm (reference, september).** Win rate is wins over matches, from the `vs X k/n` line. Drop is baseline win rate minus candidate win rate, in points. A drop of more than 5 points on both seed sets, against reference or against september, parks the candidate.
A. **The known risk (aggro).** A drop vs aggro of more than 5 points on EITHER seed set parks the candidate. Gate 1 found the model folds river all-ins that win half the time against aggro at 100 bb.
3. **No benefit rule.** The benefit was judged in gate 2 (GO).
4. **Outcome.** Pass = rules 1, 2 and A all clear. A pass ships the river model as v4.5.0 (the owner's separate decision to release). A fail parks the candidate with its numbers.
5. **No peeking; fail closed.** No result number is read until all 84 dumps exist. `bench.py` and `match.py` output go to log files under `$OUT`, with no `tee`; the runner sees only `IDENTICAL` or `different` and exit codes until then. A crash means the whole set is rerun from step 2. A `paired.py` "no metadata" warning counts as a failed pairing and means a rerun. No verdict is read unless all 36 paired files hold exactly one `A - B:` line each and all 12 match logs exactly one `vs ` line each.

`match.py --compare` (McNemar) is reported for reference, september and aggro, and does not gate.

**Identity check.** A reference 100 bb row (either seed) that comes out IDENTICAL means the model did not take, and it stops everything (gate 1 split 10 to 12 pairs there). Every other row's IDENTICAL or different status is recorded only. September rows are unseeded, so they differ whatever the candidate does.

## What the rules can and cannot see
- **No benefit check.** This gate only looks for harm.
- **Half-widths.** Rows of this size (2,000 pairs) have 95% half-widths of roughly 1 to 3 bb/100 against reference and nit and much wider against station, aggro and maniac. Taken from earlier gates, not remeasured.
- **Match noise.** The win-rate difference standard deviation is about 3.5 points at 400 matches and about 2.5 at 800 matches. Rule A fires on one seed, so the false-fail chance with no real effect is a few percent per seed.
- **September is the real, unseeded module** (`pokercpp_engine_base`, c057f40, sha256 e76e4da8363a82aea05d11dc3b0496a5ce2552051b8f4b71804b50c49889eead, the same file in both worktrees). September rows are paired on the hero side only, so their intervals are wider.

## Commands
The same as gate 9, with these changes. `BASE_WT` is the 18b447f worktree, `CAND_WT` the candidate worktree.
- **Step 0:** the baseline must be 18b447f; `git diff --numstat 18b447f..HEAD` in the candidate must read `1 1 chipzen/decide.h`.
- **Step 2:** both engines are built with the default `tools/build_engine.sh`. Engine hashes must differ, the september hashes must match, and `meta.impl` must read `cpu` in both check dumps.
- **Step 3:** the first row (reference, 100 bb, seed 2410001) runs alone and stops everything if IDENTICAL; the other rows then run under `xargs -P 10`.
- **Step 4:** the match loop over both seeds, reference and september at `--matches 200`, aggro at `--matches 400`.
- **Step 5:** gate 9's analysis with rule 1 and rule 2 as above, plus rule A and McNemar on all three opponents.

## Checklist
- [x] Decision rule and commands committed before any run (this file)
- [ ] Gate results record: written after the runs
- [ ] Run rows logged in `results/eval-log.xlsx`: after the runs

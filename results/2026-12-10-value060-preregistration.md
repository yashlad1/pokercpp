# Value-bet 0.60 pre-registration: the thinner value-bet candidate, gate 9

Date: 2026-12-10. This is a one-line candidate tested with the runs, fail-closed checks and commands of `results/2026-12-10-open45-above15-preregistration.md` (gate 6), changed only in the baseline, the candidate, the seeds, the rules and the identity check. The rules were fixed by the lead at 15:41 ET, before any gate run. This record is committed and pushed before any gate run. Nothing below was run for a result.

## Candidate and baseline
- **Change:** in `chipzen/decide.h`, line 234, `if (shaded >= 0.62 && target > 0) {` becomes `if (shaded >= 0.60 && target > 0) {`. The bot bets for value a little thinner (shaded value 0.60 instead of 0.62).
- **Where it lives:** a local detached worktree, one commit on f933671 with the message `exp: value bet 0.60 (gate 9, never pushed)`, changing only that line (`git diff --numstat f933671..HEAD` reads `1 1 chipzen/decide.h`). Never pushed. Nothing ships from this record.
- **Baseline:** commit **f933671**, unmodified, in its own already-built worktree. The baseline engine sha256 is recorded in the gate results record.
- **Engine build:** the candidate uses `tools/build_engine.sh`'s default, no `--metal` (the CPU path the shipped image runs). Step 2 checks that `meta.impl` reads `cpu` in the first dump of each build.
- **Order:** the runs start at least 60 s after this record is pushed. The Mac must be on AC power.

## Seeds and looks
- **Gate seeds:** 1910001 and 2010001. Bench pair k uses seed0 + k, so 1910001 to 1912000 and 2010001 to 2012000. Match pair m uses seed0 + m, so 1910001 to 1910200 and 2010001 to 2010200.
- **Fresh (checked 2026-12-10 at origin/main 6bf8d86).** `git grep` over origin/main and a grep over `results/` and `tools/`, for each number standing alone (not inside a longer digit or letter run): 0 hits. A plain substring grep of origin/main: 0 hits. A scan of every XML part of `results/eval-log.xlsx` as on origin/main: 0 hits.
- **Looks counted.** This is the third look at thinner value bets: two exploratory screens (value threshold 0.58, then 0.60), then this gate. The intervals here are unadjusted 95% intervals.

## Runs
- **Bench, per build and seed set:** reference, nit, station, aggro, maniac and september, at 15, 25 and 100 bb. That is 18 runs. Each is 2,000 seat-swapped pairs (`--hands 4000`), `--hero bot --wire live --sims 5000`.
- **Match, per build and seed set:** reference and september, 200 pairs each (400 matches), `--hand-cap 1000`, default schedule ("live Chipzen steps every 20 hands", 100 bb stack, big blind 100 stepping 100, 150, 200, 300, 400, 600, 800), `--hero bot --wire live --sims 5000`.
- **Totals:** 72 bench dumps (18 runs x 2 builds x 2 seeds) and 8 match dumps. About 65 minutes in all.

## Decision rules (fixed now)
Every comparison is candidate minus baseline on the same deals. The candidate dump goes first, so `tools/paired.py`'s `A - B` line is candidate minus baseline. The verdict word is `better` when the 95% interval is entirely above 0, `worse` when entirely below 0, else `inconclusive`.

1. **Bench harm.** A row is one (opponent, stack) pair. A row that is `worse` on both seed sets parks the candidate.
1b. **September at 100 bb.** The september 100 bb row `worse` on either seed set parks the candidate.
2. **Match harm.** Win rate is wins over 400 matches, from the `vs X k/n` line. Drop is candidate win rate minus baseline win rate, in points. Fails if the drop is worse than -5 points on both seed sets, against reference or against september. `match.py --compare` (McNemar) is reported but does not gate.
3. **Benefit (gating).** Station at 25 bb and nit at 25 bb are each `better` on both seed sets. Both are required.
4. **Outcome.** Pass = rules 1, 1b and 2 clear and rule 3 holds. A pass is recorded only; shipping is the owner's separate decision. A fail parks the candidate with its numbers.
5. **No peeking; fail closed.** No result number is read until all 80 dumps exist. `bench.py` and `match.py` output go to log files under `$OUT`, with no `tee`; the runner sees only `IDENTICAL` or `different` and exit codes until then. A crash means the whole set is rerun from step 2. A `paired.py` "no metadata" warning counts as a failed pairing and also means a rerun. Step 5 fails closed: no verdict is read unless all 36 paired files hold exactly one `A - B:` line each and all 8 match logs exactly one `vs ` line each.

**Identity check.** An IDENTICAL station 25 bb row (either seed) means the change did not take, and it stops everything. Every other row's IDENTICAL or different status is recorded only and does not stop the run. This differs from gate 6, where a 15 bb `different` row also stopped the run. September rows are unseeded, so they differ whatever the candidate does.

## What the rules can and cannot see
- **Benefit rule is narrow.** Only station and nit at 25 bb can pass it; other rows are checked for harm only.
- **Half-widths.** Rows of this size (2,000 pairs) have 95% half-widths of roughly 1 to 3 bb/100 against reference and nit and much wider against station, aggro and maniac. These sizes come from earlier gates and are not remeasured here.
- **False fails.** With no real effect, about 2.5% per bench row per seed set, so about 0.06% per row on both sets. The match drop rule false-fails about 0.6% per opponent on both sets (win-rate difference standard deviation about 3.5 points at 400 matches).
- **Screens picked this candidate.** Expect its gain to shrink on fresh seeds.
- **September is the real, unseeded module** (`pokercpp_engine_base`, c057f40, sha256 e76e4da8363a82aea05d11dc3b0496a5ce2552051b8f4b71804b50c49889eead, the same file in both worktrees). September rows are paired on the hero side only, so their intervals are wider.

## Commands
The same as gate 6, with these changes. `PY` is the same python (pybind11, pokerkit, openpyxl). `BASE_WT` is the f933671 worktree, `CAND_WT` the candidate worktree.
- **Step 0:** the baseline must be f933671; `git diff --numstat f933671..HEAD` in the candidate must read `1 1 chipzen/decide.h`; the diff shows exactly the 0.62 and 0.60 lines.
- **Step 2:** the candidate engine is rebuilt with the default `tools/build_engine.sh`; the baseline engine is the already-built one. Engine hashes must differ, the september hashes must match, and `meta.impl` must read `cpu` in both check dumps.
- **Step 3:** the row script is gate 6's, except the stop rule: it exits only on an IDENTICAL station 25 bb row. The first row (station, 25 bb, seed 1910001) runs alone; the other 35 rows then run under `xargs -P 10`. Rows are saved to `$OUT/step3-rows.txt`.
- **Step 4:** gate 6's match loop with seeds 1910001 and 2010001.
- **Step 5:** gate 6's analysis with the seeds changed, rule 1b added (september 100 bb `worse` on either seed), the benefit check on station and nit at 25 bb, and the same McNemar comparison.

## Checklist
- [x] Decision rule and commands committed before any run (this file)
- [ ] Gate results record: written after the runs
- [ ] Run rows logged in `results/eval-log.xlsx`: after the runs

# #221 pre-registration: the river win model, two gates

Date: 2026-12-10. Issue #221, PR #222 (branch `yash/river-model-221`, head d293f19). The owner approved "build + test, ship only on pass". This record is committed before any gate run. Nothing below was run for a result. Style, commands and fail-closed checks follow `results/2026-12-10-126-shove15-085-preregistration.md`.

## Candidate
- **Change:** PR #222 adds `riverWinProb` and the constant `kRiverModel` (false) in `chipzen/decide.h`. With the model on, a river call/fold facing a bet is `call iff riverWinProb(...) > required`. The worry: it folds many big river bets, so a bot that bluffs big could exploit it.
- **Where it lives:** local branch `exp/river-model-on`, from d293f19 plus ONE commit that changes only `constexpr bool kRiverModel = false;` to `true;` (diff vs d293f19 is 1 line, `git diff --numstat` reads `1 1 chipzen/decide.h`). Gate 1 uses it unpushed. It is pushed only if gate 1 passes, for gate 2.
- **Baseline:** commit **6f5c472** (origin/main on 2026-12-10), a detached worktree. Model code absent.
- **Builds:** both with `tools/build_engine.sh` default (CPU, no `--metal`), `PY=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3`. The September module (sha256 e76e4da8..., from c057f40) is copied from the earlier worktree into both. Candidate engine and baseline engine hashes differ (cad30e84... base, c00f602b... cand).
- Nothing ships from this record (rule 4).

## Seeds
- **Gate 1 seeds:** 1010001 and 1020001. Bench pair k uses seed0 + k, so 1010001 to 1012000 and 1020001 to 1022000.
- **Fresh (checked 2026-12-10 at origin/main 6f5c472):**
  - `grep -rnE '(^|[^0-9])(101|102)[0-9]{4}([^0-9]|$)' results docs tools chipzen Makefile readme.md`: 0 hits.
  - A scan of every XML part (15) of `results/eval-log.xlsx` for `(101|102)[0-9]{4}` as whole numbers: 0 hits.
  - So the 1030001 and 1040001 fallback was not needed.

## Gate 1: bench no-harm
- **Rows:** aggro, loosebluff0, loosebluff50, station and reference, at 25 and 100 bb: 10 rows. Each is 2,000 seat-swapped pairs (`--hands 4000`), `--hero bot --wire live --sims 5000`, base then candidate per row, both seeds. 40 dumps (10 rows x 2 builds x 2 seeds).
- **Pairing:** `tools/paired.py CAND.json BASE.json`, so the `A - B` line is candidate minus baseline on the same deals. Verdict word: `better` when the 95% interval is entirely above 0, `worse` when entirely below, else `inconclusive`.
- **Rule (fixed by the lead):** **FAIL = any row `worse` on both seeds. PASS otherwise.** A row `worse` on one seed only is listed and reported. Rows whose two dumps have identical `results` are listed as IDENTICAL to base (no river spot changed); an IDENTICAL row is neutrality, not a stop.
- **Fail-closed:** no verdict is read until all 40 dumps exist, each of the 20 paired files holds exactly one `A - B:` line, no `ENGINE FAILED` appears anywhere, and there is no `no metadata` line. A crash means the whole set is rerun. The first dump of each build must show `meta.impl == cpu`.
- **Runs:** script `rmg/run.sh`, `xargs -P 8` (another job is using a core), under `caffeinate -i`, started at least a minute after this record is pushed.

## Gate 2: Slumbot A/B (runs only if gate 1 passes)
- **Arm B only:** branch `exp/river-model-on` (pushed after gate 1 passes), dispatched through `slumbot.yml` with `--ref`. Sessions of 1,000 hands, with the replacement rule for dead sessions. Fresh workflow run numbers, so fresh seeds. Split (corrected 2026-12-10 before any gate-2 data, by the lead): two dispatches of slumbot.yml on exp/river-model-on with `sessions=52 parallel=4 hands=1000 sims=5000` (13 sessions per job; slumbot.yml allows at most 4 jobs and 350 min per job). That is 104 sessions, all analysed, in (run, shard, session) order. A session that dies is dropped whole and replaced under a new run number. The second dispatch is sent only once the first is in_progress with 4 jobs; never dispatch while a run is pending (a newer dispatch cancels the pending one).
- **Counterfactual:** paired against the live rule (scale 1.0: call iff logged shaded equity > required) on every river call/fold facing a bet. B - live per scored hand, bb/100 over scored hands.
- **GO** when net(B - live) > 0 AND the ci95 lower bound > 0 (2,000 bootstrap resamples by hand, seed 221). Otherwise STOP.
- **Implementation check:** every logged river decision with a non-null `river_p` must be call iff `river_p > required`. A tie band of |river_p - required| <= 0.00003 is reported, not judged. Any mismatch outside it is STOP.
- **Scoring tool, read from `tools/river_cf.py` (not changed now).** `river_cf.py --score LOGS --paired S` scores arm B's logs against "S off". As-is it does not fit the model:
  1. It counts only a logged fold where `equity > req` (a fold the live rule would have called, B - A = -result). The model also calls spots the live rule folds (`equity <= req`, logged call, B - A = +call result); `paired()` ignores those, so net(B - live) would be biased low.
  2. Its check tests the logged action against `equity * S` versus `req`. For the model it must test `river_p` versus `req` (tie band 0.00003) on decisions with non-null `river_p`.
  Needed change, to land with tests first and before any Day 3-style data is read: a model mode of `--paired` that adds the call-where-live-folds term and swaps the check to `river_p`. With `S = 1.0` the rest (live rule, bootstrap, seed via `--seed 221`) is the existing path.

## Rule 4
Nothing ships from this record. Shipping needs a separate PR with the setting on, a new pins base and the full merge bar.

## Addendum (10 Dec, about 18:10 ET, before any gate-2 result was computed)
- **Sessions per shard:** `slumbot.yml` plays `sessions` per shard: each job plays all of them (seed = run*100+shard, session i uses seed*100+i). So `sessions=52 parallel=4` is 208 sessions, not 13 per job as written above.
- **Serial runs, time limit:** runs 31 and 32 ran serially (concurrency group). Run 31's shards 2-4 hit the 350-minute limit at 16:58 ET.
- **Run 31 outcome:** 108 sessions completed (shard1 1-52, shard2 1-20, shard3 1-18, shard4 1-18). Three died mid-session and are dropped whole under the existing rule: shard2 s21, shard3 s19, shard4 s19.
- **Gate 2 set:** per "104 sessions, in (run, shard, session) order", gate 2 is the first 104 completed: run 31 shard1 1-52, shard2 1-20, shard3 1-18, shard4 1-14.
- **Run 32** (seeds 3201xx to 3204xx) is outside gate 2.
- **Disclosure:** while counting, each shard's `report-01.txt` (4 sessions) was printed once. No aggregate or gate statistic was computed, and the rule above leaves no choice those numbers could steer.
- The GO/STOP rule is unchanged.

# #190 (P3) / #37 pre-registration: the river calibration screen

Date: 2026-12-07. Issues #190 (P3), #37 and #204. This record is committed and pushed before any analysis of the overnight hand data. Nothing below was run for a result. Harness work only: no change to the bot's play.

## Purpose
Close the river calibration gap. On river calls facing a bet the bot expects to win 47.1% and wins 31.6% (`results/2026-11-28-river-cf-step1.md`, 3,588 scored decisions; 47% against 31% over 2,639 showdown river calls in `results/2026-11-28-slumbot-overnight.md`). River step 1 (board-aware range, bluff share 0.33) was STOP and as miscalibrated (47.7% against 30.4%). This sprint screens cheap candidates offline, picks at most one, and sends it to a fresh Slumbot A/B.

## Data and split
- **Data:** 35 Slumbot sessions of 1,000 hands, v4.1.0, seeds 2001 to 2035 (2000 plus the session number). Files: `results/slumbot-logs/2026-11-27-night/session-01.jsonl.gz` to `session-35.jsonl.gz`. A hand record has no session field; the session is the file.
- **Data prep:** `gunzip -k` the 35 files into a scratch directory outside the repo; the tools read the plain files. The file list makes the split (`river_cf.py --train/--score` take explicit lists).
- **Tuning half:** sessions 01 to 17. **Held-out half:** sessions 18 to 35, opened only by the Day 2 replay, after the choice commit.
- **Rates:** his action rates (`range_lab.rates`) are fitted on sessions 01 to 17 only, for both halves.
- **Contamination (cannot be undone):** step 1 scored sessions 11 to 35; range-lab config A was tuned on all 35,000 hands; the 47-against-31 calibration over all 35 sessions is published. The held-out half is a screen, not a clean test. **The Day 3 A/B on fresh seeds is the real gate.**

## Fields the logs carry
One record read for keys only (session-01). Hand: action, board, bot_hole, client_pos, decisions, expected, hole, showdown, winnings. Decision: action, amount, bluff, equity, pot, range, sent, street, to_call.
- **Missing:** our stack and max_raise. So `callEndsBetting = toCall >= stack || maxRaise <= 0` (`chipzen/decide.h:203`) cannot be read from the log. **(iii-a) is not computable; only (iii-b) stays.**
- Present: raw `equity` (on the river realization is 1, so logged equity is the value `shaded` takes), `pot` (includes his bet), `to_call`.

## Candidates
- **(i) Bluff share B** in river_cf's board-aware model, grid {0.20, 0.10, 0.05} (0.33 is step 1's value; 0 is not a grid point, because at 0 `p_action` reverts to the old non-polarised curve). Tuning-half analysis only. **Not eligible for selection:** the engine cannot take it this sprint (the weighted range is river step 2), and its held-out data is contaminated (step 1 scored it at 0.33 on 11 to 35). Its results feed river step 2.
- **(ii) River-only call narrowing F:** the formula at `decide.h:190-191`, `range = max(0.05, base * F^c)` with c his counted calls, applied on the river only. Grid {0.8, 0.6, 0.4}. Source: #139 built the option and the #85 gate (`results/2026-11-26-85-call-narrow-preregistration.md`) tested the single value 0.6; no other value has been tested, so 0.8 and 0.4 bracket it and are my choice, not from a gate. **Eligible only if** (a) it is implemented before the choice commit and (b) its neutral check passes. Otherwise it is not eligible; that is not a failure.
- **(iii) River call-equity scale S**, a new constant, separate from `equityRealization` and `realizationScale`. Grid {0.90, 0.80, 0.70, 0.60}.
  - **(iii-a)** (S only when the call does not end betting): not computable from the logs, see above. Dropped.
  - **(iii-b)** S applies to every river call facing a bet.
  - **The rule.** The engine's call test is `decide.h:255`: `if (shaded <= d.required) { d.action = "fold"; ... }`, with `d.required = toCall / (pot + toCall)`. A logged river call facing a bet becomes a fold when `equity * S <= to_call / (pot + to_call)` (same operator: fold when less than or equal). It never turns a fold into a call. Raises are untouched (judged on raw `equity >= 0.75`, `decide.h:258`). Logged `to_call` may be the uncapped value; the tool uses it as logged.

## Metrics (as `tools/river_cf.py` computes them)
Scored decisions are river decisions with `to_call > 0` where the logged action was call or fold; raises are counted, not scored.
- **Switch score:** fold to call gains +P if we win, -C if we lose, (P-C)/2 on a tie; call to fold is the negative. P is the pot including his bet, C the call. Win is decided by the two hands on the full board (`hole`, `bot_hole`), not by the showdown flag.
- **Net chips:** sum over scored hands of the switch scores. **ci95:** bootstrap over scored hands, 2,000 resamples, in bb/100 of scored hands (not per decision). Seed 190.
- **Calibration gap:** on river calls facing a bet, mean predicted equity minus win rate (a tie counts half), in points, for the logged bot and for the candidate, on the same decisions. Reported, not gated.

## Neutral checks (a failure is a tool bug: STOP for that candidate)
1. B = 0.33 with step 1's own sets (train 1 to 10, score 11 to 35) reproduces step 1's published numbers exactly: net -37,302 chips, 883 fold-to-call and 25 call-to-fold switches, 3,588 scored, 382 raises.
2. S = 1.0 gives 0 switches.
3. F = 1.0 reproduces at least 95% of the logged river call/fold actions on sessions 1 to 17. The exact enumeration differs from the 5,000-sim Monte Carlo, so some flips are noise.

## Choice rule (tuning half)
On sessions 01 to 17, among eligible points (all of (ii) and (iii-b)), take the one with the largest net chips. Ties go to the one with fewer switched decisions. If no eligible point has net > 0, **STOP**, with no held-out replay. The single choice is committed and pushed before any held-out replay. Only the metrics above, each grid point run once, are read from the tuning half; nothing from sessions 18 to 35.

## Day 2 held-out replay (sessions 18 to 35)
**GO** when net chips > 0 AND `ci95[0] > 0`. Otherwise STOP. The calibration gap is reported, not gated. The sprint plan said "the gap halves"; that is dropped because folding the worst calls shrinks the gap mechanically, so it cannot separate a good rule from a crude one.

## Day 3 A/B
- Arm A = main; arm B = a branch with the chosen setting on. Both are dispatched through `slumbot.yml` at the same time. Seeds are fresh by construction: the workflow derives them from the run number, which only increases. No seed_base input.
- **Primary:** luck-adjusted bb/100 difference B minus A with its 95% CI; "B better" when the lower bound > 0. **Secondary:** the river calibration gap per arm.
- **Sessions per arm:** from #190 P1's SD ratio, written in a commit before Day 3.

## Conditions for turning it on by default (Yash decides; listed only)
B better in the A/B; a bench no-harm check against aggro and reference at 15 and 100 bb on fresh bench seeds checked against the ledger before running (no row's paired-difference CI entirely below 0); a new pins base; the image gate; a new tarball name.

## Fail closed
Any analysis error, missing file or missing data means STOP. No reruns with tweaks, no second grid.

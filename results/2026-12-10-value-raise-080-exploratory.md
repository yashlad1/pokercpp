# Value-raise 0.80 exploratory (stop)

Date: 2026-12-10. Related to #126 work on the 0.85 main. **Exploratory, not a gate.** Nothing here ships and no decision rule of a gate applies; the bar below was fixed before the run only to decide whether to go on.

## Candidate and runs
- **Candidate:** two lines in `chipzen/decide.h` on 6f5c472, local commit e966cc7, never pushed. Lines 259 and 265, `0.75` to `0.80`:
  - `-    const bool riverRaise = board.size() == 5 && equity >= 0.75 &&`
  - `+    const bool riverRaise = board.size() == 5 && equity >= 0.80 &&`
  - `-    if (equity >= 0.75) {`
  - `+    if (equity >= 0.80) {`
- **Baseline:** 6f5c472. Engine hashes: base cad30e84622c1f3e791dcdcb47f983fe3f2b18cc30aa49df1ae1e4092effc7d9, candidate 45c1702baceaf280ef02ffcc77308de01cd0edd46a01cd4d61e1f059a3775bf9 (python 3.13 at `/Library/Frameworks/Python.framework/Versions/3.13/bin/python3`).
- **Runs:** seed0 950001; 9 opponents (reference, nit, station, aggro, maniac, loosebluff0, loosebluff50, loosepassive, september) at 15, 25 and 100 bb; `--hero bot --wire live --sims 5000 --hands 4000` (2,000 seat-swapped pairs); 27 paired lines, candidate minus baseline.
- **Run times (Eastern):** 10:46:14 to 10:55:49 (bench ended 10:55:48).

## The bar, fixed beforehand
Move on to the seeds 970001 and 990001 only if no row is `worse` and at least one of aggro, maniac or loosebluff (loosebluff0 or loosebluff50) at 25 or 100 bb is `better`.

## Result: STOP
- No row is `worse`.
- No target row is `better` (aggro, maniac, loosebluff0 and loosebluff50 at 25 and 100 bb are all `inconclusive`; maniac is 0.0 everywhere, the rule never fires).
- So the bar is not met: stop. Seeds 970001 and 990001 stay unused.
- For the record, one non-target row is `better`: september at 15 bb (+5.2, unadjusted, not part of the bar, one of 27 looks).

## All 27 paired lines
Verbatim `A - B:` lines from `paired-*.txt`, bb/100, unadjusted 95% intervals.

| opponent | 15 bb | 25 bb | 100 bb |
|---|---|---|---|
| reference | `A - B: +0.2 bb/100   95% CI [-0.2, +0.6]   inconclusive` | `A - B: +0.2 bb/100   95% CI [-0.2, +0.6]   inconclusive` | `A - B: +0.2 bb/100   95% CI [-0.2, +0.6]   inconclusive` |
| nit | `A - B: -0.5 bb/100   95% CI [-1.1, +0.2]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: -2.6 bb/100   95% CI [-6.6, +1.4]   inconclusive` |
| station | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` |
| aggro | `A - B: +0.5 bb/100   95% CI [-1.3, +2.3]   inconclusive` | `A - B: -0.2 bb/100   95% CI [-5.9, +5.5]   inconclusive` | `A - B: -19.0 bb/100   95% CI [-41.1, +3.0]   inconclusive` |
| maniac | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` |
| loosebluff0 | `A - B: -0.5 bb/100   95% CI [-1.3, +0.3]   inconclusive` | `A - B: -0.8 bb/100   95% CI [-2.0, +0.4]   inconclusive` | `A - B: -0.8 bb/100   95% CI [-1.9, +0.2]   inconclusive` |
| loosebluff50 | `A - B: +1.3 bb/100   95% CI [-0.1, +2.6]   inconclusive` | `A - B: +0.8 bb/100   95% CI [-2.5, +4.1]   inconclusive` | `A - B: +0.5 bb/100   95% CI [-3.0, +4.0]   inconclusive` |
| loosepassive | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` | `A - B: +0.0 bb/100   95% CI [+0.0, +0.0]   inconclusive` |
| september | `A - B: +5.2 bb/100   95% CI [+1.0, +9.3]   better` | `A - B: -3.9 bb/100   95% CI [-9.1, +1.3]   inconclusive` | `A - B: +8.2 bb/100   95% CI [-4.3, +20.8]   inconclusive` |

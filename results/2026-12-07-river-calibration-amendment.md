# River calibration screen: amendment to the gates (7 Dec 2026)

Issue #190. Approved by Yash on 7 Dec 2026 at about 12:40 ET, **before any held-out replay**: no file from sessions 18 to 35 had been read for this sprint's choice. It amends [2026-12-07-river-calibration-preregistration.md](2026-12-07-river-calibration-preregistration.md). The choice itself (S = 0.60, scope iii-b) is in [2026-12-07-river-calibration-tuning.md](2026-12-07-river-calibration-tuning.md) and does not change.

## Held-out replay (sessions 18 to 35) is a direction check
- **GO** when the `scale` key's net chips > 0. The ci95 is reported, not gated.
- **Reason:** 18 sessions are too few. The tuning half-width at 17 sessions was about 55 bb/100 of scored hands, and the held-out half was partly seen by step 1 (it scored sessions 11 to 35). The strict test moves to fresh data, below.
- **STOP on held-out** means no next candidate: (i) is ineligible and (ii) was never built. It means a new preregistered round on fresh data, not a second look at sessions 18 to 35.

## Day 3 is replaced by a paired check on fresh hands
- **Arm B only:** the engine with the river call scale at 0.60, built from an experiment branch with that default, dispatched through `slumbot.yml` with `--ref`: 6 parallel jobs of 17 sessions, 102 sessions of 1,000 hands. Seeds are fresh by construction (workflow run numbers only increase).
- **Implementation check:** on every river decision facing a bet in B's logs, a raise with raw equity >= 0.75 is fine (the raise path). Otherwise the logged action must be fold if and only if `equity * 0.60 <= to_call / (pot + to_call)`. Any mismatch means STOP, an engine bug. More than 1% of scored decisions lacking `bot_hole` also means STOP.
- **Primary measure:** the paired counterfactual on B's own hands. A is "S off": fold if and only if `equity <= to_call / (pot + to_call)`. Net(B - A) is the chip gain from B's folds where A would have called.
- **GO** when net(B - A) > 0 AND the bootstrap ci95 lower bound > 0 (2,000 resamples over scored hands, seed 190, bb/100 of scored hands). Otherwise STOP.
- **Secondary, report only:** B's luck-adjusted bb/100 against the 35 overnight v4.1.0 sessions (unpaired), and B's river calibration.
- **Tooling:** a small `river_cf.py` option that can turn a logged fold into a call under the rule, written tests first, lands before any Day 3 data is read.

## Unchanged
The conditions for turning it on by default (Yash decides): B better, a bench no-harm check against aggro and reference at 15 and 100 bb on fresh seeds, a new pins base, the image gate, a new tarball name. Fail closed: any analysis error or missing data means STOP, no reruns with tweaks.

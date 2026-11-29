# River step 1: exact offline score of river call/fold decisions (28 Nov 2026)

Issue #204, step 1 of the river fix. Analysis only; the bot's play does not change.

## Question
Would the range lab's board-aware weighted range (config A: k 8, alpha 0.3, eps 0.15, prior steepness 4, bluff share 0.33) have made better river call/fold decisions against Slumbot than the bot did?

## Method
- **The tool:** `tools/river_cf.py` at 6bbb527.
- **Data:** the 35 overnight Slumbot sessions of 27-28 Nov (v4.1.0, 1,000 hands each). His action rates come from sessions 1-10 only, and sessions 11-35 are scored.
- **What is scored:** every river decision facing a bet where the bot called or folded. Slumbot shows his cards, so a switched decision is scored exactly:
  - a call instead of a fold gains +P if we win, −C if we lose, and (P − C)/2 on a tie;
  - a fold instead of a call gains the negative of that.
  Here P is the pot including his bet and C is our call.
- **The model's rule:** call when the weighted equity is at least C/(P + C).
- **Bootstrap:** 2,000 resamples over the scored hands, seed 204.
- **Pre-registered rule (on #204 before the run):**
  - go if the full variant's net is positive AND its 95% lower bound is above 0;
  - inconclusive if the net is positive but the interval includes 0;
  - stop if the net is at most 0.
- **Counts were checked before the result was read:** an independent count from the logs alone expected 3,588 scored decisions and 382 raises left unscored, and the tool reported exactly those. No scored hand lacked his cards.

## Result: STOP

| Variant | Decisions scored | Fold → call | Call → fold | Net chips | Net bb/100 (scored hands) | 95% interval |
|---|---|---|---|---|---|---|
| full | 3,588 | 883 (24.6%) | 25 (0.7%) | −37,302 | −10.4 | −45.2 to +28.4 |
| river-only | 3,588 | 699 (19.5%) | 27 (0.8%) | −48,622 | −13.6 | −49.6 to +26.1 |

The full variant's net is negative, so by the pre-registered rule step 2 (the engine change) does not start.

## Calibration on river calls

| Who calls | Mean predicted win chance | Actual win rate |
|---|---|---|
| The bot, as logged | 47.1% | 31.6% |
| The model, full variant | 47.7% | 30.4% |
| The model, river-only | 45.0% | 31.0% |

## Reading (not pre-registered)
- The board-aware range does not fix the river miscalibration. It moves the bot the wrong way: it would turn about one scored decision in four from a fold into a call, and those extra calls lose overall.
- Both the bot and the model think they are ahead about 47% of the time when calling a river bet, but win only about 31%. Against Slumbot, river bets are stronger than either range assumes.
- A guess, untested: the bluff share in config A (0.33) is the cause. It improved how well the lab's range predicts the hand Slumbot shows, but a better shape over his whole range doesn't make the call/fold boundary more accurate.
- Any next step, such as a range with fewer bluffs or the existing call-narrowing knob, needs a new pre-registered test.

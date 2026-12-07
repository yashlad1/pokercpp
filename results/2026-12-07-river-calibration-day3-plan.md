# River calibration screen: Day 3 run plan (7 Dec 2026)

Issue #190. Approved by Yash on 7 Dec 2026 at 14:23 ET, before any Day 3 session was played. It corrects the implementation check in [the amendment](2026-12-07-river-calibration-amendment.md) and fixes the run split. The GO rule does not change.

## Corrected implementation check
On every river decision facing a bet in arm B's logs:
- A logged raise passes at any equity. Both arms raise the same way: the 0.75 raise and the short-stack shove (stack <= 10 bb, raw equity >= 0.55) skip the scaled fold test.
- A call or fold with |equity × 0.60 − to_call / (pot + to_call)| <= 0.60 × 0.00005 is ambiguous: counted and reported, not judged. The logged equity is the engine's full value, so this only covers exact ties.
- Every other call or fold must be a fold if and only if equity × 0.60 <= to_call / (pot + to_call). Any mismatch means STOP.
- More than 1% of checked decisions without `bot_hole` means STOP (unchanged).

Tool: `tools/river_cf.py --paired 0.60` (PR #220). It was validated on the 35 overnight v4.1.0 sessions, which played with the scale off:
- `--paired 1.0` gave 0 mismatches, 0 ambiguous and 0 without `bot_hole` in 5,016 checked decisions;
- `--paired 0.6` gave 1,304 mismatches (the calls S = 0.60 would fold), so the check can fail;
- 0 of the 559 river raises facing a bet had equity below 0.75.

## Run split
- 102 sessions of 1,000 hands, arm B only. They are built from the experiment branch `exp/river-scale-060-190`: main with `kRiverCallScale = 0.60`, nothing else.
- The sessions run as 17 jobs of 6 sessions, in three waves of at most 6 jobs: dispatches of 4 + 2 shards, 4 + 2, then 4 + 1.
  - Reason: a dispatch allows at most 4 shards. 17 sessions in one job would risk the 350-minute timeout, at 12 to 19 minutes per session.
  - Seeds are run number × 100 + shard, fresh by construction.
- **Sessions that don't finish:** a session that dies partway is dropped whole, along with the sessions its job no longer plays. New sessions under new run numbers replace them until 102 complete sessions exist. If more complete, the first 102 in (run number, shard, session) order count.
- **The smoke:** 1 session comes first and is not one of the 102. It is read only after PR #220 merges. It must show all three of these, or the run stops before the 102:
  - the engine build equal to the branch head;
  - at least one logged river fold with equity above the price (the scale is live);
  - 0 mismatches.

## Analysis (unchanged)
- **The command:** `river_cf.py --paired 0.60 --score <the 102 session logs> --seed 190`.
- **GO:** net(B − A) > 0 and a ci95 lower bound > 0, in bb/100 of scored hands with 2,000 resamples. Otherwise STOP.
- **Report only:** B's luck-adjusted bb/100 against the 35 overnight sessions, and B's river calibration.
- **Fail closed:** any analysis error means STOP, with no reruns with tweaks.

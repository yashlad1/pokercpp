# Open-wider-above-15 pre-registration: the open-check 0.45 candidate, gate 6

Date: 2026-12-10. This is a one-line candidate on the current main, tested with the runs, fail-closed checks and commands of `results/2026-12-10-126-shove15-085-preregistration.md`, changed only in the baseline, the candidate, the seeds, the benefit rule and the identity check. The rules were fixed by the lead at 14:09 ET, before any gate run. This record is committed and pushed before any gate run. Nothing below was run for a result.

## Candidate and baseline
- **Change:** in `chipzen/decide.h` (the preflop open check, line 226) `... toCall < bb && bb > 0 && equity >= kOpenEq) {` becomes `... toCall < bb && bb > 0 && equity >= (stackInBB > 15.0 ? 0.45 : kOpenEq)) {`. `kOpenEq` stays 0.50. The bot opens a little wider (raw equity 0.45 instead of 0.50) when the stack is above 15 big blinds; at 15 bb and below nothing changes.
- **Where it lives:** a local branch `exp/open45-gate`, one commit on f09c539 with the message `exp: kOpenEq 0.45 above 15 bb (gate 6, never pushed)`, changing only that line (`git diff --numstat f09c539..HEAD` reads `1 1 chipzen/decide.h`). Never pushed. Nothing ships from this record.
- **Baseline:** commit **f09c539** (origin/main on 2026-12-10), in its own detached worktree.
- **Engine build:** both engines use `tools/build_engine.sh`'s default, no `--metal` (the CPU path the shipped image runs). Step 2 checks that `meta.impl` reads `cpu` in the first dump of each build.
- **Order:** the runs start at least 60 s after this record is pushed. The Mac must be on AC power.

## Seeds and looks
- **Gate seeds:** 1510001 and 1610001. Bench pair k uses seed0 + k, so 1510001 to 1512000 and 1610001 to 1612000. Match pair m uses seed0 + m, so 1510001 to 1510200 and 1610001 to 1610200.
- **Fresh (checked 2026-12-10 at origin/main f09c539).** The check looked for 1510001, 1610001 and anything of the form 151xxxx or 161xxxx:
  - `git grep` over origin/main, and a grep over `results/` and `tools/`, for the number standing alone (not inside a longer digit or letter run): 0 hits. Without that guard, a plain pattern finds only fragments inside a hex hash in a live log and inside a stored number (`841513302` in a solver baseline); neither is a seed. The exact strings 1510001 and 1610001: 0 hits.
  - A scan of every XML part of `results/eval-log.xlsx` as on origin/main: no cell holds a seed of this form; the only 151xxxx or 161xxxx digit runs are inside the fractional part of a timestamp (`46350.9615162037`), not a seed.
- **Looks counted.** This is the third look at "open wider": two exploratory screens (seeds 1110001 and 1310001), then this gate. The intervals here are unadjusted 95% intervals.

## Runs
- **Bench, per build and seed set:** reference, nit, station, aggro, maniac and september, at 15, 25 and 100 bb. That is 18 runs. Each is 2,000 seat-swapped pairs (`--hands 4000`), `--hero bot --wire live --sims 5000`.
- **Match, per build and seed set:** reference and september, 200 pairs each (400 matches), `--hand-cap 1000`, the default schedule ("live Chipzen steps every 20 hands", 100 bb stack, big blind 100 stepping 100, 150, 200, 300, 400, 600, 800), `--hero bot --wire live --sims 5000`.
- **Totals:** 72 bench dumps (18 runs x 2 builds x 2 seeds) and 8 match dumps.
- **Cost:** about 65 minutes in all.

## Decision rules (fixed now)
Every comparison is candidate minus baseline on the same deals. The commands pass the candidate dump first, so `tools/paired.py`'s `A - B` line is candidate minus baseline. The verdict word is `better` when the 95% interval is entirely above 0, `worse` when entirely below 0, else `inconclusive`.

1. **Bench harm.** A row is one (opponent, stack) pair. A row fails when its paired `A - B` interval is entirely below 0 (`worse`) on both seed sets. Any failing row parks the candidate.
2. **Match harm.** Win rate is wins over 400 matches, from the `vs X k/n` line. Drop is candidate win rate minus baseline win rate, in points. Fails if the drop is worse than -5 points on both seed sets, against reference or against september. `match.py --compare` (McNemar) is reported but does not gate.
3. **Benefit (gating).** Reference at 25 bb and nit at 25 bb each have their paired `A - B` interval entirely above 0 (`better`) on both seed sets. Both are required.
4. **Outcome.** Pass = no fail under rules 1 or 2, and rule 3 holds. A pass is recorded only; shipping is the owner's separate decision. A fail parks the candidate with its numbers.
5. **No peeking; fail closed.** No result number is read until all 80 dumps exist. The `bench.py` and `match.py` output go to log files under `$OUT`, with no `tee`; the person running sees only `IDENTICAL` or `different` and exit codes until then. A crash means the whole set is rerun from step 2. A `paired.py` "no metadata" warning counts as a failed pairing and also means a rerun. Step 5 fails closed: no verdict is read unless all 36 paired files hold exactly one `A - B:` line each and all 8 match logs exactly one `vs ` line each.

**Identity check.**
- **At 15 bb** the candidate must not change play. A `different` row at 15 bb (not september) means the change leaked, and it stops everything.
- **At 25 bb** the change must take. An IDENTICAL row at 25 bb (not september) means it did not, and it stops everything.
- **At 100 bb** the result, IDENTICAL or different, is recorded and does not stop the run.
- September rows are unseeded, so two runs differ whatever the candidate does; the other five opponents carry the check.

## What the rules can and cannot see
- **Benefit rule is narrow.** Only reference and nit at 25 bb can pass it; station, aggro and maniac rows are checked for harm only. A candidate that helps elsewhere but not on those two fails.
- **Half-widths.** Rows of this size (2,000 pairs) have 95% half-widths of roughly 1 to 3 bb/100 against reference and nit and much wider against station, aggro and maniac; the 100 bb aggro and maniac rows can only fail on a very large loss. These sizes come from earlier gates and are not remeasured here.
- **False fails.** With no real effect anywhere, about 2.5% per bench row per seed set, so about 0.06% per row on both sets. The match drop rule false-fails about 0.6% per opponent on both sets (win-rate difference standard deviation about 3.5 points at 400 matches).
- **Two earlier screens.** The exploratory screens (seeds 1110001 and 1310001) picked this candidate; expect its gain to shrink on fresh seeds.
- **September is the real, unseeded module** (`pokercpp_engine_base`, c057f40). September rows are paired on the hero side only, so their intervals are wider.

## Commands
Each step is a script run with `bash`, so `exit` stops the run. Set these once. The September module is copied from an already built one whose sha256 must be e76e4da8363a82aea05d11dc3b0496a5ce2552051b8f4b71804b50c49889eead; the same file goes into both worktrees. The same `$PY` (pybind11, pokerkit and openpyxl installed) is used for every command.

```
PY=<python with pybind11 and pokerkit>
BASE_WT=<worktree of the baseline commit>
CAND_WT=<worktree of the local open-wider branch, one commit on f09c539>
OUT=<new empty directory for dumps and logs>
OPPS="reference nit station aggro maniac september"
```

**Step 0, preconditions.** Stops if any check fails.
```
[ "$(git -C $BASE_WT rev-parse --short=7 HEAD)" = f09c539 ] || { echo "baseline is not f09c539"; exit 1; }
git -C $CAND_WT diff --stat f09c539..HEAD                                        # chipzen/decide.h only, 1 line changed
[ "$(git -C $CAND_WT diff --numstat f09c539..HEAD)" = "$(printf '1\t1\tchipzen/decide.h')" ] || { echo "candidate diff is not the one line"; exit 1; }
git -C $CAND_WT diff -U0 f09c539..HEAD | grep '^[-+] '                           # shows exactly the 10.0 line and the 15.0 line
grep -n 'stackInBB <= ' $BASE_WT/chipzen/decide.h $CAND_WT/chipzen/decide.h      # 10.0 in the baseline, 15.0 in the candidate
grep -n 'kPreflopRealization =' $BASE_WT/chipzen/decide.h $CAND_WT/chipzen/decide.h   # equal in both (0.85)
for WT in $BASE_WT $CAND_WT; do grep -c -- '--wire' $WT/tools/match.py; done    # both must be 1 or more
```

**Step 1, the September module, built once and copied.** Two separate builds hash differently (observed on 26 Nov), so the same file goes into both worktrees.
```
T=$(mktemp -d)
git -C $BASE_WT archive c057f40 chipzen montecarlo model | tar -x -C $T
sed -i.bak 's/PYBIND11_MODULE(pokercpp_engine,/PYBIND11_MODULE(pokercpp_engine_base,/' $T/chipzen/pokercpp_engine.cpp
EXT=$($PY -c 'import sysconfig;print(sysconfig.get_config_var("EXT_SUFFIX"))')
( cd $T && clang++ -std=c++17 -O2 -shared -fPIC -undefined dynamic_lookup $($PY -m pybind11 --includes) \
  chipzen/pokercpp_engine.cpp montecarlo/MonteCarloSimulator.cpp model/advanced_hand_evaluator.cpp model/card.cpp model/deck.cpp \
  -o $OUT/pokercpp_engine_base$EXT )
cp $OUT/pokercpp_engine_base$EXT $BASE_WT/chipzen/ && cp $OUT/pokercpp_engine_base$EXT $CAND_WT/chipzen/
```

**Step 2, rebuild each engine right before the runs, then check provenance.** The default build, no `--metal`.
```
modpath() { (cd / && PYTHONPATH=$1/chipzen $PY -c "import $2;print($2.__file__)"); }   # run from / so the current directory (step 1 writes the base .so into $OUT) is not on sys.path
for WT in $BASE_WT $CAND_WT; do (cd $WT && PY=$PY tools/build_engine.sh) || exit 1; done
for M in pokercpp_engine pokercpp_engine_base; do for WT in $BASE_WT $CAND_WT; do
  echo "$M $WT $(modpath $WT $M)"; shasum -a 256 "$(modpath $WT $M)" || exit 1
done; done                                    # record all four; engine hashes must differ, base hashes must match
for L in base cand; do                        # september must import; the dump shows the build is CPU
  WT=$BASE_WT; [ $L = cand ] && WT=$CAND_WT
  (cd $WT && $PY tools/bench.py --hero bot --wire live --sims 100 --vs september --hands 2 --seed0 1 --dump $OUT/check-$L.json) > $OUT/check-$L.log 2>&1 || exit 1
  $PY -c "import json,sys; sys.exit(json.load(open(sys.argv[1]))['meta']['impl'] != 'cpu')" $OUT/check-$L.json || { echo "$L is not cpu"; exit 1; }
done
```
Stop if the two engine hashes are equal, the two base hashes differ, a printed module path is outside its own worktree, the september check fails, or `meta.impl` is not `cpu`.

**Step 3, bench runs, with the identity check inside each row.** A row runs the baseline, then the candidate, then compares the two `results` lists and prints only `IDENTICAL` or `different`, never a number. The `bench.py` output goes to `$OUT/bench-*.log`. Any failing command stops everything, and so does a `different` row at 15 bb (not september) or an IDENTICAL row at 25 bb (not september). At 100 bb either result is printed and the run continues. The first row (reference, 15 bb, seed 1510001) runs alone, so a bad setup stops early. Then the other 15 bb rows (both seeds) run under `xargs -P` with at most 10 jobs and must all finish before the 25 and 100 bb rows start, so a leak at 15 bb stops the run before the long grid. Every pair is seeded from seed0 + k, so job order does not change the dumps (the september rows are unseeded either way). The printed rows are saved to `$OUT/step3-rows.txt`.
```
cat > $OUT/row.sh <<'EOS'
#!/bin/bash
set -e; trap 'exit 255' ERR          # any failure makes xargs stop launching new rows
o=$1; st=$2; SEED=$3
for pair in "base:$BASE_WT" "cand:$CAND_WT"; do
  L=${pair%%:*}; WT=${pair#*:}
  (cd $WT && $PY tools/bench.py --hero bot --wire live --sims 5000 --vs $o --stack $st --hands 4000 --seed0 $SEED \
     --dump $OUT/$L-$o-$st-$SEED.json) > $OUT/bench-$L-$o-$st-$SEED.log 2>&1
done
r=$($PY -c "import json,sys; a,b=(json.load(open(p))['results'] for p in sys.argv[1:]); print('IDENTICAL' if a==b else 'different')" $OUT/cand-$o-$st-$SEED.json $OUT/base-$o-$st-$SEED.json)
echo "$o $st $SEED $r"
if [ "$r" = different ] && [ "$st" = 15 ] && [ "$o" != september ]; then exit 255; fi   # the change leaked into 15 bb
if [ "$r" = IDENTICAL ] && [ "$st" = 25 ] && [ "$o" != september ]; then exit 255; fi   # the change did not take at 25 bb
exit 0
EOS
chmod +x $OUT/row.sh; export PY BASE_WT CAND_WT OUT
date -u > $OUT/step3-start.txt
$OUT/row.sh reference 15 1510001 >> $OUT/step3-rows.txt || exit 1
for st in 15 "25 100"; do
  for SEED in 1510001 1610001; do for s1 in $st; do for o in $OPPS; do echo $o $s1 $SEED; done; done; done \
    | grep -vx 'reference 15 1510001' | xargs -P 10 -L 1 $OUT/row.sh >> $OUT/step3-rows.txt || exit 1
done
date -u > $OUT/step3-end.txt
```

**Step 4, match runs** (`--hand-cap 1000` is the default and is written out; the schedule is the default "live Chipzen steps every 20 hands"). Output goes to the `.txt` logs, with no `tee`; only the exit code is seen.
```
set -e
for SEED in 1510001 1610001; do
 for pair in "base:$BASE_WT" "cand:$CAND_WT"; do
  L=${pair%%:*}; WT=${pair#*:}
  for o in reference september; do
   (cd $WT && $PY tools/match.py --matches 200 --vs $o --hero bot --wire live --sims 5000 --hand-cap 1000 --seed0 $SEED \
      --dump $OUT/match-$L-$o-$SEED.jsonl) > $OUT/match-$L-$o-$SEED.txt 2>&1
  done
 done
done
```

**Step 5, analysis, only after every dump exists. It fails closed.** `paired.py` reports "cannot pair" to stderr through `sys.exit`, so its output is captured with `2>&1`, and nothing is read until the files are checked.
```
[ $(ls $OUT/base-*.json $OUT/cand-*.json | wc -l) = 72 ] && [ $(ls $OUT/match-*.jsonl | wc -l) = 8 ] || { echo "dumps missing"; exit 1; }
for SEED in 1510001 1610001; do for st in 15 25 100; do for o in $OPPS; do
  $PY $CAND_WT/tools/paired.py $OUT/cand-$o-$st-$SEED.json $OUT/base-$o-$st-$SEED.json > $OUT/paired-$o-$st-$SEED.txt 2>&1 || true
done; done; done
[ $(ls $OUT/paired-*.txt | wc -l) = 36 ] || { echo "paired files missing"; exit 1; }
for f in $OUT/paired-*.txt; do [ $(grep -c '^A - B:' $f) = 1 ] || { echo "cannot pair: $f"; exit 1; }; done   # exactly one A - B line each
[ $(ls $OUT/match-*.txt | wc -l) = 8 ] || { echo "match logs missing"; exit 1; }
for f in $OUT/match-*.txt; do [ $(grep -c '^vs ' $f) = 1 ] || { echo "no result line: $f"; exit 1; }; done    # exactly one vs line each
grep -l 'no metadata' $OUT/paired-*.txt && { echo "no metadata, rerun"; exit 1; }                             # must print nothing
# only now are verdicts read
for st in 15 25 100; do for o in $OPPS; do
  grep -q 'worse$' $OUT/paired-$o-$st-1510001.txt && grep -q 'worse$' $OUT/paired-$o-$st-1610001.txt && echo "GATE FAIL $o $st"
done; done                                                  # rule 1: any line printed fails the gate
for SEED in 1510001 1610001; do for o in reference september; do
  c=$(awk '/^vs /{split($3,a,"/"); print 100*a[1]/a[2]}' $OUT/match-cand-$o-$SEED.txt)
  b=$(awk '/^vs /{split($3,a,"/"); print 100*a[1]/a[2]}' $OUT/match-base-$o-$SEED.txt)
  echo "$o $SEED drop(cand-base) $($PY -c "print(round($c-$b,1))")"
done; done                                                  # rule 2: fail if below -5 on both seeds for one opponent
for o in reference nit; do
  grep -q 'better$' $OUT/paired-$o-25-1510001.txt && grep -q 'better$' $OUT/paired-$o-25-1610001.txt || echo "BENEFIT MISS $o 25"
done                                                        # rule 3: any line printed fails the benefit check
for SEED in 1510001 1610001; do for o in reference september; do
  $PY $CAND_WT/tools/match.py --compare $OUT/match-cand-$o-$SEED.jsonl $OUT/match-base-$o-$SEED.jsonl   # McNemar, reported only
done; done
```
Rule 4 then reads: pass means no `GATE FAIL` line, no drop worse than -5 on both seeds for the same opponent, and no `BENEFIT MISS` line.

## Checklist
- [x] Decision rule and exact commands committed before any run (this file)
- [ ] Gate results record: written after the runs
- [ ] Run rows logged in `results/eval-log.xlsx`: after the runs

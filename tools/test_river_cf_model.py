#!/usr/bin/env python3
"""Black-box tests for river_cf.py --paired-model (#221). Written from the spec only.

Arm B's own logs (river win model on) are scored against live rule A (call iff equity > req).
Default decision: pot 2400, to_call 2000, req = 2000/4400 = 0.454545.
"""
import json
import pathlib
import subprocess
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from river_cf import bootstrap  # noqa: E402
from test_river_cf import (CALL_BIG, FH_BOARD, FOLD_BIG, PRE, QUADS, ROYAL, TOOL,  # noqa: E402
                           hand, write_log)

WIN = (["As", "Ac"], ["8c", "8d"], QUADS)      # we win
LOSE = (["Ah", "Ad"], ["9s", "2h"], FH_BOARD)  # we lose
TIE = (["2c", "3d"], ["4c", "5d"], ROYAL)
RAISE = PRE + "kb2000b6000f"
OFF = object()  # river_p key absent
EMPTY = {"mismatches": 0, "ambiguous": 0, "missing_river_p": 0, "missing_bot_hole": 0}


def mk(action, deal, equity, river_p=OFF, pot=2400, to_call=2000, bot_hole="keep"):
    h = hand(action, *deal)
    d = h["decisions"][-1]
    d.update(equity=equity, pot=pot, to_call=to_call)
    if river_p is not OFF:
        d["river_p"] = river_p
    if bot_hole != "keep":
        h["bot_hole"] = bot_hole
    return h


def run(d, hands, *flags):
    score = write_log(d, "score.jsonl", hands)
    return subprocess.run([sys.executable, str(TOOL), "--score", score, "--seed", "1", *flags],
                          capture_output=True, text=True)


def pm(d, hands):
    out = pathlib.Path(d) / "o.json"
    r = run(d, hands, "--paired-model", "--out", str(out))
    assert r.returncode == 0, r.stderr[-400:]
    rep = json.loads(out.read_text())
    assert len(rep) == 1  # key name not pinned by the spec
    return next(iter(rep.values()))


# B called, A folds (equity 0.4 <= req): +res
@pytest.mark.parametrize("deal,chips", [(WIN, 2400), (LOSE, -2000), (TIE, 200)])
def test_call_where_live_folds(tmp_path, deal, chips):
    p = pm(tmp_path, [mk(CALL_BIG, deal, 0.4, 0.6)])
    assert (p["n_scored"], p["switch_call_where_live_folds"], p["switch_fold_to_call"]) == (1, 1, 0)
    assert p["net_chips"] == chips
    assert p["net_bb_per_100"] == pytest.approx(chips)
    assert p["check"] == EMPTY


# B folded, A calls (equity 0.7 > req): -res
@pytest.mark.parametrize("deal,chips", [(LOSE, 2000), (WIN, -2400), (TIE, -200)])
def test_fold_to_call(tmp_path, deal, chips):
    p = pm(tmp_path, [mk(FOLD_BIG, deal, 0.7, 0.3)])
    assert (p["n_scored"], p["switch_call_where_live_folds"], p["switch_fold_to_call"]) == (1, 0, 1)
    assert p["net_chips"] == chips
    assert p["check"] == EMPTY


def test_agreement_is_zero(tmp_path):
    hs = [mk(CALL_BIG, WIN, 0.7, 0.6), mk(FOLD_BIG, LOSE, 0.4, 0.3)]
    p = pm(tmp_path, hs)
    assert p["n_scored"] == 2 and p["net_chips"] == 0
    assert p["switch_call_where_live_folds"] == 0 and p["switch_fold_to_call"] == 0
    assert p["check"] == EMPTY


def test_equity_equal_req_is_live_fold(tmp_path):
    # pot 3, to_call 1: req = 0.25 exactly; equity <= req -> A folds, B called -> +res (+3 win)
    p = pm(tmp_path, [mk(CALL_BIG, WIN, 0.25, 0.9, pot=3, to_call=1)])
    assert p["switch_call_where_live_folds"] == 1 and p["net_chips"] == 3


def test_raise_skipped(tmp_path):
    p = pm(tmp_path, [mk(RAISE, WIN, 0.1, 0.9), mk(RAISE, WIN, 0.9, 0.1)])
    assert p["n_raises_skipped"] == 2 and p["n_scored"] == 0 and p["net_chips"] == 0
    assert p["check"] == EMPTY


def test_non_river_or_free_ignored(tmp_path):
    flop = mk(FOLD_BIG, LOSE, 0.7, 0.3)
    flop["decisions"][-1]["street"] = 3
    free = mk(CALL_BIG, LOSE, 0.7, 0.3, to_call=0)
    free["decisions"][-1]["sent"] = "k"
    p = pm(tmp_path, [flop, free])
    assert (p["n_scored"], p["n_raises_skipped"], p["net_chips"]) == (0, 0, 0)
    assert p["check"] == EMPTY


def test_check_counters(tmp_path):
    req = 2000 / 4400
    hs = [mk(CALL_BIG, WIN, 0.7, OFF),                  # missing_river_p (absent)
          mk(CALL_BIG, WIN, 0.7, None),                 # missing_river_p (None)
          mk(CALL_BIG, WIN, 0.7, req + 0.00002),        # ambiguous (inside 0.00003)
          mk(FOLD_BIG, WIN, 0.7, req - 0.00002),        # ambiguous
          mk(FOLD_BIG, WIN, 0.7, req + 0.0001),         # outside band, p > req => call expected, folded
          mk(CALL_BIG, WIN, 0.7, req - 0.0001),         # p <= req => fold expected, called
          mk(CALL_BIG, WIN, 0.7, 0.6),                  # consistent
          mk(FOLD_BIG, WIN, 0.7, 0.3)]                  # consistent
    p = pm(tmp_path, hs)
    assert p["check"] == {"mismatches": 2, "ambiguous": 2, "missing_river_p": 2, "missing_bot_hole": 0}
    assert p["n_scored"] == 8


def test_missing_bot_hole_checked_not_scored(tmp_path):
    hs = [mk(FOLD_BIG, LOSE, 0.7, 0.3),                       # +2000
          mk(CALL_BIG, WIN, 0.4, 0.3, bot_hole=None),         # mismatch, no chips
          mk(CALL_BIG, WIN, 0.4, OFF, bot_hole=[])]           # missing_river_p, no chips
    p = pm(tmp_path, hs)
    assert p["check"] == {"mismatches": 1, "ambiguous": 0, "missing_river_p": 1, "missing_bot_hole": 2}
    assert p["net_chips"] == 2000
    assert p["net_bb_per_100"] == pytest.approx(2000.0)  # only one hand has chips


def test_bb_per_100_and_ci(tmp_path):
    hs = [mk(CALL_BIG, WIN, 0.4, 0.6),    # +2400
          mk(CALL_BIG, LOSE, 0.4, 0.6),   # -2000
          mk(FOLD_BIG, LOSE, 0.7, 0.3)]   # +2000
    p = pm(tmp_path, hs)
    assert p["net_chips"] == 2400
    assert p["net_bb_per_100"] == pytest.approx(2400 / 100 / 3 * 100)
    assert p["ci95"] == pytest.approx(bootstrap([2400, -2000, 2000], 1))


def test_zero_chip_hand_counts_in_denominator(tmp_path):
    hs = [mk(CALL_BIG, WIN, 0.4, 0.6), mk(CALL_BIG, WIN, 0.7, 0.6)]  # +2400 and 0
    p = pm(tmp_path, hs)
    assert p["net_bb_per_100"] == pytest.approx(2400 / 100 / 2 * 100)


def test_cli_stdout_and_exclusive(tmp_path):
    r = run(tmp_path, [mk(CALL_BIG, WIN, 0.4, 0.6)], "--paired-model")
    assert r.returncode == 0, r.stderr[-400:]
    line = next(x for x in r.stdout.splitlines() if x.startswith("paired"))
    assert json.loads(line[line.index("{"):])["net_chips"] == 2400
    for other in (["--paired", "0.6"], ["--scale", "0.6"]):
        r = run(tmp_path, [mk(CALL_BIG, WIN, 0.4, 0.6)], "--paired-model", *other)
        assert r.returncode != 0 and "not allowed with" in r.stderr

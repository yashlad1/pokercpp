#!/usr/bin/env python3
"""Black-box tests for river_cf.py --paired S (#190). Written from the spec only.

Arm B folds on the river iff equity*S <= to_call/(pot+to_call); arm A (S off) iff equity <= req.
Default decision below: pot 2400, to_call 2000, req = 2000/4400 = 0.4545.
"""
import json
import pathlib
import subprocess
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_river_cf import (CALL_BIG, FH_BOARD, FOLD_BIG, PRE, QUADS, ROYAL, TOOL,  # noqa: E402
                           hand, write_log)

WIN = (["As", "Ac"], ["8c", "8d"], QUADS)      # we win, villain loses
LOSE = (["Ah", "Ad"], ["9s", "2h"], FH_BOARD)  # we lose, villain wins
TIE = (["2c", "3d"], ["4c", "5d"], ROYAL)
RAISE = PRE + "kb2000b6000f"


def mk(action, deal, equity, pot=2400, to_call=2000, bot_hole="keep"):
    h = hand(action, *deal)
    d = h["decisions"][-1]
    d.update(equity=equity, pot=pot, to_call=to_call)
    if bot_hole != "keep":
        h["bot_hole"] = bot_hole
    return h


def cmd(d, hands, *flags):
    score = write_log(d, "score.jsonl", hands)
    return [sys.executable, str(TOOL), "--score", score, "--seed", "1", *flags]


def paired(d, hands, S="0.6"):
    out = pathlib.Path(d) / "o.json"
    r = subprocess.run(cmd(d, hands, "--paired", S, "--out", str(out)), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-400:]
    return json.loads(out.read_text())["paired"]


# ---- sign: B folds a hand A would call (equity 0.7: 0.7*0.6=0.42 <= 0.4545 < 0.7)

def test_sign_villain_wins_fold_gains_to_call(tmp_path):
    p = paired(tmp_path, [mk(FOLD_BIG, LOSE, 0.7)])
    assert (p["n_scored"], p["switch_fold_to_call"], p["n_raises_skipped"]) == (1, 1, 0)
    assert p["net_chips"] == 2000
    assert p["net_bb_per_100"] == pytest.approx(2000.0)
    assert p["check"] == {"mismatches": 0, "ambiguous": 0, "missing_bot_hole": 0}


def test_sign_villain_loses_fold_costs_pot(tmp_path):
    p = paired(tmp_path, [mk(FOLD_BIG, WIN, 0.7)])
    assert p["switch_fold_to_call"] == 1
    assert p["net_chips"] == -2400
    assert p["net_bb_per_100"] == pytest.approx(-2400.0)


def test_sign_tie(tmp_path):
    p = paired(tmp_path, [mk(FOLD_BIG, TIE, 0.7)])
    assert p["net_chips"] == -200


def test_no_switch_when_both_arms_fold(tmp_path):
    p = paired(tmp_path, [mk(FOLD_BIG, LOSE, 0.4)])  # 0.4 <= req
    assert (p["n_scored"], p["switch_fold_to_call"], p["net_chips"]) == (1, 0, 0)
    assert p["check"]["mismatches"] == 0


# ---- implementation check

def test_mismatch_call_should_have_folded(tmp_path):
    p = paired(tmp_path, [mk(CALL_BIG, WIN, 0.5)])  # 0.3 <= req, logged call
    assert p["check"]["mismatches"] == 1 and p["check"]["ambiguous"] == 0
    assert p["switch_fold_to_call"] == 0


def test_mismatch_fold_should_have_called(tmp_path):
    p = paired(tmp_path, [mk(FOLD_BIG, WIN, 0.9)])  # 0.54 > req, logged fold
    assert p["check"]["mismatches"] == 1


def test_ambiguous_band(tmp_path):
    # S=0.5, pot 3, to_call 1: req = 0.25, band = 0.5*0.00005 = 0.000025
    hs = [mk(FOLD_BIG, LOSE, 0.5, pot=3, to_call=1),        # diff 0
          mk(CALL_BIG, LOSE, 0.50003, pot=3, to_call=1)]    # diff 0.000015, inside
    p = paired(tmp_path, hs, S="0.5")
    assert p["check"]["ambiguous"] == 2 and p["check"]["mismatches"] == 0
    # just outside: 0.5001*0.5 = 0.25005 > req, diff 0.00005 > band -> expected call; logged fold
    p = paired(tmp_path, [mk(FOLD_BIG, LOSE, 0.5001, pot=3, to_call=1)], S="0.5")
    assert p["check"]["ambiguous"] == 0 and p["check"]["mismatches"] == 1


def test_raises_only_counted_as_skipped(tmp_path):
    hs = [mk(RAISE, WIN, e) for e in (0.1, 0.5, 0.9)]
    p = paired(tmp_path, hs)
    assert p["n_raises_skipped"] == 3 and p["n_scored"] == 0
    assert p["net_chips"] == 0 and p["switch_fold_to_call"] == 0
    assert p["check"] == {"mismatches": 0, "ambiguous": 0, "missing_bot_hole": 0}


def test_missing_bot_hole_checked_not_scored(tmp_path):
    hs = [mk(FOLD_BIG, LOSE, 0.7),
          mk(CALL_BIG, WIN, 0.5, bot_hole=None),   # mismatch, no cards
          mk(CALL_BIG, WIN, 0.5, bot_hole=[])]     # mismatch, empty cards
    p = paired(tmp_path, hs)
    assert p["check"]["missing_bot_hole"] == 2 and p["check"]["mismatches"] == 2
    assert p["n_scored"] == 1 and p["net_chips"] == 2000
    assert p["net_bb_per_100"] == pytest.approx(2000.0)


def test_scale_one_consistent(tmp_path):
    hs = [mk(CALL_BIG, WIN, 0.9), mk(FOLD_BIG, LOSE, 0.3)]
    p = paired(tmp_path, hs, S="1.0")
    assert p["n_scored"] == 2 and p["switch_fold_to_call"] == 0
    assert p["check"]["mismatches"] == 0 and p["net_chips"] == 0


def test_ignored_decisions(tmp_path):
    flop = mk(FOLD_BIG, LOSE, 0.7)
    flop["decisions"][-1]["street"] = 3
    free = mk(CALL_BIG, LOSE, 0.7, to_call=0)
    free["decisions"][-1]["sent"] = "k"
    p = paired(tmp_path, [flop, free])
    assert (p["n_scored"], p["n_raises_skipped"], p["switch_fold_to_call"], p["net_chips"]) == (0, 0, 0, 0)
    assert p["check"] == {"mismatches": 0, "ambiguous": 0, "missing_bot_hole": 0}
    assert p["net_bb_per_100"] is None and p["ci95"] is None


def test_ci95_positive_when_all_hands_positive(tmp_path):
    p = paired(tmp_path, [mk(FOLD_BIG, LOSE, 0.7) for _ in range(6)])
    lo, hi = p["ci95"]
    assert 0 < lo <= hi


def test_calib_logged_calls(tmp_path):
    hs = [mk(CALL_BIG, WIN, 0.9), mk(CALL_BIG, LOSE, 0.6), mk(CALL_BIG, TIE, 0.5)]
    p = paired(tmp_path, hs, S="1.0")
    assert p["calib"]["logged_equity_mean"] == pytest.approx(2.0 / 3, abs=1e-3)
    assert p["calib"]["logged_win_rate"] == pytest.approx(0.5)


# ---- CLI

@pytest.mark.parametrize("S", ["0", "-0.1", "1.5"])
def test_cli_rejects_out_of_range(tmp_path, S):
    r = subprocess.run(cmd(tmp_path, [mk(FOLD_BIG, LOSE, 0.7)], "--paired", S), capture_output=True, text=True)
    assert r.returncode != 0 and "--paired" in r.stderr


def test_cli_paired_with_scale_conflicts(tmp_path):
    train = write_log(tmp_path, "train.jsonl", [mk(FOLD_BIG, LOSE, 0.7)])
    r = subprocess.run(cmd(tmp_path, [mk(FOLD_BIG, LOSE, 0.7)], "--train", train, "--paired", "0.6", "--scale", "0.6"),
                       capture_output=True, text=True)
    assert r.returncode != 0 and "not allowed with" in r.stderr  # argparse mutually-exclusive message


def test_cli_no_train_only_paired_key_and_stdout(tmp_path):
    out = tmp_path / "o.json"
    r = subprocess.run(cmd(tmp_path, [mk(FOLD_BIG, LOSE, 0.7)], "--paired", "0.6", "--out", str(out)),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-400:]
    assert list(json.loads(out.read_text())) == ["paired"]
    line = next(x for x in r.stdout.splitlines() if x.startswith("paired "))
    assert json.loads(line[len("paired "):])["net_chips"] == 2000


def test_cli_train_still_required_without_paired(tmp_path):
    r = subprocess.run(cmd(tmp_path, [mk(FOLD_BIG, LOSE, 0.7)]), capture_output=True, text=True)
    assert r.returncode != 0

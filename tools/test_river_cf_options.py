#!/usr/bin/env python3
"""Black-box tests for river_cf.py --scale and --bluff (#190). Written from the preregistration only.

Assumptions (the CLI has no variant selector; variants are keys of the --out JSON):
  - --scale S adds the key "scale" to the JSON, with the same fields as "full"/"river_only"
    (n_scored, switch_call_to_fold, switch_fold_to_call, net_chips, net_bb_per_100, ci95, calib).
    calib.model_equity_mean = mean(equity * S) over the calls the scale actor makes;
    calib.model_win_rate = win rate (tie = half) over those same calls.
  - A logged decision's equity, pot and to_call are used as logged (tests overwrite them).
"""
import json
import pathlib
import subprocess
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_river_cf import (AIR_BOARD, C, CALL_BIG, FH_BOARD, FOLD_BIG, P, PRE, QUADS,  # noqa: E402
                           ROYAL, TOOL, hand, train_hands, write_log)

FIX = HERE / "fixtures" / "river_cf"


def mk(action, hole, opp, board, equity=0.5, pot=None, to_call=None):
    h = hand(action, hole, opp, board)
    d = h["decisions"][-1]
    d["equity"] = equity
    if pot is not None:
        d["pot"] = pot
    if to_call is not None:
        d["to_call"] = to_call
    return h


def run(d, hands, *flags, tag="o", check=True):
    d = pathlib.Path(d)
    train = write_log(d, "train.jsonl", train_hands(0.5, 40, 11))
    score = write_log(d, "score.jsonl", hands)
    out = d / f"{tag}.json"
    r = subprocess.run([sys.executable, str(TOOL), "--train", train, "--score", score,
                        "--seed", "1", "--out", str(out), *flags], capture_output=True, text=True)
    if not check:
        return r
    assert r.returncode == 0, r.stderr[-400:]
    return json.loads(out.read_text())


WIN = (["As", "Ac"], ["8c", "8d"], QUADS)
LOSE = (["Ah", "Ad"], ["9s", "2h"], FH_BOARD)
TIE = (["2c", "3d"], ["4c", "5d"], ROYAL)


def test_a_scale_one_no_switches(tmp_path):
    hs = [mk(CALL_BIG, *WIN, equity=0.9), mk(CALL_BIG, *LOSE, equity=0.6), mk(CALL_BIG, *TIE, equity=0.5)]
    s = run(tmp_path, hs, "--scale", "1.0")["scale"]
    assert s["n_scored"] == 3
    assert (s["switch_call_to_fold"], s["switch_fold_to_call"]) == (0, 0)
    assert s["net_chips"] == 0


@pytest.mark.parametrize("scale,equity,folds", [(0.5, 0.5, True), (0.6, 0.5, False),
                                                (0.6, 0.4, True), (0.7, 0.4, False)])
def test_b_boundary(tmp_path, scale, equity, folds):
    h = mk(CALL_BIG, *WIN, equity=equity, pot=300, to_call=100)
    s = run(tmp_path, [h], "--scale", str(scale))["scale"]
    assert s["n_scored"] == 1
    assert s["switch_call_to_fold"] == (1 if folds else 0)
    assert s["switch_fold_to_call"] == 0
    assert s["net_chips"] == (-300 if folds else 0)
    if not folds:  # still a call: predicted equity is equity * S, and we win
        assert s["calib"]["model_equity_mean"] == pytest.approx(equity * scale)
        assert s["calib"]["model_win_rate"] == 1.0


@pytest.mark.parametrize("cards,net", [(WIN, -P), (LOSE, C), (TIE, -(P - C) / 2)])
def test_c_switch_score(tmp_path, cards, net):
    s = run(tmp_path, [mk(CALL_BIG, *cards, equity=0.5)], "--scale", "0.9")["scale"]  # 0.45 <= 0.4545
    assert s["switch_call_to_fold"] == 1
    assert s["net_chips"] == pytest.approx(net)
    assert s["net_bb_per_100"] == pytest.approx(net)  # one hand, bb 100


@pytest.mark.parametrize("scale", ["0.9", "0.6"])
def test_d_folds_raises_and_early_streets_untouched(tmp_path, scale):
    hs = [
        mk(FOLD_BIG, *WIN, equity=0.99),                                  # logged fold never becomes a call
        mk(PRE + "kb2000b6000f", *WIN, equity=0.05),                      # raise, not scored
    ]
    # flop and turn calls facing a bet, low equity
    flop = hand("b200c/kb300c", ["3c", "4d"], ["Kh", "Qc"], AIR_BOARD)
    turn = hand("b200c/kk/kb300c", ["3c", "4d"], ["Kh", "Qc"], AIR_BOARD)
    for h in (flop, turn):
        for d in h["decisions"]:
            d["equity"] = 0.05
    hs += [flop, turn]
    s = run(tmp_path, hs, "--scale", scale)["scale"]
    assert s["n_scored"] == 1  # only the logged river fold
    assert (s["switch_call_to_fold"], s["switch_fold_to_call"]) == (0, 0)
    assert s["net_chips"] == 0


def test_e_bluff_default_identity(tmp_path):
    hs = [mk(FOLD_BIG, *WIN), mk(CALL_BIG, *LOSE, equity=0.3), mk(CALL_BIG, *WIN, equity=0.9)]
    a = run(tmp_path, hs, tag="a", check=False)
    b = run(tmp_path, hs, "--bluff", "0.33", tag="b", check=False)
    assert a.returncode == 0 and b.returncode == 0, b.stderr[-400:]
    assert a.stdout == b.stdout
    assert (tmp_path / "a.json").read_text() == (tmp_path / "b.json").read_text()
    # ponytail: a case where a different B moves the output is not built (no black-box recipe)


@pytest.mark.parametrize("bad", ["0", "1.5"])
def test_f_scale_out_of_range_exits_nonzero(tmp_path, bad):
    ok = run(tmp_path, [mk(CALL_BIG, *WIN)], "--scale", "0.5", check=False)
    assert ok.returncode == 0, ok.stderr[-400:]  # control: the flag itself is accepted
    r = run(tmp_path, [mk(CALL_BIG, *WIN)], "--scale", bad, check=False)
    assert r.returncode != 0


def test_g_default_output_locked():
    r = subprocess.run([sys.executable, str(TOOL), "--train", str(FIX / "train.jsonl"),
                        "--score", str(FIX / "score.jsonl"), "--seed", "1"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-400:]
    assert r.stdout == (FIX / "default_out.txt").read_text()

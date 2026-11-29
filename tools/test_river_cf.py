#!/usr/bin/env python3
"""Black-box tests for tools/river_cf.py (#204): exact offline score of river call/fold decisions.

Written from the spec on #204 only. Only the CLI and the JSON report are tested:

  river_cf.py --train LOG [LOG ...] --score LOG [LOG ...] [--seed N] [--out FILE.json]

Report JSON, one object per variant under the keys "full" and "river_only":
  n_scored, n_raises_skipped, switch_call_to_fold, switch_fold_to_call,
  net_chips, net_bb_per_100, ci95 [lo, hi],
  calib {model_equity_mean, model_win_rate, logged_equity_mean, logged_win_rate}.

Conventions the tests rely on (fixed here, beyond the spec):
  - A scored decision is one of ours on the river facing a bet where we logged a call or a fold.
    n_scored counts every such decision, whether or not the model agrees with the log.
  - The net of a switch is the new line minus the logged line. Fold -> call is +P (we win),
    -C (we lose) or (P - C)/2 (tie). Call -> fold is the negative of that call result.
  - net_bb_per_100 = net_chips / bb / hands * 100 with bb = 100; the single-hand scoring
    sets below make "hands" unambiguous (1).

Hand logs are synthetic: blinds 50/100, stacks 20,000, client_pos 0 = big blind (acts first
after the flop), 1 = small blind. Our decisions are derived from the action string.
"""
import json
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOL = HERE / "river_cf.py"
VARIANTS = ("full", "river_only")
DECK = [r + s for r in "23456789TJQKA" for s in "cdhs"]
NBOARD = [0, 3, 4, 5]


def decisions_for(action, pos):
    """Our decisions in an action string: street (board cards), pot incl. his bet, to_call, sent."""
    prev, out = [0, 0], []
    for si, s in enumerate(action.split("/")):
        st = [100, 50] if si == 0 else [0, 0]  # index = position: 0 big blind, 1 small blind
        actor = 1 if si == 0 else 0
        for t in re.findall(r"b\d+|[kcf]", s):
            if actor == pos:
                out.append({"street": NBOARD[si], "pot": sum(prev) + sum(st),
                            "to_call": st[1 - actor] - st[actor], "sent": t,
                            "action": t[0], "equity": 0.5, "range": None, "bluff": None})
            if t[0] == "b":
                st[actor] = int(t[1:])
            elif t == "c":
                st[actor] = st[1 - actor]
            actor = 1 - actor
        prev = [prev[0] + st[0], prev[1] + st[1]]
    return out


def hand(action, hole, opp, board, pos=0):
    shown = NBOARD[len(action.split("/")) - 1]
    return {"action": action, "client_pos": pos, "hole": hole, "bot_hole": opp,
            "board": board[:shown], "decisions": decisions_for(action, pos),
            "winnings": 0, "expected": 0, "showdown": True}


def deal(rng):
    cards = rng.sample(DECK, 9)
    return cards[:2], cards[2:4], cards[4:]


def train_hands(p_bet, n, seed):
    """Hands where he bets each postflop street with probability p_bet and we call."""
    rng, out = random.Random(seed), []
    for _ in range(n):
        streets = ["b200c"] + ["kb300c" if rng.random() < p_bet else "kk" for _ in range(3)]
        out.append(hand("/".join(streets), *deal(rng)))
    return out


def filler_hands(raise_river, n, seed):
    """Hands with no scored decision: we raise his river bet (skipped), or the river is checked."""
    rng, out = random.Random(seed), []
    for _ in range(n):
        river = "kb2000b6000f" if raise_river else "kk"
        out.append(hand("b200c/kk/kk/" + river, *deal(rng)))
    return out


def write_log(d, name, hands):
    p = pathlib.Path(d) / name
    p.write_text("".join(json.dumps(h) + "\n" for h in hands))
    return str(p)


def run_tool(d, train, score, seed=1, tag="out"):
    assert TOOL.exists(), f"{TOOL.name} does not exist yet"
    out = pathlib.Path(d) / f"{tag}.json"
    r = subprocess.run([sys.executable, str(TOOL), "--train", *train, "--score", *score,
                        "--seed", str(seed), "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0, f"{TOOL.name} exited {r.returncode}: {r.stderr[-400:]}"
    return json.loads(out.read_text())


# Pot before the river: 200 each. His river bet 2000: P = 2400, C = 2000, call needs equity 0.4545.
P, C = 2400, 2000
PRE = "b200c/kk/kk/"
FOLD_BIG, CALL_BIG = PRE + "kb2000f", PRE + "kb2000c"

QUADS = ["Ah", "Ad", "7c", "7d", "2s"]        # we hold As Ac: four aces, nothing beats it
FH_BOARD = ["9h", "9d", "9c", "2s", "3d"]     # we hold Ah Ad: aces full; only 9s + any beats us
ROYAL = ["Ah", "Kh", "Qh", "Jh", "Th"]        # the board plays for everyone
AIR_BOARD = ["2c", "7d", "9h", "Jd", "Ks"]    # we hold 3c 4d: king high, no showdown value


class RiverCf(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        self.train = [write_log(self.d, "train.jsonl", train_hands(0.5, 40, 11))]

    def tearDown(self):
        self._tmp.cleanup()

    def score_one(self, h):
        return run_tool(self.d, self.train, [write_log(self.d, "score.jsonl", [h])])

    def check_net(self, rep, net):
        for v in VARIANTS:
            r = rep[v]
            self.assertEqual(r["n_scored"], 1, v)
            self.assertEqual((r["switch_fold_to_call"], r["switch_call_to_fold"]), (1, 0), v)
            self.assertAlmostEqual(r["net_chips"], net, 6, v)
            self.assertAlmostEqual(r["net_bb_per_100"], net, 6, v)
            lo, hi = r["ci95"]
            self.assertLessEqual(lo - 1e-6, r["net_bb_per_100"], v)
            self.assertLessEqual(r["net_bb_per_100"], hi + 1e-6, v)

    # 1. exact deltas: the model calls, the log folded
    def test_exact_delta_win(self):
        self.check_net(self.score_one(hand(FOLD_BIG, ["As", "Ac"], ["9c", "9d"], QUADS)), P)

    def test_exact_delta_lose(self):
        self.check_net(self.score_one(hand(FOLD_BIG, ["Ah", "Ad"], ["9s", "2h"], FH_BOARD)), -C)

    def test_exact_delta_tie(self):
        self.check_net(self.score_one(hand(FOLD_BIG, ["2c", "3d"], ["4c", "5d"], ROYAL)), (P - C) / 2)

    # 2. switch counting, and agreement adds nothing
    def test_switch_counting_and_agreement(self):
        hands = [
            hand(FOLD_BIG, ["As", "Ac"], ["9c", "9d"], QUADS),        # fold -> call, win: +P
            hand(CALL_BIG, ["3c", "4d"], ["Kh", "Qc"], AIR_BOARD),    # call -> fold, call loses: +C
            hand(CALL_BIG, ["As", "Ac"], ["8c", "8d"], QUADS),        # model agrees (call)
            hand(FOLD_BIG, ["3c", "4d"], ["Kh", "Qc"], AIR_BOARD),    # model agrees (fold)
        ]
        rep = run_tool(self.d, self.train, [write_log(self.d, "s.jsonl", hands)])
        for v in VARIANTS:
            r = rep[v]
            self.assertEqual(r["n_scored"], 4, v)
            self.assertEqual(r["switch_fold_to_call"], 1, v)
            self.assertEqual(r["switch_call_to_fold"], 1, v)
            self.assertAlmostEqual(r["net_chips"], P + C, 6, v)

    # 3. logged raises are counted, not scored
    def test_raises_counted_not_scored(self):
        hands = [
            hand(CALL_BIG, ["As", "Ac"], ["8c", "8d"], QUADS),                         # scored, agrees
            hand(PRE + "kb2000b6000f", ["As", "Ac"], ["9c", "9d"], QUADS),             # our raise
        ]
        rep = run_tool(self.d, self.train, [write_log(self.d, "s.jsonl", hands)])
        for v in VARIANTS:
            r = rep[v]
            self.assertEqual(r["n_raises_skipped"], 1, v)
            self.assertEqual(r["n_scored"], 1, v)
            self.assertEqual((r["switch_fold_to_call"], r["switch_call_to_fold"]), (0, 0), v)
            self.assertAlmostEqual(r["net_chips"], 0, 6, v)

    # 3b. logged calibration uses the bot's own logged equity over the logged calls
    def test_logged_calibration_uses_logged_equity(self):
        lose = hand(CALL_BIG, ["3c", "4d"], ["Kh", "Qc"], AIR_BOARD)   # logged call, loses
        win = hand(CALL_BIG, ["As", "Ac"], ["8c", "8d"], QUADS)        # logged call, wins
        lose["decisions"][-1]["equity"] = 0.9
        win["decisions"][-1]["equity"] = 0.7
        rep = run_tool(self.d, self.train, [write_log(self.d, "s.jsonl", [lose, win])])
        for v in VARIANTS:
            c = rep[v]["calib"]
            self.assertAlmostEqual(c["logged_equity_mean"], 0.8, 9, v)
            self.assertAlmostEqual(c["logged_win_rate"], 0.5, 9, v)

    # 4. no lookahead. His cards only score: any of his hands that lose to ours give the same
    # report. (A scored river decision ends the hand, so no action of his can follow it.)
    def test_no_lookahead_his_cards_only_score(self):
        a = self.score_one(hand(FOLD_BIG, ["As", "Ac"], ["9c", "9d"], QUADS))
        b = self.score_one(hand(FOLD_BIG, ["As", "Ac"], ["Kc", "Kd"], QUADS))
        c = self.score_one(hand(FOLD_BIG, ["As", "Ac"], ["3h", "4c"], QUADS))
        self.assertEqual(a, b)
        self.assertEqual(a, c)

    # 5. rates come from the training logs only
    def target(self):
        # top pair, he bets 200 into 400: P = 600, C = 200, so the model calls under any sane rates
        return [hand("b200c/kk/kk/kb200c", ["Kh", "Qc"], ["5c", "6d"], AIR_BOARD)]

    def full_equity(self, train, score):
        r = run_tool(self.d, train, score)["full"]
        self.assertEqual(r["n_scored"], 1)
        eq = r["calib"]["model_equity_mean"]
        self.assertIsNotNone(eq)
        return eq, r

    def test_training_rates_change_the_result(self):
        s = [write_log(self.d, "s.jsonl", self.target())]
        hot = [write_log(self.d, "hot.jsonl", train_hands(0.9, 60, 1))]
        cold = [write_log(self.d, "cold.jsonl", train_hands(0.1, 60, 2))]
        self.assertNotAlmostEqual(self.full_equity(hot, s)[0], self.full_equity(cold, s)[0], 9)

    def test_scoring_set_other_hands_do_not_change_the_score(self):
        t = self.target()
        base_eq, base = self.full_equity(self.train, [write_log(self.d, "s0.jsonl", t)])
        for i, extra in enumerate((filler_hands(True, 30, 5), filler_hands(False, 30, 6))):
            eq, r = self.full_equity(self.train, [write_log(self.d, f"s{i + 1}.jsonl", t + extra)])
            self.assertAlmostEqual(eq, base_eq, 12)
            self.assertAlmostEqual(r["net_chips"], base["net_chips"], 9)
            self.assertEqual((r["switch_fold_to_call"], r["switch_call_to_fold"]),
                             (base["switch_fold_to_call"], base["switch_call_to_fold"]))

    # 6. deterministic
    def test_same_inputs_and_seed_give_identical_json(self):
        hands = [hand(FOLD_BIG, ["As", "Ac"], ["9c", "9d"], QUADS),
                 hand(CALL_BIG, ["3c", "4d"], ["Kh", "Qc"], AIR_BOARD),
                 hand(CALL_BIG, ["As", "Ac"], ["8c", "8d"], QUADS)]
        s = [write_log(self.d, "s.jsonl", hands)]
        a = run_tool(self.d, self.train, s, seed=7, tag="a")
        b = run_tool(self.d, self.train, s, seed=7, tag="b")
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))


if __name__ == "__main__":
    unittest.main()

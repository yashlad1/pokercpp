#!/usr/bin/env python3
"""Black-box tests for tools/range_lab.py (#37, step 1: offline measurement, ships nothing).

Written from the design comment on #37 only. Names and signatures the spec does not fix are
FIXED HERE, so the implementer must match them:

  Cards are two-character strings ("Ah", "Td"). A combo is a STRING of its two cards in DECK
  order: ranks "23456789TJQKA" ascending, then suits "cdhs"; so Ah+6s is "6sAh". The tests build
  keys with key(a, b) below. Every weight / strength dict is keyed that way.

  hard_range(frac, dead=())          -> set of combo keys: the top `frac` of the 1,326 combos in
                                        montecarlo/preflop_ranks.h order (class granularity, as the
                                        engine does), THEN minus any combo holding a dead card.
  prior_weights(dead=())             -> {combo: w > 0} over all live combos (no card in `dead`):
                                        the same ranking, softened (higher rank, higher weight).
  strength_pct(board, dead=())       -> {combo: s in [0, 1]} over combos holding no card of
                                        `dead` or `board`; 1 = best. Percentile among those
                                        combos on this board (pokerkit StandardHighHand); with an
                                        empty board, the preflop rank percentile.
  p_action(action, s, raise_cut, fold_cut, k=12.0, eps=0.05) -> float, action in
                                        {"raise", "call", "fold"}; raise_cut = 1 - raise_rate,
                                        fold_cut = fold_rate.
  update(w, action, s, raise_rate, fold_rate, alpha=0.05) -> a NEW dict w2 over the keys of w:
                                        w2[c] = w[c] * p_action(action, s[c], 1-raise_rate,
                                        fold_rate), then the floor (1-alpha)*w2 + alpha*mean(w2).
                                        The input dict is not relied on to stay unmodified.
  in_top_mass(w, shown, mass)        -> bool, as in the design sketch.
  log_score(w, shown)                -> log(w[shown] * len(w) / sum(w.values())).
  CLI: range_lab.py LOG [LOG ...] [--out FILE.json] prints a table (one line per street, named
       preflop / flop / turn / river) and writes JSON
       {"streets": {"<street>": {"n": int, "covered_hard_pct": float 0-100,
                                 "covered_weighted_pct": float 0-100, "mean_log_score": float}}}.
       One decision of ours = one row; street field 0/3/4/5 = preflop/flop/turn/river.
       Dead cards for a decision: our hole + the board cards shown on that street.

Like-for-like metrics (added after #191 review; same JSON row, per street, existing keys stay):
  in_top_count(w, shown, k)          -> bool: shown is among the top k combos by weight; ties at
                                        the cutoff broken by combo key, ascending.
  log_score_hard(shown, hard_set, n_live, eps=0.05) -> float: log(P * n_live) with
                                        P = (1-eps)/|H| if shown in H else eps/(n_live-|H|);
                                        0 when H holds every live combo (P = 1/n_live).
  JSON adds "covered_weighted_count_pct" (k = len(hard_range(frac, dead)) per decision) and
  "mean_log_score_hard" (mean of log_score_hard, N = live combos = C(52-dead, 2)).
"""
import itertools
import json
import math
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
TOOL = HERE / "range_lab.py"
sys.path.insert(0, str(HERE))

DECK = [r + s for r in "23456789TJQKA" for s in "cdhs"]


def key(a, b):
    a, b = sorted((a, b), key=DECK.index)
    return a + b


def lab():
    import range_lab
    return range_lab


def uniform(cards_out):
    live = [c for c in DECK if c not in cards_out]
    return {key(a, b): 1.0 for a, b in itertools.combinations(live, 2)}


# ---- today's range ---------------------------------------------------------------------

def test_hard_range_top_and_bottom():
    rl = lab()
    top = rl.hard_range(0.01, ())
    assert {key("A" + a, "A" + b) for a, b in itertools.combinations("cdhs", 2)} <= top  # AA
    assert {key("K" + a, "K" + b) for a, b in itertools.combinations("cdhs", 2)} <= top  # KK
    half = rl.hard_range(0.5, ())
    o72 = {key("7" + a, "2" + b) for a in "cdhs" for b in "cdhs" if a != b}
    assert len(o72) == 12 and not (o72 & half)
    assert len(rl.hard_range(1.0, ())) == 1326


def test_hard_range_removes_dead_cards():
    rl = lab()
    r = rl.hard_range(1.0, {"As", "Kd"})
    assert len(r) == 50 * 49 // 2
    assert all("As" not in (c[:2], c[2:]) and "Kd" not in (c[:2], c[2:]) for c in r)


def test_prior_weights_follow_the_ranking():
    rl = lab()
    w = rl.prior_weights(())
    assert len(w) == 1326 and all(v > 0 for v in w.values())
    assert w[key("Ac", "Ad")] > w[key("7c", "2d")]
    assert w[key("Kc", "Kd")] > w[key("7c", "2d")]
    assert len(rl.prior_weights({"As"})) == 51 * 50 // 2


# ---- strength percentile ---------------------------------------------------------------

BOARD = ["6d", "9s", "3d", "6c", "5c"]
OURS = {"Kh", "Jd"}


def test_strength_pct_covers_live_combos_in_unit_interval():
    s = lab().strength_pct(BOARD, OURS)
    assert len(s) == 45 * 44 // 2
    assert all(0.0 <= v <= 1.0 for v in s.values())
    assert max(s.values()) > 0.99 and min(s.values()) < 0.01


def test_strength_pct_orders_hands_on_the_board():
    s = lab().strength_pct(BOARD, OURS)
    boat = s[key("9h", "9d")]        # full house
    a6 = s[key("6s", "Ah")]          # trips, ace kicker
    air = s[key("Qh", "Ts")]         # high card only
    assert boat > a6 > air


def test_strength_pct_preflop_uses_the_ranking():
    s = lab().strength_pct([], ())
    assert len(s) == 1326
    assert s[key("Ac", "Ad")] > 0.95 > 0.2 > s[key("7c", "2d")]


# ---- p_action --------------------------------------------------------------------------

GRID = [i / 100 for i in range(101)]


def test_p_action_monotone_in_strength():
    p = lab().p_action
    for rr, fr in [(0.15, 0.30), (0.4, 0.1), (0.05, 0.5)]:
        raise_ = [p("raise", s, 1 - rr, fr) for s in GRID]
        fold = [p("fold", s, 1 - rr, fr) for s in GRID]
        assert all(b >= a - 1e-12 for a, b in zip(raise_, raise_[1:])), "raise rises with s"
        assert all(b <= a + 1e-12 for a, b in zip(fold, fold[1:])), "fold falls with s"
        assert raise_[-1] > raise_[0] + 0.3 and fold[0] > fold[-1] + 0.3


def test_p_action_every_action_at_least_eps():
    p = lab().p_action
    for rr, fr in [(0.15, 0.30), (0.4, 0.1), (0.0, 0.0), (1.0, 1.0)]:
        for s in GRID:
            for a in ("raise", "call", "fold"):
                v = p(a, s, 1 - rr, fr)
                assert 0.05 - 1e-9 <= v <= 1.0 + 1e-9, (a, s, rr, fr, v)


def test_p_action_cutoffs_follow_the_stated_rates():
    p = lab().p_action
    mean = lambda a, rr, fr: sum(p(a, s, 1 - rr, fr) for s in GRID) / len(GRID)
    for rr in (0.1, 0.3, 0.6):  # over uniform strength the raise share is about the rate
        assert abs(mean("raise", rr, 0.2) - rr) < 0.1, rr
    for fr in (0.1, 0.3, 0.5):
        assert abs(mean("fold", 0.1, fr) - fr) < 0.1, fr
    assert mean("raise", 0.6, 0.2) > mean("raise", 0.1, 0.2) + 0.3
    assert mean("fold", 0.1, 0.5) > mean("fold", 0.1, 0.1) + 0.2
    # a 15% raiser raises the very top, not the middle
    assert p("raise", 0.97, 0.85, 0.2) > 3 * p("raise", 0.5, 0.85, 0.2)


# ---- update ----------------------------------------------------------------------------

FLOP = ["Ks", "8d", "3c"]


def wmean(w, s):
    t = sum(w.values())
    return sum(w[c] * s[c] for c in w) / t


def test_update_raise_moves_weight_to_strong_combos():
    rl = lab()
    s = rl.strength_pct(FLOP, OURS)
    w0 = {c: 1.0 for c in s}
    w1 = rl.update(dict(w0), "raise", s, 0.2, 0.2)
    assert wmean(w1, s) > wmean(w0, s) + 0.1
    strong = [c for c in s if s[c] > 0.9]
    weak = [c for c in s if s[c] < 0.3]
    assert min(w1[c] for c in strong) > max(w1[c] for c in weak)
    w2 = rl.update(dict(w0), "fold", s, 0.2, 0.2)  # a fold does the opposite
    assert wmean(w2, s) < wmean(w0, s) - 0.1


def test_update_never_zeroes_a_weight_and_keeps_the_floor():
    rl = lab()
    s = rl.strength_pct(FLOP, OURS)
    w = {c: 1.0 for c in s}
    for act in ["raise", "raise", "raise", "raise", "raise", "raise", "fold", "call"]:
        w = rl.update(dict(w), act, s, 0.15, 0.3)
        mean = sum(w.values()) / len(w)
        assert min(w.values()) > 0.0
        assert min(w.values()) >= 0.05 * mean - 1e-12, "floor alpha=0.05 of the mean weight"
    assert set(w) == set(s)


# ---- the board case --------------------------------------------------------------------

def test_board_case_river_shove_keeps_a6_offsuit():
    rl = lab()
    dead = set(BOARD) | OURS
    a6 = key("6s", "Ah")  # A6 offsuit: trips on 6d 9s 3d 6c 5c
    w = rl.prior_weights(dead)
    for n in (3, 4, 5):   # bet flop, bet turn, shove river
        s = rl.strength_pct(BOARD[:n], dead)
        w = rl.update(dict(w), "raise", s, 0.35, 0.3)
    mean = sum(w.values()) / len(w)
    assert w[a6] > 2 * mean, "A6o weight far above the average combo"
    assert rl.in_top_mass(w, a6, 0.5)
    # today's hard range at 0.06 gave it nothing
    a6_all = {key("6" + a, "A" + b) for a in "hs" for b in "cdhs" if "A" + b not in dead}
    assert a6_all and not (a6_all & rl.hard_range(0.06, dead))


# ---- in_top_mass / log_score -----------------------------------------------------------

def test_in_top_mass():
    f = lab().in_top_mass
    w = {"a": 0.5, "b": 0.3, "c": 0.2}
    assert f(w, "a", 0.4) and not f(w, "b", 0.4) and not f(w, "c", 0.4)
    assert f(w, "b", 0.8) and not f(w, "c", 0.8)
    assert f(w, "c", 0.9)
    assert f({k: v * 7 for k, v in w.items()}, "b", 0.8), "scale-free"


def test_log_score():
    f = lab().log_score
    assert abs(f({"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0}, "b")) < 1e-12
    w = {"a": 6.0, "b": 1.0, "c": 1.0, "d": 0.0001}
    assert abs(f(w, "a") - math.log(6.0 * 4 / sum(w.values()))) < 1e-9
    assert f(w, "a") > 0 > f(w, "d")


# ---- the coverage tool (CLI) -----------------------------------------------------------
# Blinds 50/100; client_pos 0 = we are the big blind, 1 = small blind. Slumbot's hole is bot_hole.

def dec(street, sent, rng):
    act = {"c": "call", "f": "fold", "k": "check"}.get(sent, "raise")
    return {"street": street, "pot": 300, "to_call": 0, "sent": sent, "action": act,
            "amount": 0, "equity": 0.5, "range": rng, "bluff": False}


def hand(action, pos, hole, bot, board, decs):
    return {"action": action, "client_pos": pos, "hole": hole, "bot_hole": bot, "board": board,
            "decisions": decs, "winnings": 0, "expected": 0, "showdown": False}


HANDS = [
    # H1: Slumbot AhAd, range 0.10 on preflop + flop (check, fold). AA is top 10%: 3 covered.
    hand("b200c/kb100f", 0, ["7c", "2d"], ["Ah", "Ad"], ["Kc", "8s", "3h"],
         [dec(0, "c", 0.10), dec(3, "k", 0.10), dec(3, "f", 0.10)]),
    # H2: Slumbot 7h2s (72o), range 0.45 preflop. 72o is not in the top 45%: miss.
    hand("b250f", 1, ["Ac", "Kd"], ["7h", "2s"], [], [dec(0, "b250", 0.45)]),
    # H3: Slumbot QhJh (QJs), range 0.45 on all four streets: 4 covered.
    hand("b200c/kk/kk/kk", 0, ["9c", "2c"], ["Qh", "Jh"], ["Td", "4s", "3d", "8c", "Ks"],
         [dec(0, "c", 0.45), dec(3, "k", 0.45), dec(4, "k", 0.45), dec(5, "k", 0.45)]),
    # H4: Slumbot 8d3c (83o). Preflop range 1.0: covered. Flop/turn/river range 0.30: 3 misses.
    hand("b250c/kk/kk/kk", 1, ["Ad", "Kc"], ["8d", "3c"], ["9s", "5h", "2d", "Jc", "6h"],
         [dec(0, "b250", 1.0), dec(3, "k", 0.30), dec(4, "k", 0.30), dec(5, "k", 0.30)]),
]
# by hand: preflop n=4 hard 3/4=75%; flop n=4 (H1 x2, H3, H4) hard 3/4=75%;
#          turn n=2 (H3, H4) hard 1/2=50%; river n=2 (H3, H4) hard 1/2=50%.
EXPECT = {"preflop": (4, 75.0), "flop": (4, 75.0), "turn": (2, 50.0), "river": (2, 50.0)}


def run_cli(d, out_name):
    log = pathlib.Path(d) / "s.jsonl"
    log.write_text("".join(json.dumps(h) + "\n" for h in HANDS))
    out = pathlib.Path(d) / out_name
    r = subprocess.run([sys.executable, str(TOOL), str(log), "--out", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout, out.read_text()


def test_cli_hard_coverage_matches_hand_count():
    with tempfile.TemporaryDirectory() as d:
        stdout, js = run_cli(d, "o.json")
    streets = json.loads(js)["streets"]
    for name, (n, hard) in EXPECT.items():
        row = streets[name]
        assert row["n"] == n, name
        assert abs(row["covered_hard_pct"] - hard) < 1e-6, name
        assert 0.0 <= row["covered_weighted_pct"] <= 100.0, name
        assert math.isfinite(row["mean_log_score"]), name
        assert name in stdout
    assert "turn" in stdout and "river" in stdout and "flop" in stdout


def test_cli_two_runs_are_identical():
    with tempfile.TemporaryDirectory() as d:
        a = run_cli(d, "a.json")
        b = run_cli(d, "b.json")
    assert a == b


# ---- like-for-like metrics: in_top_count / log_score_hard ------------------------------

def test_in_top_count_with_tie_at_cutoff():
    f = lab().in_top_count
    w = {"a": 3.0, "b": 2.0, "c": 2.0, "d": 1.0}
    assert f(w, "a", 1) and not any(f(w, x, 1) for x in "bcd")
    # k=2 cuts through the b/c tie: ascending key order keeps b, drops c
    assert f(w, "a", 2) and f(w, "b", 2) and not f(w, "c", 2) and not f(w, "d", 2)
    assert all(f(w, x, 3) for x in "abc") and not f(w, "d", 3)
    assert all(f(w, x, 4) for x in "abcd")
    assert f({k: v * 7 for k, v in w.items()}, "b", 2), "scale-free"


def test_log_score_hard_by_hand():
    f = lab().log_score_hard
    H = {"a", "b", "c", "d"}                      # 4 of 10 live combos
    assert abs(f("a", H, 10) - math.log(0.95 / 4 * 10)) < 1e-12       # inside H: log 2.375
    assert abs(f("z", H, 10) - math.log(0.05 / 6 * 10)) < 1e-12       # outside: log 0.08333
    assert abs(f("a", H, 10, eps=0.2) - math.log(0.8 / 4 * 10)) < 1e-12
    allc = {str(i) for i in range(10)}
    assert abs(f("3", allc, 10)) < 1e-12, "H = every live combo: uniform, score 0"


# CLI values by hand. Dead cards = our hole + board shown on the street; N = C(52 - dead, 2);
# H = hard_range(frac, dead) (public function, used only for |H|); Slumbot's hand is in H or not.
def expected_hard_log_means():
    rl = lab()
    tot = {}
    for h in HANDS:
        shown = key(*h["bot_hole"])
        for d in h["decisions"]:
            nb = {0: 0, 3: 3, 4: 4, 5: 5}[d["street"]]
            dead = tuple(h["hole"]) + tuple(h["board"][:nb])
            n = math.comb(52 - len(dead), 2)
            hs = rl.hard_range(d["range"], dead)
            if len(hs) == n:
                v = 0.0
            elif shown in hs:
                v = math.log((1 - 0.05) / len(hs) * n)
            else:
                v = math.log(0.05 / (n - len(hs)) * n)
            tot.setdefault(d["street"], []).append(v)
    names = {0: "preflop", 3: "flop", 4: "turn", 5: "river"}
    return {names[s]: sum(v) / len(v) for s, v in tot.items()}


def test_cli_new_keys_per_street():
    with tempfile.TemporaryDirectory() as d:
        _, js = run_cli(d, "o.json")
    streets = json.loads(js)["streets"]
    want = expected_hard_log_means()
    for name in EXPECT:
        row = streets[name]
        assert "covered_weighted_count_pct" in row, name
        assert "mean_log_score_hard" in row, name
        assert abs(row["mean_log_score_hard"] - want[name]) < 1e-6, name
    # H4 preflop range 1.0 => k = every combo => covered; every count is a multiple of 1/n
    assert streets["preflop"]["covered_weighted_count_pct"] >= 25.0 - 1e-6
    for name, (n, _) in EXPECT.items():
        c = streets[name]["covered_weighted_count_pct"] * n / 100.0
        assert abs(c - round(c)) < 1e-6, name


def test_cli_range_one_means_uniform_and_fully_covered():
    # range 1.0 on every street: k = N, so every shown hand is in the top k; H = all, score 0
    one = [hand("b200c/kk/kk/kk", 0, ["9c", "2c"], ["Qh", "Jh"], ["Td", "4s", "3d", "8c", "Ks"],
                [dec(0, "c", 1.0), dec(3, "k", 1.0), dec(4, "k", 1.0), dec(5, "k", 1.0)]),
           hand("b250c/kk/kk/kk", 1, ["Ad", "Kc"], ["8d", "3c"], ["9s", "5h", "2d", "Jc", "6h"],
                [dec(0, "b250", 1.0), dec(3, "k", 1.0), dec(4, "k", 1.0), dec(5, "k", 1.0)])]
    with tempfile.TemporaryDirectory() as d:
        log = pathlib.Path(d) / "o.jsonl"
        log.write_text("".join(json.dumps(h) + "\n" for h in one))
        out = pathlib.Path(d) / "o.json"
        r = subprocess.run([sys.executable, str(TOOL), str(log), "--out", str(out)],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        streets = json.loads(out.read_text())["streets"]
    for name in ("preflop", "flop", "turn", "river"):
        assert streets[name]["n"] == 2
        assert abs(streets[name]["covered_weighted_count_pct"] - 100.0) < 1e-6, name
        assert abs(streets[name]["mean_log_score_hard"]) < 1e-9, name


# ---- no lookahead (#37): a decision sees only Slumbot's actions BEFORE it -----------------

def street_rows(h):
    with tempfile.TemporaryDirectory() as d:
        log = pathlib.Path(d) / "one.jsonl"
        log.write_text(json.dumps(h) + "\n")
        out = pathlib.Path(d) / "one.json"
        r = subprocess.run([sys.executable, str(TOOL), str(log), "--out", str(out)],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        return json.loads(out.read_text())["streets"]


def assert_rows_equal(a, b, street):
    assert a[street]["n"] == b[street]["n"]
    for k, v in a[street].items():
        assert abs(v - b[street][k]) < 1e-9, (street, k, v, b[street][k])


def test_river_decision_ignores_slumbots_response_to_our_bet():
    # We are the big blind (act first postflop). Identical up to our river bet b500; only his
    # answer differs: fold vs call. Our river decision is the last one.
    args = (0, ["9c", "2c"], ["Qh", "Jh"], ["Td", "4s", "3d", "8c", "Ks"])
    decs = [dec(0, "c", 0.45), dec(3, "k", 0.45), dec(4, "k", 0.45), dec(5, "b500", 0.45)]
    fold = street_rows(hand("b200c/kk/kk/b500f", *args, decs))
    call = street_rows(hand("b200c/kk/kk/b500c", *args, decs))
    assert_rows_equal(fold, call, "river")


def test_flop_check_ignores_his_later_bet():
    # Our flop check, then his flop bet (and our call) vs. he checks behind. The check decision
    # must score the same. Only the check is listed as a decision in both logs.
    args = (0, ["9c", "2c"], ["Qh", "Jh"], ["Td", "4s", "3d"])
    decs = [dec(0, "c", 0.45), dec(3, "k", 0.45)]
    bet = street_rows(hand("b200c/kb300c", *args, decs))
    behind = street_rows(hand("b200c/kk", *args, decs))
    assert_rows_equal(bet, behind, "flop")


# ---- polarised bets and the sweep's knobs (#37, tune37.py) ---------------------------------
# Names FIXED HERE (the sweep driver's: k, alpha, eps, kp -> prior_steep, b -> bluff):
#   p_action(action, s, raise_cut, fold_cut, k=12.0, eps=0.05, bluff=0.0)
#       bluff=0 is exactly the old curve. With r = 1 - raise_cut and b = bluff > 0, bet/raise use
#       up = min(1, sig(k*(s - (1 - r*(1-b)))) + sig(k*(r*b - s))): a value region above
#       1 - r(1-b) and a bluff region below r*b. fold/call/check are built from this `up`.
#   update(w, action, s, raise_rate, fold_rate, alpha=0.05, k=12.0, eps=0.05, bluff=0.0)
#   prior_weights(dead=(), steep=12.0)   -> 0.05 + 0.9*sig(steep*(s - 0.5))
#   measure(hands, k=12.0, alpha=0.05, eps=0.05, prior_steep=12.0, bluff=0.0, postflop_only=False)
#   CLI: --k --alpha --eps --prior-steep --bluff (defaults as above) and --postflop-only: preflop
#       rows score the hard range only (weighted pct = hard pct, mean_log_score = mean_log_score_hard)
#       and weights start from the prior at the flop.
GRID = [i / 20 for i in range(21)]
ACTS = ("raise", "bet", "call", "fold", "check")


def test_bluff_zero_is_todays_p_action_exactly():
    rl = lab()
    for a in ACTS:
        for s in GRID:
            for rc, fc in ((0.65, 0.3), (0.9, 0.05)):
                old = rl.p_action(a, s, rc, fc)
                assert rl.p_action(a, s, rc, fc, bluff=0.0) == old
                assert rl.p_action(a, s, rc, fc, 12.0, 0.05, 0.0) == old


def test_polarised_bet_is_u_shaped_and_bounded():
    rl = lab()
    for a in ("bet", "raise"):
        lo, mid, hi = (rl.p_action(a, s, 0.65, 0.3, bluff=0.33) for s in (0.02, 0.5, 0.98))
        assert lo > mid and hi > mid
    for a in ACTS:
        for s in GRID:
            p = rl.p_action(a, s, 0.65, 0.3, bluff=0.33)
            assert 0.05 - 1e-12 <= p <= 1.0 + 1e-12, (a, s, p)


def test_bluff_mass_share_matches_requested():
    # k large so the sigmoids are near-steps: low region ~ [0, r*b], value ~ [1-r(1-b), 1].
    # Mass above eps: share_low = r*b / r = b. Tolerance 0.02 (edge smoothing ~ 1/k).
    rl = lab()
    eps, r, k, n = 0.05, 0.4, 400.0, 4000
    for b in (0.2, 0.33, 0.5):
        ss = [(i + 0.5) / n for i in range(n)]
        ps = [(rl.p_action("bet", s, 1 - r, 0.3, k=k, eps=eps, bluff=b) - eps) / (1 - 2 * eps) for s in ss]
        low = sum(p for s, p in zip(ss, ps) if s < 0.5) / n
        tot = sum(ps) / n
        assert abs(tot - r) < 0.02, (b, tot)
        assert abs(low / tot - b) < 0.02, (b, low / tot)


def test_polarised_river_bet_keeps_weight_on_a_weak_hand():
    rl = lab()
    dead = set(BOARD) | OURS
    s = rl.strength_pct(BOARD, dead)
    weak = min(s, key=s.get)  # the very weakest combo on this board
    prior = rl.prior_weights(dead)
    ratio = {}
    for b in (0.0, 0.33):
        w = rl.update(dict(prior), "bet", s, 0.35, 0.3, bluff=b)
        ratio[b] = (w[weak] / sum(w.values())) / (prior[weak] / sum(prior.values()))  # share vs prior
    assert ratio[0.33] > 2 * ratio[0.0]
    assert ratio[0.33] > 1.0, "after a bet the bluff-region hand holds more share than before it"
    assert ratio[0.0] < 1.0


def run_flags(d, flags, name="o.json", logs=None):
    if logs is None:
        logs = [pathlib.Path(d) / "s.jsonl"]
        logs[0].write_text("".join(json.dumps(h) + "\n" for h in HANDS))
    out = pathlib.Path(d) / name
    r = subprocess.run([sys.executable, str(TOOL), *map(str, logs), "--out", str(out), *flags],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout, json.loads(out.read_text())["streets"]


def test_cli_flags_change_output_and_defaults_reproduce():
    with tempfile.TemporaryDirectory() as d:
        base = run_flags(d, [], "base.json")
        explicit = run_flags(d, ["--k", "12", "--alpha", "0.05", "--eps", "0.05",
                                 "--prior-steep", "12", "--bluff", "0"], "e.json")
        assert explicit == base
        for flag, val in (("--k", "4"), ("--alpha", "0.3"), ("--eps", "0.15"),
                          ("--prior-steep", "4"), ("--bluff", "0.33")):
            assert run_flags(d, [flag, val], "x.json")[1] != base[1], flag


def test_cli_postflop_only_scores_preflop_with_the_hard_range():
    with tempfile.TemporaryDirectory() as d:
        base = run_flags(d, [], "base.json")[1]
        pf = run_flags(d, ["--postflop-only"], "pf.json")[1]
    row = pf["preflop"]
    assert abs(row["mean_log_score"] - row["mean_log_score_hard"]) < 1e-9
    assert abs(row["covered_weighted_pct"] - row["covered_hard_pct"]) < 1e-9
    assert abs(row["covered_weighted_count_pct"] - row["covered_hard_pct"]) < 1e-9
    assert row["mean_log_score_hard"] == base["preflop"]["mean_log_score_hard"]
    assert pf["flop"]["mean_log_score"] != base["flop"]["mean_log_score"], "flop starts from the prior"


def test_cli_skips_hands_without_slumbots_cards():
    # a hand whose bot_hole is null, [] or missing is counted in no street and changes no score
    for label, bot in (("null", None), ("empty", []), ("missing", "drop")):
        extra = hand("b200c/kk/kk/kk", 0, ["9c", "2c"], bot, ["Td", "4s", "3d", "8c", "Ks"],
                     [dec(0, "c", 0.45), dec(3, "k", 0.45), dec(4, "k", 0.45), dec(5, "k", 0.45)])
        if bot == "drop":
            del extra["bot_hole"]
        with tempfile.TemporaryDirectory() as d:
            base = run_flags(d, [], "base.json")[1]
            log = pathlib.Path(d) / "x.jsonl"
            log.write_text("".join(json.dumps(h) + "\n" for h in [*HANDS, extra]))
            got = run_flags(d, [], "x.json", logs=[log])[1]
        assert got == base, label

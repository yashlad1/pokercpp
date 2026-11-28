#!/usr/bin/env python3
"""Black-box tests for the 7-card evaluator in tools/slumbot_luck.py (strength, IDX).

Public contract only: strength(7 (rank, suit) tuples) -> tuple; larger tuple = better hand, equal = exact tie.
Rank 0-12 = 2..A, suit 0-3. Expected orders below are worked out by hand. Run with an interpreter that has
pokerkit (the agreement check compares against StandardHighHand).
"""
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pokerkit import StandardHighHand  # noqa: E402
from slumbot_luck import IDX, strength  # noqa: E402

DECK = [r + s for r in "23456789TJQKA" for s in "cdhs"]


def S(cards):
    return strength([IDX[c] for c in cards.split()])


def gt(a, b):
    assert S(a) > S(b) and not S(b) > S(a) and S(a) != S(b), (a, b)


def eq(a, b):
    assert S(a) == S(b) and not S(a) > S(b) and not S(b) > S(a), (a, b)


def test_idx_mapping():
    assert IDX["2c"][0] == 0 and IDX["As"][0] == 12
    assert len({IDX[r + s][1] for r in "2" for s in "cdhs"}) == 4
    assert len({IDX[c] for c in DECK}) == 52


def test_wheel_vs_six_high_straight():
    gt("2s 3d 4c 5h 6s 9d Kc", "As 2d 3c 4h 5s 9d Kc")


def test_wheel_vs_ace_high():
    gt("As 2d 3c 4h 5s 9d Kc", "As 2d 3c 4h 9s Jd Kc")


def test_broadway_vs_king_high_straight():
    gt("As Kd Qc Jh Ts 2d 3c", "Ks Qd Jc Th 9s 2d 3c")


def test_flush_vs_straight():
    gt("2s 5s 9s Js Ks 3d 4c", "5c 6d 7h 8s 9c Kd 2h")


def test_full_house_vs_flush():
    gt("Kc Kd Ks 2h 2d 9s 4c", "As 3s 7s 9s Js 2c 4d")


def test_quads_kickers():
    gt("9c 9d 9h 9s Ac 2d 3c", "9c 9d 9h 9s Kc Qd 3c")


def test_two_pair_kickers():
    gt("Ac Ad Kc Kd 9s 2h 3d", "Ac Ad Kc Kd 8s 2h 3d")


def test_two_pair_from_three_pairs():
    gt("Ac Ad Kc Kd Qs Qh 2c", "Ac Ad Kc Kd Js 3h 2c")   # kicker Q beats J
    eq("Ac Ad Kc Kd Qs Qh 2c", "Ac Ad Kc Kd Qs 2h 3d")   # best two pair + Q kicker either way


def test_trips_vs_two_pair():
    gt("2c 2d 2h 5s 9c Jd Ks", "Ac Ad Kc Kd 5s 7h 9d")


def test_straight_flush_vs_quads():
    gt("5s 6s 7s 8s 9s Ac Ad", "Ac Ad Ah As Kc Kd 2h")


def test_steel_wheel_vs_six_high_straight_flush():
    gt("2h 3h 4h 5h 6h Kd Qc", "As 2s 3s 4s 5s Kd Qc")
    gt("As 2s 3s 4s 5s Kd Qc", "Ac Ad Ah As Kc Kd 2h")   # still a straight flush, beats quads


def test_flush_fifth_card():
    gt("As Ks Qs Js 9s 2d 3c", "Ac Kc Qc Jc 8c 2d 3h")


def test_board_plays_ties():
    eq("As Ks Qs Js Ts 2c 3d", "As Ks Qs Js Ts 4h 5d")           # royal flush on board
    eq("Ac Kd Qh Jc 9s 2d 3d", "Ac Kd Qh Jc 9s 2h 4c")           # ace-high on board


def test_seven_card_flush_top_five_count():
    eq("As Ks Qs Js 9s 8s 2s", "As Ks Qs Js 9s 3d 4c")
    gt("As Ks Qs Js 9s 8s 3d", "As Ks Qs Js 8s 7s 3d")


def test_agreement_with_pokerkit():
    rng = random.Random(194)
    pools = [DECK,
             [c for c in DECK if c[1] in "sh"],                    # two suits: flushes common
             [c for c in DECK if c[0] in "6789TJQ"],               # connected ranks: straights common
             [c for c in DECK if c[0] in "A2345"],                 # wheel territory
             [c for c in DECK if c[0] in "789TJ" or c[1] == "s"]]
    n = bad = 0
    for i in range(20000):
        pool = pools[0] if i % 2 == 0 else pools[1 + (i // 2) % 4]
        d = rng.sample(pool, 9)
        a, b, board = d[0:2], d[2:4], d[4:]
        ka = StandardHighHand.from_game("".join(a), "".join(board))
        kb = StandardHighHand.from_game("".join(b), "".join(board))
        sa, sb = S(" ".join(a + board)), S(" ".join(b + board))
        n += 1
        if (sa > sb) != (ka > kb) or (sa == sb) != (ka == kb) or (sb > sa) != (kb > ka):
            bad += 1
    assert n == 20000 and bad == 0, f"{bad} mismatches in {n}"


if __name__ == "__main__":
    sys.exit(__import__("subprocess").call([sys.executable, "-m", "pytest", "-q", __file__]))

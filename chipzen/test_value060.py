"""Black-box self-check for the value bet at shaded equity >= 0.60 when checked to (v4.4.0; was 0.62).

Run:  python3 chipzen/test_value060.py [MODULE_DIR]
"""

import sys

MODULE_DIR = sys.argv[1] if len(sys.argv) > 1 else "chipzen"
sys.path.insert(0, MODULE_DIR)

import pokercpp_engine

SEED = 4242


def decide(hole, board):
    # Flop, checked to (to_call 0), pot 200, 100 bb deep: no short-stack rule applies.
    return pokercpp_engine.decide(hole, board, 200, 0, 100, 10000, 10000, 100,
                                  sims=6000, villain_raises=0, seed=SEED)


# As 9c on 9d 8h Th: shaded equity about 0.61, inside [0.60, 0.62).
PROBE = (["9c", "As"], ["9d", "8h", "Th"])
# As 2h on Qh 9c 2c: shaded equity about 0.57, no bluff.
CONTROL = (["As", "2h"], ["Qh", "9c", "2c"])


def test_probe_equity_in_band():
    d = decide(*PROBE)
    assert 0.60 <= d["realized"] < 0.62, d


def test_probe_bets_two_thirds_pot():
    d = decide(*PROBE)
    assert d["action"] == "raise" and d["amount"] == 132, d


def test_control_does_not_bet():
    d = decide(*CONTROL)
    assert 0.55 <= d["realized"] < 0.60 and not d["bluff"], d
    assert d["action"] == "check", d


if __name__ == "__main__":
    failed = []
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("PASS", name)
            except AssertionError as ex:
                print("FAIL", name, ex)
                failed.append(name)
    if failed:
        sys.exit(1)
    print("value 0.60 tests: all passed")

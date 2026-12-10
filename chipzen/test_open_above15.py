"""Black-box self-check for the wider open above 15 bb (v4.3.0).

Unopened preflop, small blind owing half a big blind: with raw equity >= 0.45 the bot opens to 2.5 bb when
its stack is above 15 bb. At 15 bb or less the open threshold stays 0.50.

Run:  python3 chipzen/test_open_above15.py [MODULE_DIR]
"""

import sys

MODULE_DIR = sys.argv[1] if len(sys.argv) > 1 else "chipzen"
sys.path.insert(0, MODULE_DIR)

import pokercpp_engine

BB = 100
# Jh 6d has equity about 0.475 (found by scanning all 169 hands at 25 bb), inside [0.45, 0.50).
PROBE = ["Jh", "6d"]
LOW = ["7h", "2d"]  # equity about 0.34


def decide(hole, stack):
    return pokercpp_engine.decide(hole, [], 150, 50, 100, stack, stack, BB,
                                  sims=4000, villain_raises=0, seed=4242)


def opens(d):
    return d["action"] == "raise" and d["amount"] == 250


def test_probe_equity_in_band():
    e = decide(PROBE, 2500)["equity"]
    assert 0.45 <= e < 0.50, e


def test_opens_at_25bb():
    d = decide(PROBE, 2500)
    assert opens(d), d


def test_no_open_at_15bb():
    d = decide(PROBE, 1500)
    assert not opens(d), d


def test_opens_at_15_5bb():
    d = decide(PROBE, 1550)
    assert opens(d), d


def test_low_equity_does_not_open_at_25bb():
    d = decide(LOW, 2500)
    assert d["equity"] < 0.45, d
    assert not opens(d), d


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
    print("open above 15 bb tests: all passed")

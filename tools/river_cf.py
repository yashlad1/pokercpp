#!/usr/bin/env python3
"""Offline score for #204: would the range lab's board-aware range have made better river call/fold
decisions than the bot did? Slumbot shows his cards, so the result of a switch is exact:
  fold -> call: +P (we win), -C (we lose), (P - C)/2 (tie); call -> fold: the negative of that.

  river_cf.py --train LOG [LOG ...] --score LOG [LOG ...] [--seed N] [--out FILE.json]

Measurement only. The model is range_lab's weighted range with the polarised bet curve and config A's knobs;
his action rates are pooled from the training logs only. His cards only score the switch: never removal,
weights or rates. Variants: "full" updates on his actions on every street, "river_only" on the river only.
"""
import argparse
import json
import pathlib
import random
import sys

from pokerkit import StandardHighHand

import range_lab as rl

K, ALPHA, EPS, STEEP, BLUFF = 8.0, 0.3, 0.15, 4.0, 0.33  # config A; BLUFF is the --bluff default
BB = 100
BOOT = 2000
VARIANTS = {"full": (0, 3, 4, 5), "river_only": (5,)}


def river_weights(h, streets, R, bluff=BLUFF):
    """(weights, his river actions, strength) at the river, from the prior and his actions on `streets`."""
    w = None
    for st in streets:
        board = h["board"][:rl.NBOARD[st]]
        dead = set(h["hole"]) | set(board)
        w = rl.prior_weights(dead, STEEP) if w is None else {c: v for c, v in w.items() if not set((c[:2], c[2:])) & dead}
        theirs = [(a, j) for s_, a, j in rl.slumbot_actions(h) if s_ == st]
        if st == 5:
            return w, theirs, rl.strength_pct(board, dead) if theirs else None
        s = rl.strength_pct(board, dead) if theirs else None
        for a, _ in theirs:
            w = rl.update(w, a, s, *R["open" if a in ("bet", "check") else "face"], ALPHA, K, EPS, bluff)


def equity(mine, board, w):
    b = "".join(board)
    tot = num = 0.0
    for c, v in w.items():
        o = StandardHighHand.from_game(c, b)
        tot += v
        num += v * (1.0 if mine > o else 0.5 if mine == o else 0.0)
    return num / tot


def switch_result(mine, his, P, C):
    return P if mine > his else -C if mine < his else (P - C) / 2


def paired(score, S, seed):
    """Day 3 check on arm B's own logs (played at river call scale S). A is "S off": fold iff equity <= to_call/(pot+to_call).
    A switch is a logged fold A would have called; B - A = -result. The check: B's logged call/fold must follow equity*S."""
    n = raises = switches = 0
    chk = {"mismatches": 0, "ambiguous": 0, "missing_bot_hole": 0}
    hands, c_eq, c_win = [], [], []
    for h in score:
        net, scored = 0.0, False
        for d in h["decisions"]:
            if d["street"] != 5 or d["to_call"] <= 0:
                continue
            a = d["sent"][0]
            if a == "b":
                raises += 1
                continue
            if a not in "cf":
                continue
            P, C = d["pot"], d["to_call"]
            req = C / (P + C)
            if abs(d["equity"] * S - req) <= S * 0.00005:
                chk["ambiguous"] += 1
            elif (a == "f") != (d["equity"] * S <= req):
                chk["mismatches"] += 1
            if not h.get("bot_hole"):
                chk["missing_bot_hole"] += 1
                continue
            if len(h["board"]) < 5:
                continue
            res = switch_result(StandardHighHand.from_game("".join(h["hole"]), "".join(h["board"])),
                                StandardHighHand.from_game("".join(h["bot_hole"]), "".join(h["board"])), P, C)
            scored = True
            n += 1
            if a == "f" and d["equity"] > req:
                switches += 1
                net -= res
            if a == "c":
                c_eq.append(d["equity"])
                c_win.append(1.0 if res == P else 0.0 if res == -C else 0.5)
        if scored:
            hands.append(net)
    return {"n_scored": n, "n_raises_skipped": raises, "switch_fold_to_call": switches, "net_chips": sum(hands),
            "net_bb_per_100": sum(hands) / BB / len(hands) * 100 if hands else None,
            "ci95": bootstrap(hands, seed), "calib": {"logged_equity_mean": mean(c_eq), "logged_win_rate": mean(c_win)},
            "check": chk}


def paired_model(score, seed):
    """Arm B's logs played with the river win model on (#221) against live rule A: call iff equity > C/(P+C).
    check: B's logged c/f must follow river_p <= req (fold)."""
    n = raises = to_fold = to_call = 0
    chk = {"mismatches": 0, "ambiguous": 0, "missing_river_p": 0, "missing_bot_hole": 0}
    hands = []
    for h in score:
        net, scored = 0.0, False
        for d in h["decisions"]:
            if d["street"] != 5 or d["to_call"] <= 0:
                continue
            a = d["sent"][0]
            if a == "b":
                raises += 1
                continue
            if a not in "cf":
                continue
            P, C = d["pot"], d["to_call"]
            req = C / (P + C)
            rp = d.get("river_p")
            if rp is None:
                chk["missing_river_p"] += 1
            elif abs(rp - req) <= 0.00003:
                chk["ambiguous"] += 1
            elif (a == "f") != (rp <= req):
                chk["mismatches"] += 1
            if not h.get("bot_hole"):
                chk["missing_bot_hole"] += 1
                continue
            if len(h["board"]) < 5:
                continue
            res = switch_result(StandardHighHand.from_game("".join(h["hole"]), "".join(h["board"])),
                                StandardHighHand.from_game("".join(h["bot_hole"]), "".join(h["board"])), P, C)
            scored = True
            n += 1
            live_calls = d["equity"] > req
            if a == "c" and not live_calls:
                to_fold += 1
                net += res
            elif a == "f" and live_calls:
                to_call += 1
                net -= res
        if scored:
            hands.append(net)
    return {"n_scored": n, "n_raises_skipped": raises, "switch_call_where_live_folds": to_fold,
            "switch_fold_to_call": to_call, "net_chips": sum(hands),
            "net_bb_per_100": sum(hands) / BB / len(hands) * 100 if hands else None,
            "ci95": bootstrap(hands, seed), "check": chk}


def score_hand(h, R, bluff=BLUFF, scale=None):
    """[(variant, model_equity, call_result, P, C, logged_call)] for each scored decision, plus raises skipped."""
    river = [(n, d) for n, d in enumerate(d for d in h["decisions"] if d["street"] == 5) if d["to_call"] > 0]
    raises = sum(d["sent"][0] == "b" for _, d in river)
    river_idx = [(n, d) for n, d in river if d["sent"][0] in "cf"]
    if not river_idx or len(h["board"]) < 5:
        return [], raises
    board = h["board"]
    mine = StandardHighHand.from_game("".join(h["hole"]), "".join(board))
    his = StandardHighHand.from_game("".join(h["bot_hole"]), "".join(board))
    def result(P, C):  # gain of a fold -> call; a call -> fold gains the negative
        return switch_result(mine, his, P, C)

    out = []
    if scale is not None:  # logged bot, but a call whose equity * scale no longer passes the call test folds
        for n_dec, d in river_idx:
            P, C = d["pot"], d["to_call"]
            res = result(P, C)
            out.append(("scale", d["equity"] * scale, res, P, C, d["sent"][0] == "c", d["equity"]))
    for v, streets in VARIANTS.items():
        w, theirs, s = river_weights(h, streets, R, bluff)
        idx = 0
        for n_dec, d in river_idx:
            while idx < len(theirs) and theirs[idx][1] <= n_dec:  # only his actions before this decision
                a = theirs[idx][0]
                w = rl.update(w, a, s, *R["open" if a in ("bet", "check") else "face"], ALPHA, K, EPS, bluff)
                idx += 1
            P, C = d["pot"], d["to_call"]
            res = result(P, C)
            out.append((v, equity(mine, board, w), res, P, C, d["sent"][0] == "c", d["equity"]))
    return out, raises


def bootstrap(per_hand, seed):
    n = len(per_hand)
    if not n:
        return None
    rng = random.Random(seed)
    vals = sorted(sum(per_hand[rng.randrange(n)] for _ in range(n)) / BB / n * 100 for _ in range(BOOT))
    return [vals[int(0.025 * BOOT)], vals[int(0.975 * BOOT) - 1]]


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def run(train, score, seed, bluff=BLUFF, scale=None):
    R = rl.rates([h for h in train if h.get("bot_hole")])
    variants = list(VARIANTS) + (["scale"] if scale is not None else [])
    rep = {v: {"n_scored": 0, "n_raises_skipped": 0, "switch_call_to_fold": 0, "switch_fold_to_call": 0,
               "net_chips": 0.0, "hands": []} for v in variants}
    cal = {v: {"m_eq": [], "m_win": [], "l_eq": [], "l_win": []} for v in variants}
    for h in score:
        if not h.get("bot_hole"):
            continue
        rows, raises = score_hand(h, R, bluff, scale)
        per = {v: 0.0 for v in variants}
        for v, eq, res, P, C, logged_call, logged_eq in rows:
            r, c = rep[v], cal[v]
            win = 1.0 if res == P else 0.0 if res == -C else 0.5
            model_call = (logged_call and eq > C / (P + C)) if v == "scale" else eq >= C / (P + C)
            r["n_scored"] += 1
            for call, tag, e in ((model_call, "m", eq), (logged_call, "l", logged_eq)):
                if call:
                    c[tag + "_eq"].append(e)
                    c[tag + "_win"].append(win)
            if model_call != logged_call:
                r["switch_fold_to_call" if model_call else "switch_call_to_fold"] += 1
                per[v] += res if model_call else -res
        for v in variants:
            rep[v]["n_raises_skipped"] += raises
            if any(x[0] == v for x in rows):
                rep[v]["hands"].append(per[v])
    out = {}
    for v, r in rep.items():
        net, hands = sum(r["hands"]), r["hands"]
        c = cal[v]
        out[v] = {"n_scored": r["n_scored"], "n_raises_skipped": r["n_raises_skipped"],
                  "switch_call_to_fold": r["switch_call_to_fold"], "switch_fold_to_call": r["switch_fold_to_call"],
                  "net_chips": net, "net_bb_per_100": net / BB / len(hands) * 100 if hands else None,
                  "ci95": bootstrap(hands, seed),
                  "calib": {"model_equity_mean": mean(c["m_eq"]), "model_win_rate": mean(c["m_win"]),
                            "logged_equity_mean": mean(c["l_eq"]), "logged_win_rate": mean(c["l_win"])}}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", nargs="+")
    ap.add_argument("--score", nargs="+", required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out")
    ap.add_argument("--bluff", type=float, default=BLUFF)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--scale", type=float)
    g.add_argument("--paired", type=float, help="score logs are arm B played at river call scale S: paired check against S off")
    g.add_argument("--paired-model", action="store_true", help="score logs are arm B with the river win model on: paired check against the live rule")
    a = ap.parse_args()
    load = lambda ps: [json.loads(line) for p in ps for line in open(p) if line.strip()]
    if a.scale is not None and not 0 < a.scale <= 1:
        ap.error("--scale must be in (0, 1]")
    if a.paired_model:
        rep = {"paired_model": paired_model(load(a.score), a.seed)}
    elif a.paired is not None:
        if not 0 < a.paired <= 1:
            ap.error("--paired must be in (0, 1]")
        rep = {"paired": paired(load(a.score), a.paired, a.seed)}
    elif not a.train:
        ap.error("--train is required without --paired/--paired-model")
    else:
        rep = run(load(a.train), load(a.score), a.seed, a.bluff, a.scale)
    for v, r in rep.items():
        print(v, json.dumps(r))
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(rep, indent=1))


if __name__ == "__main__":
    sys.exit(main())

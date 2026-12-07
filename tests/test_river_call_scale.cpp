// Black-box tests of chipzen/decide.h riverCallScale (#190): the last decideFull parameter.
// On the river, facing a bet, fold iff equity*scale <= required, unless raw equity >= 0.75 and a raise is possible.
// Run:  ./tests/test_river_call_scale

#include "../chipzen/decide.h"

#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using chipzen::Decision;
using chipzen::decideFull;
using chipzen::parseCard;

namespace {

int failures = 0;
void check(bool ok, const std::string &name) {
    if (!ok) { ++failures; std::printf("  FAIL: %s\n", name.c_str()); }
}

std::vector<Card> cards(const std::string &s) {
    std::vector<Card> out;
    for (size_t i = 0; i + 1 < s.size(); i += 2) {
        Card c(Rank::Two, Suit::Hearts);
        if (!parseCard(s.substr(i, 2), c)) { std::printf("bad card %s\n", s.c_str()); std::exit(2); }
        out.push_back(c);
    }
    return out;
}

const unsigned long long SEED = 12345;
const int SIMS = 1000;
const char *RIVER = "Ks7d2c9h4s";

struct St { const char *hole, *board; int pot, toCall, minR, maxR, stack, bb; };

// Same seed and cards every call. The range depends on the price, so equity is re-read per state.
Decision run(const St &s, double scale) {
    return decideFull(cards(s.hole), cards(s.board), s.pot, s.toCall, s.minR, s.maxR, s.stack, s.bb, SIMS, 0,
                      1.0, true, 0.0, SEED, chipzen::kPreflopRealization, 0, chipzen::kCallNarrow, scale);
}
Decision runOmitted(const St &s) {
    return decideFull(cards(s.hole), cards(s.board), s.pot, s.toCall, s.minR, s.maxR, s.stack, s.bb, SIMS, 0,
                      1.0, true, 0.0, SEED, chipzen::kPreflopRealization, 0, chipzen::kCallNarrow);
}
bool same(const Decision &a, const Decision &b) {
    return a.action == b.action && a.amount == b.amount && a.equity == b.equity && a.required == b.required;
}
bool overlaps(const std::string &h, const std::string &b) {
    for (size_t i = 0; i < h.size(); i += 2)
        for (size_t j = 0; j < b.size(); j += 2) if (h.compare(i, 2, b, j, 2) == 0) return true;
    return false;
}

const char *RIVER_HOLES[] = {"QhJd", "Ah9d", "KhQd", "8h6d", "AhAd", "5h3d", "Kh5d", "9s9d"};
const int TO_CALLS[] = {100, 250, 500, 750, 1000, 2000, 5000};

// pot includes his bet: pot = 600 + toCall
St riverState(const char *hole, int toCall) { return {hole, RIVER, 600 + toCall, toCall, 2 * toCall, 20000, 20000, 100}; }

void testDefaultMatchesOmitted() {
    std::printf("(a) scale 1.0 == argument omitted\n");
    const char *boards[] = {"", "", "Ks7d2c", "Ks7d2c", "Ks7d2c9h", "Ks7d2c9h", RIVER, RIVER};
    int n = 0, calls = 0, folds = 0, raises = 0;
    for (const char *hole : RIVER_HOLES)
        for (const char *board : boards)
            for (int tc : {0, 100, 500, 2000}) {
                if (overlaps(hole, board)) continue;
                St s{hole, board, 600 + tc, tc, tc > 0 ? 2 * tc : 100, 20000, 20000, 100};
                Decision a = run(s, 1.0), o = runOmitted(s);
                check(same(a, o), std::string("omitted==1.0 ") + hole + " " + board + " tc=" + std::to_string(tc));
                ++n; calls += a.action == "call"; folds += a.action == "fold"; raises += a.action == "raise";
            }
    std::printf("  %d states, %d calls, %d folds, %d raises\n", n, calls, folds, raises);
    check(calls > 0 && folds > 0 && raises > 0, "sweep covers call, fold and raise");
}

void testScaleFoldsMarginalCalls() {
    std::printf("(b) river call -> fold when equity*0.6 <= required\n");
    const double S = 0.6;
    int foldAtScale = 0, callBelow = 0;
    for (const char *hole : RIVER_HOLES)
        for (int tc : TO_CALLS) {
            St s = riverState(hole, tc);
            Decision d1 = run(s, 1.0), d6 = run(s, S);
            if (d1.equity >= 0.75 || d1.action == "raise") continue;
            check(d6.equity == d1.equity && d6.required == d1.required, "logged equity/required unchanged");
            bool fold = d1.equity * S <= d1.required;
            check(d6.action == (fold ? "fold" : "call"), std::string("scale 0.6 rule ") + hole + " tc=" + std::to_string(tc));
            if (d1.equity > d1.required) {  // call at 1.0
                check(d1.action == "call", "call at 1.0 when equity > required");
                if (fold) ++foldAtScale; else ++callBelow;
            }
        }
    std::printf("  folds-at-0.6-but-calls-at-1.0: %d, still-calls-at-0.6: %d\n", foldAtScale, callBelow);
    check(foldAtScale > 0, "found a state that calls at 1.0 and folds at 0.6");
    check(callBelow > 0, "found a state that still calls at 0.6");

    // Equality: e*s == required exactly. Folds (<=).
    for (const char *hole : RIVER_HOLES)
        for (int tc : TO_CALLS) {
            St s = riverState(hole, tc);
            Decision d1 = run(s, 1.0);
            if (d1.equity >= 0.75 || d1.action != "call" || d1.equity <= 0) continue;
            double sc = d1.required / d1.equity;
            for (int i = 0; i < 4 && d1.equity * sc != d1.required; ++i)
                sc = std::nextafter(sc, d1.equity * sc < d1.required ? 2.0 : 0.0);
            if (d1.equity * sc != d1.required) continue;
            Decision de = run(s, sc);
            check(de.action == "fold", "equality e*s == required folds");
            std::printf("  equality case %s tc=%d: e=%.17g s=%.17g -> %s\n", hole, tc, d1.equity, sc, de.action.c_str());
            return;
        }
    std::printf("  no exact e*s == required state found\n");
}

void testRaiseSurvivesScale() {
    std::printf("(c) equity >= 0.75 facing an overbet\n");
    const char *strong[] = {"AhAd", "KhKd", "KhQd", "Kh9d", "KhJd", "Ah9d", "9s9d", "AhKd"};
    int raised = 0, foldedNoRaise = 0;
    for (const char *hole : strong)
        for (int tc : {2000, 5000, 10000}) {
            St s{hole, RIVER, 100 + tc, tc, 2 * tc, 40000, 40000, 100};
            Decision d1 = run(s, 1.0);
            if (d1.equity < 0.75) continue;
            Decision d6 = run(s, 0.6);
            check(d1.action == "raise" && d6.action == "raise" && d6.amount == d1.amount,
                  std::string("raise survives 0.6 ") + hole + " tc=" + std::to_string(tc));
            ++raised;
            // No raise possible: same state, maxRaise 0.
            St n = s; n.minR = 0; n.maxR = 0;
            Decision n1 = run(n, 1.0), n6 = run(n, 0.6);
            check(n1.action != "raise", "no raise possible at 1.0");
            bool fold = n6.equity * 0.6 <= n6.required;
            check(n6.action == (fold ? "fold" : "call"), "no-raise follows the scale rule");
            if (fold) { check(n1.action == "call" && n6.action == "fold", "no raise: call -> fold"); ++foldedNoRaise; }
        }
    std::printf("  raise states: %d, no-raise folds at 0.6: %d\n", raised, foldedNoRaise);
    check(raised > 0, "found a raise state with equity >= 0.75");
    check(foldedNoRaise > 0, "found a no-raise state with equity >= 0.75 and e*0.6 <= required");
}

void testFlopTurnUnchanged() {
    std::printf("(d) flop and turn ignore the scale\n");
    const char *boards[] = {"Ks7d2c", "Ks7d2c9h"};
    int calls = 0, n = 0;
    for (const char *board : boards)
        for (const char *hole : RIVER_HOLES)
            for (int tc : TO_CALLS) {
                if (overlaps(hole, board)) continue;
                St s{hole, board, 600 + tc, tc, 2 * tc, 20000, 20000, 100};
                Decision a = run(s, 1.0), c = run(s, 0.6);
                check(same(a, c), std::string("flop/turn same ") + hole + " " + board + " tc=" + std::to_string(tc));
                ++n; calls += a.action == "call";
            }
    std::printf("  %d states, %d calls\n", n, calls);
    check(calls > 0, "flop/turn sweep includes calls");
}

void testRiverNoBetUnchanged() {
    std::printf("(e) river with toCall == 0 ignores the scale\n");
    int bets = 0;
    for (const char *hole : RIVER_HOLES) {
        St s{hole, RIVER, 500, 0, 100, 20000, 20000, 100};
        Decision a = run(s, 1.0), c = run(s, 0.6);
        check(same(a, c), std::string("river toCall=0 same ") + hole);
        bets += a.action == "raise";
    }
    check(bets > 0, "toCall=0 sweep includes a bet");
}

void testShortStackShove() {
    std::printf("(f) short-stack shove still fires at scale 0.6\n");
    St s{"AhAd", RIVER, 400, 200, 400, 800, 800, 100};  // 8 bb
    Decision a = run(s, 1.0), c = run(s, 0.6);
    check(a.equity >= 0.55, "AA equity >= 0.55");
    check(a.action == "raise" && a.amount == 800, "shove at 1.0");
    check(c.action == "raise" && c.amount == 800, "shove at 0.6");
}

}  // namespace

int main() {
    testDefaultMatchesOmitted();
    testScaleFoldsMarginalCalls();
    testRaiseSurvivesScale();
    testFlopTurnUnchanged();
    testRiverNoBetUnchanged();
    testShortStackShove();
    if (failures) { std::printf("%d FAILED\n", failures); return 1; }
    std::printf("river call scale: all passed\n");
    return 0;
}

// Black-box tests of chipzen/decide.h riverWinProb and the riverModel / villainBets / button parameters (#221).
// Run:  ./tests/test_river_model

#include "../chipzen/decide.h"

#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using chipzen::Decision;
using chipzen::decideFull;
using chipzen::parseCard;
using chipzen::riverWinProb;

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
const int BB = 100;

// pot includes the bet we face: pot = potBefore + toCall.
Decision run(const char *hole, const char *board, int potBefore, int toCall, bool model, int vb, bool button) {
    return decideFull(cards(hole), cards(board), potBefore + toCall, toCall, toCall ? 2 * toCall : BB, 20000, 20000, BB, SIMS, 0,
                      1.0, true, 0.0, SEED, chipzen::kPreflopRealization, 0, chipzen::kCallNarrow,
                      chipzen::kRiverCallScale, model, vb, button);
}
bool same(const Decision &a, const Decision &b) {
    return a.action == b.action && a.amount == b.amount && a.equity == b.equity && a.required == b.required;
}

void testValues() {
    std::printf("(a) riverWinProb against python3 values\n");
    // Expected values computed with python3: 1/(1+exp(-z)), z = -2.281 + 1.5695e + 0.313b + 0.2628v - 0.0056p + 0.2749*button.
    struct C { double e, b; int v; double p; bool bt; double want; } cs[] = {
        {0.5, 1.0, 0, 100, false, 0.14890059445949397},
        {0.5, 0.25, 2, 10, true, 0.3377135757923489},
        {0.8, 0.75, 1, 30, true, 0.39628944584229886},
        {0.2, 0.5, 3, 60, false, 0.20453300519273734},
        {0.0, 0.0, 0, 0, false, 0.09270880496891933},
    };
    for (const C &c : cs)
        check(std::fabs(riverWinProb(c.e, c.b, c.v, c.p, c.bt) - c.want) < 1e-9,
              "riverWinProb e=" + std::to_string(c.e) + " b=" + std::to_string(c.b));
}

void testMonotonic() {
    std::printf("(b) monotonic in equity\n");
    double prev = riverWinProb(0.0, 0.5, 1, 30, true);
    for (int i = 1; i <= 100; ++i) {
        double p = riverWinProb(i / 100.0, 0.5, 1, 30, true);
        check(p > prev, "increasing at equity " + std::to_string(i / 100.0));
        prev = p;
    }
}

void testBigBetFolds() {
    std::printf("(c) pot-sized river bet, moderate equity: off calls, on folds\n");
    // Pot before 2000 (20 bb), bet 2000: pot 4000 = 40 bb, betToPot 1.0.
    Decision off = run("As4d", RIVER, 2000, 2000, false, 0, false);
    Decision on = run("As4d", RIVER, 2000, 2000, true, 0, false);
    check(off.equity > 0.35 && off.equity < 0.65, "precondition: equity in (0.35, 0.65)");
    check(off.action == "call", "precondition: off calls");
    double p = riverWinProb(off.equity, 1.0, 0, 40.0, false);
    check(p < off.required, "precondition: model p < required");
    check(on.equity == off.equity && on.required == off.required, "logged equity/required unchanged");
    check(on.action == "fold", "on folds");
    std::printf("  equity %.4f required %.4f p %.4f\n", off.equity, off.required, p);
}

void testSmallBetCalls() {
    std::printf("(d) quarter-pot river bet: on calls\n");
    // Pot before 2000, bet 500: pot 2500 = 25 bb, betToPot 0.25. Villain bet twice before, we are on the button.
    Decision off = run("As4d", RIVER, 2000, 500, false, 2, true);
    Decision on = run("As4d", RIVER, 2000, 500, true, 2, true);
    check(off.equity > 0.35 && off.equity < 0.65, "precondition: equity in (0.35, 0.65)");
    double p = riverWinProb(off.equity, 0.25, 2, 25.0, true);
    check(p > off.required, "precondition: model p > required");
    check(on.action == "call", "on calls");
    std::printf("  equity %.4f required %.4f p %.4f\n", off.equity, off.required, p);
}

void testDefaultsEqualOff() {
    std::printf("(e) default arguments == explicit riverModel=false; unaffected spots\n");
    const char *holes[] = {"As4d", "QhJd", "Ah9d", "Jh8d", "8h6d", "Th9s"};
    const char *boards[] = {"", "Ks7d2c", "Ks7d2c9h", RIVER};
    int n = 0;
    for (const char *h : holes)
        for (const char *b : boards)
            for (int tc : {0, 500, 2000}) {
                Decision def = decideFull(cards(h), cards(b), 2000 + tc, tc, tc ? 2 * tc : BB, 20000, 20000, BB, SIMS, 0,
                                          1.0, true, 0.0, SEED, chipzen::kPreflopRealization, 0, chipzen::kCallNarrow,
                                          chipzen::kRiverCallScale);
                Decision off = run(h, b, 2000, tc, false, 3, true);
                Decision on = run(h, b, 2000, tc, true, 3, true);
                check(same(def, off), std::string("default == off ") + h + " " + b + " tc=" + std::to_string(tc));
                bool river = std::string(b).size() == 10;
                if (!(river && tc > 0 && def.action != "raise"))  // model only changes river call/fold
                    check(same(def, on), std::string("on unchanged ") + h + " " + b + " tc=" + std::to_string(tc));
                ++n;
            }
    std::printf("  %d states\n", n);
}

}  // namespace

int main() {
    testValues();
    testMonotonic();
    testBigBetFolds();
    testSmallBetCalls();
    testDefaultsEqualOff();
    if (failures) { std::printf("%d FAILED\n", failures); return 1; }
    std::printf("river model: all passed\n");
    return 0;
}

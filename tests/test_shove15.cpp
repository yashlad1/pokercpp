// Black-box tests of the short-stack all-in rule (#126): stack <= 15 bb and raw equity >= 0.55 -> raise to maxRaise.
// Above 15 bb or below 0.55 equity the forced shove does not apply.
// Run:  ./tests/test_shove15

#include "../chipzen/decide.h"

#include <cstdio>
#include <cstdlib>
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

const int BB = 100;
const int SIMS = 2000;

// Preflop, facing one big blind, stack given in half-big-blinds so 15.5 bb is exact.
Decision run(const char *hole, int stackHalfBB) {
    int stack = stackHalfBB * BB / 2;
    return decideFull(cards(hole), {}, 3 * BB, BB, 2 * BB, stack, stack, BB, SIMS, 0,
                      1.0, true, 0.0, 12345);
}
bool shoves(const Decision &d, int stackHalfBB) { return d.action == "raise" && d.amount == stackHalfBB * BB / 2; }

void shoveCase(const char *hole, int stackHalfBB, bool expect, const std::string &name) {
    Decision d = run(hole, stackHalfBB);
    std::printf("  %s: eq=%.3f action=%s amount=%d\n", name.c_str(), d.equity, d.action.c_str(), d.amount);
    if (expect) check(d.equity >= 0.55, name + " precondition equity>=0.55");
    check(shoves(d, stackHalfBB) == expect, name + (expect ? " must shove" : " must not shove"));
}

}  // namespace

int main() {
    std::printf("R1 strong hand, <=15 bb shoves\n");
    shoveCase("AhAd", 24, true, "AA 12bb");
    shoveCase("AhAd", 30, true, "AA 15.0bb");
    std::printf("control, <=10 bb shoves (held before the change)\n");
    shoveCase("AhAd", 20, true, "AA 10bb");
    std::printf("R3 equity < 0.55, <=15 bb no forced shove\n");
    {
        Decision d = run("7h2d", 24);
        check(d.equity < 0.55, "7h2d precondition equity<0.55");
    }
    shoveCase("7h2d", 24, false, "72o 12bb");
    std::printf("R2 above 15 bb no forced shove\n");
    shoveCase("AhAd", 31, false, "AA 15.5bb");
    shoveCase("AhAd", 40, false, "AA 20bb");
    std::printf(failures ? "%d FAILED\n" : "all passed\n", failures);
    return failures ? 1 : 0;
}

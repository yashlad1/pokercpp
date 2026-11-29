
#include "../montecarlo/MonteCarloSimulator.h"
#include "../model/card.h"
#include <iostream>
#include <cassert>
#include <cmath>
#include <vector>
#include "test_util.h"

#define ASSERT_NEAR(a, b, epsilon) do { \
    if (std::abs((a) - (b)) > (epsilon)) { \
        std::cerr << "FAILED: " << #a << " (" << (a) << ") not near " \
                  << #b << " (" << (b) << ") at line " << __LINE__ << "\n"; \
        exit(1); \
    } \
} while(0)

TEST(percentages_sum_to_one) {
    std::vector<Card> playerHand = {
        Card(Rank::Ace, Suit::Hearts),
        Card(Rank::King, Suit::Hearts)
    };
    std::vector<Card> community = {
        Card(Rank::Queen, Suit::Hearts),
        Card(Rank::Jack, Suit::Hearts),
        Card(Rank::Ten, Suit::Clubs)
    };
    
    MonteCarloSimulator sim(playerHand, community, 100);
    sim.runSimulation();
    
    double sum = sim.getWinPercentage() + sim.getTiePercentage() + sim.getLosePercentage();
    ASSERT_NEAR(sum, 1.0, 0.01);
}

TEST(royal_flush_wins) {
    std::vector<Card> playerHand = {
        Card(Rank::Ace, Suit::Hearts),
        Card(Rank::King, Suit::Hearts)
    };
    std::vector<Card> community = {
        Card(Rank::Queen, Suit::Hearts),
        Card(Rank::Jack, Suit::Hearts),
        Card(Rank::Ten, Suit::Hearts)
    };
    
    MonteCarloSimulator sim(playerHand, community, 100);
    sim.runSimulation();
    
    double winRate = sim.getWinPercentage();
    ASSERT_TRUE(winRate > 0.90);
}

TEST(high_pair_beats_random) {
    std::vector<Card> playerHand = {
        Card(Rank::Ace, Suit::Hearts),
        Card(Rank::Ace, Suit::Diamonds)
    };
    std::vector<Card> community = {
        Card(Rank::Two, Suit::Clubs),
        Card(Rank::Seven, Suit::Spades),
        Card(Rank::Nine, Suit::Hearts)
    };
    
    MonteCarloSimulator sim(playerHand, community, 500);
    sim.runSimulation();
    
    double winRate = sim.getWinPercentage();
    ASSERT_TRUE(winRate > 0.50);
}

int main() {
    std::cout << "=== Monte Carlo Simulator Unit Tests ===\n\n";
    
    RUN_TEST(percentages_sum_to_one);
    RUN_TEST(royal_flush_wins);
    RUN_TEST(high_pair_beats_random);
    
    std::cout << "\n✓ All tests passed!\n";
    return 0;
}

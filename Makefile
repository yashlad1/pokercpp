CXX = clang++
CXXFLAGS = -std=c++17 -Wall -Wextra

STRICTFLAGS = -Wshadow -Wconversion -Wsign-conversion -Wnon-virtual-dtor -Wcast-qual
SANFLAGS = -fsanitize=address,undefined -fno-omit-frame-pointer -g

.DEFAULT_GOAL := test

# tools/build_engine.sh adds only the Python wrapper to these.
ENGINE_SRC = model/card.cpp \
             model/advanced_hand_evaluator.cpp \
             montecarlo/MonteCarloSimulator.cpp

TEST_MC = tests/test_monte_carlo
TEST_HAND = tests/test_hand_evaluator
TEST_EQUITY = tests/test_equity_exact
TEST_PROPS = tests/test_decide_properties
TEST_EXHAUSTIVE = tests/test_eval_exhaustive
TEST_ORDER = tests/test_eval_order

test_monte_carlo: tests/test_monte_carlo.cpp tests/test_util.h $(ENGINE_SRC)
	$(CXX) $(CXXFLAGS) tests/test_monte_carlo.cpp $(ENGINE_SRC) -o $(TEST_MC)
	./$(TEST_MC)

test_hand_evaluator: tests/test_hand_evaluator.cpp tests/test_util.h model/advanced_hand_evaluator.cpp model/card.cpp
	$(CXX) $(CXXFLAGS) tests/test_hand_evaluator.cpp model/advanced_hand_evaluator.cpp model/card.cpp -o $(TEST_HAND)
	./$(TEST_HAND)

# Pass --slow for the preflop and flop enumerations (~12s).
test_equity_exact: tests/test_equity_exact.cpp $(ENGINE_SRC)
	$(CXX) $(CXXFLAGS) tests/test_equity_exact.cpp $(ENGINE_SRC) -o $(TEST_EQUITY)
	./$(TEST_EQUITY)

test_decide_properties: tests/test_decide_properties.cpp chipzen/decide.h $(ENGINE_SRC)
	$(CXX) $(CXXFLAGS) tests/test_decide_properties.cpp $(ENGINE_SRC) -o $(TEST_PROPS)
	./$(TEST_PROPS)

# Built with -O2: ~2.5s optimised, ~19s without.
test_eval_exhaustive: tests/test_eval_exhaustive.cpp model/fast_eval.h model/advanced_hand_evaluator.cpp model/card.cpp
	$(CXX) $(CXXFLAGS) -O2 tests/test_eval_exhaustive.cpp model/advanced_hand_evaluator.cpp model/card.cpp -o $(TEST_EXHAUSTIVE)
	./$(TEST_EXHAUSTIVE)

# Score order over all 2,598,960 five-card hands against a rules-built key, plus 7 vs best-of-5.
test_eval_order: tests/test_eval_order.cpp model/fast_eval.h model/advanced_hand_evaluator.cpp model/card.cpp
	$(CXX) $(CXXFLAGS) -O2 tests/test_eval_order.cpp model/advanced_hand_evaluator.cpp model/card.cpp -o $(TEST_ORDER)
	./$(TEST_ORDER)

TEST_RIVER = tests/test_river_call_scale
TEST_SHOVE15 = tests/test_shove15

test_river_call_scale: tests/test_river_call_scale.cpp chipzen/decide.h $(ENGINE_SRC)
	$(CXX) $(CXXFLAGS) tests/test_river_call_scale.cpp $(ENGINE_SRC) -o $(TEST_RIVER)
	./$(TEST_RIVER)

TEST_RMODEL = tests/test_river_model

test_river_model: tests/test_river_model.cpp chipzen/decide.h $(ENGINE_SRC)
	$(CXX) $(CXXFLAGS) tests/test_river_model.cpp $(ENGINE_SRC) -o $(TEST_RMODEL)
	./$(TEST_RMODEL)

test_shove15: tests/test_shove15.cpp chipzen/decide.h $(ENGINE_SRC)
	$(CXX) $(CXXFLAGS) tests/test_shove15.cpp $(ENGINE_SRC) -o $(TEST_SHOVE15)
	./$(TEST_SHOVE15)

test: test_hand_evaluator test_monte_carlo test_equity_exact test_decide_properties test_river_call_scale test_river_model test_shove15 test_eval_exhaustive test_eval_order
	@echo "\n=== All Tests Passed ==="

ASAN_DIR = build-asan
test-asan:
	@mkdir -p $(ASAN_DIR)
	$(CXX) $(CXXFLAGS) $(SANFLAGS) tests/test_hand_evaluator.cpp model/advanced_hand_evaluator.cpp model/card.cpp -o $(ASAN_DIR)/test_hand_evaluator
	$(CXX) $(CXXFLAGS) $(SANFLAGS) tests/test_monte_carlo.cpp $(ENGINE_SRC) -o $(ASAN_DIR)/test_monte_carlo
	$(CXX) $(CXXFLAGS) $(SANFLAGS) tests/test_decide_properties.cpp $(ENGINE_SRC) -o $(ASAN_DIR)/test_decide_properties
	@echo "\n--- running under ASan/UBSan ---"
	./$(ASAN_DIR)/test_hand_evaluator > /dev/null && echo "  hand_evaluator: clean"
	./$(ASAN_DIR)/test_monte_carlo   > /dev/null && echo "  monte_carlo:    clean"
	./$(ASAN_DIR)/test_decide_properties > /dev/null && echo "  decide_props:   clean"
	@echo "\n=== No sanitizer findings ==="

strict:
	$(CXX) $(CXXFLAGS) $(STRICTFLAGS) -fsyntax-only $(ENGINE_SRC)
	@echo "=== Strict warning pass clean ==="

.PHONY: test test_decide_properties test_river_call_scale test_river_model test_shove15 test_eval_exhaustive test_eval_order test-asan strict clean

clean:
	rm -f $(TEST_MC) $(TEST_HAND) $(TEST_EQUITY) $(TEST_PROPS) $(TEST_EXHAUSTIVE) $(TEST_ORDER) $(TEST_RIVER) $(TEST_RMODEL) $(TEST_SHOVE15)
	rm -rf $(ASAN_DIR)
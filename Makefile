# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
CXX ?= g++
CXXFLAGS ?= -O3 -march=native -std=c++17 -Wall -Wextra
LDFLAGS += -pthread
HDR = $(wildcard src/*.h)
LIB = src/board.cpp src/book.cpp src/eval.cpp src/search.cpp

engine: $(LIB) src/main.cpp $(HDR)
	$(CXX) $(CXXFLAGS) $(LIB) src/main.cpp -o $@ $(LDFLAGS)

run_tests: $(LIB) tests/tests.cpp $(HDR)
	$(CXX) $(CXXFLAGS) $(LIB) tests/tests.cpp -o $@ $(LDFLAGS)

selfplay: $(LIB) tools/selfplay.cpp $(HDR)
	$(CXX) $(CXXFLAGS) $(LIB) tools/selfplay.cpp -o $@ $(LDFLAGS)

test: run_tests
	./run_tests

# крайние случаи UCI; нужен python3, пакеты не нужны
test-uci: engine
	python3 tests/uci.py ./engine

clean:
	rm -f engine run_tests selfplay

.PHONY: test test-uci clean

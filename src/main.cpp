// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
// Отдельные места следуют Stockfish: Copyright (C) The Stockfish developers, GPL-3.0-or-later.
// Протокол UCI: движок читает команды из stdin и отвечает в stdout.
#include <algorithm>
#include <chrono>
#include <iostream>
#include <memory>
#include <random>
#include <sstream>
#include <thread>

#include "book.h"
#include "eval.h"
#include "search.h"

namespace {

Position pos;
std::vector<uint64_t> gameKeys;
std::unique_ptr<Searcher> searcher;
std::thread worker;
bool ownBook = false;  // в матчах книга выключена, чтобы сравнивать сам поиск
BookStyle bookStyle = BookStyle::ANY;
std::mt19937_64 rng{std::random_device{}()};

void stopSearch() {
    searcher->stop = true;
    if (worker.joinable()) worker.join();
}

// Разбор команды position построен так же, как в uci.cpp Stockfish (GPL-3.0). См. THIRD_PARTY.md.
void setPosition(std::istringstream& in) {
    std::string tok, fen;
    in >> tok;
    if (tok == "startpos") { fen = START_FEN; in >> tok; }
    else if (tok == "fen") while (in >> tok && tok != "moves") fen += tok + " ";
    Position p;
    if (!p.setFen(fen)) { std::cout << "info string invalid position" << std::endl; return; }
    pos = p;
    gameKeys = {pos.key};
    while (in >> tok) {
        if (tok == "moves") continue;
        Move m = parseMove(pos, tok);
        if (!m) { std::cout << "info string illegal move " << tok << std::endl; return; }
        pos.make(m);
        gameKeys.push_back(pos.key);
    }
}

void runPerft(int depth) {
    auto t = std::chrono::steady_clock::now();
    uint64_t total = 0;
    MoveList l;
    pos.legalMoves(l);
    for (Move m : l) {
        Position p = pos;
        p.make(m);
        uint64_t n = depth > 1 ? perft(p, depth - 1) : 1;
        total += n;
        std::cout << moveToUci(m) << ": " << n << "\n";
    }
    double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count();
    std::cout << "\nnodes " << total << " time " << int(s * 1000) << " ms" << std::endl;
}

void go(std::istringstream& in) {
    Limits lim;
    int64_t time[2] = {0, 0}, inc[2] = {0, 0}, moveTime = 0;
    int movesToGo = 30, perftDepth = 0;
    // Есть ли ограничение, решает само слово в команде: при задержке связи остаток бывает отрицательным.
    bool infinite = false, fixed = false, clock[2] = {false, false};
    std::string tok;
    while (in >> tok) {
        if (tok == "depth") in >> lim.depth;
        else if (tok == "nodes") in >> lim.nodes;
        else if (tok == "movetime") { in >> moveTime; fixed = true; }
        else if (tok == "wtime") { in >> time[WHITE]; clock[WHITE] = true; }
        else if (tok == "btime") { in >> time[BLACK]; clock[BLACK] = true; }
        else if (tok == "winc") in >> inc[WHITE];
        else if (tok == "binc") in >> inc[BLACK];
        else if (tok == "movestogo") in >> movesToGo;
        else if (tok == "infinite") infinite = true;
        else if (tok == "perft") in >> perftDepth;
    }
    if (perftDepth > 0) return runPerft(perftDepth);

    if (ownBook && !infinite) {
        if (Move m = bookMove(pos, bookStyle, rng())) {
            std::cout << "info string book: " << openingName(gameKeys) << "\nbestmove " << moveToUci(m) << std::endl;
            return;
        }
    }

    const int64_t overhead = 20;  // запас на передачу хода оболочке
    if (fixed)  // при коротком времени на ход запас не должен съедать его целиком
        lim.hardMs = std::max<int64_t>(1, moveTime - std::min(overhead, moveTime / 10));
    else if (clock[pos.side]) {
        int64_t left = std::max<int64_t>(1, time[pos.side] - overhead);
        int64_t target = left / std::clamp(movesToGo, 1, 30) + inc[pos.side] * 3 / 4;
        lim.hardMs = std::max<int64_t>(1, std::min(target * 3, movesToGo == 1 ? left * 4 / 5 : left / 3));
        lim.softMs = std::max<int64_t>(1, std::min(target / 2, lim.hardMs));
    }
    searcher->stop = false;
    worker = std::thread([lim, infinite] {
        Move m = searcher->think(pos, gameKeys, lim);
        // По протоколу при `go infinite` ответ даётся только после `stop`.
        while (infinite && !searcher->stop) std::this_thread::sleep_for(std::chrono::milliseconds(2));
        std::cout << "bestmove " << moveToUci(m) << std::endl;
    });
}

}  // namespace

int main() {
    initBoard();
    pos.setFen(START_FEN);
    gameKeys = {pos.key};
    searcher = std::make_unique<Searcher>();

    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream in(line);
        std::string cmd;
        in >> cmd;
        if (cmd == "uci")
            std::cout << "id name Lemma 1.4\nid author deserve\n"
                         "option name Hash type spin default 64 min 1 max 4096\n"
                         "option name Threads type spin default 1 min 1 max 64\n"
                         "option name OwnBook type check default false\n"
                         "option name BookStyle type combo default any var any var gambits var solid\nuciok" << std::endl;
        else if (cmd == "isready") std::cout << "readyok" << std::endl;
        else if (cmd == "stop") stopSearch();
        else if (cmd == "quit") break;
        else if (cmd == "ucinewgame") { stopSearch(); searcher->clear(); }
        else if (cmd == "position") { stopSearch(); setPosition(in); }
        else if (cmd == "go") { stopSearch(); go(in); }
        else if (cmd == "setoption") {
            std::string t, name, value;
            in >> t >> name >> t >> value;
            const int mb = std::atoi(value.c_str());
            if (name == "Threads" && mb > 0) { stopSearch(); searcher->setThreads(std::clamp(mb, 1, 64)); }
            if (name == "OwnBook") ownBook = value == "true";
            if (name == "BookStyle") bookStyle = value == "gambits" ? BookStyle::GAMBITS : value == "solid" ? BookStyle::SOLID : BookStyle::ANY;
            if (name == "Hash" && mb > 0) { stopSearch(); searcher->resizeHash(std::clamp(mb, 1, 4096)); }
        }
        else if (cmd == "d") std::cout << pos.pretty() << std::flush;
        else if (cmd == "book") std::cout << openingName(gameKeys) << std::endl;
        else if (cmd == "eval") std::cout << explainEval(pos) << std::flush;
    }
    stopSearch();
}

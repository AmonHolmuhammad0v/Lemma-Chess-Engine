// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
// Партии движка с самим собой для подбора весов.
//   ./selfplay ФАЙЛ.csv [партий=5000] [узлов на ход=5000] [потоков=все] [seed=1]
//
// Столбцы: game,result,eval,fen
//   result - итог партии для белых (1, 0.5, 0), eval - статическая оценка для белых.
// Берутся только спокойные позиции: нет шаха, лучший ход не взятие и не превращение.
// Позиции одной партии зависимы: делите данные на обучение и проверку по столбцу game.
#include <algorithm>
#include <atomic>
#include <cstdio>
#include <iostream>
#include <memory>
#include <random>
#include <thread>

#include "../src/eval.h"
#include "../src/search.h"

namespace {

constexpr int PER_GAME = 20;    // позиций с одной партии
constexpr int MAX_PLIES = 600;  // длиннее - партия отбрасывается

struct Sample { std::string fen; int eval; };
struct Game { double result = -1; std::vector<Sample> samples; };

int whiteEval(const Position& p) { return p.side == WHITE ? evaluate(p) : -evaluate(p); }

// 8 или 9 случайных ходов; явно проигранные начала не берём.
void randomOpening(Position& p, std::vector<uint64_t>& keys, std::mt19937_64& rng) {
    for (;;) {
        p.setFen(START_FEN);
        keys = {p.key};
        int plies = 8 + int(rng() % 2), i = 0;
        for (; i < plies; i++) {
            MoveList l;
            p.legalMoves(l);
            if (!l.size) break;
            p.make(l.moves[rng() % l.size]);
            keys.push_back(p.key);
        }
        MoveList l;
        p.legalMoves(l);
        if (i == plies && l.size && std::abs(evaluate(p)) <= 300) return;
    }
}

bool isDraw(const Position& p, const std::vector<uint64_t>& keys) {
    if (p.halfmove >= 100 || std::count(keys.begin(), keys.end(), p.key) >= 3) return true;
    for (int pt : {PAWN, ROOK, QUEEN}) if (p.pieces[0][pt] | p.pieces[1][pt]) return false;
    return popcount(p.all()) <= 3;
}

Game playGame(Searcher& s, uint64_t seed, uint64_t nodes) {
    std::mt19937_64 rng(seed);
    Position p;
    std::vector<uint64_t> keys;
    randomOpening(p, keys, rng);
    s.clear();
    Limits lim;
    lim.nodes = nodes;
    Game g;
    for (int ply = 0; ply < MAX_PLIES; ply++) {
        MoveList l;
        p.legalMoves(l);
        if (!l.size) g.result = !p.inCheck() ? 0.5 : p.side == WHITE ? 0.0 : 1.0;
        else if (isDraw(p, keys)) g.result = 0.5;
        if (g.result >= 0) break;
        s.stop = false;
        Move m = s.think(p, keys, lim, false);
        if (!p.inCheck() && !isCapture(m) && !isPromo(m)) g.samples.push_back({p.fen(), whiteEval(p)});
        p.make(m);
        keys.push_back(p.key);
    }
    std::shuffle(g.samples.begin(), g.samples.end(), rng);
    if (g.samples.size() > PER_GAME) g.samples.resize(PER_GAME);
    return g;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) { std::cerr << "usage: selfplay out.csv [games] [nodes] [threads] [seed]\n"; return 1; }
    auto arg = [&](int i, long d) { return argc > i ? std::max(1L, std::atol(argv[i])) : d; };
    const long games = arg(2, 5000), nodes = arg(3, 5000);
    const long threads = arg(4, std::max(1u, std::thread::hardware_concurrency()));
    const uint64_t seed = uint64_t(arg(5, 1));
    FILE* out = std::fopen(argv[1], "w");
    if (!out) { std::perror(argv[1]); return 1; }

    initBoard();
    std::vector<Game> all(games);
    std::atomic<long> next{0};
    std::vector<std::thread> pool;
    for (long t = 0; t < threads; t++)
        pool.emplace_back([&] {
            auto s = std::make_unique<Searcher>();
            s->resizeHash(1);
            // Зерно зависит только от номера партии, а не от потока.
            for (long i; (i = next++) < games;) all[i] = playGame(*s, seed * 1000003 + i, nodes);
        });
    for (auto& t : pool) t.join();

    long w = 0, d = 0, l = 0, dropped = 0, rows = 0;
    std::fprintf(out, "game,result,eval,fen\n");
    for (long i = 0; i < games; i++) {
        const Game& g = all[i];
        if (g.result < 0) { dropped++; continue; }
        (g.result == 1 ? w : g.result == 0 ? l : d)++;
        for (auto& x : g.samples) {
            std::fprintf(out, "%ld,%g,%d,%s\n", i, g.result, x.eval, x.fen.c_str());
            rows++;
        }
    }
    if (std::fclose(out)) { std::perror(argv[1]); return 1; }
    std::printf("games %ld: +%ld =%ld -%ld, dropped %ld, positions %ld\n", games, w, d, l, dropped, rows);
}

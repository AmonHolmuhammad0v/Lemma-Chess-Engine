// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
#pragma once
#include <atomic>
#include <chrono>
#include <memory>
#include <vector>

#include "board.h"

constexpr int MAX_PLY = 128;
constexpr int MATE = 30000;
constexpr int MATE_BOUND = MATE - MAX_PLY;  // |оценка| не меньше этой = найден мат

struct Limits {
    int depth = MAX_PLY - 1;
    uint64_t nodes = 0;        // 0 = без ограничения
    int64_t softMs = 0;        // после этого не начинаем новую глубину (0 = нет)
    int64_t hardMs = 0;        // после этого прерываем поиск (0 = нет)
    bool solo = false;         // искать одним потоком, даже если их больше
};

class Searcher {
public:
    std::atomic<bool> stop{false};
    Move excluded = 0;  // этот ход в корне пропускается: так ищется второй по силе ход

    Searcher() { resizeHash(64); }
    void resizeHash(int mb);
    void setThreads(int n);  // 1 = обычный поиск
    void clear();
    // history - ключи всех позиций партии, включая текущую.
    Move think(const Position& root, const std::vector<uint64_t>& history, const Limits& limits,
               bool verbose = true);

private:
    enum Bound : uint8_t { NONE, UPPER, LOWER, EXACT };
    struct Entry {
        Move move = 0;
        int16_t score = 0;
        int8_t depth = 0;
        uint8_t bound = NONE;
    };
    // Таблица общая для всех потоков и без блокировок: вместо ключа хранится key ^ data,
    // поэтому запись, наполовину затёртая другим потоком, не пройдёт проверку.
    struct Slot { std::atomic<uint64_t> check{0}, data{0}; };
    struct Table {
        size_t size;
        std::unique_ptr<Slot[]> slots;
        explicit Table(size_t n) : size(n), slots(new Slot[n]) {}
    };
    bool probe(uint64_t key, Entry& e) const;
    void store(uint64_t key, const Entry& e);
    explicit Searcher(std::shared_ptr<Table> shared);  // помощник
    Move search(const Position& root, const std::vector<uint64_t>& history, const Limits& limits,
                bool verbose, int id);

    int negamax(const Position& pos, int alpha, int beta, int depth, int ply,
                bool allowNull = true);
    int quiescence(const Position& pos, int alpha, int beta, int ply);
    bool isRepetition(const Position& pos) const;
    void scoreMoves(const Position& pos, const MoveList& l, int* scores, Move ttMove, int ply) const;
    bool checkStop();
    int64_t elapsedMs() const;
    void report(int depth, int score) const;

    std::shared_ptr<Table> table;
    std::vector<std::unique_ptr<Searcher>> helpers;
    std::vector<uint64_t> keys;
    size_t rootIndex = 0;
    Limits lim;
    std::chrono::steady_clock::time_point start;
    uint64_t nodeCount = 0;
    Move pv[MAX_PLY + 1][MAX_PLY + 1];
    int pvLen[MAX_PLY + 1];
    Move killers[MAX_PLY + 1][2];
    int history_[2][64][64];
};

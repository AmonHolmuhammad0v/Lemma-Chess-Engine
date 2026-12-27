// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
// Насколько результат поиска глубины d отличается от статической оценки (М, раздел 24).
// ./margins data/selfplay4.csv ШАГ СДВИГ: печатает "d разность" для позиций без шаха.
// С четвёртым аргументом quiet - то же для случайного тихого хода.
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "../src/eval.h"
#include "../src/search.h"

int main(int argc, char** argv) {
    if (argc < 4) return 1;
    std::ifstream in(argv[1]);
    const long step = std::atol(argv[2]), shift = std::atol(argv[3]);
    std::string line;
    initBoard();
    Searcher s;
    s.resizeHash(8);
    for (long i = 0; std::getline(in, line); i++) {
        if (i % step != shift) continue;
        Position p;
        if (!p.setFen(line.substr(line.rfind(',') + 1)) ) continue;
        // Случайный ход: в дереве поиска большинство позиций возникает после слабых ходов,
        // а сохранённые позиции партий для этого слишком спокойны.
        MoveList l;
        p.legalMoves(l);
        if (!l.size) continue;
        p.make(l.moves[(i * 7919L) % l.size]);
        if (p.inCheck()) continue;
        s.clear();
        const int e = evaluate(p);
        auto search = [&](const Position& q, int d) {  // оценка поиска глубины d для ходящего
            std::ostringstream log;
            Limits lim;
            lim.depth = d;
            s.stop = false;
            auto* old = std::cout.rdbuf(log.rdbuf());
            s.think(q, {q.key}, lim);
            std::cout.rdbuf(old);
            const std::string t = log.str();
            const size_t at = t.rfind("score ");
            if (at == std::string::npos) return q.inCheck() ? -30000 : 0;  // ходов нет
            std::string kind;
            int v = 0;
            std::istringstream(t.substr(at + 6)) >> kind >> v;
            return kind == "mate" ? (v > 0 ? 30000 : -30000) : v;
        };
        if (argc < 5) {
            for (int d = 1; d <= 6; d++) std::cout << d << ' ' << search(p, d) - e << '\n';
            continue;
        }
        // Режим quiet: один случайный тихий ход без шаха, поиск после него на глубину d-1.
        l.size = 0;
        p.legalMoves(l);
        for (int k = 0; k < l.size; k++) {
            const Move m = l.moves[(k + i) % l.size];
            Position q = p;
            q.make(m);
            if (isCapture(m) || isPromo(m) || q.inCheck()) continue;
            for (int d = 2; d <= 6; d++) std::cout << d << ' ' << -search(q, d - 1) - e << '\n';
            break;
        }
    }
}

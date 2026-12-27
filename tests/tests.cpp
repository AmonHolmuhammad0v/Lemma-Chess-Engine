// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
#include <algorithm>
#include <cctype>
#include <iostream>
#include <sstream>

#include "../src/eval.h"
#include "../src/search.h"
#include "../src/book.h"
#include "../src/book_data.h"

static int failures = 0;
static void check(bool ok, const std::string& name) {
    std::cout << (ok ? "ok    " : "FAIL  ") << name << std::endl;
    failures += !ok;
}

// Та же позиция с переставленными цветами: оценка обязана совпасть.
static std::string mirror(const std::string& fen) {
    std::istringstream in(fen);
    std::string b, s, c, e, row, out;
    in >> b >> s >> c >> e;
    std::istringstream rows(b);
    while (std::getline(rows, row, '/')) out = row + (out.empty() ? "" : "/" + out);
    auto swapCase = [](std::string x) {
        for (char& ch : x) ch = char(isupper(ch) ? tolower(ch) : toupper(ch));
        return x;
    };
    if (e != "-") e[1] = e[1] == '3' ? '6' : '3';
    return swapCase(out) + (s == "w" ? " b " : " w ") + (c == "-" ? c : swapCase(c)) + " " + e + " 0 1";
}

// Обходит дерево и сверяет инкрементальный хеш и симметрию оценки.
static bool walk(const Position& p, int depth) {
    if (p.key != p.computeKey()) return false;
    Position copy;
    if (!copy.setFen(p.fen()) || copy.key != p.key || copy.fen() != p.fen()) return false;
    if (!p.inCheck()) {
        Position n = p;
        n.makeNull();
        if (n.key != n.computeKey() || n.side == p.side) return false;
    }
    if (!depth) return true;
    MoveList l;
    p.legalMoves(l);
    for (Move m : l) { Position n = p; n.make(m); if (!walk(n, depth - 1)) return false; }
    return true;
}

// Размен на поле t настоящими ходами: бьёт самая дешёвая фигура, можно остановиться.
// Легальность проверяем только у короля, как и в see().
static int exchange(const Position& p, int t) {
    MoveList l;
    p.generate(l, true);
    Move best = 0;
    for (Move m : l) {
        if (toSq(m) != t || !isCapture(m)) continue;
        int pt = p.board[fromSq(m)] % 6;
        Position n = p;
        if (!n.make(m) && pt == KING) continue;
        int bp = best ? p.board[fromSq(best)] % 6 : 99;
        if (pt < bp || (pt == bp && fromSq(m) < fromSq(best))) best = m;
    }
    if (!best) return 0;
    Position n = p;
    n.make(best);
    return std::max(0, EXCHANGE_VALUE[p.board[t] % 6] - exchange(n, t));
}

static int seeChecked = 0, seeLosing = 0;
static bool walkSee(const Position& p, int depth) {
    MoveList l;
    p.legalMoves(l);
    for (Move m : l) {
        Position n = p;
        n.make(m);
        int rank = toSq(m) / 8;
        if (isCapture(m) && rank != 0 && rank != 7) {  // на крайних рядах мешают превращения
            int first = flagOf(m) == EN_PASSANT ? 100 : EXCHANGE_VALUE[p.board[toSq(m)] % 6];
            int s = p.see(m);
            if (s != first - exchange(n, toSq(m)) || (s < 0 && !p.mayLose(m) && flagOf(m) != EN_PASSANT))
                return false;
            seeChecked++;
            seeLosing += s < 0;
        }
        if (depth > 1 && !walkSee(n, depth - 1)) return false;
    }
    return true;
}

int main() {
    initBoard();
    struct { const char* fen; int depth; uint64_t nodes; } cases[] = {
        {START_FEN, 5, 4865609},
        {"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 5, 193690690},
        {"8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 6, 11030083},
        {"r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 5, 15833292},
        {"rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 4, 2103487},
        {"r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 4, 3894594},
    };
    int i = 0;
    for (auto& c : cases) {
        std::string n = " position " + std::to_string(++i);
        Position p, q;
        check(p.setFen(c.fen), "fen" + n);
        uint64_t got = perft(p, c.depth);
        check(got == c.nodes, "perft" + n + ": " + std::to_string(got));
        check(walkSee(p, 3), "exchange" + n);
        check(walk(p, 3), "zobrist and fen round trip" + n);
        check(q.setFen(mirror(c.fen)) && evaluate(p) == evaluate(q), "eval symmetry" + n);
        check(perft(q, 3) == perft(p, 3), "perft symmetry" + n);
    }

    std::cout << "      exchanges compared: " << seeChecked << ", losing: " << seeLosing << std::endl;

    // Поиск второго хода: в корне пропускается только указанный ход.
    {
        Position p;
        p.setFen("6k1/5ppp/8/8/8/8/5PPP/R3R1K1 w - - 0 1");
        Searcher s;
        Limits lim;
        lim.depth = 4;
        Move first = s.think(p, {p.key}, lim, false);
        s.excluded = first;
        Move second = s.think(p, {p.key}, lim, false);
        s.excluded = 0;
        check(second != first && toSq(second) / 8 == 7 && toSq(first) / 8 == 7, "second best move");
        check(s.think(p, {p.key}, lim, false) != 0, "search after exclusion");
    }

    // Несколько потоков: ход легален, мат находится, с пометкой solo перебор такой же, как у одного потока.
    {
        Position p;
        p.setFen("r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4");
        Searcher one, four;
        four.setThreads(4);
        Limits lim;
        lim.depth = 6;
        check(moveToUci(four.think(p, {p.key}, lim, false)) == "h5f7", "threads: mate in 1");
        p.setFen("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1");
        MoveList l;
        p.legalMoves(l);
        bool legal = true;
        for (int i = 0; i < 20; i++) {
            const Move m = four.think(p, {p.key}, lim, false);
            legal &= std::find(l.begin(), l.end(), m) != l.end();
        }
        check(legal, "threads: legal move");
        four.clear();
        lim.solo = true;
        std::ostringstream a, b;
        auto* old = std::cout.rdbuf(a.rdbuf());
        one.think(p, {p.key}, lim);
        std::cout.rdbuf(b.rdbuf());
        four.think(p, {p.key}, lim);
        std::cout.rdbuf(old);
        auto nodes = [](const std::string& s) { return s.substr(s.rfind(" nodes "), s.rfind(" nps ") - s.rfind(" nodes ")); };
        check(nodes(a.str()) == nodes(b.str()), "threads: solo search is the same");
    }

    // Книга: каждый вариант читается целиком, а выбранный ход никогда не помечен как плохой.
    {
        bool whole = true, clean = true, gambit = true, solid = true;
        std::vector<std::pair<uint64_t, Move>> offers;
        std::vector<std::pair<uint64_t, Move>> bad;
        std::vector<Position> seen;
        for (int pass = 0; pass < 2; pass++)
            for (const char* text : BOOK_LINES) {
                Position p;
                p.setFen(START_FEN);
                std::istringstream in(text);
                std::string t;
                while (in >> t) {
                    Move m = parseMove(p, t.substr(0, t.find_first_of("?#*+")));
                    if (!m) { whole = false; break; }
                    if (!pass && t.find('?') != std::string::npos) bad.push_back({p.key, m});
                    if (!pass && t.find('*') != std::string::npos) offers.push_back({p.key, m});
                    if (!pass) seen.push_back(p);
                    p.make(m);
                }
            }
        for (const Position& p : seen)
            for (uint64_t r = 0; r < 200; r++)
                for (BookStyle s : {BookStyle::ANY, BookStyle::GAMBITS, BookStyle::SOLID}) {
                    Move m = bookMove(p, s, r);
                    if (s == BookStyle::SOLID)
                        for (auto& b : offers) solid &= !(b.first == p.key && b.second == m);
                    for (auto& b : bad) clean &= !(b.first == p.key && b.second == m);
                }
        Position start;
        start.setFen(START_FEN);
        for (uint64_t r = 0; r < 200; r++) gambit &= bookMove(start, BookStyle::GAMBITS, r) != 0;
        check(whole, "book lines legal");
        check(clean, "book never plays marked moves");
        check(gambit, "book gambit style");
        Position qg;  // ферзевый гамбит остаётся и в книге без гамбитов
        qg.setFen(START_FEN);
        for (const char* m : {"d2d4", "d7d5"}) qg.make(parseMove(qg, m));
        bool queens = false;
        for (uint64_t r = 0; r < 200; r++) queens |= moveToUci(bookMove(qg, BookStyle::SOLID, r)) == "c2c4";
        check(solid && queens, "book solid style");
        Position a, b;  // разный порядок ходов, одна позиция
        a.setFen(START_FEN); b.setFen(START_FEN);
        for (const char* m : {"d2d4", "d7d5", "c2c4", "e7e6"}) a.make(parseMove(a, m));
        for (const char* m : {"c2c4", "e7e6", "d2d4", "d7d5"}) b.make(parseMove(b, m));
        check(!openingName({a.key}).empty() && openingName({a.key}) == openingName({b.key}), "book transposition");
    }

    Position bad;
    check(!bad.setFen("8/8/8/8/8/8/8/8 w - - 0 1") && !bad.setFen("garbage"), "invalid fen rejected");

    auto best = [](const char* fen, int depth) {
        static Searcher s;
        s.stop = false;
        s.clear();
        Position p;
        p.setFen(fen);
        Limits l;
        l.depth = depth;
        return moveToUci(s.think(p, {p.key}, l, false));
    };
    check(best("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", 3) == "a1a8", "mate in 1");
    check(best("7k/8/8/8/8/8/R7/1R5K w - - 99 80", 3) != "0000", "move at halfmove 99");
    check(best("4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1", 3) == "e4d5", "takes free queen");
    check(best("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1", 3) == "0000", "no move in stalemate");

    std::cout << (failures ? "\nFAILED: " + std::to_string(failures) : "\nAll tests passed") << std::endl;
    return failures != 0;
}

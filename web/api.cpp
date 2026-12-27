// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
// Мост между движком и страницей: функции, которые вызывает web/index.src.html.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <memory>
#include <random>
#include <sstream>

#include "../src/book.h"
#include "../src/eval.h"
#include "../src/search.h"

static Position pos;
static std::vector<uint64_t> gameKeys;
static std::unique_ptr<Searcher> searcher;
static std::string out;

static std::string square(int s) { return {char('a' + s % 8), char('1' + s / 8)}; }

// Запись хода латинскими буквами: Nf3, exd5, O-O, e8=Q; знаки + и # добавляются отдельно.
static std::string san(const Position& p, Move m) {
    const int f = fromSq(m), t = toSq(m), pt = p.board[f] % 6;
    if (flagOf(m) == CASTLE) return t > f ? "O-O" : "O-O-O";
    std::string s;
    if (pt == PAWN) {
        if (isCapture(m)) s = square(f)[0];
    } else {
        s = "PNBRQK"[pt];
        bool other = false, file = false, rank = false;
        MoveList l;
        p.legalMoves(l);
        for (Move o : l)
            if (toSq(o) == t && fromSq(o) != f && p.board[fromSq(o)] == p.board[f]) {
                other = true;
                file |= fromSq(o) % 8 == f % 8;
                rank |= fromSq(o) / 8 == f / 8;
            }
        if (other && (!file || rank)) s += square(f)[0];
        if (file) s += square(f)[1];
    }
    if (isCapture(m)) s += 'x';
    s += square(t);
    if (isPromo(m)) s += std::string("=") + "PNBRQK"[promoType(m)];
    return s;
}

static bool bareMaterial(const Position& p) {  // мат невозможен: короли и не больше одной лёгкой фигуры
    int minor = 0;
    for (int8_t x : p.board) {
        if (x == NO_PIECE || x % 6 == KING) continue;
        if (x % 6 != KNIGHT && x % 6 != BISHOP) return false;
        minor++;
    }
    return minor <= 1;
}

extern "C" {

void mc_init(int threads) {
    initBoard();
    searcher = std::make_unique<Searcher>();
    searcher->resizeHash(32);
    searcher->setThreads(threads);
}

// Проигрывает партию с начала; ответ - строки: FEN, легальные ходы, шах, итог, запись ходов, дебют, все позиции.
const char* mc_game(const char* moves) {
    pos.setFen(START_FEN);
    gameKeys = {pos.key};
    std::istringstream in(moves);
    std::string uci, record, all = pos.fen();  // all - FEN после каждого хода, для просмотра партии
    MoveList l;
    while (in >> uci) {
        Move m = parseMove(pos, uci);
        if (!m) break;
        record += san(pos, m);
        pos.make(m);
        gameKeys.push_back(pos.key);
        all += '|' + pos.fen();
        MoveList r;
        pos.legalMoves(r);
        if (pos.inCheck()) record += r.size ? '+' : '#';
        record += ' ';
    }
    pos.legalMoves(l);
    const char* result = "";
    if (!l.size) result = pos.inCheck() ? "mate" : "stalemate";
    else if (bareMaterial(pos)) result = "material";
    else if (pos.halfmove >= 100) result = "fifty";
    else if (std::count(gameKeys.begin(), gameKeys.end(), pos.key) >= 3) result = "repetition";
    out = pos.fen() + "\n";
    for (Move m : l) out += moveToUci(m) + " ";
    out += std::string("\n") + (pos.inCheck() ? "1" : "0") + "\n" + result + "\n" + record + "\n" + openingName(gameKeys) + "\n" + all;
    return out.c_str();
}

// Ход из дебютной книги или пустая строка; style: 1 - стремиться к гамбитам.
const char* mc_book(int style, unsigned random) {
    Move m = bookMove(pos, style ? BookStyle::GAMBITS : BookStyle::ANY, random);
    return (out = m ? moveToUci(m) : "").c_str();
}

// Обычный поиск за ms миллисекунд, solo - одним потоком. Ход; строки info печатаются по мере углубления.
const char* mc_best(int ms, int solo) {
    Limits lim;
    lim.solo = solo;
    lim.hardMs = ms;
    searcher->stop = false;
    return (out = moveToUci(searcher->think(pos, gameKeys, lim))).c_str();
}

// Первые ходы варианта (в виде e2e4 ...) из текущей позиции в обычной записи.
const char* mc_line(const char* moves) {
    Position p = pos;
    std::istringstream in(moves);
    std::string uci;
    out.clear();
    for (int i = 0; i < 4 && in >> uci; i++) {
        Move m = parseMove(p, uci);
        if (!m) break;
        out += (i ? " " : "") + san(p, m);
        p.make(m);
        MoveList r;
        p.legalMoves(r);
        if (p.inCheck()) out += r.size ? '+' : '#';
    }
    return out.c_str();
}

const char* mc_explain() { return (out = explainEval(pos)).c_str(); }

// Второй по силе ход: поиск без хода move. Оценка печатается в строке info.
const char* mc_second(const char* move, int ms) {
    Limits lim;
    lim.hardMs = ms;
    searcher->stop = false;
    searcher->excluded = parseMove(pos, move);
    Move m = searcher->think(pos, gameKeys, lim);
    searcher->excluded = 0;
    return (out = moveToUci(m)).c_str();
}

// Сколько материала сторона, чей ход, выигрывает лучшим взятием (по SEE).
static int threat(const Position& p) {
    MoveList l;
    p.legalMoves(l);
    int best = 0;
    for (Move m : l) if (isCapture(m)) best = std::max(best, p.see(m));
    return best;
}

// Сколько материала ход m отдаёт: лучшее взятие соперника минус то, что взял сам ход.
static int given(const Position& p, Move m) {
    Position after = p;
    after.make(m);
    const int taken = flagOf(m) == EN_PASSANT ? EXCHANGE_VALUE[PAWN]
                      : isCapture(m) ? EXCHANGE_VALUE[p.board[toSq(m)] % 6] : 0;
    return threat(after) - taken;
}

// Три числа о ходе move: 1, если позиция есть в книге; на сколько больше материала он отдаёт,
// чем самый осторожный ход; 1, если ход напрашивается (ответ на шах или выигрыш материала взятием).
const char* mc_traits(const char* move) {
    int offer = 0;
    bool obvious = false;
    if (Move m = parseMove(pos, move)) {
        int careful = given(pos, m);
        const int mine = careful;
        MoveList l;
        pos.legalMoves(l);
        for (Move x : l) careful = std::min(careful, given(pos, x));
        offer = mine - std::max(careful, 0);
        obvious = pos.inCheck() || (isCapture(m) && pos.see(m) >= EXCHANGE_VALUE[PAWN]);
    }
    return (out = std::to_string(inBook(pos.key)) + " " + std::to_string(offer) + " " + std::to_string(obvious)).c_str();
}

// Разбирает ходы партии (Nf3, exd5, O-O, e8=Q или g1f3). Ответ: ходы в виде g1f3, затем
// с новой строки - первый непонятный или невозможный ход, если он есть.
const char* mc_import(const char* text) {
    Position p;
    p.setFen(START_FEN);
    std::istringstream in(text);
    std::string t, list;
    while (in >> t) {
        const std::string whole = t;
        t.erase(std::remove_if(t.begin(), t.end(), [](char c) { return std::string("+#!?x=-").find(c) != std::string::npos; }), t.end());
        Move found = parseMove(p, t);
        int matches = found ? 1 : 0;
        if (!found) {
            MoveList l;
            p.legalMoves(l);
            const bool castle = t == "OO" || t == "OOO" || t == "00" || t == "000";
            for (Move m : l) {
                bool ok;
                if (castle) ok = flagOf(m) == CASTLE && (toSq(m) > fromSq(m)) == (t.size() == 2);
                else {
                    std::string r = t;
                    int pt = PAWN, promo = 0;
                    const std::string letters = "PNBRQK";
                    if (!r.empty() && letters.find(r[0]) != std::string::npos) { pt = int(letters.find(r[0])); r.erase(0, 1); }
                    if (!r.empty() && letters.find(r.back()) != std::string::npos) { promo = int(letters.find(r.back())); r.pop_back(); }
                    ok = r.size() >= 2 && p.board[fromSq(m)] % 6 == pt && r.substr(r.size() - 2) == square(toSq(m)) &&
                         (isPromo(m) ? promoType(m) : 0) == promo && flagOf(m) != CASTLE;
                    for (size_t i = 0; ok && i + 2 < r.size(); i++)  // уточнение вертикали или горизонтали
                        ok = square(fromSq(m)).find(r[i]) != std::string::npos;
                }
                if (ok) { found = m; matches++; }
            }
        }
        if (matches != 1) { out = list + "\n" + whole; return out.c_str(); }
        list += moveToUci(found) + " ";
        p.make(found);
    }
    return (out = list + "\n").c_str();
}

// Ослабленная игра: каждый ход оценивается поиском на глубину depth, затем ход выбирается
// случайно с вероятностью, пропорциональной exp(оценка / temperature).
// Выигранное окончание (перевес от 7 пешек, у соперника кроме пешек не больше ладьи) доигрывается
// обычным поиском за ms: иначе почти все ходы одинаково хороши и уровень не ставит мат.
const char* mc_weak(int depth, double temperature, unsigned seed, int ms) {
    static std::mt19937 rng;
    static bool seeded = false;
    if (!seeded) { rng.seed(seed); seeded = true; }
    searcher->clear();  // иначе слабый уровень подсмотрит результаты глубокого поиска
    MoveList l;
    pos.legalMoves(l);
    std::uniform_real_distribution<double> uniform(1e-12, 1.0);
    std::ostringstream log;
    Move best = 0;
    double top = -1e18, lead = -1e18;
    for (Move m : l) {
        Position next = pos;
        next.make(m);
        std::vector<uint64_t> keys = gameKeys;
        keys.push_back(next.key);
        MoveList replies;
        next.legalMoves(replies);
        double score;
        if (!replies.size) score = next.inCheck() ? MATE : 0;
        else {
            Limits lim;
            lim.solo = true;  // сила слабых уровней не зависит от числа потоков
            lim.depth = std::max(1, depth - 1);
            searcher->stop = false;
            // Оценка нужна из строки info, поэтому на время поиска перехватываем вывод.
            log.str("");
            auto* old = std::cout.rdbuf(log.rdbuf());
            searcher->think(next, keys, lim);
            std::cout.rdbuf(old);
            std::string text = log.str(), kind;
            size_t at = text.rfind("score ");
            int v = 0;
            if (at != std::string::npos) std::istringstream(text.substr(at + 6)) >> kind >> v;
            score = -(kind == "mate" ? (v > 0 ? MATE : -MATE) : v);
        }
        lead = std::max(lead, score);
        score = std::clamp(score, -2000.0, 2000.0);
        // Максимум из s/T + шум Гумбеля имеет ровно нужное распределение.
        double noisy = score / temperature - std::log(-std::log(uniform(rng)));
        if (noisy > top) { top = noisy; best = m; }
    }
    int enemy = 0;
    for (int8_t x : pos.board)
        if (x != NO_PIECE && x / 6 != pos.side && x % 6 != PAWN && x % 6 != KING) enemy += EXCHANGE_VALUE[x % 6];
    if (ms > 0 && lead >= 700 && enemy <= EXCHANGE_VALUE[ROOK]) return mc_best(ms, 1);
    return (out = moveToUci(best)).c_str();
}

}

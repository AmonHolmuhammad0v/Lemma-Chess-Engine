// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
// Формула LMR совпадает с Ethereal: автор Andrew Grant, GPL-3.0-or-later.
#include "search.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <sstream>
#include <thread>

#include "eval.h"

namespace {

// Расстояние до мата в таблице хранится от текущего узла, а не от корня.
int toTable(int s, int ply) { return s >= MATE_BOUND ? s + ply : s <= -MATE_BOUND ? s - ply : s; }
int fromTable(int s, int ply) { return s >= MATE_BOUND ? s - ply : s <= -MATE_BOUND ? s + ply : s; }

constexpr int LOSING_CAPTURE = -(1 << 27);

// Ставит на место i лучший из оставшихся ходов.
void pickNext(MoveList& l, int* scores, int i) {
    int best = i;
    for (int j = i + 1; j < l.size; j++) if (scores[j] > scores[best]) best = j;
    std::swap(l.moves[i], l.moves[best]);
    std::swap(scores[i], scores[best]);
}

// Мат невозможен: голые короли или одна лёгкая фигура на всей доске.
bool insufficientMaterial(const Position& p) {
    for (int pt : {PAWN, ROOK, QUEEN}) if (p.pieces[0][pt] | p.pieces[1][pt]) return false;
    return popcount(p.all()) <= 3;
}

// --- Формулы сокращения глубины (вывод - docs/lemma-math.pdf, раздел 10) ---------------

int nullReduction(int depth) { return 2 + depth / 4; }

// LMR: R = 0.75 + ln(depth) * ln(номер хода) / 2.25, округление вниз.
// Формула вместе с числами совпадает с движком Ethereal 12.75 (src/search.c, GPL-3.0). См. THIRD_PARTY.md.
struct LmrTable {
    int r[64][64] = {};
    LmrTable() {
        for (int d = 1; d < 64; d++)
            for (int m = 1; m < 64; m++) r[d][m] = int(0.75 + std::log(d) * std::log(m) / 2.25);
    }
    int get(int depth, int move) const { return r[std::min(depth, 63)][std::min(move, 63)]; }
};
const LmrTable LMR;

// Запас статической оценки (М, раздел 24): поиск глубины depth редко меняет её сильнее.
constexpr int FUTILITY_DEPTH = 6;
int betaMargin(int depth) { return 80 * depth; }
int alphaMargin(int depth) { return 100 + 80 * depth; }

}  // namespace

Searcher::Searcher(std::shared_ptr<Table> shared) : table(std::move(shared)) {
    std::memset(killers, 0, sizeof killers);
    std::memset(history_, 0, sizeof history_);
}

void Searcher::resizeHash(int mb) {
    const int n = int(helpers.size()) + 1;
    helpers.clear();
    table.reset();  // сначала освобождаем старую
    table = std::make_shared<Table>(size_t(mb) * 1024 * 1024 / sizeof(Slot));
    setThreads(n);
    clear();
}

void Searcher::setThreads(int n) {
    helpers.clear();
    for (int i = 1; i < n; i++) helpers.emplace_back(new Searcher(table));
}

void Searcher::clear() {
    for (size_t i = 0; i < table->size; i++) {
        table->slots[i].check.store(0, std::memory_order_relaxed);
        table->slots[i].data.store(0, std::memory_order_relaxed);
    }
    std::memset(killers, 0, sizeof killers);
    std::memset(history_, 0, sizeof history_);
    for (auto& h : helpers) std::memset(h->history_, 0, sizeof h->history_);
}

bool Searcher::probe(uint64_t key, Entry& e) const {
    const Slot& s = table->slots[key % table->size];
    const uint64_t d = s.data.load(std::memory_order_relaxed);
    if ((s.check.load(std::memory_order_relaxed) ^ d) != key) return false;
    std::memcpy(static_cast<void*>(&e), &d, sizeof e);
    return e.bound != NONE;
}

void Searcher::store(uint64_t key, const Entry& e) {
    Slot& s = table->slots[key % table->size];
    uint64_t d = 0;
    std::memcpy(&d, &e, sizeof e);
    s.check.store(key ^ d, std::memory_order_relaxed);
    s.data.store(d, std::memory_order_relaxed);
}

int64_t Searcher::elapsedMs() const {
    using namespace std::chrono;
    return duration_cast<milliseconds>(steady_clock::now() - start).count();
}

bool Searcher::checkStop() {
    if ((lim.nodes && nodeCount >= lim.nodes) ||
        ((nodeCount & 1023) == 0 && lim.hardMs && elapsedMs() >= lim.hardMs))
        stop = true;
    return stop;
}

// Внутри поиска достаточно одного повторения, для позиций партии нужно два.
bool Searcher::isRepetition(const Position& pos) const {
    int n = int(keys.size()) - 1, count = 0;
    for (int i = n - 4; i >= 0 && i >= n - pos.halfmove; i -= 2)
        if (keys[i] == pos.key && (size_t(i) > rootIndex || ++count == 2)) return true;
    return false;
}

void Searcher::scoreMoves(const Position& pos, const MoveList& l, int* scores, Move ttMove,
                          int ply) const {
    for (int i = 0; i < l.size; i++) {
        Move m = l.moves[i];
        int s;
        if (m == ttMove) s = 1 << 30;
        else if (isCapture(m) || isPromo(m)) {
            // MVV-LVA: сначала самая ценная жертва, затем самый дешёвый нападающий.
            int victim = flagOf(m) == EN_PASSANT ? int(PAWN)
                         : isCapture(m) ? pos.board[toSq(m)] % 6 : -1;
            s = (1 << 28) + (victim + 1) * 16 - pos.board[fromSq(m)] % 6;
            if (isPromo(m)) s += promoType(m) == QUEEN ? 1000 : -(1 << 28) - 1000;
            // Проигрывающие размены - в самый конец, после тихих ходов.
            else if (pos.mayLose(m) && pos.see(m) < 0) s += LOSING_CAPTURE - (1 << 28);
        }
        else if (m == killers[ply][0]) s = (1 << 27) + 1;
        else if (m == killers[ply][1]) s = 1 << 27;
        else s = history_[pos.side][fromSq(m)][toSq(m)];
        scores[i] = s;
    }
}

int Searcher::negamax(const Position& pos, int alpha, int beta, int depth, int ply,
                      bool allowNull) {
    pvLen[ply] = 0;
    const bool root = ply == 0, pvNode = beta - alpha > 1;
    const bool inCheck = pos.inCheck();
    if (inCheck) depth++;  // под шахом смотрим на полуход глубже
    if (depth <= 0) return quiescence(pos, alpha, beta, ply);

    nodeCount++;
    if (checkStop()) return 0;
    if (!root) {
        if (isRepetition(pos) || insufficientMaterial(pos)) return 0;
        if (pos.halfmove >= 100) {  // мат важнее правила 50 ходов
            if (!inCheck) return 0;
            MoveList l;
            pos.legalMoves(l);
            return l.size ? 0 : -MATE + ply;
        }
        if (ply >= MAX_PLY - 1) return evaluate(pos);
        // Более короткий мат уже найден - дальше искать незачем.
        alpha = std::max(alpha, -MATE + ply);
        beta = std::min(beta, MATE - ply - 1);
        if (alpha >= beta) return alpha;
    }

    Entry e;
    Move ttMove = 0;
    if (probe(pos.key, e)) {
        ttMove = e.move;
        int s = fromTable(e.score, ply);
        if (!pvNode && e.depth >= depth &&
            (e.bound == EXACT || (e.bound == LOWER && s >= beta) || (e.bound == UPPER && s <= alpha)))
            return s;
    }

    // Статическая оценка нужна только там, где по ней можно что-то отсечь.
    const bool canPrune = !pvNode && !inCheck && std::abs(beta) < MATE_BOUND;
    const int staticEval = canPrune ? evaluate(pos) : 0;
    // Обратная futility: оценка выше beta с большим запасом.
    if (canPrune && depth <= FUTILITY_DEPTH && staticEval - betaMargin(depth) >= beta)
        return staticEval - betaMargin(depth);

    // Null move: если даже после пропуска хода оценка не ниже beta, узел можно отсечь.
    // Без фигур (только король и пешки) нельзя: там пропуск хода бывает выгоден (цугцванг).
    const Bitboard pawnsAndKing = pos.pieces[pos.side][PAWN] | pos.pieces[pos.side][KING];
    if (allowNull && !pvNode && !inCheck && depth >= 3 && std::abs(beta) < MATE_BOUND &&
        (pos.occ[pos.side] & ~pawnsAndKing) && staticEval >= beta) {
        Position next = pos;
        next.makeNull();
        keys.push_back(next.key);
        int s = -negamax(next, -beta, -beta + 1, depth - 1 - nullReduction(depth), ply + 1, false);
        keys.pop_back();
        if (stop) return 0;
        if (s >= beta) return s >= MATE_BOUND ? beta : s;  // мату после пропуска не верим
    }

    MoveList l;
    int scores[256];
    pos.generate(l);
    scoreMoves(pos, l, scores, ttMove, ply);

    const int alphaOrig = alpha;
    // Futility: тихий ход вряд ли поднимет оценку до alpha.
    const int reach = staticEval + alphaMargin(depth);
    const bool futile = canPrune && depth <= FUTILITY_DEPTH && reach <= alpha;
    int best = -MATE, legal = 0;
    Move bestMove = 0;
    for (int i = 0; i < l.size; i++) {
        pickNext(l, scores, i);
        Move m = l.moves[i];
        Position next = pos;
        if (!next.make(m) || (root && m == excluded)) continue;
        legal++;
        if (futile && best > -MATE_BOUND && !isCapture(m) && !isPromo(m) && !next.inCheck()) {
            best = std::max(best, reach);  // пропущенный ход, по предположению, не лучше этого
            continue;
        }
        keys.push_back(next.key);
        int s;
        // PVS: первый ход - полное окно, остальные сначала проверяем нулевым.
        if (legal == 1) s = -negamax(next, -beta, -alpha, depth - 1, ply + 1);
        else {
            // LMR: поздние тихие ходы сначала смотрим мельче; удачный - на полную глубину.
            int red = 0;
            if (depth >= 3 && legal >= 4 && !inCheck && !isCapture(m) && !isPromo(m) &&
                m != killers[ply][0] && m != killers[ply][1] && !next.inCheck())
                red = std::clamp(LMR.get(depth, legal) - pvNode, 0, depth - 2);
            s = -negamax(next, -alpha - 1, -alpha, depth - 1 - red, ply + 1);
            if (red && s > alpha && !stop)
                s = -negamax(next, -alpha - 1, -alpha, depth - 1, ply + 1);
            if (s > alpha && s < beta) s = -negamax(next, -beta, -alpha, depth - 1, ply + 1);
        }
        keys.pop_back();
        if (stop) return 0;

        if (s > best) {
            best = s;
            bestMove = m;
            if (s > alpha) {
                alpha = s;
                pv[ply][0] = m;
                std::copy_n(pv[ply + 1], pvLen[ply + 1], pv[ply] + 1);
                pvLen[ply] = pvLen[ply + 1] + 1;
            }
        }
        if (alpha >= beta) {
            if (!isCapture(m) && !isPromo(m)) {
                if (killers[ply][0] != m) { killers[ply][1] = killers[ply][0]; killers[ply][0] = m; }
                int& h = history_[pos.side][fromSq(m)][toSq(m)];
                h = std::min(h + depth * depth, 1 << 26);
            }
            break;
        }
    }
    if (!legal) return inCheck ? -MATE + ply : 0;

    if (root && excluded) return best;  // оценка без лучшего хода - не оценка позиции
    e = {bestMove, int16_t(toTable(best, ply)), int8_t(std::min(depth, 127)),
         uint8_t(best >= beta ? LOWER : best > alphaOrig ? EXACT : UPPER)};
    store(pos.key, e);
    return best;
}

// Досчитывает взятия, чтобы не оценивать позицию посреди размена.
int Searcher::quiescence(const Position& pos, int alpha, int beta, int ply) {
    pvLen[ply] = 0;
    nodeCount++;
    if (checkStop()) return 0;
    if (ply >= MAX_PLY - 1) return evaluate(pos);
    if (insufficientMaterial(pos)) return 0;

    const bool inCheck = pos.inCheck();
    int best = -MATE + ply;
    if (!inCheck) {
        best = evaluate(pos);
        if (best >= beta) return best;
        alpha = std::max(alpha, best);
    }
    MoveList l;
    int scores[256];
    pos.generate(l, !inCheck);  // под шахом нужны все ответы, а не только взятия
    scoreMoves(pos, l, scores, 0, ply);
    for (int i = 0; i < l.size; i++) {
        pickNext(l, scores, i);
        Move m = l.moves[i];
        if (!inCheck && scores[i] < LOSING_CAPTURE / 2) break;  // дальше только проигрывающие размены
        Position next = pos;
        if (!next.make(m)) continue;
        int s = -quiescence(next, -beta, -alpha, ply + 1);
        if (stop) return 0;
        if (s > best) {
            best = s;
            if (s > alpha) {
                alpha = s;
                pv[ply][0] = m;
                std::copy_n(pv[ply + 1], pvLen[ply + 1], pv[ply] + 1);
                pvLen[ply] = pvLen[ply + 1] + 1;
            }
        }
        if (alpha >= beta) break;
    }
    return best;
}

void Searcher::report(int depth, int score) const {
    int64_t ms = elapsedMs();
    std::ostringstream o;
    o << "info depth " << depth << " score ";
    if (std::abs(score) >= MATE_BOUND)
        o << "mate " << (score > 0 ? (MATE - score + 1) / 2 : -(MATE + score) / 2);
    else o << "cp " << score;
    o << " nodes " << nodeCount << " nps " << nodeCount * 1000 / uint64_t(std::max<int64_t>(ms, 1))
      << " time " << ms << " pv";
    for (int i = 0; i < pvLen[0]; i++) o << ' ' << moveToUci(pv[0][i]);
    std::cout << o.str() << std::endl;
}

Move Searcher::think(const Position& root, const std::vector<uint64_t>& gameKeys,
                     const Limits& limits, bool verbose) {
    // Lazy SMP: помощники ищут ту же позицию, начиная с разных глубин, и делятся таблицей.
    std::vector<std::thread> pool;
    for (size_t i = 0; i < helpers.size() && !limits.solo; i++) {
        Searcher* h = helpers[i].get();
        h->stop = false;
        h->excluded = excluded;
        pool.emplace_back([&, h, i] { h->search(root, gameKeys, Limits(), false, int(i) + 1); });
    }
    const Move best = search(root, gameKeys, limits, verbose, 0);
    for (auto& h : helpers) h->stop = true;
    for (auto& t : pool) t.join();
    return best;
}

Move Searcher::search(const Position& root, const std::vector<uint64_t>& gameKeys,
                     const Limits& limits, bool verbose, int id) {
    start = std::chrono::steady_clock::now();
    lim = limits;
    nodeCount = 0;
    keys = gameKeys;
    rootIndex = keys.size() - 1;
    std::memset(killers, 0, sizeof killers);
    for (auto& c : history_) for (auto& f : c) for (int& h : f) h /= 8;

    MoveList legal;
    root.legalMoves(legal);
    if (!legal.size) return 0;
    Move best = legal.moves[0];

    for (int depth = 1 + id % 2; depth <= std::min(lim.depth, MAX_PLY - 1); depth++) {
        int score = negamax(root, -MATE, MATE, depth, 0);
        // Первым идёт лучший ход прошлой глубины, поэтому и неполный результат не хуже.
        if (pvLen[0]) best = pv[0][0];
        if (stop) break;
        if (verbose) report(depth, score);
        if (lim.softMs && elapsedMs() >= lim.softMs) break;
        // Кратчайший мат уже доказан, глубже ничего не изменится.
        if (std::abs(score) >= MATE_BOUND && depth > MATE - std::abs(score)) break;
    }
    return best;
}

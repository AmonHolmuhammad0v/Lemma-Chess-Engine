// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
// Доска, ходы и генератор ходов. Поля: a1 = 0, b1 = 1, ..., h8 = 63.
#pragma once
#include <cstdint>
#include <string>

using Bitboard = uint64_t;  // бит i = 1, если поле i входит в множество

enum Color { WHITE, BLACK };
enum PieceType { PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING };
constexpr int NO_PIECE = 12;  // фигура = цвет * 6 + тип
constexpr int NO_SQ = 64;

inline int popcount(Bitboard b) { return __builtin_popcountll(b); }
inline int lsb(Bitboard b) { return __builtin_ctzll(b); }
inline int popLsb(Bitboard& b) { int s = lsb(b); b &= b - 1; return s; }
inline Bitboard bit(int s) { return 1ULL << s; }

// Условные ценности для разменов; от весов оценки не зависят.
constexpr int EXCHANGE_VALUE[6] = {100, 300, 300, 500, 900, 10000};

// Ход в 16 битах: откуда (6) | куда (6) | флаг (4).
using Move = uint16_t;
enum MoveFlag { QUIET = 0, DOUBLE_PUSH = 1, CASTLE = 2, CAPTURE = 4, EN_PASSANT = 5,
                PROMO = 8, PROMO_CAPTURE = 12 };  // к PROMO* добавляется 0..3 = N, B, R, Q
inline Move makeMove(int from, int to, int flag) { return Move(from | to << 6 | flag << 12); }
inline int fromSq(Move m) { return m & 63; }
inline int toSq(Move m) { return m >> 6 & 63; }
inline int flagOf(Move m) { return m >> 12; }
inline bool isCapture(Move m) { return flagOf(m) & 4; }
inline bool isPromo(Move m) { return flagOf(m) & 8; }
inline int promoType(Move m) { return KNIGHT + (flagOf(m) & 3); }

struct MoveList {
    Move moves[256];
    int size = 0;
    void add(Move m) { moves[size++] = m; }
    Move* begin() { return moves; }
    Move* end() { return moves + size; }
};

struct Position {
    Bitboard pieces[2][6];
    Bitboard occ[2];
    int8_t board[64];
    int side;       // чей ход
    int castling;   // биты: 1 = K, 2 = Q, 4 = k, 8 = q
    int ep;         // поле взятия на проходе (только если взятие возможно) или NO_SQ
    int halfmove;   // полуходы без взятий и ходов пешек
    int fullmove;
    uint64_t key;   // хеш Zobrist

    bool setFen(const std::string& fen);  // false, если FEN некорректен
    std::string fen() const;
    std::string pretty() const;
    uint64_t computeKey() const;

    Bitboard all() const { return occ[WHITE] | occ[BLACK]; }
    int kingSq(int c) const { return lsb(pieces[c][KING]); }
    bool attacked(int sq, int by) const;
    // Итог размена на поле взятия (сотые пешки), если обе стороны бьют самой дешёвой фигурой
    // и могут остановиться. Связки и превращения при ответных взятиях не учитываются.
    int see(Move m) const;
    // false = взятие заведомо не проигрывает материал (жертва не дешевле нападающего).
    bool mayLose(Move m) const;
    bool inCheck() const { return attacked(kingSq(side), side ^ 1); }

    // Псевдолегальные ходы; tactical = только взятия и превращения.
    void generate(MoveList& list, bool tactical = false) const;
    // Делает ход. false = свой король под шахом, позицию нужно отбросить.
    bool make(Move m);
    void makeNull();  // пропуск хода; нельзя вызывать под шахом
    void legalMoves(MoveList& list) const;

private:
    void put(int c, int pt, int sq);
    void remove(int sq);
};

void initBoard();  // вызвать один раз при запуске
Bitboard attacksFrom(int pt, int sq, Bitboard occ);  // для всех фигур, кроме пешек
Bitboard pawnAttacks(int c, int sq);
std::string moveToUci(Move m);
Move parseMove(const Position& pos, const std::string& s);  // 0, если ход нелегален
uint64_t perft(const Position& pos, int depth);

extern const char* START_FEN;

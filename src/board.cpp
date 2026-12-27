// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
// Отдельные места следуют Stockfish: Copyright (C) The Stockfish developers, GPL-3.0-or-later.
#include "board.h"

#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <sstream>
#include <vector>

const char* START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

namespace {

const Bitboard FILE_A = 0x0101010101010101ULL, FILE_H = FILE_A << 7;
const Bitboard RANK_1 = 0xFFULL, RANK_3 = RANK_1 << 16, RANK_6 = RANK_1 << 40;
const Bitboard RANK_8 = RANK_1 << 56;

Bitboard knightAtt[64], kingAtt[64], pawnAtt[2][64];
uint64_t zPiece[12][64], zCastle[16], zEp[8], zSide;
int castleMask[64];

// xorshift64* (С. Винья) с фиксированным зерном: запуски воспроизводимы.
// Начальное число похоже на 1070372 из Stockfish и Ethereal. См. THIRD_PARTY.md.
uint64_t rng() {
    static uint64_t s = 1070372631ULL;
    s ^= s >> 12; s ^= s << 25; s ^= s >> 27;
    return s * 2685821657736338717ULL;
}

// Magic bitboards: (маска занятости * magic) >> shift даёт номер в таблице атак.
struct Magic {
    Bitboard mask, magic;
    int shift;
    std::vector<Bitboard> table;
    Bitboard get(Bitboard occ) const { return table[((occ & mask) * magic) >> shift]; }
};
Magic rookM[64], bishopM[64];

Bitboard slide(int sq, Bitboard occ, bool rook) {
    static const int D[2][4][2] = {{{1, 1}, {1, -1}, {-1, 1}, {-1, -1}},
                                   {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}};
    Bitboard a = 0;
    for (auto& d : D[rook])
        for (int r = sq / 8 + d[0], f = sq % 8 + d[1]; r >= 0 && r < 8 && f >= 0 && f < 8;
             r += d[0], f += d[1]) {
            a |= bit(r * 8 + f);
            if (occ & bit(r * 8 + f)) break;
        }
    return a;
}

// Поиск магических чисел следует той же схеме, что bitboard.cpp в Stockfish (GPL-3.0):
// формула краёв, перебор подмножеств (Carry-Rippler), отсев по старшим битам. См. THIRD_PARTY.md.
void findMagic(Magic& m, int sq, bool rook) {
    Bitboard rank = RANK_1 << (sq & 56), file = FILE_A << (sq & 7);
    Bitboard edges = ((RANK_1 | RANK_8) & ~rank) | ((FILE_A | FILE_H) & ~file);
    m.mask = slide(sq, 0, rook) & ~edges;
    int bits = popcount(m.mask), n = 1 << bits;
    m.shift = 64 - bits;
    std::vector<Bitboard> occs, atts;
    Bitboard sub = 0;
    do {
        occs.push_back(sub);
        atts.push_back(slide(sq, sub, rook));
        sub = (sub - m.mask) & m.mask;
    } while (sub);
    for (;;) {
        m.magic = rng() & rng() & rng();
        if (popcount((m.mask * m.magic) >> 56) < 6) continue;
        m.table.assign(n, 0);  // 0 = свободно: множество атак никогда не пусто
        bool ok = true;
        for (int i = 0; i < n && ok; i++) {
            Bitboard& e = m.table[(occs[i] * m.magic) >> m.shift];
            if (!e) e = atts[i];
            else ok = e == atts[i];
        }
        if (ok) return;
    }
}

}  // namespace

void initBoard() {
    auto leaper = [](int sq, std::initializer_list<std::pair<int, int>> ds) {
        Bitboard a = 0;
        for (auto [dr, df] : ds) {
            int r = sq / 8 + dr, f = sq % 8 + df;
            if (r >= 0 && r < 8 && f >= 0 && f < 8) a |= bit(r * 8 + f);
        }
        return a;
    };
    for (int s = 0; s < 64; s++) {
        knightAtt[s] = leaper(s, {{1,2},{2,1},{-1,2},{-2,1},{1,-2},{2,-1},{-1,-2},{-2,-1}});
        kingAtt[s] = leaper(s, {{1,0},{1,1},{0,1},{-1,1},{-1,0},{-1,-1},{0,-1},{1,-1}});
        pawnAtt[WHITE][s] = leaper(s, {{1,-1},{1,1}});
        pawnAtt[BLACK][s] = leaper(s, {{-1,-1},{-1,1}});
        findMagic(rookM[s], s, true);
        findMagic(bishopM[s], s, false);
        castleMask[s] = 15;
    }
    // Ход с этих полей или на них лишает права на рокировку.
    castleMask[0] = 15 & ~2;  castleMask[7] = 15 & ~1;  castleMask[4] = 12;
    castleMask[56] = 15 & ~8; castleMask[63] = 15 & ~4; castleMask[60] = 3;
    for (auto& p : zPiece) for (auto& z : p) z = rng();
    for (auto& z : zCastle) z = rng();
    for (auto& z : zEp) z = rng();
    zSide = rng();
}

Bitboard attacksFrom(int pt, int sq, Bitboard occ) {
    switch (pt) {
        case KNIGHT: return knightAtt[sq];
        case BISHOP: return bishopM[sq].get(occ);
        case ROOK:   return rookM[sq].get(occ);
        case QUEEN:  return bishopM[sq].get(occ) | rookM[sq].get(occ);
        default:     return kingAtt[sq];
    }
}
Bitboard pawnAttacks(int c, int sq) { return pawnAtt[c][sq]; }

void Position::put(int c, int pt, int sq) {
    pieces[c][pt] |= bit(sq);
    occ[c] |= bit(sq);
    board[sq] = int8_t(c * 6 + pt);
    key ^= zPiece[c * 6 + pt][sq];
}
void Position::remove(int sq) {
    int p = board[sq];
    pieces[p / 6][p % 6] ^= bit(sq);
    occ[p / 6] ^= bit(sq);
    board[sq] = NO_PIECE;
    key ^= zPiece[p][sq];
}

uint64_t Position::computeKey() const {
    uint64_t k = zCastle[castling];
    for (int s = 0; s < 64; s++) if (board[s] != NO_PIECE) k ^= zPiece[board[s]][s];
    if (ep != NO_SQ) k ^= zEp[ep & 7];
    if (side == BLACK) k ^= zSide;
    return k;
}

bool Position::setFen(const std::string& fen) {
    Position p;
    std::memset(&p, 0, sizeof p);
    std::memset(p.board, NO_PIECE, 64);
    std::istringstream in(fen);
    std::string b, s, c, e;
    if (!(in >> b >> s)) return false;
    if (!(in >> c)) c = "-";
    if (!(in >> e)) e = "-";
    if (!(in >> p.halfmove)) p.halfmove = 0;
    if (!(in >> p.fullmove)) p.fullmove = 1;
    if (p.halfmove < 0) p.halfmove = 0;

    int r = 7, f = 0;
    for (char ch : b) {
        if (ch == '/') { if (f != 8 || r == 0) return false; r--; f = 0; }
        else if (ch >= '1' && ch <= '8') { f += ch - '0'; if (f > 8) return false; }
        else {
            static const std::string names = "PNBRQKpnbrqk";
            size_t i = names.find(ch);
            if (i == std::string::npos || f > 7) return false;
            p.put(int(i) / 6, int(i) % 6, r * 8 + f++);
        }
    }
    if (r != 0 || f != 8) return false;
    if (s != "w" && s != "b") return false;
    p.side = s == "w" ? WHITE : BLACK;
    if (popcount(p.pieces[0][KING]) != 1 || popcount(p.pieces[1][KING]) != 1) return false;
    if ((p.pieces[0][PAWN] | p.pieces[1][PAWN]) & (RANK_1 | RANK_8)) return false;
    if (p.attacked(p.kingSq(p.side ^ 1), p.side)) return false;

    // Право на рокировку засчитываем, только если король и ладья на месте.
    auto has = [&](char ch) { return c.find(ch) != std::string::npos; };
    if (has('K') && p.board[4] == KING && p.board[7] == ROOK) p.castling |= 1;
    if (has('Q') && p.board[4] == KING && p.board[0] == ROOK) p.castling |= 2;
    if (has('k') && p.board[60] == 6 + KING && p.board[63] == 6 + ROOK) p.castling |= 4;
    if (has('q') && p.board[60] == 6 + KING && p.board[56] == 6 + ROOK) p.castling |= 8;

    p.ep = NO_SQ;
    if (e.size() == 2 && e[0] >= 'a' && e[0] <= 'h' && e[1] == (p.side == WHITE ? '6' : '3')) {
        int sq = (e[1] - '1') * 8 + e[0] - 'a', victim = sq + (p.side == WHITE ? -8 : 8);
        if (p.board[sq] == NO_PIECE && p.board[victim] == (p.side ^ 1) * 6 + PAWN &&
            (pawnAtt[p.side ^ 1][sq] & p.pieces[p.side][PAWN]))
            p.ep = sq;
    }
    p.key = p.computeKey();
    *this = p;
    return true;
}

std::string Position::fen() const {
    std::string o;
    for (int r = 7; r >= 0; r--) {
        int gap = 0;
        for (int f = 0; f < 8; f++) {
            int p = board[r * 8 + f];
            if (p == NO_PIECE) { gap++; continue; }
            if (gap) o += char('0' + gap);
            gap = 0;
            o += "PNBRQKpnbrqk"[p];
        }
        if (gap) o += char('0' + gap);
        if (r) o += '/';
    }
    o += side == WHITE ? " w " : " b ";
    for (int i = 0; i < 4; i++) if (castling >> i & 1) o += "KQkq"[i];
    if (!castling) o += '-';
    o += ' ';
    if (ep == NO_SQ) o += '-';
    else { o += char('a' + ep % 8); o += char('1' + ep / 8); }
    return o + ' ' + std::to_string(halfmove) + ' ' + std::to_string(fullmove);
}

std::string Position::pretty() const {
    std::string o;
    for (int r = 7; r >= 0; r--) {
        o += char('1' + r); o += ' ';
        for (int f = 0; f < 8; f++) { o += ' '; o += "PNBRQKpnbrqk."[int(board[r * 8 + f])]; }
        o += '\n';
    }
    return o + "\n   a b c d e f g h   " + (side == WHITE ? "white" : "black") + " to move\n";
}

bool Position::attacked(int sq, int by) const {
    const Bitboard* p = pieces[by];
    if (pawnAtt[by ^ 1][sq] & p[PAWN]) return true;
    if (knightAtt[sq] & p[KNIGHT]) return true;
    if (kingAtt[sq] & p[KING]) return true;
    Bitboard o = all();
    return (bishopM[sq].get(o) & (p[BISHOP] | p[QUEEN])) || (rookM[sq].get(o) & (p[ROOK] | p[QUEEN]));
}

bool Position::mayLose(Move m) const {
    if (!isCapture(m) || isPromo(m) || flagOf(m) == EN_PASSANT) return false;
    int attacker = board[fromSq(m)] % 6, victim = board[toSq(m)] % 6;
    // Король бьёт только незащищённое поле, иначе ход нелегален.
    return attacker != KING && EXCHANGE_VALUE[victim] < EXCHANGE_VALUE[attacker];
}

int Position::see(Move m) const {
    const int f = fromSq(m), t = toSq(m);
    int gain[33], d = 0, us = side, piece = board[f] % 6;  // piece - кто сейчас стоит на поле t
    Bitboard o = all() ^ bit(f);
    if (flagOf(m) == EN_PASSANT) {
        gain[0] = EXCHANGE_VALUE[PAWN];
        o ^= bit(t + (us == WHITE ? -8 : 8));
    } else gain[0] = isCapture(m) ? EXCHANGE_VALUE[board[t] % 6] : 0;
    if (isPromo(m)) {
        piece = promoType(m);
        gain[0] += EXCHANGE_VALUE[piece] - EXCHANGE_VALUE[PAWN];
    }
    auto both = [&](int pt) { return pieces[WHITE][pt] | pieces[BLACK][pt]; };
    const Bitboard diagonal = both(BISHOP) | both(QUEEN), straight = both(ROOK) | both(QUEEN);
    const Bitboard steppers = (knightAtt[t] & both(KNIGHT)) | (kingAtt[t] & both(KING)) |
                              (pawnAtt[BLACK][t] & pieces[WHITE][PAWN]) |
                              (pawnAtt[WHITE][t] & pieces[BLACK][PAWN]);
    for (;;) {
        us ^= 1;
        // Линии пересчитываем каждый раз: за ушедшей фигурой может открыться другая.
        Bitboard att = (steppers | (bishopM[t].get(o) & diagonal) | (rookM[t].get(o) & straight)) & o;
        Bitboard mine = att & occ[us];
        if (!mine) break;
        int pt = PAWN;
        while (!(mine & pieces[us][pt])) pt++;
        if (pt == KING && (att & occ[us ^ 1])) break;  // король не бьёт защищённое
        d++;
        gain[d] = EXCHANGE_VALUE[piece] - gain[d - 1];
        piece = pt;
        o ^= bit(lsb(mine & pieces[us][pt]));
    }
    for (; d; d--) gain[d - 1] = -std::max(-gain[d - 1], gain[d]);
    return gain[0];
}

void Position::generate(MoveList& list, bool tactical) const {
    const int us = side, them = side ^ 1, up = us == WHITE ? 8 : -8;
    const Bitboard enemy = occ[them], empty = ~all();
    const Bitboard last = us == WHITE ? RANK_8 : RANK_1;
    const Bitboard pawns = pieces[us][PAWN];
    auto shift = [&](Bitboard b) { return us == WHITE ? b << 8 : b >> 8; };
    auto promos = [&](int from, int to, int flag) {
        for (int i = 3; i >= 0; i--) list.add(makeMove(from, to, flag + i));
    };

    Bitboard one = shift(pawns) & empty;
    Bitboard two = shift(one & (us == WHITE ? RANK_3 : RANK_6)) & empty;
    for (Bitboard b = one & last; b;) { int t = popLsb(b); promos(t - up, t, PROMO); }
    if (!tactical) {
        for (Bitboard b = one & ~last; b;) { int t = popLsb(b); list.add(makeMove(t - up, t, QUIET)); }
        while (two) { int t = popLsb(two); list.add(makeMove(t - 2 * up, t, DOUBLE_PUSH)); }
    }
    for (Bitboard b = pawns; b;) {
        int f = popLsb(b);
        for (Bitboard a = pawnAtt[us][f] & enemy; a;) {
            int t = popLsb(a);
            if (bit(t) & last) promos(f, t, PROMO_CAPTURE);
            else list.add(makeMove(f, t, CAPTURE));
        }
        if (ep != NO_SQ && (pawnAtt[us][f] & bit(ep))) list.add(makeMove(f, ep, EN_PASSANT));
    }

    for (int pt = KNIGHT; pt <= KING; pt++)
        for (Bitboard b = pieces[us][pt]; b;) {
            int f = popLsb(b);
            Bitboard a = attacksFrom(pt, f, all());
            for (Bitboard c = a & enemy; c;) list.add(makeMove(f, popLsb(c), CAPTURE));
            if (!tactical)
                for (Bitboard q = a & empty; q;) list.add(makeMove(f, popLsb(q), QUIET));
        }

    // Рокировка. Шах на конечном поле проверит make().
    if (!tactical && (castling & (us == WHITE ? 3 : 12))) {
        int k = us == WHITE ? 4 : 60, rights = us == WHITE ? castling : castling >> 2;
        if (!attacked(k, them)) {
            if ((rights & 1) && !(all() & (bit(k + 1) | bit(k + 2))) && !attacked(k + 1, them))
                list.add(makeMove(k, k + 2, CASTLE));
            if ((rights & 2) && !(all() & (bit(k - 1) | bit(k - 2) | bit(k - 3))) &&
                !attacked(k - 1, them))
                list.add(makeMove(k, k - 2, CASTLE));
        }
    }
}

bool Position::make(Move m) {
    const int f = fromSq(m), t = toSq(m), flag = flagOf(m), us = side, them = side ^ 1;
    const int pt = board[f] % 6, up = us == WHITE ? 8 : -8;
    if (ep != NO_SQ) { key ^= zEp[ep & 7]; ep = NO_SQ; }
    halfmove = pt == PAWN || isCapture(m) ? 0 : halfmove + 1;

    if (flag == EN_PASSANT) remove(t - up);
    else if (isCapture(m)) remove(t);
    remove(f);
    put(us, isPromo(m) ? promoType(m) : pt, t);

    if (flag == CASTLE) {
        bool kingside = t > f;
        remove(kingside ? t + 1 : t - 2);
        put(us, ROOK, kingside ? t - 1 : t + 1);
    } else if (flag == DOUBLE_PUSH && (pawnAtt[us][t - up] & pieces[them][PAWN])) {
        ep = t - up;
        key ^= zEp[ep & 7];
    }
    key ^= zCastle[castling];
    castling &= castleMask[f] & castleMask[t];
    key ^= zCastle[castling] ^ zSide;
    if (us == BLACK) fullmove++;
    side = them;
    return !attacked(kingSq(us), them);
}

void Position::makeNull() {
    if (ep != NO_SQ) { key ^= zEp[ep & 7]; ep = NO_SQ; }
    key ^= zSide;
    side ^= 1;
    halfmove = 0;  // повторения через пропуск хода не считаются
}

void Position::legalMoves(MoveList& out) const {
    MoveList l;
    generate(l);
    for (Move m : l) { Position p = *this; if (p.make(m)) out.add(m); }
}

std::string moveToUci(Move m) {
    if (!m) return "0000";
    auto sq = [](int s) { return std::string{char('a' + s % 8), char('1' + s / 8)}; };
    std::string s = sq(fromSq(m)) + sq(toSq(m));
    if (isPromo(m)) s += "nbrq"[flagOf(m) & 3];
    return s;
}

Move parseMove(const Position& pos, const std::string& s) {
    MoveList l;
    pos.legalMoves(l);
    for (Move m : l) if (moveToUci(m) == s) return m;
    return 0;
}

uint64_t perft(const Position& pos, int depth) {
    if (depth == 0) return 1;
    MoveList l;
    pos.generate(l);
    uint64_t n = 0;
    for (Move m : l) { Position p = pos; if (p.make(m)) n += perft(p, depth - 1); }
    return n;
}

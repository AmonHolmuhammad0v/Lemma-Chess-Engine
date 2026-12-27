// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
// ============================================================================
//  ФУНКЦИЯ ОЦЕНКИ - математическая часть проекта. Остальной код знать не нужно.
//
//      E = сумма w_i * x_i,   x_i = (признак у белых) - (признак у чёрных)
//
//  Единица: 100 = одна пешка. E > 0 значит, что лучше белым.
//
//  Как добавить признак:
//    1) задать его вес рядом с остальными весами;
//    2) посчитать признак в sideTerms() для ОДНОЙ стороны c;
//    3) добавить имя в TERM_NAMES и номер в enum Term.
//  Вычитание «белые минус чёрные» и смена знака делаются автоматически.
// ============================================================================
#include "eval.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>

namespace {

enum Term { MATERIAL, PIECE_SQUARE, BISHOP_PAIR, MOBILITY, PASSED, KING_ATTACK, KING_SHELTER, PAWN_STRUCTURE, TERM_COUNT };
const char* TERM_NAMES[TERM_COUNT] = {"material", "piece-square", "bishop pair", "mobility", "passed pawns", "king attack",
                                      "king shelter", "pawn structure"};

// --- Веса -------------------------------------------------------------------

//                       пешка конь слон ладья ферзь король
const int PIECE_VALUE[6] = {99, 304, 316, 487, 1008, 0};
const int BISHOP_PAIR_BONUS = 33;

// Подвижность: w * (sqrt(n) - sqrt(n0)), n - число доступных полей без тех,
// что бьют пешки соперника; n0 - «нормальная» подвижность, где вклад равен 0.
//                                пешка конь слон ладья ферзь король
const double MOBILITY_WEIGHT[6] = {0, 14.3, 18.5, 22.8, 11.4, 0};
const double MOBILITY_NORMAL[6] = {0,   4,   6,   6,    12,   0};

// Проходная пешка: A(горизонталь, фаза) + B(группа вертикалей).
// Горизонталь считается от своей стороны: 0 = первая, 6 = седьмая (шаг до превращения).
const int PASSED_MIDGAME[8] = {0, -38, -42, 2, -34, 3, 23, 0};
const int PASSED_ENDGAME[8] = {0, 50, 42, 45, 78, 117, 116, 0};
//                          a,h b,g c,f d,e
const int PASSED_FILE[4] = {5, 8, -6, -12};

// Безопасность короля; всё умножается на фазу/24: в эндшпиле король сам активен.
// Давление U = сумма ATTACK_UNIT[фигура] * (число атакованных полей зоны короля),
// зона = поле короля и соседние. Одна фигура без поддержки не считается.
// Бонус атакующему: a*U + b*U*U/16.
const int ATTACK_UNIT[6] = {0, 2, 2, 3, 5, 0};
const double KING_ATTACK_WEIGHT[2] = {3.30, 3.83};  // a, b
// Укрытие по трём вертикалям у короля: своя пешка прямо перед ним, через одно поле;
// вертикаль без своих пешек (но с чужой); вертикаль совсем без пешек.
const int KING_SHELTER_WEIGHT[4] = {7, -3, -5, -23};

// Слабые пешки: {дебют, эндшпиль}. Изолированная - нет своих пешек на соседних вертикалях;
// сдвоенная - каждая лишняя пешка на вертикали.
const int ISOLATED_PAWN[2] = {-10, -15};
const int DOUBLED_PAWN[2] = {-8, -15};

// Фаза игры: 24 = все фигуры на доске (дебют), 0 = только пешки (эндшпиль).
const int PHASE_WEIGHT[6] = {0, 1, 1, 2, 4, 0};
const int PHASE_MAX = 24;

// Таблицы «фигура-поле». Исходные - Simplified Evaluation Function (Т. Михневский);
// tools/tune.py уточняет их по партиям.
// Записаны как доска глазами белых: первая строка - 8-я горизонталь.
const int PST[5][64] = {
    {// пешка
        0,   0,   0,   0,   0,   0,   0,   0,
       54,  53,  51,  53,  54,  52,  52,  53,
       15,  14,  20,  33,  32,  23,  15,  13,
       10,   3,   6,  20,  19,  10,   9,   5,
       -5,  -6,   3,  21,   9,  -6,  -2,  -1,
        1,  -2,   0,  -6,  -4,  -1,   6,  -2,
      -14,   4,   2,  -3, -15,   7,  11,  -5,
        0,   0,   0,   0,   0,   0,   0,   0},
    {// конь
      -51, -40, -30, -30, -30, -30, -40, -51,
      -40, -20,   1,   0,   0,   2, -19, -39,
      -29,   1,   9,  16,  18,  11,   0, -30,
      -30,   3,  16,  23,  22,  15,  11, -28,
      -29,  -1,  12,  19,  21,  21,   0, -30,
      -34,   8,  -5,  13,  12,  -3,   3, -31,
      -41, -21,   0,   8,  -2,   3, -20, -41,
      -50, -27, -30, -31, -30, -31, -35, -49},
    {// слон
      -22, -10, -10, -10, -10, -10, -10, -19,
      -12,   2,  -1,   0,   0,   0,   0, -10,
      -11,   0,   5,  11,   9,   5,   1, -10,
       -8,   5,   7,  11,  11,   6,   7, -11,
      -13,   2,  16,  10,  13,   8,   0, -11,
      -12,  10,  10,  10,  14,   8,   9,  -8,
      -10,   9,  -2,   1,  -3,  -3,   1, -10,
      -20, -10, -10, -11, -10, -17, -10, -20},
    {// ладья
        0,   1,   1,   1,   1,   0,   1,   2,
        6,  13,  12,  12,  12,  12,   9,   7,
       -3,   2,   1,   1,   1,   1,   1,  -2,
       -4,   3,   3,   4,   0,   2,   1,  -3,
       -6,   2,   0,   1,   1,   1,   0,  -4,
       -4,   1,   1,   0,  -1,   1,   0,  -9,
       -9,  -2,   0,  -1,  -1,   0,  -1,  -9,
      -19,  -4,   1,   8,   3,   8,  -4, -18},
    {// ферзь
      -19, -10, -10,  -4,  -5,  -9, -11, -20,
      -12,  -2,   0,   1,   0,   2,   0, -10,
      -13,  -1,   5,   6,   6,   6,   2,  -9,
       -7,   0,   3,   6,   7,   8,   0,  -2,
       -7,  -1,   5,   2,  10,   3,   2,  -6,
      -10,  -6,  -1,   8,   6,   7,   0,  -9,
      -11,  -2,   5,   1,   4,   1,   2, -10,
      -21, -12,  -9,  -3,  -8, -11, -10, -20}};

// Король: в дебюте прячется, в эндшпиле идёт в центр.
const int KING_MIDGAME[64] = {
      -30, -40, -40, -50, -50, -40, -40, -30,
      -30, -40, -40, -50, -50, -40, -40, -30,
      -30, -40, -40, -50, -50, -40, -40, -30,
      -30, -40, -40, -50, -50, -40, -40, -30,
      -20, -30, -30, -40, -41, -30, -30, -20,
      -10, -20, -22, -24, -22, -24, -21, -11,
       20,  22,   0, -10,  -3,  -2,  22,  21,
       19,  33,   8,   1,  11,   6,  48,  20};
const int KING_ENDGAME[64] = {
      -50, -40, -30, -20, -20, -30, -40, -50,
      -30, -19,  -9,   0,   0, -10, -20, -30,
      -30,  -9,  22,  30,  30,  21,  -8, -29,
      -30,  -9,  30,  39,  41,  30,  -8, -30,
      -30, -10,  30,  40,  38,  31,  -9, -30,
      -30, -10,  20,  27,  28,  16, -11, -31,
      -30, -30,   0,  -1,  -4,   0, -29, -30,
      -51, -27, -29, -30, -28, -33, -31, -50};

// --- Признаки ---------------------------------------------------------------

int gamePhase(const Position& pos) {
    int phase = 0;
    for (int pt = KNIGHT; pt <= QUEEN; pt++)
        phase += PHASE_WEIGHT[pt] * popcount(pos.pieces[WHITE][pt] | pos.pieces[BLACK][pt]);
    return phase < PHASE_MAX ? phase : PHASE_MAX;
}

// Корни считаем один раз при запуске: в поиске нужен только готовый результат.
struct MobilityTable {
    int value[6][28];
    MobilityTable() {
        for (int pt = 0; pt < 6; pt++)
            for (int n = 0; n < 28; n++)
                value[pt][n] = int(std::lround(
                    MOBILITY_WEIGHT[pt] * (std::sqrt(n) - std::sqrt(MOBILITY_NORMAL[pt]))));
    }
};
const MobilityTable MOBILITY_TABLE;

const int MAX_UNITS = 100;
struct KingAttackTable {
    int value[MAX_UNITS + 1];
    KingAttackTable() {
        for (int u = 0; u <= MAX_UNITS; u++)
            value[u] = int(std::lround(KING_ATTACK_WEIGHT[0] * u + KING_ATTACK_WEIGHT[1] * u * u / 16));
    }
};
const KingAttackTable KING_ATTACK_TABLE;

struct ShelterMasks {
    Bitboard front[2][2][64] = {};  // [цвет][0 = прямо перед королём, 1 = через поле][поле короля]
    int files[8] = {};              // вертикаль короля и соседние, бит = вертикаль
    ShelterMasks() {
        for (int k = 0; k < 64; k++)
            for (int f = std::max(0, k % 8 - 1); f <= std::min(7, k % 8 + 1); f++) {
                files[k % 8] |= 1 << f;
                for (int i = 0; i < 2; i++) {
                    if (k / 8 + i + 1 < 8) front[WHITE][i][k] |= bit((k / 8 + i + 1) * 8 + f);
                    if (k / 8 - i - 1 >= 0) front[BLACK][i][k] |= bit((k / 8 - i - 1) * 8 + f);
                }
            }
    }
};
const ShelterMasks SHELTER;

// Вертикали, на которых есть хотя бы одна пешка (8 бит).
int filesOf(Bitboard pawns) {
    pawns |= pawns >> 32;
    pawns |= pawns >> 16;
    pawns |= pawns >> 8;
    return int(pawns & 0xFF);
}

int pawnStructure(const Position& pos, int c, int phase) {
    const Bitboard pawns = pos.pieces[c][PAWN];
    const int files = filesOf(pawns);
    const int lonely = files & ~(files << 1) & ~(files >> 1);  // нет соседей слева и справа
    const int isolated = popcount(pawns & (Bitboard(lonely) * 0x0101010101010101ULL));
    const int doubled = popcount(pawns) - popcount(Bitboard(files));
    return ((ISOLATED_PAWN[0] * isolated + DOUBLED_PAWN[0] * doubled) * phase +
            (ISOLATED_PAWN[1] * isolated + DOUBLED_PAWN[1] * doubled) * (PHASE_MAX - phase)) / PHASE_MAX;
}

int kingShelter(const Position& pos, int c) {
    const Bitboard own = pos.pieces[c][PAWN];
    const int k = pos.kingSq(c), bare = SHELTER.files[k % 8] & ~filesOf(own);
    const int enemy = filesOf(pos.pieces[c ^ 1][PAWN]);
    return KING_SHELTER_WEIGHT[0] * popcount(own & SHELTER.front[c][0][k]) +
           KING_SHELTER_WEIGHT[1] * popcount(own & SHELTER.front[c][1][k]) +
           KING_SHELTER_WEIGHT[2] * popcount(Bitboard(bare & enemy)) +
           KING_SHELTER_WEIGHT[3] * popcount(Bitboard(bare & ~enemy));
}

// Поля, где чужая пешка (своя вертикаль и соседние) или своя (только своя вертикаль)
// мешает пешке стороны c на поле sq считаться проходной.
struct PassedMasks {
    Bitboard enemy[2][64] = {}, own[2][64] = {};
    PassedMasks() {
        for (int s = 0; s < 64; s++)
            for (int t = 0; t < 64; t++) {
                int df = std::abs(t % 8 - s % 8);
                int c = t / 8 > s / 8 ? WHITE : BLACK;  // для кого поле t впереди
                if (t / 8 == s / 8 || df > 1) continue;
                enemy[c][s] |= bit(t);
                if (df == 0) own[c][s] |= bit(t);
            }
    }
};
const PassedMasks PASSED_MASKS;

// Слагаемые оценки для одной стороны c.
void sideTerms(const Position& pos, int c, int phase, int terms[TERM_COUNT]) {
    // Номер клетки в таблицах выше: для чёрных доска зеркально перевёрнута.
    auto index = [c](int sq) { return c == WHITE ? sq ^ 56 : sq; };

    // Поля, куда фигуре можно пойти: не заняты своими и не под боем чужих пешек.
    Bitboard pawnGuard = 0;
    for (Bitboard b = pos.pieces[c ^ 1][PAWN]; b;) pawnGuard |= pawnAttacks(c ^ 1, popLsb(b));
    const Bitboard available = ~pos.occ[c] & ~pawnGuard, occupied = pos.all();

    const int enemyKing = pos.kingSq(c ^ 1);
    const Bitboard zone = attacksFrom(KING, enemyKing, 0) | bit(enemyKing);
    int attackers = 0, units = 0;

    for (int pt = PAWN; pt <= QUEEN; pt++)
        for (Bitboard b = pos.pieces[c][pt]; b;) {
            int sq = popLsb(b);
            terms[MATERIAL] += PIECE_VALUE[pt];
            terms[PIECE_SQUARE] += PST[pt][index(sq)];
            if (pt == PAWN) continue;
            Bitboard attacks = attacksFrom(pt, sq, occupied);
            terms[MOBILITY] += MOBILITY_TABLE.value[pt][popcount(attacks & available)];
            if (attacks & zone) {
                attackers++;
                units += ATTACK_UNIT[pt] * popcount(attacks & zone);
            }
        }
    if (attackers >= 2)
        terms[KING_ATTACK] += KING_ATTACK_TABLE.value[std::min(units, MAX_UNITS)] * phase / PHASE_MAX;
    terms[PAWN_STRUCTURE] += pawnStructure(pos, c, phase);
    terms[KING_SHELTER] += kingShelter(pos, c) * phase / PHASE_MAX;

    for (Bitboard b = pos.pieces[c][PAWN]; b;) {
        int sq = popLsb(b);
        if ((PASSED_MASKS.enemy[c][sq] & pos.pieces[c ^ 1][PAWN]) ||
            (PASSED_MASKS.own[c][sq] & pos.pieces[c][PAWN])) continue;
        int rank = c == WHITE ? sq / 8 : 7 - sq / 8, file = sq % 8;
        terms[PASSED] += PASSED_FILE[file < 4 ? file : 7 - file] +
            (PASSED_MIDGAME[rank] * phase + PASSED_ENDGAME[rank] * (PHASE_MAX - phase)) / PHASE_MAX;
    }

    // Плавный переход между таблицами: (mg * phase + eg * (24 - phase)) / 24
    int k = index(pos.kingSq(c));
    terms[PIECE_SQUARE] +=
        (KING_MIDGAME[k] * phase + KING_ENDGAME[k] * (PHASE_MAX - phase)) / PHASE_MAX;

    if (popcount(pos.pieces[c][BISHOP]) >= 2) terms[BISHOP_PAIR] += BISHOP_PAIR_BONUS;
}

}  // namespace

int evaluate(const Position& pos) {
    int t[2][TERM_COUNT] = {}, phase = gamePhase(pos), e = 0;
    for (int c : {WHITE, BLACK}) sideTerms(pos, c, phase, t[c]);
    for (int i = 0; i < TERM_COUNT; i++) e += t[WHITE][i] - t[BLACK][i];
    return pos.side == WHITE ? e : -e;
}

std::string explainEval(const Position& pos) {
    int t[2][TERM_COUNT] = {}, phase = gamePhase(pos), e = 0;
    for (int c : {WHITE, BLACK}) sideTerms(pos, c, phase, t[c]);
    char line[128];
    std::string out = "term            white  black   diff\n";
    for (int i = 0; i < TERM_COUNT; i++) {
        int d = t[WHITE][i] - t[BLACK][i];
        e += d;
        snprintf(line, sizeof line, "%-14s %6d %6d %6d\n", TERM_NAMES[i], t[WHITE][i], t[BLACK][i], d);
        out += line;
    }
    snprintf(line, sizeof line, "phase %d/%d, total (white's view): %d\n", phase, PHASE_MAX, e);
    return out + line;
}

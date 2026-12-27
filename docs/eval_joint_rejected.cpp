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

enum Term { MATERIAL, PIECE_SQUARE, BISHOP_PAIR, MOBILITY, PASSED, KING_ATTACK, KING_SHELTER,
            TEMPO, ROOK_FILE, OUTPOST, THREAT, TERM_COUNT };
const char* TERM_NAMES[TERM_COUNT] = {"material", "piece-square", "bishop pair", "mobility", "passed pawns", "king attack",
                                      "king shelter", "tempo", "rook files", "outposts", "threats"};

// --- Веса -------------------------------------------------------------------

//                       пешка конь слон ладья ферзь король
const int PIECE_VALUE[6] = {78, 305, 323, 507, 979, 0};
const int BISHOP_PAIR_BONUS = 42;

// Подвижность: w * (sqrt(n) - sqrt(n0)), n - число доступных полей без тех,
// что бьют пешки соперника; n0 - «нормальная» подвижность, где вклад равен 0.
//                                пешка конь слон ладья ферзь король
const double MOBILITY_WEIGHT[6] = {0, 17.2, 20.7, 23.5, 14.8, 0};
const double MOBILITY_NORMAL[6] = {0,   4,   6,   6,    12,   0};

// Проходная пешка: A(горизонталь, фаза) + B(группа вертикалей).
// Горизонталь считается от своей стороны: 0 = первая, 6 = седьмая (шаг до превращения).
const int PASSED_MIDGAME[8] = {0, -24, -41, -38, -21, 11, 37, 0};
const int PASSED_ENDGAME[8] = {0, 45, 32, 58, 89, 112, 124, 0};
//                          a,h b,g c,f d,e
const int PASSED_FILE[4] = {8, 7, 3, 0};

// Безопасность короля; всё умножается на фазу/24: в эндшпиле король сам активен.
// Давление U = сумма ATTACK_UNIT[фигура] * (число атакованных полей зоны короля),
// зона = поле короля и соседние. Одна фигура без поддержки не считается.
// Бонус атакующему: a*U + b*U*U/16.
const int ATTACK_UNIT[6] = {0, 2, 2, 3, 5, 0};
const double KING_ATTACK_WEIGHT[2] = {3.85, 2.88};  // a, b
// Укрытие по трём вертикалям у короля: своя пешка прямо перед ним, через одно поле;
// вертикаль без своих пешек (но с чужой); вертикаль совсем без пешек.
const int KING_SHELTER_WEIGHT[4] = {4, -5, -24, -49};

// Право хода: дебют, эндшпиль.
const int TEMPO_BONUS[2] = {30, 7};
// Ладья на вертикали без пешек (дебют, эндшпиль) и только с чужими пешками (то же).
const int ROOK_FILE_BONUS[4] = {39, -1, 5, 27};
// Форпост: конь или слон на 4-6 горизонтали под защитой своей пешки, где его не прогнать пешкой.
const int OUTPOST_BONUS[2] = {31, 18};
// Угрозы, за каждую фигуру: пешка бьёт лёгкую, ладью, ферзя; лёгкая бьёт ладью, ферзя;
// ладья бьёт ферзя; фигура под боем без защиты; пешка под боем без защиты.
const int THREAT_BONUS[8] = {59, 49, 52, 44, 60, 55, 25, 26};
// Проходная, умножается на (горизонталь - 1): расстояние от поля перед ней до своего и чужого
// короля (не больше 5, в эндшпиле); защищена пешкой; путь свободен и не под боем (в эндшпиле).
const double PASSED_SUPPORT[4] = {-6.9, 9.3, 8.1, 18.4};

// Фаза игры: 24 = все фигуры на доске (дебют), 0 = только пешки (эндшпиль).
const int PHASE_WEIGHT[6] = {0, 1, 1, 2, 4, 0};
const int PHASE_MAX = 24;

// Таблицы «фигура-поле». Исходные - Simplified Evaluation Function (Т. Михневский);
// tools/tune.py уточняет их по партиям.
// Записаны как доска глазами белых: первая строка - 8-я горизонталь.
const int PST[5][64] = {
    {// пешка
        0,   0,   0,   0,   0,   0,   0,   0,
       29,  63,  54,  72,  84,  41,  50,  34,
       27,  21,  15,  42,  35,  31,  36,  14,
        6,   9,  11,   7,  13,   9,   8,  -3,
       -8,  -1,   4,  10,   4,  -6,  -7, -18,
       -2,  -3,   3,  -8,  -3,  -3,  16,  -9,
      -10,   7,   0, -12, -11,   4,  19, -16,
        0,   0,   0,   0,   0,   0,   0,   0},
    {// конь
      -98, -54, -38, -34, -27, -36, -42, -92,
      -31, -14,  10,  14,   5,  19,  -6, -29,
      -26,   6,   5,  12,  11,   9,  -1, -33,
      -27,   7,   8,  19,  23,  25,  10,  23,
      -25, -16,  15,  17,  20,  22,   3, -11,
      -37,   4,  -4,   9,   7,   0,  15, -15,
      -47, -48,  -3,   0,   3,  12, -22, -46,
      -62, -27, -31, -39, -22, -42, -24, -35},
    {// слон
      -57, -16,   1, -10, -20, -24, -17,  -9,
      -22,  -4,   2, -13,   6, -16,   2, -17,
      -11,   2,   6,   4,   5,  26,  -2,   1,
       -3,   8,   9,  14,   5,  14,   8, -13,
      -19,  -1,  17,   4,  12,  10,   1,  -9,
        4,  27,   2,   8,   6,   6,   8,  -1,
        2,   8,   4,   5,   3,   9,  11, -20,
      -13,   5,  -9, -37,   4, -16, -16, -17},
    {// ладья
        7,  29,  16,  13,  12,  16,  14,  25,
       24,  13,  12,  21,  19,  12,   2,  30,
       19,  12,  13,  25,  18,  12,  17,  27,
       12,   6,  15,  22,  10,  17,  -2,   7,
      -32,   0,  -2,   5,   2,  13,   4,  -7,
      -21, -23, -13,  -2, -22,  -2,  -2, -19,
      -37, -35, -13, -22, -25, -22, -15, -49,
      -28, -20, -15,  -5,  -8,  -8, -15, -20},
    {// ферзь
      -50,  -5,  -8,  22,  18,   7,  -2, -39,
      -31, -24,   9,  27,  19,  36,  14, -13,
      -39,  -6,   8,  19,  22,  46,  24,  21,
      -25,  -8,  -5,  12,  17,  15,   7,  21,
      -23, -25,  -6,   8,  16,   2,  23, -12,
       -8, -16, -18,   1,   6,   1,   1, -28,
      -22, -34,   2,  -9,  -3,  -4,   4,  -9,
      -24, -32,   3,  -3, -19, -28, -25, -21}};

// Король: в дебюте прячется, в эндшпиле идёт в центр.
const int KING_MIDGAME[64] = {
      -26, -34, -35, -48, -45, -35, -34, -27,
      -28, -35, -38, -46, -47, -36, -37, -27,
      -26, -37, -43, -52, -58, -47, -35, -29,
      -36, -37, -48, -65, -59, -48, -44, -34,
      -32, -34, -41, -56, -72, -47, -32, -30,
      -17,  -4, -26, -34, -29, -42,  -9, -34,
       33,  36,  17, -19,  -9,  14,  28,  33,
      -11,  59,  28,   0,  23,  13,  82,  30};
const int KING_ENDGAME[64] = {
      -28,  -3,  -8,  -8,   4, -10,  -9, -36,
      -10,  20,   8,  17,   6,   6,   1, -10,
       -7,   7,  -9,  -6, -14, -13,  21, -12,
      -20,   6,   1,  -5,  -8,  -2,  10, -12,
      -31,   1,   5,  -7,   4,  12,  -4, -21,
      -23, -10,   6,  -1,   5,   6, -13, -34,
      -13, -21,  -6,   3,  -5,  -4, -18, -46,
      -44, -24, -15, -29, -24, -47, -54, -63};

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

// Поля под боем каждой стороны: по типам фигур и все вместе.
struct Attacks {
    Bitboard by[2][6] = {}, all[2] = {};
    explicit Attacks(const Position& pos) {
        const Bitboard occupied = pos.all();
        for (int c : {WHITE, BLACK})
            for (int pt = PAWN; pt <= KING; pt++) {
                for (Bitboard b = pos.pieces[c][pt]; b;) {
                    const int sq = popLsb(b);
                    by[c][pt] |= pt == PAWN ? pawnAttacks(c, sq) : attacksFrom(pt, sq, occupied);
                }
                all[c] |= by[c][pt];
            }
    }
};

int distance(int a, int b) { return std::max(std::abs(a / 8 - b / 8), std::abs(a % 8 - b % 8)); }

int threats(const Position& pos, const Attacks& att, int c) {
    const auto& foe = pos.pieces[c ^ 1];
    const Bitboard minor = foe[KNIGHT] | foe[BISHOP], mine = att.by[c][KNIGHT] | att.by[c][BISHOP];
    const Bitboard loose = att.all[c] & ~att.all[c ^ 1];
    return THREAT_BONUS[0] * popcount(att.by[c][PAWN] & minor) +
           THREAT_BONUS[1] * popcount(att.by[c][PAWN] & foe[ROOK]) +
           THREAT_BONUS[2] * popcount(att.by[c][PAWN] & foe[QUEEN]) +
           THREAT_BONUS[3] * popcount(mine & foe[ROOK]) +
           THREAT_BONUS[4] * popcount(mine & foe[QUEEN]) +
           THREAT_BONUS[5] * popcount(att.by[c][ROOK] & foe[QUEEN]) +
           THREAT_BONUS[6] * popcount(loose & (minor | foe[ROOK] | foe[QUEEN])) +
           THREAT_BONUS[7] * popcount(loose & foe[PAWN]);
}

// Слагаемые оценки для одной стороны c.
void sideTerms(const Position& pos, const Attacks& att, int c, int phase, int terms[TERM_COUNT]) {
    // Номер клетки в таблицах выше: для чёрных доска зеркально перевёрнута.
    auto index = [c](int sq) { return c == WHITE ? sq ^ 56 : sq; };

    // Поля, куда фигуре можно пойти: не заняты своими и не под боем чужих пешек.
    const Bitboard available = ~pos.occ[c] & ~att.by[c ^ 1][PAWN], occupied = pos.all();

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
            const int rank = c == WHITE ? sq / 8 : 7 - sq / 8;
            if (pt == ROOK) {
                const Bitboard file = 0x0101010101010101ULL << (sq % 8);
                if (!(pos.pieces[c][PAWN] & file)) {
                    const int* w = ROOK_FILE_BONUS + (pos.pieces[c ^ 1][PAWN] & file ? 2 : 0);
                    terms[ROOK_FILE] += (w[0] * phase + w[1] * (PHASE_MAX - phase)) / PHASE_MAX;
                }
            } else if (pt <= BISHOP && rank >= 3 && rank <= 5 && (att.by[c][PAWN] & bit(sq))) {
                // Прогнать может только чужая пешка впереди на соседней вертикали.
                const Bitboard sides = PASSED_MASKS.enemy[c][sq] & ~PASSED_MASKS.own[c][sq];
                if (!(sides & pos.pieces[c ^ 1][PAWN])) terms[OUTPOST] += OUTPOST_BONUS[pt - KNIGHT];
            }
        }
    if (attackers >= 2)
        terms[KING_ATTACK] += KING_ATTACK_TABLE.value[std::min(units, MAX_UNITS)] * phase / PHASE_MAX;
    terms[KING_SHELTER] += kingShelter(pos, c) * phase / PHASE_MAX;

    for (Bitboard b = pos.pieces[c][PAWN]; b;) {
        int sq = popLsb(b);
        if ((PASSED_MASKS.enemy[c][sq] & pos.pieces[c ^ 1][PAWN]) ||
            (PASSED_MASKS.own[c][sq] & pos.pieces[c][PAWN])) continue;
        int rank = c == WHITE ? sq / 8 : 7 - sq / 8, file = sq % 8;
        terms[PASSED] += PASSED_FILE[file < 4 ? file : 7 - file] +
            (PASSED_MIDGAME[rank] * phase + PASSED_ENDGAME[rank] * (PHASE_MAX - phase)) / PHASE_MAX;
        if (rank < 2) continue;
        const int next = c == WHITE ? sq + 8 : sq - 8;
        const bool open = !(PASSED_MASKS.own[c][sq] & (occupied | att.all[c ^ 1]));
        const double late = PASSED_SUPPORT[0] * std::min(5, distance(pos.kingSq(c), next)) +
                            PASSED_SUPPORT[1] * std::min(5, distance(enemyKing, next)) +
                            PASSED_SUPPORT[3] * open;
        const bool guarded = att.by[c][PAWN] & bit(sq);
        terms[PASSED] += int((rank - 1) * (late * (PHASE_MAX - phase) / PHASE_MAX + PASSED_SUPPORT[2] * guarded));
    }

    // Плавный переход между таблицами: (mg * phase + eg * (24 - phase)) / 24
    int k = index(pos.kingSq(c));
    terms[PIECE_SQUARE] +=
        (KING_MIDGAME[k] * phase + KING_ENDGAME[k] * (PHASE_MAX - phase)) / PHASE_MAX;

    terms[THREAT] += threats(pos, att, c);
    if (pos.side == c)
        terms[TEMPO] += (TEMPO_BONUS[0] * phase + TEMPO_BONUS[1] * (PHASE_MAX - phase)) / PHASE_MAX;
    if (popcount(pos.pieces[c][BISHOP]) >= 2) terms[BISHOP_PAIR] += BISHOP_PAIR_BONUS;
}

}  // namespace

int evaluate(const Position& pos) {
    int t[2][TERM_COUNT] = {}, phase = gamePhase(pos), e = 0;
    const Attacks att(pos);
    for (int c : {WHITE, BLACK}) sideTerms(pos, att, c, phase, t[c]);
    for (int i = 0; i < TERM_COUNT; i++) e += t[WHITE][i] - t[BLACK][i];
    return pos.side == WHITE ? e : -e;
}

std::string explainEval(const Position& pos) {
    int t[2][TERM_COUNT] = {}, phase = gamePhase(pos), e = 0;
    const Attacks att(pos);
    for (int c : {WHITE, BLACK}) sideTerms(pos, att, c, phase, t[c]);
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

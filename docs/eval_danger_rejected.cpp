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
            TEMPO, ROOK_FILE, OUTPOST, THREAT, PAWN_SHAPE_TERM, KING_DANGER_TERM, TERM_COUNT };
const char* TERM_NAMES[TERM_COUNT] = {"material", "piece-square", "bishop pair", "mobility", "passed pawns", "king attack",
                                      "king shelter", "tempo", "rook files", "outposts", "threats",
                                      "pawn shape", "king danger"};

// --- Веса -------------------------------------------------------------------

//                       пешка конь слон ладья ферзь король
const int PIECE_VALUE[6] = {73, 307, 325, 508, 1026, 0};
const int BISHOP_PAIR_BONUS = 35;

// Подвижность: w * (sqrt(n) - sqrt(n0)), n - число доступных полей без тех,
// что бьют пешки соперника; n0 - «нормальная» подвижность, где вклад равен 0.
//                                пешка конь слон ладья ферзь король
const double MOBILITY_WEIGHT[6] = {0, 16.0, 20.6, 27.9, 17.0, 0};
const double MOBILITY_NORMAL[6] = {0,   4,   6,   6,    12,   0};

// Проходная пешка: A(горизонталь, фаза) + B(группа вертикалей).
// Горизонталь считается от своей стороны: 0 = первая, 6 = седьмая (шаг до превращения).
const int PASSED_MIDGAME[8] = {0, -29, -43, -31, -27, 2, 12, 0};
const int PASSED_ENDGAME[8] = {0, 38, 42, 70, 98, 131, 139, 0};
//                          a,h b,g c,f d,e
const int PASSED_FILE[4] = {19, 18, 4, -5};

// Безопасность короля; всё умножается на фазу/24: в эндшпиле король сам активен.
// Давление U = сумма ATTACK_UNIT[фигура] * (число атакованных полей зоны короля),
// зона = поле короля и соседние. Одна фигура без поддержки не считается.
// Бонус атакующему: a*U + b*U*U/16.
const int ATTACK_UNIT[6] = {0, 2, 2, 3, 5, 0};
const double KING_ATTACK_WEIGHT[2] = {3.72, 2.48};  // a, b
// Укрытие по трём вертикалям у короля: своя пешка прямо перед ним, через одно поле;
// вертикаль без своих пешек (но с чужой); вертикаль совсем без пешек.
const int KING_SHELTER_WEIGHT[4] = {7, -4, -15, -45};

// Опасность для чужого короля, тоже умножается на фазу/24. Безопасные шахи: число полей, откуда
// конь, слон, ладья, ферзь дают шах и где их не бьют; слабые поля рядом с королём: под нашим
// боем, а защищает только сам король; наши пешки на трёх вертикалях у короля в 2, 3, 4 рядах от
// него; прорыв: пешка рядом с королём, которую наша пешка бьёт сейчас или после хода на одно
// поле; чужие кони и слоны не дальше двух полей от своего короля (защитники).
const int KING_DANGER[10] = {39, 20, 66, 26, 11, 27, 4, 5, 4, -3};

// Пешечная структура, пары {дебют, эндшпиль}: изолированная (нет своих пешек на соседних вертикалях);
// лишняя пешка на вертикали; отсталая (соседние пешки уже впереди, а поле перед ней бьёт чужая пешка);
// защищённая своей пешкой; стоящая рядом с пешкой на той же горизонтали.
const int PAWN_SHAPE[10] = {0, -11, -2, -1, -6, -7, 3, 6, 2, 5};

// Право хода: дебют, эндшпиль.
const int TEMPO_BONUS[2] = {30, 7};
// Ладья на вертикали без пешек (дебют, эндшпиль) и только с чужими пешками (то же).
const int ROOK_FILE_BONUS[4] = {38, -5, -1, 25};
// Форпост: конь или слон на 4-6 горизонтали под защитой своей пешки, где его не прогнать пешкой.
const int OUTPOST_BONUS[2] = {29, 14};
// Угрозы, за каждую фигуру: пешка бьёт лёгкую, ладью, ферзя; лёгкая бьёт ладью, ферзя;
// ладья бьёт ферзя; фигура под боем без защиты; пешка под боем без защиты.
const int THREAT_BONUS[8] = {57, 34, 37, 40, 57, 45, 26, 26};
// Проходная, умножается на (горизонталь - 1): расстояние от поля перед ней до своего и чужого
// короля (не больше 5, в эндшпиле); защищена пешкой; путь свободен и не под боем (в эндшпиле).
const double PASSED_SUPPORT[4] = {-6.1, 6.9, 6.1, 18.2};

// Фаза игры: 24 = все фигуры на доске (дебют), 0 = только пешки (эндшпиль).
const int PHASE_WEIGHT[6] = {0, 1, 1, 2, 4, 0};
const int PHASE_MAX = 24;

// Таблицы «фигура-поле». Исходные - Simplified Evaluation Function (Т. Михневский);
// tools/tune.py уточняет их по партиям.
// Записаны как доска глазами белых: первая строка - 8-я горизонталь.
const int PST[5][64] = {
    {// пешка
        0,   0,   0,   0,   0,   0,   0,   0,
       45,  60,  50,  60,  65,  48,  50,  47,
       27,  17,  16,  32,  26,  21,  23,  12,
        8,   4,  11,  13,  16,   3,   7,  -4,
      -13,  -2,   7,  18,   7,  -3,  -6, -19,
       -2,  -2,   9,  -3,   2,   0,  19,  -4,
      -10,   9,   4,  -6,  -7,   3,  19, -15,
        0,   0,   0,   0,   0,   0,   0,   0},
    {// конь
      -70, -43, -31, -33, -31, -31, -40, -63,
      -38, -18,  11,   4,   2,   9, -15, -35,
      -29,   8,   8,  14,  18,  12,  -1, -33,
      -32,  11,  11,  22,  24,  21,   9, -11,
      -27,  -6,  10,  15,  16,  24,   2, -22,
      -39,   5,  -4,  10,   4,  -4,   8, -23,
      -44, -28,  -1,  -1,   0,   5, -23, -47,
      -52, -21, -28, -36, -29, -38, -20, -46},
    {// слон
      -31, -12,  -7, -10, -13, -16, -12, -12,
      -17,   0,   1,  -5,   4,  -4,   1, -11,
      -15,   0,   4,  13,   5,  16,   6,  -8,
       -2,   1,   7,  18,   7,   9,   6, -14,
      -16,   0,  15,   3,  12,  10,  -5, -12,
       -7,  18,   3,   8,   7,   7,   8,  -5,
       -8,   7,   0,   3,   3,   4,   8,  -9,
      -19,  -6,  -4, -20,  -5, -13, -14, -23},
    {// ладья
        2,  13,   7,   5,   5,   5,   6,  10,
       21,  12,  13,  22,  23,  10,   2,  20,
       11,   8,   6,  13,  11,   5,   3,  15,
        5,   7,  12,  16,   5,  10,   1,   3,
      -23,   7,   0,   4,   4,   8,   2,  -6,
      -17,  -8,  -6,   3, -12,  -1,  -3, -19,
      -30, -20,  -7, -13, -10, -15,  -7, -35,
      -24, -13,  -5,   5,   1,  -4, -10, -16},
    {// ферзь
      -31,  -9,  -9,   1,  -3,  -7, -10, -28,
      -19, -10,   1,   8,   2,  15,   4, -12,
      -25,  -2,   5,   8,   9,  18,   9,   3,
      -15,  -4,  -1,   7,  11,  10,  -1,  16,
      -17, -14,   0,   2,  18,   4,  13,  -6,
       -7, -10,  -9,   8,   9,   5,   3, -17,
      -14, -17,   4,   2,   4,   1,   3, -10,
      -24, -19,   5,   9, -10, -14, -15, -21}};

// Король: в дебюте прячется, в эндшпиле идёт в центр.
const int KING_MIDGAME[64] = {
      -30, -40, -40, -50, -49, -39, -40, -30,
      -30, -39, -39, -49, -49, -39, -39, -30,
      -29, -39, -38, -50, -49, -39, -38, -29,
      -31, -39, -41, -54, -54, -40, -40, -30,
      -22, -30, -33, -46, -50, -35, -30, -23,
      -12, -16, -23, -29, -26, -34, -19, -19,
       22,  26,   2, -18, -11,   3,  21,  24,
       12,  43,  13,   2,  19,   7,  77,  20};
const int KING_ENDGAME[64] = {
      -49, -38, -28, -18, -16, -28, -38, -51,
      -28, -11,  -6,   3,   3,  -6, -15, -29,
      -26,  -1,  30,  23,  31,  30,   8, -22,
      -29,  -2,  24,  22,  14,  28,   3, -23,
      -31,  -3,  18,  11,  18,  24,  -3, -28,
      -29,  -8,  20,  18,  20,  11, -11, -35,
      -26, -25,   3,   9,   2,   1, -20, -40,
      -53, -24, -18, -26, -18, -42, -52, -56};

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

struct DangerMasks {
    Bitboard near[64] = {};         // не дальше двух полей от короля
    Bitboard storm[2][3][64] = {};  // [кто атакует][расстояние - 2][поле чужого короля]
    DangerMasks() {
        for (int k = 0; k < 64; k++)
            for (int s = 0; s < 64; s++) {
                if (distance(k, s) <= 2) near[k] |= bit(s);
                if (std::abs(k % 8 - s % 8) > 1) continue;
                const int d = k / 8 - s / 8;  // белая пешка ниже короля на d рядов
                if (d >= 2 && d <= 4) storm[WHITE][d - 2][k] |= bit(s);
                if (-d >= 2 && -d <= 4) storm[BLACK][-d - 2][k] |= bit(s);
            }
    }
};
const DangerMasks DANGER;

// Сдвиг всех пешек на соседнюю вертикаль: влево (к a) и вправо (к h).
Bitboard west(Bitboard b) { return (b >> 1) & ~0x8080808080808080ULL; }
Bitboard east(Bitboard b) { return (b << 1) & ~0x0101010101010101ULL; }
// Все поля вперёд (для стороны c) и поля самих пешек.
Bitboard fillForward(Bitboard b, int c) {
    if (c == WHITE) { b |= b << 8; b |= b << 16; return b | b << 32; }
    b |= b >> 8; b |= b >> 16; return b | b >> 32;
}

// Опасность, которую сторона c создаёт чужому королю (до умножения на фазу).
int kingDanger(const Position& pos, const Attacks& att, int c) {
    const int foe = c ^ 1, k = pos.kingSq(foe);
    const Bitboard occupied = pos.all(), own = pos.pieces[c][PAWN], ring = attacksFrom(KING, k, 0);
    const Bitboard lines = attacksFrom(ROOK, k, occupied), diagonals = attacksFrom(BISHOP, k, occupied);
    const Bitboard safe = ~pos.occ[c] & ~att.all[foe];
    const Bitboard guarded = att.by[foe][PAWN] | att.by[foe][KNIGHT] | att.by[foe][BISHOP] |
                             att.by[foe][ROOK] | att.by[foe][QUEEN];
    const Bitboard reach = own | ((c == WHITE ? own << 8 : own >> 8) & ~occupied);
    const Bitboard hits = c == WHITE ? (west(reach) | east(reach)) << 8 : (west(reach) | east(reach)) >> 8;
    const int* w = KING_DANGER;
    return w[0] * popcount(att.by[c][KNIGHT] & attacksFrom(KNIGHT, k, 0) & safe) +
           w[1] * popcount(att.by[c][BISHOP] & diagonals & safe) +
           w[2] * popcount(att.by[c][ROOK] & lines & safe) +
           w[3] * popcount(att.by[c][QUEEN] & (lines | diagonals) & safe) +
           w[4] * popcount(ring & att.all[c] & ~guarded) +
           w[5] * popcount(own & DANGER.storm[c][0][k]) + w[6] * popcount(own & DANGER.storm[c][1][k]) +
           w[7] * popcount(own & DANGER.storm[c][2][k]) +
           w[8] * popcount(hits & ring & pos.pieces[foe][PAWN]) +
           w[9] * popcount(DANGER.near[k] & (pos.pieces[foe][KNIGHT] | pos.pieces[foe][BISHOP]));
}

int pawnShape(const Position& pos, const Attacks& att, int c, int phase) {
    const Bitboard own = pos.pieces[c][PAWN], sides = west(own) | east(own);
    const Bitboard files = fillForward(own, c) | fillForward(own, c ^ 1);
    const Bitboard isolated = own & ~(west(files) | east(files));
    const Bitboard ahead = c == WHITE ? fillForward(own, c) << 8 : fillForward(own, c) >> 8;
    // Поля, рядом с которыми или сзади на соседней вертикали есть своя пешка.
    const Bitboard helped = fillForward(sides, c), stop = c == WHITE ? own << 8 : own >> 8;
    const Bitboard stuck = stop & att.by[c ^ 1][PAWN];
    const Bitboard backward = own & ~isolated & ~helped & (c == WHITE ? stuck >> 8 : stuck << 8);
    const int n[5] = {popcount(isolated), popcount(own & ahead), popcount(backward),
                      popcount(own & att.by[c][PAWN]), popcount(own & sides)};
    int mg = 0, eg = 0;
    for (int i = 0; i < 5; i++) { mg += PAWN_SHAPE[2 * i] * n[i]; eg += PAWN_SHAPE[2 * i + 1] * n[i]; }
    return (mg * phase + eg * (PHASE_MAX - phase)) / PHASE_MAX;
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
    terms[KING_DANGER_TERM] += kingDanger(pos, att, c) * phase / PHASE_MAX;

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
    terms[PAWN_SHAPE_TERM] += pawnShape(pos, att, c, phase);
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

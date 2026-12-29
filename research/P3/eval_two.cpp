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
            TEMPO, ROOK_FILE, OUTPOST, THREAT, PAWN_SHAPE_TERM, TERM_COUNT };
const char* TERM_NAMES[TERM_COUNT] = {"material", "piece-square", "bishop pair", "mobility", "passed pawns", "king attack",
                                      "king shelter", "tempo", "rook files", "outposts", "threats",
                                      "pawn shape"};

// --- Веса -------------------------------------------------------------------

//                       пешка конь слон ладья ферзь король
const int PIECE_VALUE[6] = {73, 311, 330, 515, 1000, 0};
const int BISHOP_PAIR_BONUS = 42;

// Подвижность: w * (sqrt(n) - sqrt(n0)), n - число доступных полей без тех,
// что бьют пешки соперника; n0 - «нормальная» подвижность, где вклад равен 0.
//                                пешка конь слон ладья ферзь король
[[maybe_unused]] const double MOBILITY_WEIGHT[6] = {0, 0.0, 0.0, 0.0, 0.0, 0};
[[maybe_unused]] const double MOBILITY_NORMAL[6] = {0,   4,   6,   6,    12,   0};

// Проходная пешка: A(горизонталь, фаза) + B(группа вертикалей).
// Горизонталь считается от своей стороны: 0 = первая, 6 = седьмая (шаг до превращения).
const int PASSED_MIDGAME[8] = {0, -47, -60, -58, -39, -12, 19, 0};
const int PASSED_ENDGAME[8] = {0, 25, 13, 38, 69, 88, 101, 0};
//                          a,h b,g c,f d,e
const int PASSED_FILE[4] = {37, 40, 33, 28};

// Безопасность короля; всё умножается на фазу/24: в эндшпиле король сам активен.
// Давление U = сумма ATTACK_UNIT[фигура] * (число атакованных полей зоны короля),
// зона = поле короля и соседние. Одна фигура без поддержки не считается.
// Бонус атакующему: a*U + b*U*U/16.
const int ATTACK_UNIT[6] = {0, 2, 2, 3, 5, 0};
const double KING_ATTACK_WEIGHT[2] = {3.89, 2.87};  // a, b
// Укрытие по трём вертикалям у короля: своя пешка прямо перед ним, через одно поле;
// вертикаль без своих пешек (но с чужой); вертикаль совсем без пешек.
const int KING_SHELTER_WEIGHT[4] = {5, -6, -20, -47};

// Пешечная структура, пары {дебют, эндшпиль}: изолированная (нет своих пешек на соседних вертикалях);
// лишняя пешка на вертикали; отсталая (соседние пешки уже впереди, а поле перед ней бьёт чужая пешка);
// защищённая своей пешкой; стоящая рядом с пешкой на той же горизонтали.
const int PAWN_SHAPE[10] = {-2, -13, -2, 2, -6, -8, 8, 10, 3, 6};

// Право хода: дебют, эндшпиль.
const int TEMPO_BONUS[2] = {30, 7};
// Ладья на вертикали без пешек (дебют, эндшпиль) и только с чужими пешками (то же).
const int ROOK_FILE_BONUS[4] = {42, -4, 8, 26};
// Форпост: конь или слон на 4-6 горизонтали под защитой своей пешки, где его не прогнать пешкой.
const int OUTPOST_BONUS[2] = {30, 17};
// Угрозы, за каждую фигуру: пешка бьёт лёгкую, ладью, ферзя; лёгкая бьёт ладью, ферзя;
// ладья бьёт ферзя; фигура под боем без защиты; пешка под боем без защиты.
const int THREAT_BONUS[8] = {60, 49, 53, 45, 60, 55, 25, 24};
// Проходная, умножается на (горизонталь - 1): расстояние от поля перед ней до своего и чужого
// короля (не больше 5, в эндшпиле); защищена пешкой; путь свободен и не под боем (в эндшпиле).
const double PASSED_SUPPORT[4] = {-6.7, 9.5, 2.8, 19.0};

// Фаза игры: 24 = все фигуры на доске (дебют), 0 = только пешки (эндшпиль).
const int PHASE_WEIGHT[6] = {0, 1, 1, 2, 4, 0};
const int PHASE_MAX = 24;

// Таблицы «фигура-поле». Исходные - Simplified Evaluation Function (Т. Михневский);
// tools/tune.py уточняет их по партиям.
// Записаны как доска глазами белых: первая строка - 8-я горизонталь.
const int PST[5][64] = {
    {// пешка
        0,   0,   0,   0,   0,   0,   0,   0,
       29,  60,  55,  76,  90,  40,  47,  33,
       32,  21,  20,  48,  42,  36,  38,  19,
        9,   7,  11,   8,  15,  11,   5,   0,
       -4,  -7,   5,  11,   5,  -5, -12, -14,
       -2, -12,   0, -10,  -5,  -5,   7,  -9,
       -9,  -1,   0, -10, -11,   3,  10, -15,
        0,   0,   0,   0,   0,   0,   0,   0},
    {// конь
     -108, -68, -47, -35, -24, -44, -46,-112,
      -30, -15,  10,  19,   7,  21,  -4, -29,
      -26,   6,   9,  16,  14,  12,  -1, -34,
      -25,   7,  12,  22,  26,  29,  11,  29,
      -24, -17,  18,  20,  23,  24,   4,  -8,
      -35,   5,  -3,  12,  10,   1,  16, -14,
      -48, -57,  -2,   1,   4,  12, -21, -42,
      -75, -27, -34, -40, -19, -43, -24, -28},
    {// слон
      -72, -21,   5, -10, -24, -29, -20, -10,
      -25,  -4,   2, -13,   8, -19,   3, -20,
      -11,   3,   8,   6,   9,  30,  -3,   3,
       -5,   9,  12,  17,   8,  17,   9, -12,
      -19,   0,  19,   7,  15,  12,   3,  -8,
        4,  27,   3,   9,   6,   7,   8,   0,
        4,   8,   5,   6,   5,  10,  11, -29,
      -14,   8, -10, -41,   4, -17, -18, -16},
    {// ладья
        8,  30,  17,  13,  13,  18,  16,  25,
       23,  13,  12,  19,  17,  11,   1,  29,
       19,  12,  14,  26,  18,  12,  18,  28,
       12,   5,  15,  22,  11,  18,  -2,   7,
      -31,   0,  -2,   6,   2,  14,   4,  -7,
      -21, -24, -13,  -3, -23,  -2,   0, -17,
      -37, -36, -14, -23, -27, -23, -16, -50,
      -29, -20, -17,  -6,  -9,  -9, -15, -21},
    {// ферзь
      -57,  -3,  -7,  35,  33,  19,   1, -43,
      -34, -27,  12,  34,  27,  41,  17, -14,
      -42,  -6,   9,  23,  26,  55,  26,  24,
      -28,  -9,  -4,  13,  18,  15,   8,  19,
      -26, -26,  -7,   7,  15,   2,  22, -14,
      -10, -17, -18,  -1,   5,   0,   0, -32,
      -26, -38,   0, -11,  -5,  -5,   2, -10,
      -24, -37,  -1,  -6, -24, -35, -34, -23}};

// Король: в дебюте прячется, в эндшпиле идёт в центр.
const int KING_MIDGAME[64] = {
      -20, -26, -28, -44, -40, -30, -26, -23,
      -26, -34, -39, -44, -46, -33, -35, -25,
      -25, -35, -43, -50, -65, -53, -32, -31,
      -46, -37, -55, -76, -63, -54, -51, -45,
      -47, -40, -48, -64, -92, -54, -32, -41,
      -26,   9, -23, -31, -28, -39,   1, -46,
       42,  45,  28, -14,  -4,  18,  33,  41,
      -38,  67,  34,   3,  27,  16,  88,  38};
const int KING_ENDGAME[64] = {
        6,  51,  21,   6,  29,  15,  33, -12,
       11,  45,  18,  26,   5,  11,  11,  10,
        7,   5, -30, -20, -33, -36,  18,  -9,
      -16,   4,  -8, -12, -15, -13,   7, -11,
      -33,  -4,  -3, -14,  -1,   5, -12, -21,
      -24, -21,  -4, -11,  -4,  -3, -23, -37,
      -18, -29, -18,  -8, -16, -13, -27, -57,
      -35, -37, -28, -40, -35, -56, -65, -75};

// --- Признаки ---------------------------------------------------------------

int gamePhase(const Position& pos) {
    int phase = 0;
    for (int pt = KNIGHT; pt <= QUEEN; pt++)
        phase += PHASE_WEIGHT[pt] * popcount(pos.pieces[WHITE][pt] | pos.pieces[BLACK][pt]);
    return phase < PHASE_MAX ? phase : PHASE_MAX;
}

// Корни считаем один раз при запуске: в поиске нужен только готовый результат.
// P3: готовые значения для дебюта [0] и эндшпиля [1].
struct MobilityTable {
    int value[2][6][28] = {{{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
        {-46,-23,-13,-6,0,5,10,15,19,23,27,30,34,37,40,43,46,49,52,54,57,59,62,64,67,69,71,74},
        {-51,-30,-22,-15,-9,-4,0,4,8,12,15,18,21,24,27,30,33,35,38,40,43,45,47,49,51,54,56,58},
        {-53,-31,-22,-16,-10,-5,0,4,8,12,15,19,22,25,28,31,34,36,39,41,44,46,49,51,53,55,58,60},
        {-57,-40,-33,-28,-24,-20,-17,-13,-10,-8,-5,-2,0,2,5,7,9,11,13,15,16,18,20,22,23,25,27,28},
        {0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0}},
        {{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
        {0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
        {-24,-14,-10,-7,-4,-2,0,2,4,5,7,9,10,12,13,14,15,17,18,19,20,21,22,23,24,25,26,27},
        {-73,-43,-31,-21,-13,-6,0,6,11,16,21,26,30,34,38,42,46,50,53,57,60,63,66,69,73,76,78,81},
        {0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
        {0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0}}};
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

// Сдвиг всех пешек на соседнюю вертикаль: влево (к a) и вправо (к h).
Bitboard west(Bitboard b) { return (b >> 1) & ~0x8080808080808080ULL; }
Bitboard east(Bitboard b) { return (b << 1) & ~0x0101010101010101ULL; }
// Все поля вперёд (для стороны c) и поля самих пешек.
Bitboard fillForward(Bitboard b, int c) {
    if (c == WHITE) { b |= b << 8; b |= b << 16; return b | b << 32; }
    b |= b >> 8; b |= b >> 16; return b | b >> 32;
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
    int attackers = 0, units = 0, mobMg = 0, mobEg = 0;

    for (int pt = PAWN; pt <= QUEEN; pt++)
        for (Bitboard b = pos.pieces[c][pt]; b;) {
            int sq = popLsb(b);
            terms[MATERIAL] += PIECE_VALUE[pt];
            terms[PIECE_SQUARE] += PST[pt][index(sq)];
            if (pt == PAWN) continue;
            Bitboard attacks = attacksFrom(pt, sq, occupied);
            const int moves = popcount(attacks & available);
            mobMg += MOBILITY_TABLE.value[0][pt][moves];
            mobEg += MOBILITY_TABLE.value[1][pt][moves];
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
    terms[MOBILITY] += (mobMg * phase + mobEg * (PHASE_MAX - phase)) / PHASE_MAX;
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

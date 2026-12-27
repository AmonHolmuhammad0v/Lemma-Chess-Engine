#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Подбор весов src/eval.cpp по партиям: логистическая регрессия с ridge, метод Ньютона.

  ./tools/tune.py data/selfplay.csv                 # только показать результат
  ./tools/tune.py data/selfplay.csv --set all --write   # записать веса в eval.cpp

--set basic: материал, пара слонов, подвижность (10 весов)
--set passed: только проходные пешки (16 весов)
--set king:   только безопасность короля (6 весов)
--set pawns:  только изолированные и сдвоенные пешки (4 веса)
--set threats: темп, линии ладей, форпосты, угрозы, поддержка проходных (20 весов)
--set shape:  пешечная структура (10 весов)
--set danger: опасность для короля и 6 прежних весов короля (16 весов); только с docs/eval_danger_rejected.cpp
--set all:   всё вместе с таблицами «фигура-поле» (524 веса; меньше, если в eval.cpp нет
             более поздних признаков)
Нужны пакеты: pip install numpy chess. Вывод формул - docs/lemma-math.pdf.
"""
import argparse
import csv
import math
import re
from multiprocessing import Pool
from pathlib import Path

import chess
import numpy as np

EVAL = Path(__file__).resolve().parent.parent / "src" / "eval.cpp"
PHASE = {2: 1, 3: 1, 4: 2, 5: 4}  # типы фигур python-chess: конь = 2 ... ферзь = 5
N_BASIC = 10                       # 5 материал + 1 пара слонов + 4 подвижность
N_PST = N_BASIC + 7 * 64           # + PST[5] + король (дебют) + король (эндшпиль)
N_PASSED = N_PST + 16              # + проходные: 6 дебют + 6 эндшпиль + 4 вертикали
N_KING = N_PASSED + 6              # + король: атака U, U^2/16; 4 веса укрытия
N_PAWNS = N_KING + 4               # + изолированные (дебют, эндшпиль), сдвоенные (то же)
N_ALL = N_PAWNS + 40               # + массивы NEW
N_SHAPE = N_ALL - 20               # пешечная структура
N_DANGER = N_ALL - 10              # опасность для короля
NEW = [("TEMPO_BONUS", 2), ("ROOK_FILE_BONUS", 4), ("OUTPOST_BONUS", 2), ("THREAT_BONUS", 8),
       ("PASSED_SUPPORT", 4), ("PAWN_SHAPE", 10), ("KING_DANGER", 10)]
UNIT = {2: 2, 3: 2, 4: 3, 5: 5}    # ATTACK_UNIT из eval.cpp
# Характерный разброс веса (сотые пешки): насколько далеко он может уйти от начального.
SCALE = np.array([100.0] * 5 + [30] + [10] * 4 + [20] * (7 * 64) + [40] * 16 + [3, 3, 15, 15, 15, 15] + [15] * 4
                 + [30] * 16 + [15] * 4 + [15] * 10 + [30] * 5 + [20] * 5)


# --- eval.cpp: чтение и запись весов ------------------------------------------

def array_span(src, name):
    m = re.search(r"\b" + name + r"(?:\[\d+\])+ = \{(.*?)\};", src, re.S)
    if not m:
        raise SystemExit(f"не найден массив {name} в {EVAL}")
    return m.span(1)


def numbers(src, name):
    a, b = array_span(src, name)
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", re.sub(r"//.*", "", src[a:b]))]


def read_weights():
    src = EVAL.read_text()
    pair = float(re.search(r"BISHOP_PAIR_BONUS = (-?\d+);", src)[1])
    w = (numbers(src, "PIECE_VALUE")[:5] + [pair] + numbers(src, "MOBILITY_WEIGHT")[1:5]
         + numbers(src, "PST") + numbers(src, "KING_MIDGAME") + numbers(src, "KING_ENDGAME"))
    if "PASSED_FILE" in src:
        w += (numbers(src, "PASSED_MIDGAME")[1:7] + numbers(src, "PASSED_ENDGAME")[1:7]
              + numbers(src, "PASSED_FILE"))
    else:
        w += [0.0] * 16  # старая версия eval.cpp без проходных
    if "KING_SHELTER_WEIGHT" in src:
        w += numbers(src, "KING_ATTACK_WEIGHT") + numbers(src, "KING_SHELTER_WEIGHT")
    else:
        w += [0.0] * 6
    if "ISOLATED_PAWN" in src:
        w += numbers(src, "ISOLATED_PAWN") + numbers(src, "DOUBLED_PAWN")
    else:
        w += [0.0] * 4
    for name, n in NEW:
        w += numbers(src, name) if name in src else [0.0] * n
    assert len(w) == N_ALL, len(w)
    return np.array(w), numbers(src, "MOBILITY_NORMAL")


def write_weights(w):
    src = EVAL.read_text()

    def put(name, body):
        nonlocal src
        a, b = array_span(src, name)
        src = src[:a] + body + src[b:]

    def grid(v):
        return ",\n".join("     " + ",".join(f"{round(x):4d}" for x in v[r:r + 8])
                          for r in range(0, 64, 8))

    put("PIECE_VALUE", ", ".join(str(round(x)) for x in w[:5]) + ", 0")
    src = re.sub(r"(BISHOP_PAIR_BONUS = )-?\d+;", rf"\g<1>{round(w[5])};", src)
    put("MOBILITY_WEIGHT", "0, " + ", ".join(f"{x:.1f}" for x in w[6:10]) + ", 0")
    t = w[N_BASIC:N_PST].reshape(7, 64)
    names = ["пешка", "конь", "слон", "ладья", "ферзь"]
    put("PST", ",".join(f"\n    {{// {n}\n{grid(v)}}}" for n, v in zip(names, t)))
    put("KING_MIDGAME", "\n" + grid(t[5]))
    put("KING_ENDGAME", "\n" + grid(t[6]))
    if "PASSED_FILE" in src:
        row = lambda v: ", ".join(str(round(x)) for x in v)
        put("PASSED_MIDGAME", "0, " + row(w[N_PST:N_PST + 6]) + ", 0")
        put("PASSED_ENDGAME", "0, " + row(w[N_PST + 6:N_PST + 12]) + ", 0")
        put("PASSED_FILE", row(w[N_PST + 12:N_PASSED]))
    if "KING_SHELTER_WEIGHT" in src:
        put("KING_ATTACK_WEIGHT", ", ".join(f"{x:.2f}" for x in w[N_PASSED:N_PASSED + 2]))
        put("KING_SHELTER_WEIGHT", ", ".join(str(round(x)) for x in w[N_PASSED + 2:N_KING]))
    if "ISOLATED_PAWN" in src:
        put("ISOLATED_PAWN", ", ".join(str(round(x)) for x in w[N_KING:N_KING + 2]))
        put("DOUBLED_PAWN", ", ".join(str(round(x)) for x in w[N_KING + 2:N_PAWNS]))
    i = N_PAWNS
    for name, n in NEW:
        if name in src:
            put(name, ", ".join(f"{x:.1f}" if name == "PASSED_SUPPORT" else str(round(x)) for x in w[i:i + n]))
        i += n
    EVAL.write_text(src)


# --- Признаки: x_i = (у белых) - (у чёрных) ------------------------------------

def features(args):
    fen, normal = args
    b = chess.Board(fen)
    x = np.zeros(N_ALL, dtype=np.float32)
    phase = min(24, sum(k * chess.popcount(b.pieces_mask(t, True) | b.pieces_mask(t, False))
                        for t, k in PHASE.items()))
    mg, eg = phase / 24, 1 - phase / 24
    x[N_PAWNS] = mg if b.turn else -mg
    x[N_PAWNS + 1] = eg if b.turn else -eg
    hit = {c: [0] * 7 for c in (True, False)}  # поля под боем по типам фигур, [0] - все
    for c in hit:
        for t in range(1, 7):
            for s in b.pieces(t, c):
                hit[c][t] |= b.attacks_mask(s)
            hit[c][0] |= hit[c][t]
    for color, sign in ((chess.WHITE, 1), (chess.BLACK, -1)):
        flip = 56 if color else 0
        guard = 0
        for s in b.pieces(chess.PAWN, not color):
            guard |= chess.BB_PAWN_ATTACKS[not color][s]
        free = ~b.occupied_co[color] & ~guard
        ek = b.king(not color)
        zone = chess.BB_KING_ATTACKS[ek] | chess.BB_SQUARES[ek]
        attackers = units = 0
        for t in range(1, 6):
            for s in b.pieces(t, color):
                x[t - 1] += sign
                x[N_BASIC + (t - 1) * 64 + (s ^ flip)] += sign
                if t > 1:
                    att = b.attacks_mask(s)
                    n = chess.popcount(att & free)
                    if att & zone:
                        attackers += 1
                        units += UNIT[t] * chess.popcount(att & zone)
                    x[4 + t] += sign * (math.sqrt(n) - math.sqrt(normal[t - 1]))
        if len(b.pieces(chess.BISHOP, color)) >= 2:
            x[5] += sign
        own, enemy = b.pieces_mask(chess.PAWN, color), b.pieces_mask(chess.PAWN, not color)
        count = [chess.popcount(own & m) for m in chess.BB_FILES]
        isolated = sum(n for f, n in enumerate(count)
                       if not (f > 0 and count[f - 1]) and not (f < 7 and count[f + 1]))
        doubled = sum(max(0, n - 1) for n in count)
        for i, n in ((0, isolated), (2, doubled)):
            x[N_KING + i] += sign * n * phase / 24
            x[N_KING + i + 1] += sign * n * (24 - phase) / 24
        ranks = lambda s: s >> 3 if color else 7 - (s >> 3)
        mine = list(b.pieces(chess.PAWN, color))
        beside = {s: [q for q in mine if abs((q & 7) - (s & 7)) == 1] for s in mine}
        shape = [isolated, doubled,
                 sum(bool(beside[s]) and all(ranks(q) > ranks(s) for q in beside[s])
                     and guard >> (s + (8 if color else -8)) & 1 for s in mine),
                 sum(hit[color][1] >> s & 1 for s in mine),
                 sum(any(ranks(q) == ranks(s) for q in beside[s]) for s in mine)]
        for i, n in enumerate(shape):
            x[N_SHAPE + 2 * i] += sign * n * mg
            x[N_SHAPE + 2 * i + 1] += sign * n * eg
        ring, occ, enemy_all = chess.BB_KING_ATTACKS[ek], b.occupied, hit[not color][0]
        dirs = [chess.BB_KNIGHT_ATTACKS[ek], 0, 0, 0]
        dirs[1] = chess.BB_DIAG_ATTACKS[ek][chess.BB_DIAG_MASKS[ek] & occ]
        dirs[2] = (chess.BB_RANK_ATTACKS[ek][chess.BB_RANK_MASKS[ek] & occ]
                   | chess.BB_FILE_ATTACKS[ek][chess.BB_FILE_MASKS[ek] & occ])
        dirs[3] = dirs[1] | dirs[2]
        guarded = 0
        for t in range(1, 6):
            guarded |= hit[not color][t]
        danger = [sum(1 for s in chess.scan_forward(hit[color][t] & d & ~b.occupied_co[color])
                      if not enemy_all >> s & 1) for t, d in zip((2, 3, 4, 5), dirs)]
        danger.append(chess.popcount(ring & hit[color][0] & ~guarded))
        gap = [((ek >> 3) - (s >> 3)) * sign for s in mine if abs((s & 7) - (ek & 7)) <= 1]
        danger += [gap.count(2), gap.count(3), gap.count(4)]
        hits = 0
        for s in mine:
            hits |= chess.BB_PAWN_ATTACKS[color][s]
            step = s + (8 if color else -8)
            if not occ >> step & 1:
                hits |= chess.BB_PAWN_ATTACKS[color][step]
        danger.append(chess.popcount(hits & ring & enemy))
        danger.append(sum(chess.square_distance(s, ek) <= 2 for t in (2, 3) for s in b.pieces(t, not color)))
        for i, n in enumerate(danger):
            x[N_DANGER + i] += sign * n * mg
        for s in b.pieces(chess.ROOK, color):
            file = chess.BB_FILES[s & 7]
            if not own & file:
                i = N_PAWNS + (4 if enemy & file else 2)
                x[i] += sign * mg
                x[i + 1] += sign * eg
        for t in (2, 3):
            for s in b.pieces(t, color):
                f, rank = s & 7, s >> 3
                if 3 <= (rank if color else 7 - rank) <= 5 and hit[color][1] >> s & 1 and not any(
                        abs((q & 7) - f) == 1 and ((q >> 3) > rank if color else (q >> 3) < rank)
                        for q in b.pieces(chess.PAWN, not color)):
                    x[N_PAWNS + 4 + t] += sign
        foe = [b.pieces_mask(t, not color) if t else 0 for t in range(7)]
        minor, by = foe[2] | foe[3], hit[color]
        loose = by[0] & ~hit[not color][0]
        for i, m in enumerate((by[1] & minor, by[1] & foe[4], by[1] & foe[5], (by[2] | by[3]) & foe[4],
                               (by[2] | by[3]) & foe[5], by[4] & foe[5],
                               loose & (minor | foe[4] | foe[5]), loose & foe[1])):
            x[N_PAWNS + 8 + i] += sign * chess.popcount(m)
        for s in b.pieces(chess.PAWN, color):
            f, rank = s & 7, s >> 3
            ahead = sum(chess.BB_RANKS[q] for q in (range(rank + 1, 8) if color else range(rank)))
            near = sum(chess.BB_FILES[q] for q in range(max(0, f - 1), min(7, f + 1) + 1))
            if enemy & ahead & near or own & ahead & chess.BB_FILES[f]:
                continue
            q = (rank if color else 7 - rank) - 1
            x[N_PST + q] += sign * phase / 24
            x[N_PST + 6 + q] += sign * (24 - phase) / 24
            x[N_PST + 12 + min(f, 7 - f)] += sign
            stop, i = s + (8 if color else -8), N_PAWNS + 16
            x[i] += sign * eg * q * min(5, chess.square_distance(b.king(color), stop))
            x[i + 1] += sign * eg * q * min(5, chess.square_distance(ek, stop))
            x[i + 2] += sign * q * (hit[color][1] >> s & 1)
            x[i + 3] += sign * eg * q * (not (b.occupied | hit[not color][0]) & ahead & chess.BB_FILES[f])
        if attackers >= 2:
            x[N_PASSED] += sign * units * phase / 24
            x[N_PASSED + 1] += sign * units ** 2 / 16 * phase / 24
        k = b.king(color)
        for f in range(max(0, (k & 7) - 1), min(7, (k & 7) + 1) + 1):
            mine = own & chess.BB_FILES[f]
            for i in (1, 2):
                q = (k >> 3) + (i if color else -i)
                if 0 <= q < 8 and mine & chess.BB_RANKS[q]:
                    x[N_PASSED + 1 + i] += sign * phase / 24
            if not mine:
                x[N_PASSED + (4 if enemy & chess.BB_FILES[f] else 5)] += sign * phase / 24
        k ^= flip
        x[N_BASIC + 5 * 64 + k] += sign * phase / 24
        x[N_BASIC + 6 * 64 + k] += sign * (24 - phase) / 24
    return x


def reduced(args):
    """Для подбора части весов: вклад всех признаков и только нужные столбцы (экономит память)."""
    fen, normal, w0, act = args
    x = features((fen, normal)).astype(np.float64)
    return np.append(x[act], x @ w0)


# --- Модель --------------------------------------------------------------------

def logloss(e, r, k):
    """Поэлементно: -r ln p - (1-r) ln(1-p), p = 1/(1+exp(-k e)), без переполнений."""
    z = k * e
    return np.logaddexp(0, z) - r * z


def fit_k(e, r):
    """Масштаб k: выпуклая задача с одним неизвестным, метод Ньютона."""
    k = 1e-3
    for _ in range(50):
        p = 1 / (1 + np.exp(-k * e))
        step = ((p - r) @ e) / ((p * (1 - p)) @ (e * e))
        k -= step
        if abs(step) < 1e-10:
            break
    return k


def fit(X, r, k, w0, scale, lam, w=None):
    """min  sum logloss + lam/2 * sum ((w - w0)/scale)^2."""
    D = lam / scale ** 2
    w = w0.copy() if w is None else w.copy()
    obj = lambda v: logloss(X @ v, r, k).sum() + 0.5 * (D * (v - w0) ** 2).sum()
    f = obj(w)
    for _ in range(50):
        p = 1 / (1 + np.exp(-k * (X @ w)))
        g = k * (X.T @ (p - r)) + D * (w - w0)
        H = k * k * (X.T @ (X * (p * (1 - p))[:, None])) + np.diag(D)
        step = np.linalg.solve(H, g)
        t = 1.0
        while obj(w - t * step) > f and t > 1e-6:  # шаг не должен увеличивать ошибку
            t /= 2
        w -= t * step
        f = obj(w)
        if np.abs(t * step).max() < 1e-3:
            break
    return w


def clustered(diff, game):
    """Среднее и стандартная ошибка; позиции одной партии считаем зависимыми."""
    _, idx = np.unique(game, return_inverse=True)
    s = np.bincount(idx, diff - diff.mean())
    return diff.mean(), math.sqrt((s ** 2).sum()) / len(diff)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="+", help="один или несколько файлов selfplay")
    ap.add_argument("--set", choices=["basic", "passed", "king", "pawns", "threats", "shape", "danger", "all"], default="all")
    ap.add_argument("--write", action="store_true", help="записать веса в src/eval.cpp")
    a = ap.parse_args()

    w0, normal = read_weights()
    rows, shift = [], 0
    for path in a.data:  # номера партий из разных файлов не должны совпасть
        with open(path) as f:
            part = list(csv.DictReader(f))
        for q in part:
            q["game"] = int(q["game"]) + shift
        shift = max(q["game"] for q in part) + 1
        rows += part
    game = np.array([int(q["game"]) for q in rows])
    r = np.array([float(q["result"]) for q in rows])
    src = EVAL.read_text()
    top = N_PAWNS if "ISOLATED_PAWN" in src else N_KING if "KING_SHELTER_WEIGHT" in src else N_PASSED if "PASSED_FILE" in src else N_PST
    act = {"basic": np.arange(N_BASIC), "passed": np.arange(N_PST, N_PASSED),
           "king": np.arange(N_PASSED, N_KING), "pawns": np.arange(N_KING, N_PAWNS),
           "threats": np.arange(N_PAWNS, N_SHAPE), "shape": np.arange(N_SHAPE, N_DANGER),
           "danger": np.append(np.arange(N_PASSED, N_KING), np.arange(N_DANGER, N_ALL)),
           "all": np.append(np.arange(top), np.arange(N_PAWNS, N_ALL if "KING_DANGER" in src else N_DANGER) if "THREAT_BONUS" in src else [])}[a.set].astype(int)
    n = len(act)
    with Pool() as pool:
        X = np.array(pool.map(reduced, [(q["fen"], normal, w0, act) for q in rows], 500))
    total, X = X[:, -1].copy(), X[:, :-1]

    # Признаки посчитаны независимо от движка: сверяем с его же оценкой.
    err = np.abs(total - np.array([float(q["eval"]) for q in rows]))
    print(f"позиций {len(r)}, партий {len(np.unique(game))}; "
          f"расхождение с оценкой движка: макс. {err.max():.1f}, среднее {err.mean():.2f}")
    if err.max() > 12:
        print("  (данные сыграны с другими весами: сверка с движком не проводится)")

    fixed = total - X @ w0[act]
    rng = np.random.default_rng(1)
    part = rng.random(game.max() + 1)[game]  # делим по партиям, а не по позициям
    tr, va, te = part < 0.6, (part >= 0.6) & (part < 0.8), part >= 0.8
    k = fit_k(total[tr], r[tr])
    print(f"k = {k:.6f}  (K = {k * 400 / math.log(10):.3f});  "
          f"обучение/выбор/проверка: {tr.sum()}/{va.sum()}/{te.sum()}")

    # Незатронутые веса входят постоянным сдвигом: прячем его в отдельный столбец.
    Z = np.column_stack([X, fixed])
    z0 = np.append(w0[act], 1.0)
    scale = np.append(SCALE[act], 1e-6)  # вес сдвига закреплён на 1

    best, w = None, None
    for lam in (3000, 1000, 300, 100, 30, 10, 3, 1):
        w = fit(Z[tr], r[tr], k, z0, scale, lam, w)
        lt, lv = (logloss(Z[m] @ w, r[m], k).mean() for m in (tr, va))
        print(f"  lambda {lam:5}: обучение {lt:.5f}  выбор {lv:.5f}")
        if best is None or lv < best[0]:
            best = (lv, lam, w.copy())
    _, lam, w = best
    before, after = logloss(Z[te] @ z0, r[te], k), logloss(Z[te] @ w, r[te], k)
    d, se = clustered(after - before, game[te])
    print(f"lambda = {lam}; проверка: {before.mean():.5f} -> {after.mean():.5f}, "
          f"разность {d:+.5f} +- {1.96 * se:.5f} (95%)")

    final = w0.copy()
    final[act] = fit(Z, r, k, z0, scale, lam, w)[:n]  # итог - на всех данных
    names = ["пешка", "конь", "слон", "ладья", "ферзь", "пара слонов",
             "подв. коня", "подв. слона", "подв. ладьи", "подв. ферзя"]
    for name, x, y in zip(names, w0, final):
        print(f"  {name:12} {x:7.1f} -> {y:7.1f}")
    for name, i, j in (("проходная, дебют (2-7 гор.)", 0, 6), ("проходная, эндшпиль (2-7 гор.)", 6, 12),
                       ("проходная, ah bg cf de", 12, 16),
                       ("король: a, b; пешка 1, 2; полуоткр., откр.", 16, 22),
                       ("изолир. дебют, энд.; сдвоен. дебют, энд.", 22, 26),
                       ("темп, ладья на линии, форпосты", 26, 34), ("угрозы", 34, 42),
                       ("поддержка проходной", 42, 46),
                       ("структура: изол., сдвоен., отстал., защищ., рядом (дебют, энд.)", 46, 56),
                       ("опасность: шахи К С Л Ф, слабые поля, пешки 2 3 4, прорыв, защитники", 56, 66)):
        print(f"  {name}: " + " ".join(f"{x:.1f}" for x in final[N_PST + i:N_PST + j]))
    if a.write:
        write_weights(final)
        print(f"записано в {EVAL}")


if __name__ == "__main__":
    main()

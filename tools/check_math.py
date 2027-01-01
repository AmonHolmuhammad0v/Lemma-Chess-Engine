#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Численная проверка формул из docs/lemma-math.pdf. Нужны numpy и chess."""
import math
import random

import numpy as np

rng = np.random.default_rng(0)
ok_all = True


def check(name, ok):
    global ok_all
    ok_all &= bool(ok)
    print(("ok    " if ok else "FAIL  ") + name)


sig = lambda z: 1 / (1 + np.exp(-z))
k, h = 0.0063, 1e-3

# Лемма 2: производная сигмоиды
E = rng.normal(0, 300, 1000)
p = sig(k * E)
check("dp/dE = k p (1-p)", np.allclose((sig(k * (E + h)) - sig(k * (E - h))) / (2 * h), k * p * (1 - p), atol=1e-8))
check("p(-E) = 1 - p(E)", np.allclose(sig(-k * E), 1 - p))

# Теорема 3 и формулы (4), (5), (6): градиенты и гессиан против конечных разностей
X = rng.integers(-3, 4, (200, 5)).astype(float)
r = rng.choice([0, .5, 1], 200)
w = rng.normal(0, 60, 5)
P = lambda v: sig(k * X @ v)
sq = lambda v: ((r - P(v)) ** 2).sum()
ll = lambda v: (-r * np.log(P(v)) - (1 - r) * np.log(1 - P(v))).sum()
num = lambda f, v: np.array([(f(v + h * e) - f(v - h * e)) / (2 * h) for e in np.eye(len(v))])
q = P(w)
check("градиент квадратичной ошибки", np.allclose(num(sq, w), -2 * k * X.T @ ((r - q) * q * (1 - q)), atol=1e-6))
grad = lambda v: k * X.T @ (P(v) - r)
check("градиент логарифмической ошибки", np.allclose(num(ll, w), grad(w), atol=1e-6))
H = k * k * X.T @ (X * (q * (1 - q))[:, None])
check("гессиан", np.allclose(np.array([(grad(w + h * e) - grad(w - h * e)) / (2 * h) for e in np.eye(5)]), H, atol=1e-7))
check("гессиан неотрицательно определён", np.linalg.eigvalsh(H).min() > -1e-12)

# Теорема 4: у квадратичной ошибки вторая производная меняет знак при p = 1/3
f2 = lambda z: ((1 - sig(z + h)) ** 2 - 2 * (1 - sig(z)) ** 2 + (1 - sig(z - h)) ** 2) / h ** 2
z = np.array([-3., -1, 0, 2])
s = sig(z)
check("f'' = 2p(1-p)^2(3p-1), отрицательна при p < 1/3", np.allclose(f2(z), 2 * s * (1 - s) ** 2 * (3 * s - 1), atol=1e-4) and f2(-3.) < 0 < f2(2.))


# Теоремы 9 и 10: альфа-бета против полного минимакса
def tree(d, b):
    return random.randint(-20, 20) if d == 0 else [tree(d - 1, b) for _ in range(b)]


def minimax(t):
    return t if isinstance(t, int) else max(-minimax(c) for c in t)


leaves = 0


def ab(t, a, b):
    global leaves
    if isinstance(t, int):
        leaves += 1
        return t
    best = -10 ** 9
    for c in t:
        best = max(best, -ab(c, -b, -max(a, best)))
        if best >= b:
            break
    return best


random.seed(0)
good = True
for _ in range(3000):
    t = tree(random.randint(1, 5), random.randint(1, 4))
    a = random.randint(-22, 20)
    b = random.randint(a + 1, 22)
    v, m = ab(t, a, b), minimax(t)
    good &= (m <= v if v <= a else m >= v if v >= b else m == v)
check("альфа-бета: три случая теоремы 9 на 3000 деревьях", good)


def order(t):  # лучший ход первым
    return t if isinstance(t, int) else sorted((order(c) for c in t), key=lambda c: -minimax(c), reverse=True)


good = True
for b in (2, 3, 4):
    for d in range(1, 6):
        def distinct(d):
            return random.randint(-10 ** 8, 10 ** 8) if d == 0 else [distinct(d - 1) for _ in range(b)]
        leaves = 0
        ab(order(distinct(d)), -10 ** 9, 10 ** 9)
        good &= leaves == b ** math.ceil(d / 2) + b ** (d // 2) - 1
check("число листьев при идеальном порядке ходов", good)

# Утверждения 14, 15, 17: проходные и давление на короля
theta = .1
full = rng.random((200000, 9)) < theta
check("доля проходных (1-t)^6 и (1-t)^9", abs((~full[:, :6].any(1)).mean() - .9 ** 6) < .005 and abs((~full.any(1)).mean() - .9 ** 9) < .005)
A, B, ph = rng.normal(size=(2, 6)), rng.normal(size=4), rng.uniform(0, 24, 50)
Q = lambda A, B, f: (f * A[0][:, None] + (24 - f) * A[1][:, None]) / 24 + B[:, None, None]
check("сдвиг A+c, B-c не меняет бонус проходной", np.allclose(Q(A, B, ph), Q(A + 7, B - 7, ph)))
D = lambda u, a=1.0, b=1.5: a * u + b * u * u / 16
u, v = rng.uniform(0, 50, (2, 1000))
check("D(u+v) - D(u) - D(v) = b u v / 8", np.allclose(D(u + v) - D(u) - D(v), 1.5 * u * v / 8))

# Теорема 18: обратный ход по массиву g даёт V0 - S1
good = True
for _ in range(3000):
    V = [random.choice([1, 3, 5, 9]) for _ in range(random.randint(1, 9))]
    S = 0
    for x in reversed(V[1:]):
        S = max(0, x - S)
    g = [V[0]]
    for x in V[1:]:
        g.append(x - g[-1])
    for i in range(len(g) - 1, 0, -1):
        g[i - 1] = min(g[i - 1], -g[i])
    good &= g[0] == V[0] - S
check("SEE: свёртка массива равна V0 - S1", good)

# Утверждение 20: изолированные и сдвоенные пешки через биты
good = True
for _ in range(3000):
    c = [random.choice([0, 0, 1, 1, 2, 3]) for _ in range(8)]
    M = sum(1 << f for f in range(8) if c[f])
    L = M & ~(M << 1) & ~(M >> 1)
    e = [0] + c + [0]
    good &= sum(max(0, x - 1) for x in c) == sum(c) - bin(M).count("1")
    good &= sum(c[f] for f in range(8) if L >> f & 1) == sum(e[f] for f in range(1, 9) if not e[f - 1] and not e[f + 1])
check("слабые пешки: битовые формулы", good)
# Утверждение 21: доля удачных матчей при расчётном числе партий
se = 15 / 1.96 * math.sqrt(1000 / (1000 * (15 / 10 * 2.8 / 1.96) ** 2))
check("мощность матча около 80%", abs((rng.normal(10, se, 200000) > 1.96 * se).mean() - .8) < .01)

# Теорема 22: максимум с шумом Гумбеля = softmax
sc = np.array([30., 0, -100, -300])
q = np.exp(sc / 120); q /= q.sum()
pick = (sc / 120 - np.log(-np.log(rng.random((400000, 4))))).argmax(1)
check("уровни: шум Гумбеля даёт softmax", np.abs(np.bincount(pick, minlength=4) / 400000 - q).max() < .004)
# Утверждения 24 и 25: разбор партии
ps = rng.random(41)
de = np.where(np.arange(40) % 2 == 0, ps[:-1] - ps[1:], ps[1:] - ps[:-1])
check("разбор: результат = начало - потери белых + потери чёрных", abs(ps[0] - de[::2].sum() + de[1::2].sum() - ps[-1]) < 1e-12)
kk = .006281
sg = lambda e: 1 / (1 + np.exp(-kk * e))
ee, dd = rng.uniform(-900, 900, 9999), rng.uniform(0, 900, 9999)
fall = sg(ee) - sg(ee - dd)
check("разбор: потеря не больше k*D/4", (fall >= 0).all() and (fall <= kk * dd / 4 + 1e-12).all())
check("разбор: 5, 10, 20% = 32, 65, 135", [round(math.log((1 - x) / x) / kk) for x in (.45, .4, .3)] == [32, 65, 135])
# Утверждения 27 и 28: жертва и разница оценок для сильного хода
ok = True
for _ in range(3000):
    G = rng.integers(-9, 10, rng.integers(1, 30)) * 100
    O = G - max(0, G.min())
    ok &= all(G[i] >= 200 and G[i] - G.min() >= 200 for i in np.flatnonzero(O >= 200))
check("жертва: O >= T влечёт G >= T и есть ход осторожнее на T", ok)
gap = lambda p, d: (np.log(p / (1 - p)) - np.log((p - d) / (1 - p + d))) / kk
check("сильный ход: 64 и 129 сотых пешки", round(gap(.55, .1)) == 64 and round(gap(.9, .1)) == 129)
pp = np.linspace(.101, .999, 9000)
check("сильный ход: минимум при p = (1+d)/2", abs(pp[gap(pp, .1).argmin()] - .55) < 1e-3)
# Утверждение 29: остаток времени на часах
def clock(R, i, n):
    for _ in range(n):
        R += i - (R / 30 + .7 * i)
    return R
check("часы: формула остатка", all(abs(clock(R, i, n) - (9 * i + (29 / 30) ** n * (R - 9 * i))) < 1e-9 for R in (1, 60, 180) for i in (0, 2, 10) for n in (1, 40, 200)))
check("часы: 15.5 с после 40 ходов, 136 ходов до 0.6 с", round(clock(60, 0, 40), 1) == 15.5 and round(math.log(100) / math.log(30 / 29)) == 136)
# Утверждение 31: futility не ошибается, пока запас не превышен
ok = True
for _ in range(20000):
    E, a, al = rng.integers(-300, 300), rng.integers(1, 200), int(rng.integers(-300, 300))
    v = rng.integers(-400, 400, 8)
    seen = rng.random(8) < .5
    seen[0] = True
    if E + a <= al and (v[~seen] <= E + a).all():
        r, T = max(v[seen].max(), E + a), v.max()
        ok &= (r == T) if v[seen].max() > al else (T <= r <= al)
check("futility: правило B при соблюдённом запасе", bool(ok))
check("futility: +58 Эло и q = 3,2", round(400 * math.log10(.5825 / .4175)) == 58 and
      round((1332647 / 1018273 * 8434785 / 1752334 * 4105597 / 971827 * 273784 / 68781) ** .25, 1) == 3.2)
# Утверждение 33: если форпост не бьётся, то без взятий пешки его и не смогут ударить
ok = True
for v in range(8):
    for h in range(3, 6):
        for f in range(8):
            for r0 in range(1, 7):
                ahead = abs(f - v) == 1 and r0 > h
                hits = any(abs(f - v) == 1 and r - 1 == h for r in range(r0, 1, -1))
                ok &= ahead == hits
check("форпост: без взятий бьют только пешки впереди на соседних вертикалях", ok)
check("новые признаки: +88 Эло, формула (35), среднее +81 ± 40", round(400 * math.log10(374 / 226)) == 88 and
      abs(4 * (-6.1 * 1 + 6.9 * 4 + 18.2) - 158.8) < 1e-9 and round(math.hypot(55.3, 59.1) / 2, 1) == 40.5 and
      round(400 * math.log10(.6425 / .3575) - 400 * math.log10(.55 / .45)) == 67 and
      round(400 * math.log10(.385 / .615) - 400 * math.log10(.265 / .735)) == 96)
# Утверждение 34: сдвиг веса в точке минимума
Xq = rng.normal(0, 1, (300, 4)); rq = rng.integers(0, 3, 300) / 2
kq, lq, sq2 = .5, 3., np.array([1., 4., 9., .25]); wq = np.zeros(4)
for _ in range(60):
    pq = 1 / (1 + np.exp(-kq * (Xq @ wq)))
    wq -= np.linalg.solve(kq ** 2 * (Xq.T * (pq * (1 - pq))) @ Xq + np.diag(lq / sq2), kq * Xq.T @ (pq - rq) + lq * wq / sq2)
pq = 1 / (1 + np.exp(-kq * (Xq @ wq)))
check("сдвиг веса: формула (36) и граница", np.abs(wq - kq * sq2 / lq * (Xq.T @ (rq - pq))).max() < 1e-9 and
      (np.abs(wq) <= kq * sq2 / lq * np.abs(Xq).sum(0)).all())
check("совместный подбор: +10 Эло, сдвиги 34.9 и 316, 4300 партий", round(400 * math.log10(.515 / .485)) == 10 and
      round(.006364 * 400 * 41.13 / 3, 1) == 34.9 and round(.006364 * 400 * 12.41 / .1) == 316 and
      round(1000 * (7.4 * 2.8 / 10) ** 2, -2) == 4300)
# Утверждение 35: смесь двух записей общей таблицы (ключи 6 бит, номер ячейки - 2 младших)
KK = np.arange(64)
k0, k1, dx = np.meshgrid(KK, KK, KK, indexing="ij")  # dx = D1 xor D2
acc = ((k1 ^ dx) == k0)
same = (k0 & 3) == (k1 & 3)
rate = [(acc & same & (k1 != k0))[a, :, d].sum() / 16 for a in KK for d in KK]
check("общая таблица: формула (37), пункты б) и в)", (acc == ((k0 ^ k1) == dx)).all() and
      (dx[acc & (k0 == k1)] == 0).all() and max(rate) <= 1 / 16)
check("потоки в браузере: +97 Эло", round(400 * math.log10(152.5 / 87.5)) == 97)
check("потоки: +54 и +99 Эло, разность 45 ± 33, 51 сутки", round(400 * math.log10(.5775 / .4225)) == 54 and
      round(400 * math.log10(191.5 / 108.5)) == 99 and round(math.hypot(26, 20.5)) == 33 and
      round(2 ** 42 / 1e6 / 86400) == 51)
# Утверждение 36: рейтинг по серии с разными соперниками
_r = np.array([2263, 2501, 2316, 2297, 2388, 2281, 2301, 2521, 2494, 2506.]); _s = np.array([.5, 0, 0, .5, 0, 0, .5, 0, 0, 0])
_k = math.log(10) / 400; _p = lambda R: 1 / (1 + 10 ** ((_r - R) / 400))
_l = lambda R: (_s * np.log(_p(R)) + (1 - _s) * np.log(1 - _p(R))).sum()
_g = np.arange(1000, 3000.); _v = np.array([_l(x) for x in _g]); _R = _g[_v.argmax()]; _in = _g[_v.max() - _v <= 1.92]
check("серия: максимум (38) там же, где корень (39), 2065", _R == 2065 and abs(_p(_R).sum() - 1.5) < .003)
check("серия: погрешность (40) 157, интервал (41) [1673, 2331]",
      round(1 / (_k * math.sqrt((_p(_R) * (1 - _p(_R))).sum()))) == 157 and abs(_in[0] - 1673) <= 1 and abs(_in[-1] - 2331) <= 1)
_h = 1.; check("серия: первая и вторая производные", all(abs((_l(x + _h) - _l(x - _h)) / 2 / _h - _k * (1.5 - _p(x).sum())) < 1e-6 and
      abs((_l(x + _h) - 2 * _l(x) + _l(x - _h)) + _k ** 2 * (_p(x) * (1 - _p(x))).sum()) < 1e-6 for x in (1700., 2065., 2400.)))
_w, _d = .2, .3; check("серия: дисперсия с ничьими", abs((_w + _d / 4 - (_w + _d / 2) ** 2) - ((_w + _d / 2) * (1 - _w - _d / 2) - _d / 4)) < 1e-12)
# Утверждение 37: пешечная структура через множества полей (поле = вертикаль, горизонталь)
_rg = np.random.default_rng(5); _good = True; _seen = 0
for _ in range(4000):
    _P = {(int(f), int(r)) for f, r in zip(_rg.integers(0, 8, 8), _rg.integers(1, 7, 8))}
    _E = {(int(f), int(r)) for f, r in zip(_rg.integers(0, 8, 8), _rg.integers(1, 7, 8))} - _P
    _A = {(f + d, r - 1) for f, r in _E for d in (-1, 1)}
    _sig = lambda B: {(f + d, r) for f, r in B for d in (-1, 1)}
    _F = lambda B: {(f, q) for f, r in B for q in range(r, 8)}
    _V = {(f, q) for f, _ in _P for q in range(8)}; _I = _P - _sig(_V)
    _near = {p: [q for q in _P if abs(q[0] - p[0]) == 1] for p in _P}
    _back = {p for p in _P - _I if p not in _F(_sig(_P)) and (p[0], p[1] + 1) in _A}
    _def = {p for p in _P if _near[p] and all(q[1] > p[1] for q in _near[p]) and (p[0], p[1] + 1) in _A}
    _n = [sum(f == c for f, _ in _P) for c in range(8)]; _seen += len(_def)
    _good &= _I == {p for p in _P if not _near[p]} and _back == _def and \
        len(_P & {(f, r + 1) for f, r in _F(_P)}) == sum(max(0, x - 1) for x in _n)
check("пешечная структура: а), (42), (43) на 4000 расстановках", _good and _seen > 300)
check("структура: +217 =203 -180 даёт +21 Эло", round(400 * math.log10(318.5 / 281.5)) == 21)
# Утверждение 38: две серии, общий рейтинг и согласие
_r1 = _r; _r2 = np.array([1919, 1868, 2121, 1977, 1907, 1870, 1990, 2049, 1947, 2113.])
_q = lambda r, R: 1 / (1 + 10 ** ((r - R) / 400))
def _fit(r, S):
    a, b = -3000., 8000.
    for _ in range(60):
        m = (a + b) / 2
        a, b = (m, b) if _q(r, m).sum() < S else (a, m)
    return a
_ll = lambda r, S, R: S * _k * R - np.log1p(np.exp(_k * (R - r))).sum()  # (38) без слагаемого, не зависящего от R
_all = np.concatenate([_r1, _r2])
_T = lambda a, b: 2 * (_ll(_r1, a, _fit(_r1, a)) + _ll(_r2, b, _fit(_r2, b)) - _ll(_all, a + b, _fit(_all, a + b)))
_R1, _R2, _R0 = _fit(_r1, 1.5), _fit(_r2, 9.5), _fit(_all, 11)
_in = [x for x in range(1500, 3000) if _ll(_all, 11, _R0) - _ll(_all, 11, x) <= 1.92]
_i2 = [x for x in range(1500, 4000) if _ll(_r2, 9.5, _R2) - _ll(_r2, 9.5, x) <= 1.92]
check("две серии: 2065, 2508, вместе 2229 [2048, 2413]", [round(x) for x in (_R1, _R2, _R0)] == [2065, 2508, 2229] and
      abs(_in[0] - 2048) <= 1 and abs(_in[-1] - 2413) <= 1 and abs(_i2[0] - 2144) <= 1 and abs(_i2[-1] - 3353) <= 1)
_tt = {(i, j): _T(i / 2, j / 2) for i in range(21) for j in range(21)}
check("две серии: пункты а), б)", min(_tt.values()) > -1e-6 and all(
      min(_fit(_r1, i / 2), _fit(_r2, j / 2)) - 1e-6 <= _fit(_all, (i + j) / 2) <= max(_fit(_r1, i / 2), _fit(_r2, j / 2)) + 1e-6
      for i in range(1, 20) for j in range(1, 20)))
def _dist(r, R, d):
    D = np.ones(1)
    for x in r:
        p = _q(x, R); e = min(d, 2 * min(p, 1 - p)); D = np.convolve(D, [1 - p - e / 2, e, p - e / 2])
    return D
_pv = lambda d: sum(_dist(_r1, _R0, d)[i] * _dist(_r2, _R0, d)[j] for (i, j), t in _tt.items() if t >= _tt[3, 19] - 1e-9)
check("две серии: T = 3.28, вероятности 0.117, 0.047, 0.027", round(_tt[3, 19], 2) == 3.28 and [round(_pv(d), 3) for d in (0, .2, .3)] == [.117, .047, .027])
_a, _b, _m1, _m2 = 1 / 157 ** 2, 1 / 254 ** 2, 2065., 2508.; _m = (_a * _m1 + _b * _m2) / (_a + _b)
check("две серии: формула (45)", abs(_a * (_m - _m1) ** 2 + _b * (_m - _m2) ** 2 - (_m1 - _m2) ** 2 / (157 ** 2 + 254 ** 2)) < 1e-9 and round((_m1 - _m2) ** 2 / (157 ** 2 + 254 ** 2), 1) == 2.2)
# Утверждение 39: шахи и прорывы через множества полей, сверка с настоящими ходами
import random as _rnd
import chess as _ch
_rnd.seed(4); _ok = _ok2 = True; _nc = _nl = _np = 0
for _g in range(150):
    b = _ch.Board()
    for _m in range(_rnd.randint(10, 90)):
        mv = list(b.legal_moves)
        if not mv: break
        b.push(_rnd.choice(mv))
    c = b.turn; k = b.king(not c); occ = b.occupied; own = b.occupied_co[c]
    if b.was_into_check(): continue
    _np += 1
    line = _ch.BB_RANK_ATTACKS[k][_ch.BB_RANK_MASKS[k] & occ] | _ch.BB_FILE_ATTACKS[k][_ch.BB_FILE_MASKS[k] & occ]
    diag = _ch.BB_DIAG_ATTACKS[k][_ch.BB_DIAG_MASKS[k] & occ]
    for t, A in ((2, _ch.BB_KNIGHT_ATTACKS[k]), (3, diag), (4, line), (5, line | diag)):
        B = 0
        for q in b.pieces(t, c): B |= b.attacks_mask(q)
        real = 0
        for m in b.pseudo_legal_moves:
            if b.piece_type_at(m.from_square) == t:
                n = b.copy(stack=False); n.push(m)
                if n.attacks_mask(m.to_square) >> k & 1: real |= 1 << m.to_square
        _ok &= real == B & A & ~own; _nc += real != 0
    P = b.pieces_mask(1, c); E = b.pieces_mask(1, not c) & _ch.BB_KING_ATTACKS[k]; up = 8 if c else -8
    left, right = ~_ch.BB_FILE_A, ~_ch.BB_FILE_H
    sh = lambda x: (x << 8 if c else x >> 8) & _ch.BB_ALL
    H = lambda x: sh(((x & left) >> 1) | ((x & right) << 1))
    real = 0
    for q in _ch.scan_forward(P):
        real |= _ch.BB_PAWN_ATTACKS[c][q]
        if b.piece_at(q + up) is None: real |= _ch.BB_PAWN_ATTACKS[c][q + up]
    _ok2 &= real & E == H(P | sh(P) & ~occ) & E; _nl += real & E != 0
check(f"атака на короля: (46) на настоящих ходах ({_np} позиций, шахи в {_nc} случаях)", _ok and _nc > 100)
check(f"атака на короля: (47), прорывы в {_nl} позициях", _ok2 and _nl > 20)
check("атака на короля: U = 12 давало 77, теперь 67", round(3.91 * 12 + 3.35 * 9) == 77 and round(3.72 * 12 + 2.48 * 9) == 67)
# Утверждение 30: почти равные ходы выбираются почти равновероятно
ok = True
for _ in range(2000):
    m, D, T = rng.integers(1, 40), rng.uniform(0, 100), rng.uniform(5, 150)
    v = rng.uniform(0, D, m)
    P = np.exp((v - v.max()) / T)
    P /= P.sum()
    ok &= (P >= math.exp(-D / T) / m - 1e-12).all() and (P <= math.exp(D / T) / m + 1e-12).all()
check("слабые уровни: exp(-D/T)/m <= P <= exp(D/T)/m", bool(ok))
check("слабые уровни: 0.055 и 9e-6", round(math.exp(.5) / 30, 3) == .055 and round((math.exp(.5) / 30) ** 4 * 1e6) == 9)
# Утверждение 26: доля накрытий 95% интервала при общей удаче дебюта
c4 = 400 / math.log(10)
hit = 0
for _ in range(4000):
    luck = rng.normal(0, .15, 40)
    A, B = (np.clip(m + luck + rng.normal(0, .2, 40), 0, 1) for m in (.45, .6))
    z = c4 * (B - B.mean()) / (B.mean() * (1 - B.mean())) - c4 * (A - A.mean()) / (A.mean() * (1 - A.mean()))
    D = c4 * (math.log(B.mean() / (1 - B.mean())) - math.log(A.mean() / (1 - A.mean())))
    hit += abs(D - c4 * (math.log(.6 / .4) - math.log(.45 / .55))) < 1.96 * math.sqrt((z ** 2).sum() / 40 / 39)
check("парный прирост: накрытие около 95%", .925 < hit / 4000 < .97)

# Утверждение 6: края и общий вес; теорема 40: PVS; утверждения 41-43
fq = lambda p, q: -(q * np.log(p) + (1 - q) * np.log(1 - p))
grid = np.linspace(.001, .999, 999)
check("утверждение 6: минимум при p = q внутри, на краях убывает до границы",
      all(abs(grid[fq(grid, q).argmin()] - q) < 1e-9 for q in (.1, .5, .9)) and (np.diff(fq(grid, 1)) < 0).all() and (np.diff(fq(grid, 0)) > 0).all())
xs, qs, w1 = np.array([1., 2.]), np.array([.9, .6]), 0.
for _ in range(50):
    pp = sig(w1 * xs)
    w1 -= (pp - qs) @ xs / ((pp * (1 - pp)) @ xs ** 2)
check("утверждение 6: общий вес даёт 0.626 и 0.737", sig(w1 * xs).round(3).tolist() == [.626, .737])


def pvs(t, a, b):
    if not isinstance(t, list):
        return t
    best = -10 ** 9
    for i, c in enumerate(t):
        if i == 0:
            y = -pvs(c, -b, -a)
        else:
            y = -pvs(c, -a - 1, -a)
            if a < y < b:
                y = -pvs(c, -b, -a)
        best, a = max(best, y), max(a, y)
        if a >= b:
            break
    return best


def small(d):
    return random.randint(-6, 6) if d == 0 or random.random() < .1 else [small(d - 1) for _ in range(random.randint(1, 4))]


good = True
for _ in range(2000):
    t = small(5)
    v = minimax(t)
    for a in range(-8, 8, 2):
        for b in (a + 1, a + 3, a + 6):
            u = pvs(t, a, b)
            good &= v <= u if u <= a else v == u if u < b else v >= u
check("PVS: три случая теоремы 40 на 2000 деревьях", good)
XX = rng.normal(0, 2, (300, 4)); rr = rng.integers(0, 3, 300) / 2; DD = np.full(4, .01); ws = np.zeros(4); kk1 = .05
JJ = lambda w: (np.logaddexp(0, kk1 * XX @ w) - rr * kk1 * (XX @ w)).sum() + .5 * (DD * w * w).sum()
for _ in range(50):
    pp = sig(kk1 * XX @ ws)
    ws -= np.linalg.solve(kk1 ** 2 * XX.T @ (XX * (pp * (1 - pp))[:, None]) + np.diag(DD), kk1 * XX.T @ (pp - rr) + DD * ws)
dl = np.round(ws) - ws
check("округление: граница (49)", 0 <= JJ(np.round(ws)) - JJ(ws) <= .5 * dl @ (kk1 ** 2 / 4 * XX.T @ XX + np.diag(DD)) @ dl + 1e-9)
qf = lambda x, y: (x - .4) ** 2 + (y - .4) ** 2 + 1.8 * (x - .4) * (y - .4)
check("округление: 0.608 и 0.088", round(qf(0, 0), 3) == .608 and round(qf(1, 0), 3) == .088)
Zs = rng.normal(0, 1, (40000, 8)) * .6 + rng.normal(0, 1, (40000, 1)) * .8  # зависимые проверки
Zs[:, 5:] += 3  # три гипотезы неверны, пять верны
pv = np.array([math.erfc(abs(z) / 2 ** .5) for z in Zs.ravel()]).reshape(Zs.shape)
od = pv.argsort(1)
stop = (np.take_along_axis(pv, od, 1) <= .05 / np.arange(8, 0, -1)).cumprod(1).astype(bool)
check("метод Холма: ошибка не больше 5%", ((od < 5) & stop).any(1).mean() <= .053)
dd1 = rng.normal(10, 10, 2000000)
check("завышение отбором (50): 16.9% и 24.9", abs((dd1 > 19.6).mean() - .169) < .002 and abs(dd1[dd1 > 19.6].mean() - 24.9) < .1)

# Утверждения 44-46: формы подвижности
nn = np.arange(28.)
check("утверждение 44: 0 <= n - (1-exp(-bn))/b <= b n^2/2", all((0 <= (d := nn - (1 - np.exp(-b * nn)) / b) + 1e-12).all() and (d <= b * nn ** 2 / 2 + 1e-12).all() for b in (.01, .1, .4, 2)))
check("утверждение 44: (n^a - 1)/a -> ln n", np.allclose((nn[1:] ** 1e-7 - 1) / 1e-7, np.log(nn[1:]), atol=1e-5))
loss1 = lambda w, a: math.log1p(math.exp(-w * 4 ** a))
check("утверждение 45: 4.018 < 5.007", round(loss1(-1, 1), 3) == round(loss1(-4, 0), 3) == 4.018 and round(loss1(-2.5, .5), 3) == 5.007)
TT = lambda g, l, m, h: (g(m) - g(l)) / (m - l) - (g(h) - g(m)) / (h - m)
check("утверждение 46: T", round(TT(np.sqrt, 1, 4, 7), 4) == .1181 and abs(TT(lambda n: 3 * n + 5, 1, 4, 7)) < 1e-12
      and all(TT(g, *q) > 0 for g in (np.sqrt, np.log1p, lambda n: 1 - np.exp(-.1 * n)) for q in ((1, 4, 7), (0, 4, 9), (0, 5, 13), (2, 8, 20))))

# Утверждения 47-49: итог P1
ND = lambda u: math.erfc(u / 2 ** .5)                 # P(|Z| > u)
zz = np.sort(np.abs(rng.normal(1.8, 1, (20000, 2))), 1)[:, ::-1]; p47 = np.vectorize(ND)(zz); Z4 = 2.2414027
holm2 = (p47[:, 0] <= .025) & (p47[:, 1] <= .05)
check("утверждение 47: интервал 97.5% и метод Холма", np.array_equal(zz[:, 1] < Z4, p47[:, 1] > .025) and np.array_equal(holm2 & (zz[:, 1] < Z4), (p47[:, 0] <= .025) & (p47[:, 1] > .025) & (p47[:, 1] <= .05)) and not ((zz[:, 1] >= Z4) & ~holm2).any())
cn = rng.integers(-2, 3, 28); F48 = lambda a: 30 * sum(cn[n] * n ** a for n in range(28))
check("утверждение 48: производная по alpha (53)", np.isclose((F48(.5 + 1e-6) - F48(.5 - 1e-6)) / 2e-6, 30 * sum(cn[n] * n ** .5 * math.log(n) for n in range(1, 28)), rtol=1e-6))
EL = lambda w, d, l: 400 * math.log10((w + d / 2) / (l + d / 2))
check("раздел 34: +9.5 и +7.2 Эло", round(EL(1274, 1561, 1165), 1) == 9.5 and round(EL(1280, 1523, 1197), 1) == 7.2)
a5, s5 = np.array([.76, .58, .58, .53, .47]), np.array([.20, .13, .15, .10, .08]) / 1.96
check("раздел 34: согласие пяти наборов, Q = 8.2", abs((((a5 - (a5 / s5 ** 2).sum() / (1 / s5 ** 2).sum()) / s5) ** 2).sum() - 8.2) < .25)

# Раздел 35: независимые веса
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chess
import tune as T35


def _positions(games=1500, seed=3500):
    R = random.Random(seed)
    for _ in range(games):
        b = chess.Board()
        for _ in range(R.randint(10, 250)):
            m = list(b.legal_moves)
            if not m: break
            b.push(R.choice(m))
            if R.random() < .12: yield b.fen()

def section35(check):
    act = np.r_[0:T35.N_KING, T35.N_PAWNS:T35.N_DANGER]; nrm = T35.read_weights()[1]
    X = np.array([T35.features((f, nrm))[act] for f in _positions()], dtype=float)
    B, Q, N = T35.N_BASIC, T35.N_PST, []
    def add(d): a = np.zeros(T35.N_ALL); a[list(d)] = list(d.values()); N.append(a[act])
    for s in [*range(8), *range(56, 64)]: add({B + s: 1})
    for t in range(5): add({t: 1, **{B + 64 * t + s: -1 for s in range(64)}})
    for t in (5, 6): add({B + 64 * t + s: 1 for s in range(64)})
    add({**{Q + i: 1 for i in range(12)}, **{Q + 12 + i: -1 for i in range(4)}})
    add({Q + 5: 1, Q + 11: 1, **{B + 8 + j: -1 for j in range(8)}})
    N = np.array(N); L = np.linalg.norm(X, axis=0); G = X / np.where(L > 0, L, 1); s = np.linalg.eigvalsh(G.T @ G)[::-1]
    check("теорема 50: 25 независимых невидимых векторов", len(act) == 510 and np.linalg.matrix_rank(N) == 25 and np.abs(X @ N.T).max() < 1e-5)
    check("теорема 50: ранг 485", s[484] > 1e-4 and abs(s[485]) < 1e-9)


section35(check)

# Раздел 37: два веса, запрет на минус, два матча, разложение ошибки
R37 = np.random.default_rng(3700); bad = 0
for _ in range(40):
    A = R37.normal(size=(30, 5)); A = A.T @ A; c = R37.normal(size=5) * 20; z = []
    while True:
        i = np.setdiff1d(range(5), z); w = np.zeros(5); w[i] = np.linalg.solve(A[np.ix_(i, i)], c[i]) if len(i) else 0
        if (w >= 0).all(): break
        z += list(np.flatnonzero(w < 0))
    if (A @ w - c)[z].min(initial=0) < 0: continue
    J37 = lambda v: v @ A @ v / 2 - c @ v
    bad += any(J37(v) < J37(w) - 1e-9 for v in [np.maximum(w + R37.normal(size=5) * s, 0) for s in (.01, .1, 1, 10) for _ in range(200)])
check("утв. 53: при неотрицательных производных это минимум", bad == 0)
z37 = R37.normal(size=(2, 400000)) > 1.96
check("утв. 54: ложное принятие не чаще 2,5%", (z37[0] & (R37.normal(size=400000) + 9 > 1.96)).mean() < .0258 and (z37[0] & z37[1]).mean() < .0258)
check("(62): разложение на контроле C", abs(8596 / 235889 * -.003735 + 227293 / 235889 * -.000067 + .000201) < 1e-6)

# Раздел 38: потеря без группы, Спирмен, возрастающее преобразование
R38 = np.random.default_rng(3800); ok56 = True
for _ in range(50):
    A = R38.normal(size=(20, 7)); H = A.T @ A; w = R38.normal(size=7); g, r_ = np.arange(3), np.arange(3, 7)
    d = np.zeros(7); d[g] = -w[g]; simple = d @ H @ d / 2; d[r_] = -np.linalg.solve(H[np.ix_(r_, r_)], H[np.ix_(r_, g)] @ d[g]); best = d @ H @ d / 2
    ok56 &= np.isclose(best, w[g] @ np.linalg.solve(np.linalg.inv(H)[np.ix_(g, g)], w[g]) / 2) and best <= simple + 1e-9
H = np.array([[2., 1], [1, 2]]); check("утв. 56, формула (63)", ok56 and np.isclose(.5 / np.linalg.inv(H)[0, 0], .75) and H[0, 0] / 2 == 1)
import itertools
rho38 = lambda a, b: 1 - 6 * sum((x - y) ** 2 for x, y in zip(a, b)) / (len(a) * (len(a) ** 2 - 1))
q38 = np.array([rho38(range(7), p) for p in itertools.permutations(range(7))]); check("утв. 57: среднее 0, дисперсия 1/(n-1) по всем перестановкам", abs(q38.mean()) < 1e-12 and np.isclose(q38.var(), 1 / 6))
check("(64): rho P2 = 0,895", round(rho38([1, 2, 4, 3, 5, 9, 7, 8, 10, 6, 11, 12], [1, 5, 2, 3, 4, 7, 10, 8, 9, 6, 12, 11]), 3) == .895)
z38 = R38.normal(size=(200, 6, 6, 6)); mm = lambda z: z.max(3).min(2)
check("утв. 58: возрастающая замена не меняет лучший ход", (mm(z38).argmax(1) == mm(z38 ** 3 + z38).argmax(1)).all())

# Числовые примеры из документа
elo = lambda x: 400 * math.log10(x / (1 - x))
check("матч +176 =111 -113: 55 Эло", round(elo((176 + 111 / 2) / 400)) == 55)
p0 = sig(0.0063 * 100)
print(f"\nпример: k=0.0063, E=100: p={p0:.4f}, dp/dE={0.0063 * p0 * (1 - p0):.6f}, ln-ошибка при r=1: {-math.log(p0):.4f}")
print("\nВсё сошлось" if ok_all else "\nЕСТЬ ОШИБКИ")
raise SystemExit(not ok_all)

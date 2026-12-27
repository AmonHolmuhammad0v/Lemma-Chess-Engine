"""Общая часть исследования P1: признаки, формы подвижности, подбор весов.

Подвижность хранится 66 счётчиками: сколько фигур типа t имеют ровно n полей (белые минус чёрные).
Любая форма g(n) - линейная комбинация этих столбцов, таблица - сами столбцы.
"""
import csv, os, sys
from multiprocessing import Pool
from pathlib import Path
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
import chess
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools")); sys.dont_write_bytecode = True
import tune as T

TMP = Path(os.environ.get("P1_TMP", "/tmp/lemma-p1")); TMP.mkdir(parents=True, exist_ok=True)
K = 0.006281                       # масштаб сигмоиды версии 1.4, один для всех моделей
SIZE = {2: 9, 3: 14, 4: 15, 5: 28}  # число значений n: конь, слон, ладья, ферзь
OFF = {2: 0, 3: 9, 4: 23, 5: 38}
NM = 66
LAMBDAS = (3000, 1000, 300, 100, 30, 10, 3, 1)
POINTS = {2: (1, 4, 7), 3: (0, 4, 9), 4: (0, 5, 13), 5: (2, 8, 20)}
NAMES = {2: "конь", 3: "слон", 4: "ладья", 5: "ферзь"}
# все признаки версии 1.4, кроме четырёх весов подвижности
BASE = np.r_[0:6, 10:T.N_KING, T.N_PAWNS:T.N_DANGER]
NB = len(BASE)
TAU, FLOOR = 30.0, 0.02            # разброс вклада подвижности в сотых пешки; нижняя граница разброса столбца


def start_weights():
    """Веса до всякого подбора; более поздние признаки начинаются с нуля."""
    keep, T.EVAL = T.EVAL, ROOT / "docs" / "eval_before_tuning.cpp"
    w = T.read_weights()[0]; T.EVAL = keep
    return w[BASE]


def row(fen):
    x = T.features((fen, [0] * 6)).astype(np.float32)
    b, m = chess.Board(fen), np.zeros(NM, np.float32)
    for c, sign in ((True, 1), (False, -1)):
        guard = 0
        for s in b.pieces(1, not c):
            guard |= chess.BB_PAWN_ATTACKS[not c][s]
        free = ~b.occupied_co[c] & ~guard
        for t in OFF:
            for s in b.pieces(t, c):
                m[OFF[t] + chess.popcount(b.attacks_mask(s) & free)] += sign
    # сверка: корневая форма должна совпасть с признаком из tune.py
    for t in OFF:
        assert abs(m[OFF[t]:OFF[t] + SIZE[t]] @ np.sqrt(np.arange(SIZE[t])) - x[4 + t]) < 1e-3
    return np.r_[x[BASE], m]


def build(name, files):
    """Признаки в TMP/name.npy, номера партий и результаты в TMP/name.npz."""
    rows, shift, src = [], 0, []
    for i, f in enumerate(files):
        part = list(csv.DictReader(open(f)))
        g = [int(q["game"]) + shift for q in part]; shift = max(g) + 1
        rows += [(q["fen"], a, float(q["result"])) for q, a in zip(part, g)]; src += [i] * len(part)
    X = np.lib.format.open_memmap(TMP / f"{name}.npy", "w+", np.float32, (len(rows), NB + NM))
    with Pool(4) as p:
        for i, x in enumerate(p.imap(row, (q[0] for q in rows), 1000)):
            X[i] = x
    X.flush()
    np.savez(TMP / f"{name}.npz", g=[q[1] for q in rows], r=[q[2] for q in rows], src=src)
    print(name, len(rows), "позиций,", len({q[1] for q in rows}), "партий")


def load(name):
    m = np.load(TMP / f"{name}.npz")
    return np.load(TMP / f"{name}.npy"), m["r"], m["g"], m["src"]


def shapes(sep=False):
    """Формы: имя -> функция g."""
    F = {"линейная": lambda n: n, "корень": np.sqrt, "логарифм": np.log1p}
    for a in (.25, .375, .625, .75, 1.25):
        F[f"степень {a}"] = lambda n, a=a: n ** a
    for b in (.03, .06, .12, .25, .5):
        F[f"насыщение {b}"] = lambda n, b=b: 1 - np.exp(-b * n)
    return F


def basis(g):
    """Матрица 66 x 4 для формы g; None - без подвижности; 'таблица' - единичная."""
    if g is None: return np.zeros((NM, 0))
    if isinstance(g, str): return np.eye(NM)
    G = np.zeros((NM, 4))
    for j, t in enumerate(OFF):
        n = np.arange(SIZE[t], dtype=float); G[OFF[t]:OFF[t] + SIZE[t], j] = g(n)
    return G


class Model:
    """Веса z = (базовые, подвижность u); вклад подвижности = счётчики @ G @ u."""
    def __init__(self, g, sd_mob):
        G = basis(g); s = np.sqrt(np.einsum("ij,ik,kj->j", G, sd_mob, G)) if G.shape[1] else np.zeros(0)
        self.G = G / np.maximum(s, FLOOR)          # одинаковый разброс вклада при одинаковом u
        n = NB + G.shape[1]
        self.B = np.zeros((NB + NM, n)); self.B[:NB, :NB] = np.eye(NB); self.B[NB:, NB:] = self.G
        self.z0 = np.r_[start_weights(), np.zeros(G.shape[1])]
        self.prec = 1 / np.r_[T.SCALE[BASE], np.full(G.shape[1], TAU)] ** 2


def chunks(parts, size=60000):
    """parts - список отрезков (начало, конец); отрезки не копируются."""
    for a, b in parts:
        for i in range(a, b, size):
            yield slice(i, min(b, i + size))


def grad_loss(X, r, v, parts):
    """Градиент и сумма ошибок по всем столбцам (базовые + 66)."""
    g, L, v = np.zeros(X.shape[1]), 0.0, v.astype(np.float32)
    for c in chunks(parts):
        e = K * (X[c] @ v).astype(float); p = 1 / (1 + np.exp(-e))
        L += (np.logaddexp(0, e) - r[c] * e).sum(); g += K * (X[c].T @ (p - r[c]).astype(np.float32))
    return g, L


def hessian(X, v, parts):
    H, v = np.zeros((X.shape[1],) * 2), v.astype(np.float32)
    for c in chunks(parts):
        e = K * (X[c] @ v); p = 1 / (1 + np.exp(-e))
        y = X[c] * (K * np.sqrt(p * (1 - p)))[:, None].astype(np.float32); H += (y.T @ y).astype(float)
    return H


def fit(X, r, m, lam, H, z=None, parts=None, tol=1e-3, it=60):
    """Метод Ньютона с одной матрицей H (посчитана рядом с решением); градиент точный.
    Остановка: половина g' H^-1 g (оценка оставшегося снижения суммы ошибок) меньше tol."""
    parts = parts or [(0, len(r))]
    D = lam * m.prec; A = m.B.T @ H @ m.B + np.diag(D); C = np.linalg.cholesky(A + 1e-9 * np.eye(len(D)))
    z = m.z0.copy() if z is None else z.copy()
    def f(z):
        g, L = grad_loss(X, r, m.B @ z, parts)
        return m.B.T @ g + D * (z - m.z0), L + .5 * (D * (z - m.z0) ** 2).sum()
    g, J = f(z)
    for _ in range(it):
        s = np.linalg.solve(C.T, np.linalg.solve(C, g)); dec = .5 * g @ s
        if dec < tol: return z, dec
        t = 1.0
        while True:
            z2 = z - t * s; g2, J2 = f(z2)
            if J2 <= J - 1e-4 * t * g @ s + 1e-9 * abs(J): break   # условие Армихо
            t /= 2
            if t < 1e-4: return z, dec
        z, g, J = z2, g2, J2
    return z, dec


def loss(X, r, v):
    e = K * (X @ v.astype(np.float32)).astype(float)
    return np.logaddexp(0, e) - r * e


def contrast(t):
    """Вектор c длины 66: T = c @ M, М (52)."""
    l, m, h = POINTS[t]; c = np.zeros(NM); o = OFF[t]
    c[o + m] += 1 / (m - l) + 1 / (h - m); c[o + l] -= 1 / (m - l); c[o + h] -= 1 / (h - m)
    return c


def holm(p):
    o = np.argsort(p); out = np.empty(len(p)); run = 0
    for i, j in enumerate(o):
        run = max(run, min(1, (len(p) - i) * p[j])); out[j] = run
    return out

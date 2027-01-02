"""Разведка: цены фигур по одному счёту фигур, как у Томашева и др. (2020), формулы (16)-(17) там; плюс логистическая ошибка этой статьи.
piece_values.py > research/article/piece_values.txt   Данные - те же пять наборов партий, что и при подборе."""
import csv, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]; X, r, g, off = [], [], [], 0
for f in ("", 2, 3, 4, 5):
    m = 0
    for z in csv.DictReader(open(R / f"data/selfplay{f}.csv")):
        b, side = z["fen"].split()[:2]; s = 1 if side == "w" else -1
        X.append([s] + [b.count(c) - b.count(c.lower()) for c in "PNBRQ"]); r.append(float(z["result"])); k = int(z["game"]); m = max(m, k); g.append(off + k)
    off += m + 1
X, r = np.array(X, float), np.array(r); g = np.unique(np.array(g), return_inverse=True)[1]; z = 2 * r - 1
def report(t, V, n):
    v = t[1:] / t[1]; se = []
    for j in range(1, 6): a = np.zeros(6); a[j] = 1 / t[1]; a[1] -= t[j] / t[1] ** 2; se.append(1.96 * np.sqrt(a @ V @ a))
    print(f"{n}: " + "  ".join(f"{c} {x:.2f} ± {s:.2f}" for c, x, s in zip("пешка конь слон ладья ферзь".split(), v, se)), f" право хода {t[0] / t[1]:+.2f}")
def sandwich(Z, H): U = np.zeros((g.max() + 1, 6)); np.add.at(U, g, Z); A = np.linalg.inv(H); return A @ (U.T @ U) @ A
def logistic(X, r):
    t = np.zeros(6)
    for _ in range(40): p = 1 / (1 + np.exp(-X @ t)); H = (X * (p * (1 - p))[:, None]).T @ X; d = np.linalg.solve(H, X.T @ (p - r)); t -= d
    assert abs(d).max() < 1e-9; return t, X * (p - r)[:, None], H
t, G, H = logistic(X, r); print("позиций", len(r), "партий", g.max() + 1); report(t, sandwich(G, H), "логарифмическая ошибка")
t = t / 2                                                      # tanh(u) = 2 sigma(2u) - 1
for _ in range(100):
    u = X @ t; h = np.tanh(u); J = (1 - h * h)[:, None] * X; e = h - z; H = J.T @ J; d = np.linalg.solve(H, J.T @ e); t = t - d   # Гаусс - Ньютон
    if abs(d).max() < 1e-10: break
else: raise SystemExit("не сошлось")
H2 = H - (X * (2 * h * (1 - h * h) * e)[:, None]).T @ X; report(t, sandwich(J * e[:, None], H2), "квадратичная ошибка, tanh (как у Томашева и др.)")
print("AlphaZero, классические шахматы, таблица 6 там: пешка 1  конь 3.05  слон 3.33  ладья 5.63  ферзь 9.5")

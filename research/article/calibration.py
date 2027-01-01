"""Калибровка на новых партиях движка с собой: p = sigma(a + b*k*E), верная модель даёт a = 0, b = 1. Посчитано после P1-P4, разведка.
calibration.py КЭШ > research/article/calibration.txt   (веса: версия 1.4 и полная версия P2; контроли A, C, D не участвовали в подборе)"""
import csv, json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "research/P2")]; sys.dont_write_bytecode = True
import numpy as np
from groups import data, K, W14, ACT, SP, cluster
key = lambda z: " ".join(z["fen"].split()[:4]); old = {key(z) for f in SP for z in csv.DictReader(open(f))}; W = {"1.4": W14[ACT], "полная версия P2": np.array(json.load(open(R / "research/P2/weights.json"))[0])}
for name, f, c in (("A", sys.argv[2], "cal-a.npz"), ("C", "data/p3/control_c.csv", "p3-c.npz"), ("D", "data/p2/control_d.csv", "p2-d.npz")):
    q = np.array([key(z) not in old for z in csv.DictReader(open(R / f))]); X, r, g, _ = data([R / f], f"{sys.argv[1]}/{c}"); X, r = X[q], r[q]; g = np.unique(g[q], return_inverse=True)[1]
    for v, w in W.items():
        e = K * (X @ w); Z = np.c_[np.ones(len(e)), e]; t = np.array([0., 1.])
        for _ in range(20): p = 1 / (1 + np.exp(-Z @ t)); H = (Z * (p * (1 - p))[:, None]).T @ Z; t -= np.linalg.solve(H, Z.T @ (p - r))
        U = np.zeros((g.max() + 1, 2)); np.add.at(U, g, Z * (p - r)[:, None]); V = np.linalg.inv(H); V = V @ (U.T @ U) @ V; s = 1.96 * np.sqrt(np.diag(V))
        print(f"контроль {name}, веса {v}: позиций {len(e)}, партий {g.max() + 1}; сдвиг {t[0]:+.3f} ± {s[0]:.3f}, наклон {t[1]:.3f} ± {s[1]:.3f}")
        if name == "D" and v != "1.4":
            E, p = e / K, 1 / (1 + np.exp(-e)); b = [-1e9, -600, -300, -150, -50, 50, 150, 300, 600, 1e9]
            for lo, hi in zip(b, b[1:]): i = (E >= lo) & (E < hi); m, se = cluster((r - p)[i], g[i]); print(f"   от {lo:.0f} до {hi:.0f}: позиций {i.sum()}, в партиях {r[i].mean():.3f}, модель {p[i].mean():.3f}, разность {m:+.3f} ± {1.96 * se:.3f}")

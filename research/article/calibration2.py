"""Разведка после P1-P4: диаграмма надёжности, поправка уверенности одним числом, общий подбор 500 весов, цены фигур по одному счёту фигур.
calibration2.py КЭШ > research/article/calibration2.txt   (кэш признаков: cal-a, p3-c, p2-d, p4-all)"""
import csv, json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "research/P2"), str(R / "tools")]; sys.dont_write_bytecode = True
import numpy as np
from groups import data, K, W14, ACT, SP, T, cluster
S = sys.argv[1]; key = lambda z: " ".join(z["fen"].split()[:4]); old = {key(z) for f in SP for z in csv.DictReader(open(f))}
def weights(f): keep, T.EVAL = T.EVAL, R / "docs" / f; w = T.read_weights()[0]; T.EVAL = keep; return w[ACT]
def fit(Z, r, g, offs=0.):
    """Логистическая регрессия без штрафа; погрешность по партиям."""
    t = np.zeros(Z.shape[1])
    for _ in range(30): p = 1 / (1 + np.exp(-Z @ t)); H = (Z * (p * (1 - p))[:, None]).T @ Z; d = np.linalg.solve(H, Z.T @ (p - r)); t -= d
    assert np.abs(d).max() < 1e-9
    U = np.zeros((g.max() + 1, Z.shape[1])); np.add.at(U, g, Z * (p - r)[:, None]); V = np.linalg.inv(H); return t, V @ (U.T @ U) @ V
L = lambda e, r: np.logaddexp(0, e) - r * e
V = {"1.2": weights("eval_before_shape.cpp"), "общий подбор 500": weights("eval_joint_rejected.cpp"), "1.4": W14[ACT]}
print("разность 1.2 и 1.4 в весах:", int((V["1.2"] != V["1.4"]).sum()), "; общего подбора и 1.2:", int((V["1.2"] != V["общий подбор 500"]).sum()))
B, out = {}, {}
for name, f, c in (("A", "data/p1/control_a.csv", "cal-a.npz"), ("C", "data/p3/control_c.csv", "p3-c.npz"), ("D", "data/p2/control_d.csv", "p2-d.npz")):
    q = np.array([key(z) not in old for z in csv.DictReader(open(R / f))]); X, r, g, _ = data([R / f], f"{S}/{c}"); X, r = X[q], r[q]; g = np.unique(g[q], return_inverse=True)[1]
    e = {v: K * (X @ w) for v, w in V.items()}; b = {v: fit(x[:, None], r, g)[0][0] for v, x in e.items()}
    if name == "A": B = b; print("наклон без сдвига, найден на A:", {v: round(float(x), 4) for v, x in B.items()})
    else:
        d, se = cluster(L(B["1.4"] * e["1.4"], r) - L(e["1.4"], r), g); print(f"контроль {name}: поправка наклона с A меняет ошибку 1.4 на {d:+.6f} ± {1.96 * se:.6f} (ошибка до {L(e['1.4'], r).mean():.6f})")
    a, c_ = e["1.2"], e["общий подбор 500"]
    for t, u, v in (("как есть", c_, a), ("у обоих наклон подогнан на этом же контроле", b["общий подбор 500"] * c_, b["1.2"] * a)):
        d, se = cluster(L(u, r) - L(v, r), g); print(f"контроль {name}: общий подбор минус 1.2, {t}: {d:+.6f} ± {1.96 * se:.6f}", {v: round(float(x), 3) for v, x in b.items()} if t != "как есть" else "")
    p = 1 / (1 + np.exp(-e["1.4"])); i = np.minimum((p * 10).astype(int), 9); rows = []
    for m in range(10): s = i == m; d, se = cluster((r - p)[s], g[s]); rows.append([int(s.sum()), float(p[s].mean()), float(r[s].mean()), float(1.96 * se)])
    ece = sum(n * abs(y - x) for n, x, y, _ in rows) / len(r); out[name] = rows; print(f"контроль {name}: ECE (10 равных интервалов) {ece:.4f}, наибольшее расхождение {max(abs(y - x) for _, x, y, _ in rows):.4f}")
    for n, x, y, s in rows: print(f"   позиций {n:6d} модель {x:.3f} в партиях {y:.3f} ± {s:.3f}")
json.dump(out, open(R / "research/article/reliability.json", "w"))

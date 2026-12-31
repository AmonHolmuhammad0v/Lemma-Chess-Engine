"""P3, проверка к математике 37.2 (после матча, на итоги не влияет): веса, поставленные в ноль, - действительно минимум
при условии >= 0? Нужно: производная J по нулевым весам >= 0, по остальным около 0. check_kkt.py КЭШ"""
import json, sys
import numpy as np
from phase import R, SP, MOB, N, NAMES, K, data, two, prior
X, r, g, ph = data(SP, f"{sys.argv[1]}/p4-all.npz"); W = json.load(open(R / "research/P3/weights.json")); Y = two(X, ph)
w = np.array(W["two"]); w0, s = prior(np.array(W["sd"]), 2); G = (w - w0) / s ** 2
for i in range(0, len(Y), 50000): x = Y[i:i + 50000]; G += K * x.T @ (1 / (1 + np.exp(-K * (x @ w))) - r[i:i + 50000])
mob = [*MOB, *range(N, N + 4)]; zero = [k for k in mob if w[k] == 0]; free = np.setdiff1d(np.arange(len(w)), zero)
for k in zero: print("вес 0:", NAMES[(k - N) if k >= N else k - 6], "эндшпиль" if k >= N else "дебют", f"производная {G[k]:+.3f}")
print(f"остальные веса: наибольшая |производная| * масштаб {abs(G[free] * s[free]).max():.4f}")

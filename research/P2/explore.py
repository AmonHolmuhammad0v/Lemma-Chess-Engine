"""P2, после результата: перепроверка главного числа другой программой и разведка. На итог по протоколу не влияет.
explore.py КЭШ > research/P2/explore.txt"""
import glob, json, math, re, sys
from collections import Counter, defaultdict
import numpy as np
from groups import *
C = json.load(open(R / "research/P2/confirm.json")); dL, sL, mu, se = (np.array(C[k]) for k in ("dL", "sL", "score", "se")); dE = np.array([elo(m) for m in mu]); LP = np.array(C["dLpawns"])
# 1. Счёт и Спирмен заново: счёт прямым подсчётом строк, rho как обычная корреляция рангов
for j in range(12):
    c = Counter(tuple(l.split(" ", 2)[:2]) for f in glob.glob(str(R / f"data/p2/full-no{j + 1:02}-*.txt")) for l in open(f))
    assert [c["new", "1-0"] + c["old", "0-1"], sum(v for k, v in c.items() if k[1] == "1/2-1/2"), c["new", "0-1"] + c["old", "1-0"]] == C["wdl"][j], c
ra, rb = ([sorted(v).index(x) for x in v] for v in (dL.tolist(), dE.tolist())); print(f"счёт 12 матчей совпал; rho другой формулой {np.corrcoef(ra, rb)[0, 1]:.3f}; ранги ошибки {[12 - x for x in ra]}, ранги силы {[12 - x for x in rb]}")
rng = np.random.default_rng(21); P = np.array([spearman(np.arange(12), rng.permutation(12)) for _ in range(400000)]); print(f"случайный порядок даёт rho не ниже этого в {(P >= spearman(dL, dE) - 1e-9).mean():.1e} случаев")
# 2. Насколько rho держится при погрешностях измерений
b = np.array([spearman(dL + rng.normal(size=12) * sL, mu + rng.normal(size=12) * se) for _ in range(40000)]); print(f"rho, если добавить ещё раз погрешности обоих измерений: середина {np.median(b):.2f}, 95% от {np.quantile(b, .025):.2f} до {np.quantile(b, .975):.2f}; ниже порога {100 * (b < RHO).mean():.1f}%")
# 3. Размер связи
print(f"обычная корреляция {np.corrcoef(dL, dE)[0, 1]:.2f}; Эло на 0,001 ошибки:", *(f"{j + 1}: {dE[j] / dL[j] / 1e3:.0f}" for j in range(12)))
for name, i in (("семь малых групп (ошибка < 0,001)", np.flatnonzero(dL < 1e-3)), ("пять больших", np.flatnonzero(dL >= 1e-3))): print(f"{name}: {[int(k) + 1 for k in i]}, rho {spearman(dL[i], dE[i]):.2f}, средняя потеря {dE[i].mean():.1f} Эло")
# 4. Скорость: третий замер
sp = np.array([float(x) for x in re.findall(r"no\d+ к полной ([+-][\d.]+)%, по", (R / "research/P2/speed.txt").read_text())]); assert len(sp) == 12
for q in (1, 2): print(f"поправка на скорость, {q} Эло за 1%: rho {spearman(dL, dE + q * sp):.3f}")
n = np.array([len(i) for i in G]); print(f"число весов группы против ошибки: rho {spearman(n + np.arange(12) * 1e-6, dL):.2f}, против силы {spearman(n + np.arange(12) * 1e-6, dE):.2f}")
# 5. М, (63): потеря на данных подбора по одному гессиану полной версии
X, r, g, ph = data(SP, f"{sys.argv[1]}/p4-all.npz"); w0, s = prior(X[:, MOB].std(0), 1); W = np.array(json.load(open(R / "research/P2/weights.json"))); D = 1 / s ** 2
_, H = newton(X, r, W[0] * 0 + w0, s, np.ones(N, bool)); V = np.linalg.inv(H)
J = lambda w: sum(loss(X[i:i + 50000], r[i:i + 50000], w).sum() for i in range(0, len(X), 50000)) + .5 * (D * (w - w0) ** 2).sum()
J0 = J(W[0])
for j in range(12): q = W[0][G[j]]; print(f"{j + 1:2} рост суммы ошибок при подборе: настоящий {J(W[j + 1]) - J0:8.1f}, по формуле (63) {.5 * q @ np.linalg.solve(V[np.ix_(G[j], G[j])], q):8.1f}")

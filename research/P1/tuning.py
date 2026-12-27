"""Шаг 3 протокола: выбор lambda, alpha, beta на наборе настройки (5 частей по партиям) и итоговые веса."""
import json, time
from p1lib import *
X, r, g, src = load("tune"); N = len(r); t0 = time.time()
fold = np.random.default_rng(2700).integers(0, 5, g.max() + 1)[g]
o = np.argsort(fold, kind="stable"); X, r, g, fold = X[o], r[o], g[o], fold[o]   # части идут подряд
cut = np.r_[0, np.cumsum(np.bincount(fold))]
S0 = np.cov(X[::7, NB:].T.astype(float)); np.save(TMP / "sd_mob.npy", S0)
F = {"без подвижности": None, **shapes(), "таблица": "таблица"}
M = {k: Model(v, S0) for k, v in F.items()}
# Опорная точка для матрицы Ньютона: таблица на всех данных
part = [(cut[j], cut[j + 1]) for j in range(5)]; m = M["таблица"]; allv = m.B @ m.z0
for _ in range(2):
    z, dec = fit(X, r, m, 100, hessian(X, allv, part), tol=.1); allv = m.B @ z
    print("опорная точка", round(dec, 5), f"{time.time()-t0:.0f} c", flush=True)
Hs = [hessian(X, allv, [q]) for q in part]
R = {k: {} for k in M}
for j in range(5):
    tr, H = [part[i] for i in range(5) if i != j], sum(Hs[i] for i in range(5) if i != j)
    for k, m in M.items():
        z = None
        for lam in LAMBDAS:
            z, dec = fit(X, r, m, lam, H, z, tr, tol=.02)
            R[k].setdefault(lam, []).append(float(loss(X[cut[j]:cut[j + 1]], r[cut[j]:cut[j + 1]], m.B @ z).sum()))
    print("часть", j, f"{time.time()-t0:.0f} c", flush=True)
H = sum(Hs); out, W = {}, {}
for k, m in M.items():
    cv = {lam: sum(v) / N for lam, v in R[k].items()}; lam = min(cv, key=cv.get)
    z, dec = fit(X, r, m, lam, H, tol=1e-3)
    W[k] = m.B @ z; out[k] = {"lambda": lam, "ошибка": cv[lam], "по lambda": cv, "остаток": dec,
                              "веса формы": (m.G @ z[NB:]).round(3).tolist() if k == "таблица" else [float(m.G[OFF[t] + 1, i] * z[NB + i] / F[k](1.)) for i, t in enumerate(OFF)] if F[k] else []}
    print(f"{k:18} lambda {lam:5} ошибка {cv[lam]:.6f} остаток {dec:.1e}", flush=True)
np.savez(ROOT / "research/P1/weights_tuning.npz", **{k: v for k, v in W.items()})
one = [k for k in M if k not in ("без подвижности", "таблица")]
best = min(one, key=lambda k: out[k]["ошибка"]); print("лучшая форма с одним числом на фигуру:", best)
json.dump({"лучшая форма": best, "модели": out}, open(ROOT / "research/P1/tuning.json", "w"), ensure_ascii=False, indent=1)

# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Разведка (раздел 7 протокола): показатель степени alpha как параметр подбора. Метод Гаусса-Ньютона по всем весам
и alpha сразу, погрешность по партиям. Дополнительно: T только на позициях с пешками.
   explore_alpha.py A | tune"""
from p1lib import *
S0 = np.load(TMP / "sd_mob.npy"); LAM = 1.0
def phase(files):
    v = {"n": 1, "b": 1, "r": 2, "q": 4}; F = [q["fen"].split()[0].lower() for f in files for q in csv.DictReader(open(f))]
    return np.array([min(24, sum(v.get(c, 0) for c in f)) for f in F]) / 24, np.array(["p" in f for f in F])
def shape(al):
    """al: 4 x блоки. Матрица G и её производная по alpha."""
    nb = al.shape[1]; G = np.zeros((NM * nb, 4 * nb)); D = G.copy()
    for b in range(nb):
        for j, t in enumerate(OFF):
            n = np.arange(1, SIZE[t], dtype=float); s = slice(NM * b + OFF[t] + 1, NM * b + OFF[t] + SIZE[t]); G[s, 4 * b + j] = n ** al[j, b]; D[s, 4 * b + j] = n ** al[j, b] * np.log(n)
    return G, D
def fit_alpha(X, r, g, tie, nb=1):
    """tie(a) -> таблица 4 x nb показателей; A - её (постоянная) производная по a."""
    k = tie(None); A = np.array([tie(e) for e in np.eye(k)]).reshape(k, 4, nb); a = np.full(k, .5); nx = X.shape[1]
    u = np.concatenate([[8., 8, 8, 4]] * nb); z = np.r_[start_weights(), u]; full = [(0, len(r))]
    scale = np.concatenate([[TAU / max(np.sqrt(q @ S0 @ q), FLOOR) for q in shape(np.full((4, 1), .5))[0].T]] * nb)
    prec = LAM / np.r_[T.SCALE[BASE], scale] ** 2; z0 = np.r_[start_weights(), np.zeros(4 * nb)]
    def vec(z, a): G, _ = shape(np.tensordot(a, A, 1)); return np.r_[z[:NB], G @ z[NB:]]
    def J(z, a): return float(loss(X, r, vec(z, a)).sum() + .5 * (prec * (z - z0) ** 2).sum())
    cur = J(z, a)
    for it in range(40):
        G, D = shape(np.tensordot(a, A, 1)); M = np.zeros((nx, NB + 4 * nb + k)); M[:NB, :NB] = np.eye(NB); M[NB:, NB:NB + 4 * nb] = G
        for i in range(k): M[NB:, NB + 4 * nb + i] = D @ (z[NB:] * A[i].T.ravel())
        v = vec(z, a); gr = M.T @ grad_loss(X, r, v, full)[0] + np.r_[prec * (z - z0), np.zeros(k)]
        if it % 3 == 0 or dec < 1: H = hessian(X, v, full)
        I = np.linalg.inv(M.T @ H @ M + np.diag(np.r_[prec, np.zeros(k)]) + 1e-9 * np.eye(M.shape[1])); s = I @ gr; dec = .5 * gr @ s
        if dec < 1e-3: break
        t = 1.0
        while True:
            z2, a2 = z - t * s[:len(z)], np.clip(a - t * s[len(z):], .01, 4); new = J(z2, a2)
            if new < cur or t < 1e-3: break
            t /= 2
        z, a, cur = z2, a2, new
    p = 1 / (1 + np.exp(-K * (X @ v.astype(np.float32)).astype(float))); U = (X @ (M @ I[:, -k:]).astype(np.float32)) * (K * (r - p))[:, None]
    _, gi = np.unique(g, return_inverse=True); se = np.sqrt((np.array([np.bincount(gi, U[:, i]) for i in range(k)]) ** 2).sum(1))
    return a, se, float(loss(X, r, v).mean()), dec, v
common = lambda e: 1 if e is None else np.full((4, 1), e[0])
piece = lambda e: 4 if e is None else np.asarray(e)[:, None]
stage = lambda e: 2 if e is None else np.tile(e, (4, 1))
common2 = lambda e: 1 if e is None else np.full((4, 2), e[0])
show = lambda n, q: print(f"{n:34}", "  ".join(f"{a:.2f} ± {1.96 * s:.2f}" for a, s in zip(q[0], q[1])), f"  ошибка {q[2]:.6f}, остаток {q[3]:.0e}", flush=True)
def with_table(X, r, g, name):
    m = Model("таблица", S0); v = m.B @ m.z0; al = [(0, len(r))]
    for _ in range(3): H = hessian(X, v, al); z, dec = fit(X, r, m, LAM, H, tol=1e-4); v = m.B @ z
    I = np.linalg.inv(m.B.T @ hessian(X, v, al) @ m.B + np.diag(LAM * m.prec)); C = np.array([np.r_[np.zeros(NB), contrast(t)] for t in OFF]); p = 1 / (1 + np.exp(-K * (X @ v.astype(np.float32)).astype(float)))
    U = (X @ ((C @ m.B @ I) @ m.B.T).T.astype(np.float32)) * (K * (r - p))[:, None]; _, gi = np.unique(g, return_inverse=True)
    se = np.sqrt((np.array([np.bincount(gi, U[:, i]) for i in range(4)]) ** 2).sum(1)); print(f"T, {name}: " + ", ".join(f"{NAMES[t]} {a:+.1f} ± {1.96 * s:.1f}" for t, a, s in zip(OFF, C @ v, se)), flush=True)
D = ROOT / "data"; name = sys.argv[1]; OLD = [D / f"selfplay{i}.csv" for i in ("", 2, 3, 4, 5)]; NEW = [D / "p1/control_a.csv"]
epd = lambda f: " ".join(f.split()[:4]); fens = lambda F: [epd(q["fen"]) for f in F for q in csv.DictReader(open(f))]
split = lambda X, ph: np.concatenate([X[:, :NB], X[:, NB:] * ph[:, None].astype(np.float32), X[:, NB:] * (1 - ph[:, None]).astype(np.float32)], 1)
def control():
    """Контроль A без позиций, совпавших с настройкой, как в confirm.py."""
    X, r, g, _ = load("A"); ph, pw = phase(NEW); old = set(fens(OLD)); q = np.array([f not in old for f in fens(NEW)]); return X[q], r[q], g[q], ph[q], pw[q]
if name == "A": X, r, g, ph, pw = control()
else: X, r, g, src = load(name); ph, pw = phase(OLD)
print(f"Набор {name}: {len(r)} позиций"); one = fit_alpha(X, r, g, common); show("один alpha", one); show("конь, слон, ладья, ферзь", fit_alpha(X, r, g, piece))
two = fit_alpha(split(X, ph), r, g, stage, 2); show("дебют, эндшпиль", two); same = fit_alpha(split(X, ph), r, g, common2, 2); show("разные веса, один alpha", same)
with_table(X, r, g, "все позиции"); with_table(X[pw], r[pw], g[pw], "есть пешки"); show("один alpha, есть пешки", fit_alpha(X[pw], r[pw], g[pw], common)); show("по фигурам, есть пешки", fit_alpha(X[pw], r[pw], g[pw], piece))
if name == "tune":
    for i in range(5): q = src == i; show(f"один alpha, набор {i + 1}", fit_alpha(X[q], r[q], g[q], common))
    v = same[4][NB:].reshape(2, NM); print("Веса u при одном alpha, эндшпиль и дебют раздельно (n = 1):", "; ".join(f"{NAMES[t]} дебют {v[0, OFF[t] + 1]:.1f}, эндшпиль {v[1, OFF[t] + 1]:.1f}" for t in OFF))
    del X; X, r, g, ph, pw = control(); a = loss(X, r, one[4]); b = loss(split(X, ph), r, same[4]); print("Веса с настройки, ошибка на A: общие", f"{a.mean():.6f}, по фазе {b.mean():.6f}")
    for n, q in (("все", pw | True), ("есть пешки", pw)): d, e = T.clustered((b - a)[q], g[q]); print(f"  по фазе - общие, {n}: {d:+.6f} ± {1.96 * e:.6f}")

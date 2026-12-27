"""Шаг 2 протокола: проверка программы на искусственных результатах, где ответ известен.
Позиции - пятый набор, результаты случайные с известной моделью. Настоящие результаты не используются."""
from p1lib import *
X, r, g, src = load("tune"); q = np.flatnonzero(src == 4); q = slice(q[0], q[-1] + 1); X, g = X[q].copy(), g[q]
S0 = np.cov(X[::7, NB:].T.astype(float)); rng = np.random.default_rng(1)
m = Model("таблица", S0); lam = 10
_, gi = np.unique(g, return_inverse=True)
truth = {"линейная": (lambda n: n, (7, 6, 4, 2.)), "корень": (np.sqrt, (16, 20, 28, 17.))}
for name, (f, w) in truth.items():
    v = np.r_[start_weights(), basis(f) @ np.array(w)]; p = 1 / (1 + np.exp(-K * (X @ v.astype(np.float32)).astype(float)))
    H = hessian(X, v, [(0, len(X))]); D = lam * m.prec; I = np.linalg.inv(m.B.T @ H @ m.B + np.diag(D))
    C = np.array([np.r_[np.zeros(NB), contrast(t)] for t in OFF]); true = C @ v; cover, est = [], []
    for s in range(100):
        # половина позиций партии получает общий жребий: позиции внутри партии зависимы
        u = np.where(rng.random(len(p)) < .5, rng.random(gi.max() + 1)[gi], rng.random(len(p)))
        y = (u < p).astype(float); z, dec = fit(X, y, m, lam, H, z=np.linalg.lstsq(m.B, v, rcond=None)[0], tol=1e-2)
        pp = 1 / (1 + np.exp(-K * (X @ (m.B @ z).astype(np.float32)).astype(float)))
        L = (C @ m.B @ I) @ m.B.T; s_ = K * (y - pp) ; U = (X @ L.T.astype(np.float32)) * s_[:, None]
        G = np.array([np.bincount(gi, U[:, i]) for i in range(4)]); se = np.sqrt((G ** 2).sum(1))
        T_ = C @ m.B @ z; est.append(T_); cover.append(np.abs(T_ - true) < 1.96 * se)
    print(name, "истинное T", true.round(3), "среднее", np.mean(est, 0).round(3), "разброс", np.std(est, 0, ddof=1).round(3), "погрешность", se.round(3), "накрытие", np.mean(cover, 0).round(2), flush=True)

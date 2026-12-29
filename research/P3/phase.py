"""P3: один или два веса подвижности (дебют и эндшпиль). Протокол: research/protocols/P3-phase.pdf.
phase.py check КЭШ ЗЕРНО      - придуманные результаты, ответ известен
phase.py equal КЭШ ПАПКА      - движок с двумя равными таблицами весов 1.4 (должен совпасть с версией 1.4)
phase.py fit КЭШ ПАПКА        - подбор двух вариантов на selfplay 1-5, исходники движков в ПАПКУ/one и ПАПКУ/two
phase.py confirm КЭШ ФАЙЛ     - гипотезы 3 и 4 на контроле C"""
import csv, json, math, shutil, sys
from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "research/P4"), str(R / "research/P1")]
import numpy as np
from rules import load, ACT, NRM, W14, T
from p1lib import start_weights, BASE, TAU, K
MOB, N = np.arange(6, 10), len(ACT); SP = [R / f"data/selfplay{i}.csv" for i in ("", 2, 3, 4, 5)]; NAMES = ("конь", "слон", "ладья", "ферзь")
TEST = ([5., 30, 10, 25], [25., 10, 40, 3])                  # разные веса для check_engine.py
assert (ACT[MOB] == MOB).all() and (np.delete(ACT, MOB) == BASE).all()


def data(files, cache):
    X, r, g, _, _ = load(files, cache)
    ph = np.array([min(24, sum({"n": 1, "b": 1, "r": 2, "q": 4}.get(z, 0) for z in q["fen"].split()[0].lower())) / 24
                   for f in files for q in csv.DictReader(open(f))], np.float32)
    return X, r, g, ph


def two(X, ph):
    """Столбцы 6-9 - дебют, последние четыре - эндшпиль."""
    Y = np.empty((len(X), N + 4), np.float32); Y[:, :N] = X; Y[:, MOB] *= ph[:, None]; Y[:, N:] = X[:, MOB] * (1 - ph[:, None]); return Y


def prior(sd, k):
    w0 = np.zeros(N); w0[np.delete(np.arange(N), MOB)] = start_weights(); s = T.SCALE[ACT].astype(float).copy(); s[MOB] = TAU / sd
    return (np.r_[w0, np.zeros(4)], np.r_[s, TAU / sd]) if k == 2 else (w0, s)


def newton(X, r, w0, s, keep, lam=1.):
    """Точный метод Ньютона по весам keep, остальные равны 0. Возвращает веса и гессиан."""
    D, w, C = lam / s ** 2, w0 * keep, [slice(i, i + 50000) for i in range(0, len(X), 50000)]; i = np.flatnonzero(keep)
    def J(w): return sum((np.logaddexp(0, e := K * (X[c] @ w)) - r[c] * e).sum() for c in C) + .5 * (D * (w - w0) ** 2).sum()
    def gh(w):
        G, H = D * (w - w0), np.diag(D)
        for c in C:
            x = X[c].astype(float); p = 1 / (1 + np.exp(-K * (x @ w))); G = G + K * x.T @ (p - r[c]); y = x * (K * np.sqrt(p * (1 - p)))[:, None]; H += y.T @ y
        return G, H
    j = J(w)
    for _ in range(40):
        G, H = gh(w); st = np.zeros(len(w)); st[i] = -np.linalg.solve(H[np.ix_(i, i)], G[i]); t = 1.
        while (n := J(w + t * st)) > j and t > 1e-6: t /= 2
        w, j = w + t * st, n
        if np.abs(t * st).max() < 1e-3: return w, H
    raise SystemExit("Ньютон не сошёлся")


def fit(X, r, w0, s, mob, nonneg):
    keep = np.ones(len(w0), bool)
    while True:
        w, H = newton(X, r, w0, s, keep); bad = [k for k in mob if w[k] < 0]
        if not nonneg or not bad: return w, H
        keep[bad] = False                                    # отрицательные веса подвижности - в ноль, остальные заново


def loss(X, r, w): e = K * (X @ w); return np.logaddexp(0, e) - r * e


def cluster(d, g):
    """Среднее по позициям и его погрешность с группировкой по партиям."""
    m = d.mean(); return m, math.sqrt((np.bincount(g, d - m) ** 2).sum()) / len(d)


def phases(X2, r, g, w0, s):
    """Гипотеза 4: эндшпиль минус дебют и погрешность (18)."""
    w, H = fit(X2, r, w0, s, [], False); U = np.zeros((g.max() + 1, len(w)))
    for i in range(0, len(X2), 50000):
        c = slice(i, i + 50000); np.add.at(U, g[c], K * X2[c] * (1 / (1 + np.exp(-K * (X2[c] @ w))) - r[c])[:, None])
    A = np.zeros((4, len(w))); A[range(4), range(N, N + 4)] = 1; A[range(4), MOB] = -1
    L = np.linalg.solve(H, A.T); return w, A @ w, np.sqrt(((U @ L) ** 2).sum(0))


def engine(out, base, mg, eg):
    """Копия движка: таблица подвижности на две фазы, код одинаков у всех вариантов."""
    out = Path(out); shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
    for q in ("src", "Makefile", "tests"): (shutil.copytree if (R / q).is_dir() else shutil.copy)(R / q, out / q)
    f = out / "src/eval.cpp"; w = np.zeros(T.N_ALL); w[ACT] = base; w[MOB] = 0; T.EVAL = f; T.write_weights(w); s = f.read_text()
    tab = lambda v: "{" + ",\n        ".join("{" + ",".join(str(round(v[t - 1] * (math.sqrt(n) - math.sqrt(NRM[t]))) if 1 <= t <= 4 else 0) for n in range(28)) + "}" for t in range(6)) + "}"
    def sub(a, b):
        nonlocal s; assert s.count(a) == 1, a; s = s.replace(a, b)
    a, b = s.index("struct MobilityTable {"), s.index("const MobilityTable MOBILITY_TABLE;")
    s = s[:a] + f"// P3: готовые значения для дебюта [0] и эндшпиля [1].\nstruct MobilityTable {{\n    int value[2][6][28] = {{{tab(mg)},\n        {tab(eg)}}};\n}};\n" + s[b:]
    sub("    int attackers = 0, units = 0;\n", "    int attackers = 0, units = 0, mobMg = 0, mobEg = 0;\n")
    sub("            terms[MOBILITY] += MOBILITY_TABLE.value[pt][popcount(attacks & available)];\n",
        "            const int moves = popcount(attacks & available);\n            mobMg += MOBILITY_TABLE.value[0][pt][moves];\n            mobEg += MOBILITY_TABLE.value[1][pt][moves];\n")
    sub("    if (attackers >= 2)\n", "    terms[MOBILITY] += (mobMg * phase + mobEg * (PHASE_MAX - phase)) / PHASE_MAX;\n    if (attackers >= 2)\n")
    for q in ("WEIGHT", "NORMAL"): sub(f"const double MOBILITY_{q}[6]", f"[[maybe_unused]] const double MOBILITY_{q}[6]")
    f.write_text(s)


if __name__ == "__main__":
    mode, cache = sys.argv[1:3]
    if mode == "equal": engine(sys.argv[3], W14[ACT], W14[MOB], W14[MOB])
    if mode == "differ": engine(sys.argv[3], W14[ACT], *TEST)
    if mode == "check":
        X, r, g, ph = data(SP, f"{cache}/p4-all.npz"); rng = np.random.default_rng(int(sys.argv[3])); i = np.isin(g, rng.permutation(g.max() + 1)[:9000]); X, ph = X[i], ph[i]
        g = np.unique(g[i], return_inverse=True)[1]; sd = X[:, MOB].std(0); Y = two(X, ph); z, better = [], []
        half = g < 4500                                       # подбор на половине партий, гипотеза 3 на другой
        for k in range(6):
            diff = np.zeros(4) if k % 2 else np.array([-8., 6, 12, -10]); w = np.r_[W14[ACT], W14[MOB] + diff / 2]; w[MOB] -= diff / 2
            p = 1 / (1 + np.exp(-K * (Y @ w))); y = (rng.random(len(p)) < p).astype(float)
            _, d, se = phases(Y, y, g, *prior(sd, 2)); z.append((d - diff) / se)
            a, _ = fit(X[half], y[half], *prior(sd, 1), MOB, True); b, _ = fit(Y[half], y[half], *prior(sd, 2), [*MOB, *range(N, N + 4)], True)
            m, e = cluster(loss(Y[~half], y[~half], b) - loss(X[~half], y[~half], a), g[~half] - 4500); better.append((k % 2, m, e))
        z = np.array(z); print("z по фигурам (СКО):", np.sqrt((z ** 2).mean(0)).round(2), "вне 2,50:", (abs(z) > 2.498).sum(), "из", z.size)
        print("гипотеза 3, фазы различаются:", *(f"{1e5 * m:+.0f}±{196e3 * e:.0f}" for q, m, e in better if not q), "| одинаковы:", *(f"{1e5 * m:+.0f}±{196e3 * e:.0f}" for q, m, e in better if q), "(x 1e-5)")
    if mode == "fit":
        X, r, g, ph = data(SP, f"{cache}/p4-all.npz"); sd = X[:, MOB].std(0); a, _ = fit(X, r, *prior(sd, 1), MOB, True)
        b, _ = fit(two(X, ph), r, *prior(sd, 2), [*MOB, *range(N, N + 4)], True)
        json.dump({"sd": sd.tolist(), "one": a.tolist(), "two": b.tolist()}, open(R / "research/P3/weights.json", "w"))
        engine(f"{sys.argv[3]}/one", a, a[MOB], a[MOB]); engine(f"{sys.argv[3]}/two", b[:N], b[MOB], b[N:])
        print("один:", dict(zip(NAMES, a[MOB].round(1)))); print("два, дебют:", dict(zip(NAMES, b[MOB].round(1))), "эндшпиль:", dict(zip(NAMES, b[N:].round(1))))
    if mode == "confirm":
        old = {" ".join(q["fen"].split()[:4]) for f in SP for q in csv.DictReader(open(f))}; q = [" ".join(z["fen"].split()[:4]) not in old for z in csv.DictReader(open(sys.argv[3]))]
        X, r, g, ph = data([sys.argv[3]], f"{cache}/p3-c.npz"); q = np.array(q); X, r, ph = X[q], r[q], ph[q]; g = np.unique(g[q], return_inverse=True)[1]; Y = two(X, ph)
        W = json.load(open(R / "research/P3/weights.json")); a, b = np.array(W["one"]), np.array(W["two"])
        print(f"контроль C: позиций {len(X)}, партий {g.max() + 1}, убрано повторов {(~q).sum()}")
        m, e = cluster(loss(Y, r, b) - loss(X, r, a), g); print(f"гипотеза 3: два минус один {m:+.6f} [{m - 1.96 * e:+.6f}, {m + 1.96 * e:+.6f}]", "подтверждена" if m + 1.96 * e < 0 else "не подтверждена")
        w, d, se = phases(Y, r, g, *prior(np.array(W["sd"]), 2))
        for t in range(4): print(f"гипотеза 4, {NAMES[t]}: дебют {w[MOB[t]]:.1f}, эндшпиль {w[N + t]:.1f}, разность {d[t]:+.1f} ± {2.498 * se[t]:.1f}", "подтверждена" if abs(d[t]) > 2.498 * se[t] else "не подтверждена")

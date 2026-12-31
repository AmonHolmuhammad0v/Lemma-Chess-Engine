"""P2: какие группы признаков дают силу. Протокол: research/protocols/P2-groups.pdf.
groups.py check КЭШ         - придуманные результаты, ответ известен
groups.py fit КЭШ ПАПКА     - подбор 13 версий на selfplay 1-5, исходники движков в ПАПКУ/{full,no01..no12}
groups.py engines ПАПКА     - оценка собранных движков против формулы
groups.py confirm КЭШ ФАЙЛ  - гипотезы 1-3: матчи data/p2 и контроль D"""
import csv, glob, json, math, re, shutil, subprocess, sys
from collections import defaultdict
from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "research/P3")]; sys.dont_write_bytecode = True
import numpy as np
from phase import ACT, NRM, W14, T, K, SP, MOB, N, data, prior, newton, loss, cluster
A, B, C, D = T.N_BASIC, T.N_PST, T.N_PASSED, T.N_PAWNS       # начала блоков в полном списке весов
GROUPS = [("проходные пешки", [*range(B, C), *range(D + 16, D + 20)]), ("таблицы полей фигур", range(A, A + 320)), ("подвижность", range(6, 10)), ("угрозы", range(D + 8, D + 16)),
          ("право хода", range(D, D + 2)), ("атака на короля", range(C, C + 2)), ("пара слонов", [5]), ("укрытие короля", range(C + 2, C + 6)), ("пешечная структура", range(D + 20, D + 30)),
          ("таблицы полей короля", range(A + 320, B)), ("ладьи на открытых линиях", range(D + 2, D + 6)), ("форпосты", range(D + 6, D + 8))]
G = [np.searchsorted(ACT, np.array([*q])) for _, q in GROUPS]; G_ = np.sort(np.concatenate(G))
assert (G_ == np.arange(5, N)).all() and all((ACT[i] == np.array([*q])).all() for i, (_, q) in zip(G, GROUPS)) and [len(i) for i in G] == [20, 320, 4, 8, 2, 2, 1, 4, 10, 128, 4, 2]
RHO = 0.587


def fits(X, r, w0, s, which=range(13)):
    """Нулевая строка - полная версия, строка j - без группы j."""
    out = np.zeros((13, N))
    for j in which:
        keep = np.ones(N, bool)
        if j: keep[G[j - 1]] = False
        out[j] = newton(X, r, w0, s, keep)[0]; print("подбор", j, end=" ", flush=True, file=sys.stderr)
    return out


def pairs(files):
    """Доля очков новой версии по парам дебютов, как в research/P3/matches.py."""
    P, c = defaultdict(list), [0, 0, 0]
    for f in files:
        for l in open(f):
            tag, r, mv = l.split(" ", 2); s = {"1-0": 1, "0-1": 0}.get(r, .5); s = s if tag == "new" else 1 - s
            P[f, " ".join([w for w in mv.split() if not w.rstrip(".").isdigit()][:8])].append(s); c[int(2 - 2 * s)] += 1
    m = np.array([sum(v) / len(v) for v in P.values()]); return m.mean(), m.std(ddof=1) / math.sqrt(len(m)), c


elo = lambda p: 400 * math.log10(p / (1 - p))
rank = lambda a: np.argsort(np.argsort(a))
def spearman(a, b): n = len(a); return 1 - 6 * ((rank(a) - rank(b)) ** 2).sum() / (n * (n * n - 1))


def holm(z):
    """Двусторонние p с поправкой Холма."""
    p = np.array([math.erfc(abs(q) / 2 ** .5) for q in z]); out, run = np.empty(len(p)), 0
    for i, k in enumerate(np.argsort(p)): run = max(run, min(1, p[k] * (len(p) - i))); out[k] = run
    return out


def verdict(a, b): v = spearman(a, b); return v, "подтверждена" if v >= RHO else "обратная связь" if v <= -RHO else "не доказана"


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "check":
        mu, se, c = pairs(sorted(glob.glob(str(R / "data/p3/two-one-*.txt")))); print(f"матч P3 этой программой: {c}, {elo(mu):+.1f} [{elo(mu - 1.96 * se):+.1f}, {elo(mu + 1.96 * se):+.1f}]")
        rng = np.random.default_rng(20); n = 200000; q = np.array([spearman(np.arange(12), rng.random(12)) for _ in range(n)]); print(f"порог {RHO}: случайно выше {100 * (q >= RHO).mean():.2f}%, ниже минуса {100 * (q <= -RHO).mean():.2f}%")
        z = rng.normal(size=(20000, 12)); print(f"Холм без настоящих эффектов: хоть одна ошибка в {100 * np.mean([(holm(v) < .05).any() for v in z]):.1f}% случаев")
        X, r, g, ph = data(SP, f"{sys.argv[2]}/p4-all.npz"); i = np.isin(g, rng.permutation(g.max() + 1)[:16000]); X = X[i]; g = np.unique(g[i], return_inverse=True)[1]; w0, s = prior(X[:, MOB].std(0), 1)
        w = np.r_[W14[ACT]]; none = [2, 7, 9]                 # у групп 3, 8 и 10 придуманной пользы нет
        for k in none: w[G[k]] = 0
        y = (rng.random(len(X)) < 1 / (1 + np.exp(-K * (X @ w)))).astype(float); h = g < 8000; W = fits(X[h], y[h], w0, s); print(file=sys.stderr)
        for j in range(1, 13):
            m, e = cluster(loss(X[~h], y[~h], W[j]) - loss(X[~h], y[~h], W[0]), g[~h] - 8000); print(f"{j:2} {GROUPS[j - 1][0]:26} {1e5 * m:+7.1f} ± {196e3 * e:.1f}", "(пользы нет)" if j - 1 in none else "")
    if mode == "fit":
        X, r, g, ph = data(SP, f"{sys.argv[2]}/p4-all.npz"); W = fits(X, r, *prior(X[:, MOB].std(0), 1)); json.dump(W.tolist(), open(R / "research/P2/weights.json", "w"))
        for j in range(13):
            out = Path(sys.argv[3]) / (f"no{j:02}" if j else "full"); shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
            for q in ("src", "Makefile", "tests"): (shutil.copytree if (R / q).is_dir() else shutil.copy)(R / q, out / q)
            w = np.zeros(T.N_ALL); w[ACT] = W[j]; T.EVAL = out / "src/eval.cpp"; T.write_weights(w); back = T.read_weights()[0]
            assert np.abs(back - w).max() <= .51 and (j == 0 or (back[ACT][G[j - 1]] == 0).all())
    if mode == "engines":
        rows = [q["fen"] for f in SP for q in csv.DictReader(open(f))][::231][:3000]; X = np.array([T.features((f, NRM))[ACT] for f in rows]); W = np.array(json.load(open(R / "research/P2/weights.json")))
        for j in range(13):
            o = subprocess.run([f"{sys.argv[2]}/" + (f"no{j:02}" if j else "full") + "/engine"], input="".join(f"position fen {f}\neval\n" for f in rows) + "quit\n", text=True, capture_output=True).stdout
            v = np.array([int(x) for x in re.findall(r"total \(white's view\): (-?\d+)", o)]); d = np.abs(v - X @ W[j]); print(f"{j:2} отличие от формулы: среднее {d.mean():.2f}, наибольшее {d.max():.1f} сотых пешки; разброс оценки {v.std():.0f}")
    if mode == "confirm":
        key = lambda z: " ".join(z["fen"].split()[:4]); old = {key(z) for f in SP for z in csv.DictReader(open(f))}; Q = list(csv.DictReader(open(sys.argv[3]))); q = np.array([key(z) not in old for z in Q])
        X, r, g, ph = data([sys.argv[3]], f"{sys.argv[2]}/p2-d.npz"); pw = np.array(["p" in z["fen"].split()[0].lower() for z in Q])[q]; X, r = X[q], r[q]; g = np.unique(g[q], return_inverse=True)[1]; W = np.array(json.load(open(R / "research/P2/weights.json")))
        print(f"контроль D: позиций {len(X)}, партий {g.max() + 1}, убрано повторов {(~q).sum()}, без пешек {(~pw).sum()}"); f = loss(X, r, W[0]); L, E, LP = [], [], []
        for j in range(1, 13):
            d = loss(X, r, W[j]) - f; L.append(cluster(d, g)); LP.append(d[pw].mean()); F = sorted(glob.glob(str(R / f"data/p2/full-no{j:02}-*.txt"))); assert len(F) == 2; E.append(pairs(F)); assert sum(E[-1][2]) == 2000
        dL, sL = np.array(L).T; mu, se = np.array([e[0] for e in E]), np.array([e[1] for e in E]); dE = np.array([elo(m) for m in mu]); pL, pE = holm(dL / sL), holm((mu - .5) / se)
        print("гипотеза 1: rho = %.3f, %s" % verdict(dL, dE)); yes = lambda d, p: "да" if d > 0 and p < .05 else "вред" if d < 0 and p < .05 else "нет"
        for j in range(12): print(f"{j + 1:2} {GROUPS[j][0]:26} ошибка {1e5 * dL[j]:+7.1f} ± {196e3 * sL[j]:5.1f}, Холм {pL[j]:.4f} {yes(dL[j], pL[j]):4} | матч +{E[j][2][0]} ={E[j][2][1]} -{E[j][2][2]}, Эло {dE[j]:+6.1f} [{elo(mu[j] - 1.96 * se[j]):+.1f}, {elo(mu[j] + 1.96 * se[j]):+.1f}], Холм {pE[j]:.4f} {yes(dE[j], pE[j])}")
        print("описание: rho без одной группы:", *(f"{j + 1}: {spearman(np.delete(dL, j), np.delete(dE, j)):.2f}" for j in range(12))); print(f"описание: rho на позициях с пешками {spearman(np.array(LP), dE):.3f}")
        top = np.argsort(-dE); print("прогноз 2:", len({1, 2, 3} & set(top[:3])), "из 3; прогноз 3:", "совпал" if top[-1] == 10 else "не совпал")
        json.dump({"dL": dL.tolist(), "sL": sL.tolist(), "dLpawns": [float(x) for x in LP], "score": mu.tolist(), "se": se.tolist(), "wdl": [e[2] for e in E]}, open(R / "research/P2/confirm.json", "w"))

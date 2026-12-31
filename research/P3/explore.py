"""P3, разведка после результата (на итоги протокола не влияет): дело ли в окончаниях без пешек? explore.py КЭШ КОНТРОЛЬ_C"""
import csv, json, sys
import numpy as np
from phase import R, SP, MOB, N, NAMES, data, two, prior, loss, cluster, phases
W = json.load(open(R / "research/P3/weights.json")); a, b, sd = (np.array(W[k]) for k in ("one", "two", "sd"))
key = lambda z: " ".join(z["fen"].split()[:4]); old = {key(z) for f in SP for z in csv.DictReader(open(f))}
for name, files, cache in (("контроль C", [sys.argv[2]], "p3-c"), ("selfplay 1-5", SP, "p4-all")):
    fen = [z["fen"] for f in files for z in csv.DictReader(open(f))]; X, r, g, ph = data(files, f"{sys.argv[1]}/{cache}.npz")
    keep = np.array([" ".join(f.split()[:4]) not in old for f in fen]) if cache == "p3-c" else np.ones(len(fen), bool)
    pawn = np.array(["p" in f.split()[0].lower() for f in fen])
    for part, q in (("все", keep), ("с пешками", keep & pawn), ("без пешек", keep & ~pawn)):
        x, y, p = X[q], r[q], ph[q]; h = np.unique(g[q], return_inverse=True)[1]; Y = two(x, p); s = f"{name}, {part}: позиций {len(x)}, средняя фаза {24 * p.mean():.1f}"
        if cache == "p3-c": m, e = cluster(loss(Y, y, b) - loss(x, y, a), h); s += f"; ошибка два - один {m:+.6f} ± {1.96 * e:.6f}, вклад в сумму {m * len(x):+.1f}"
        print(s, flush=True)
        if part == "без пешек": continue
        w, d, se = phases(Y, y, h, *prior(sd, 2))
        print("   дебют / эндшпиль / разность ± 1,96 погрешности:", "; ".join(f"{NAMES[t]} {w[MOB[t]]:.1f} / {w[N + t]:.1f} / {d[t]:+.1f} ± {1.96 * se[t]:.1f}" for t in range(4)), flush=True)
# тот же подбор на selfplay 1-5, но без запрета на отрицательные веса: сколько стоил запрет
from phase import fit
X, r, g, ph = data(SP, f"{sys.argv[1]}/p4-all.npz"); f, _ = fit(two(X, ph), r, *prior(sd, 2), [], False)
fen = [z["fen"] for z in csv.DictReader(open(sys.argv[2]))]; X, r, g, ph = data([sys.argv[2]], f"{sys.argv[1]}/p3-c.npz")
keep = np.array([" ".join(z.split()[:4]) not in old for z in fen]); X, r, ph = X[keep], r[keep], ph[keep]; h = np.unique(g[keep], return_inverse=True)[1]; Y = two(X, ph)
for s, u in (("один", loss(X, r, a)), ("два с запретом", loss(Y, r, b))): m, e = cluster(loss(Y, r, f) - u, h); print(f"контроль C, два без запрета минус {s}: {m:+.6f} ± {1.96 * e:.6f}")

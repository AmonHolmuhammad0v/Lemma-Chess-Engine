"""Шаг 5 протокола: гипотезы 1-3 на контроле A, описательно - на B. Запускается один раз."""
import json, math
from p1lib import *
W = np.load(ROOT / "research/P1/weights_tuning.npz"); tun = json.load(open(ROOT / "research/P1/tuning.json"))
BEST, LAM = tun["лучшая форма"], tun["модели"]["таблица"]["lambda"]; S0 = np.load(TMP / "sd_mob.npy")
epd = lambda f: " ".join(f.split()[:4]); fens = lambda f: [q["fen"] for q in csv.DictReader(open(f))]
old = {epd(f) for i in ("", 2, 3, 4, 5) for f in fens(ROOT / f"data/selfplay{i}.csv")}
pv = lambda z: math.erfc(abs(z) / 2 ** .5); out = {}
def ratio(name, L, gi, mask, form):
    a = [np.bincount(gi[mask], L[k][mask], gi.max() + 1) for k in (form, "таблица", "без подвижности")]
    R = lambda w: (w @ (a[0] - a[1])) / (w @ (a[2] - a[1])); n = gi.max() + 1; rng = np.random.default_rng(2703)
    b = np.array([R(np.bincount(rng.integers(0, n, n), minlength=n)) for _ in range(2000)]); q = np.quantile(b, (.025, .975))
    print(f"  {name}: R = {R(np.ones(n)):.3f} [{q[0]:.3f}, {q[1]:.3f}], доля повторов с R >= 0.10: {(b >= .1).mean():.4f}, позиций {mask.sum()}")
    return [float(R(np.ones(n))), *map(float, q), float((b >= .1).mean())]
for name, file in (("A", ROOT / "data/p1/control_a.csv"), ("B", ROOT / "data/p1/control_b.csv")):
    X, r, g, _ = load(name); F = fens(file); keep = np.array([epd(f) not in old for f in F]); pawn = np.array(["p" in f.split()[0].lower() for f in F])
    print(f"\nКонтроль {name}: позиций {len(r)}, удалено совпадений с настройкой {(~keep).sum()}"); X, r, g, pawn = X[keep], r[keep], g[keep], pawn[keep]
    _, gi = np.unique(g, return_inverse=True); print("  партий (групп)", gi.max() + 1); o = out[name] = {}
    if name == "A":
        m = Model("таблица", S0); v = m.B @ m.z0
        for _ in range(3): H = hessian(X, v, [(0, len(r))]); z, dec = fit(X, r, m, LAM, H, tol=1e-4); v = m.B @ z
        I = np.linalg.inv(m.B.T @ hessian(X, v, [(0, len(r))]) @ m.B + np.diag(LAM * m.prec)); C = np.array([np.r_[np.zeros(NB), contrast(t)] for t in OFF])
        p = 1 / (1 + np.exp(-K * (X @ v.astype(np.float32)).astype(float)))
        U = (X @ ((C @ m.B @ I) @ m.B.T).T.astype(np.float32)) * (K * (r - p))[:, None]
        se = np.sqrt((np.array([np.bincount(gi, U[:, i]) for i in range(4)]) ** 2).sum(1)); T_ = C @ v; ph = holm(np.array([pv(a / b) for a, b in zip(T_, se)]))
        print("  Гипотеза 1 (остаток подбора %.1e):" % dec)
        for i, t in enumerate(OFF): print(f"    {NAMES[t]:6} T = {T_[i]:+.2f} ± {1.96 * se[i]:.2f}, p по Холму {ph[i]:.4g} -> {'подтверждена' if ph[i] < .05 and T_[i] > 0 else 'не подтверждена'}")
        o["T"], o["se"], o["holm"] = T_.tolist(), se.tolist(), ph.tolist(); np.save(ROOT / "research/P1/table_on_A.npy", v[NB:])
    L = {k: loss(X, r, W[k]) for k in W.files}
    o["ошибка"] = {k: float(x.mean()) for k, x in L.items()}
    for k in sorted(L, key=lambda k: L[k].mean()): print(f"    {k:18} {L[k].mean():.6f}")
    d, s = T.clustered(L["корень"] - L["линейная"], g); o["корень-линейная"] = [float(d), float(s), pv(d / s)]
    print(f"  Гипотеза 2: корень - линейная = {d:+.6f} ± {1.96 * s:.6f}, p = {pv(d / s):.3g}")
    print("  Гипотеза 3, форма:", BEST); al = np.ones(len(r), bool)
    o["R"] = ratio("основная", L, gi, al, BEST); o["R с пешками"] = ratio("дополнительная, есть пешки", L, gi, pawn, BEST)
    o["R корень"] = ratio("справочно, корень", L, gi, al, "корень"); o["R корень с пешками"] = ratio("справочно, корень, есть пешки", L, gi, pawn, "корень")
    print("  Разведка, калибровка и Брир:")
    for k in ("линейная", "корень", "таблица"):
        e = K * (X @ W[k].astype(np.float32)).astype(float); b = np.zeros(2)
        for _ in range(30):
            q = 1 / (1 + np.exp(-np.clip(b[0] + b[1] * e, -500, 500))); Z = np.c_[np.ones(len(e)), e]; b -= np.linalg.lstsq((Z * (q * (1 - q))[:, None]).T @ Z, Z.T @ (q - r), rcond=None)[0]
        print(f"    {k:10} наклон {b[1]:.3f}, Брир {((1 / (1 + np.exp(-e)) - r) ** 2).mean():.5f}"); o["наклон " + k] = float(b[1])
json.dump(out, open(ROOT / "research/P1/confirm.json", "w"), ensure_ascii=False, indent=1)

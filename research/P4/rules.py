"""P4: веса из партий против правил учебника. Протокол: research/protocols/P4-rules.pdf.
rules.py test ПАПКА - придуманные веса и результаты, известный ответ; rules.py run ПАПКА - один настоящий запуск."""
import csv, json, math, sys
from multiprocessing import Pool
from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R / "tools")); sys.dont_write_bytecode = True
import chess, numpy as np, tune as T

W14, NRM = T.read_weights(); ACT = np.r_[0:T.N_KING, T.N_PAWNS:T.N_DANGER]; M = len(ACT); K = .006364; Z = 2.8375969
P, Q, SH, NW = T.N_BASIC, T.N_PST, T.N_SHAPE, T.N_PAWNS
SQ = lambda names: [chess.parse_square(s) ^ 56 for s in names.split()]      # номер клетки в таблице, взгляд белых
EDGE = [s for s in range(64) if s & 7 in (0, 7) or s >> 3 in (0, 7)]
NC = SQ("d4 e4 d5 e5 f4 f5 g4 g5")


def sides(fen):
    """Признаки фигур и проходных отдельно для белых и чёрных: цена, поле, подвижность, проходная."""
    b = chess.Board(fen); ph = min(24, sum(k * len(b.pieces(t, c)) for t, k in T.PHASE.items() for c in (True, False))) / 24
    out = np.zeros((2, Q + 16)); kn = np.zeros((2, 64))
    for c in (True, False):
        v, fl = out[0 if c else 1], 56 if c else 0
        guard = 0
        for s in b.pieces(chess.PAWN, not c): guard |= chess.BB_PAWN_ATTACKS[not c][s]
        free = ~b.occupied_co[c] & ~guard; own, foe = b.pieces(chess.PAWN, c), b.pieces(chess.PAWN, not c)
        for t in range(1, 6):
            for s in b.pieces(t, c):
                v[t - 1] += 1; v[P + 64 * (t - 1) + (s ^ fl)] += 1
                if t > 1:
                    m = math.sqrt(chess.popcount(b.attacks_mask(s) & free)) - math.sqrt(NRM[t - 1]); v[4 + t] += m
                    if t == 2: kn[0, s ^ fl] += 1; kn[1, s ^ fl] += m
        for s in own:
            f, r = s & 7, s >> 3; up = (lambda q: q >> 3 > r) if c else (lambda q: q >> 3 < r)
            if any(up(q) and abs((q & 7) - f) <= 1 for q in foe) or any(up(q) and q & 7 == f for q in own): continue
            q = (r if c else 7 - r) - 1; v[Q + q] += ph; v[Q + 6 + q] += 1 - ph; v[Q + 12 + min(f, 7 - f)] += 1
    return out, kn


def row(fen):
    x = T.features((fen, NRM)); s, kn = sides(fen); d = s[0] - s[1]; i = [*range(5), *range(6, P + 320), *range(Q, Q + 16)]
    assert np.abs(d[i] - x[i]).max() < 1e-4, fen
    return x[ACT], s.sum(0), kn


def load(files, cache):
    F = Path(cache)
    if not F.exists():
        D = [(k, q) for k, f in enumerate(files) for q in csv.DictReader(open(f))]
        g = np.unique([f"{k}-{q['game']}" for k, q in D], return_inverse=True)[1]; r = np.array([float(q["result"]) for _, q in D])
        X = np.empty((len(D), M), np.float32); s, kn = 0, 0
        with Pool() as p:
            for i, (x, a, b) in enumerate(p.imap(row, [q["fen"] for _, q in D], 500)): X[i] = x; s = s + a; kn = kn + b
        np.savez(F, X=X, r=r, g=g, s=s, kn=kn)
    d = np.load(F); return d["X"], d["r"], d["g"], d["s"], d["kn"]


def quantities(s, kn):
    """Строки a: величина = a*w. s - суммы признаков по всем фигурам, kn - подвижность коня по клеткам."""
    def vec(d): a = np.zeros(T.N_ALL); [a.__setitem__(k, a[k] + v) for k, v in d]; return a
    def piece(t):
        a = np.zeros(T.N_ALL); i = np.r_[t, P + 64 * t:P + 64 * t + 64, [5 + t] if t else np.arange(Q, Q + 16)]; a[i] = s[i] / s[t]; return a
    u, N, B, L, F = (piece(t) for t in range(5)); mob = kn[1] / np.maximum(kn[0], 1)
    knight = lambda S: vec([(P + 64 + q, 1 / len(S)) for q in S] + [(6, mob[q] / len(S)) for q in S])
    king = lambda t, S: vec([(P + 64 * t + q, 1 / len(S)) for q in S])
    rest = [q for q in range(64) if q not in EDGE]; mid, c4 = SQ("d1 e1 f1"), SQ("d4 e4 d5 e5"); one = lambda i: vec([(i, 1)])
    I = math.inf
    return u, [("1а сдвоенные, эндшпиль", [one(SH + 3)], -I, 0), ("1б сдвоенные, дебют", [one(SH + 2)], -.1, .1),
        ("2а два слона вместе", [2 * B + one(5)], 6, 7), ("2б добавка за пару", [one(5)], 3, I),
        ("3 конь на краю - центр; - остальные", [knight(EDGE) - knight(NC), knight(EDGE) - knight(rest)], -I, 0),
        ("4 король d1e1f1 - g1; - c1, дебют", [king(5, mid) - king(5, SQ("g1")), king(5, mid) - king(5, SQ("c1"))], -I, 0),
        ("5 король центр - край; - 1-я, эндшпиль", [king(6, c4) - king(6, EDGE), king(6, c4) - king(6, SQ("a1 b1 c1 d1 e1 f1 g1 h1"))], 0, I),
        ("6а ладья на открытой, эндшпиль", [one(NW + 3)], 0, I), ("6б ладья на открытой, дебют", [one(NW + 2)], -.1, .1),
        ("8 конь + слон - ладья - пешка", [N + B - L - u], 0, I), ("9 1,5 (конь + слон) - ферзь", [1.5 * (N + B) - F], -1, 1)]


def blind():
    """25 невидимых направлений (М, теорема 50)."""
    V = []
    def add(d): a = np.zeros(T.N_ALL); a[list(d)] = list(d.values()); V.append(a)
    for q in [*range(8), *range(56, 64)]: add({P + q: 1})
    for t in range(5): add({t: 1, **{P + 64 * t + q: -1 for q in range(64)}})
    for t in (5, 6): add({P + 64 * t + q: 1 for q in range(64)})
    add({**{Q + i: 1 for i in range(12)}, **{Q + 12 + i: -1 for i in range(4)}}); add({Q + 5: 1, Q + 11: 1, **{P + 8 + j: -1 for j in range(8)}})
    return np.array(V)


def fit(X, r, g, lam):
    D = lam / T.SCALE[ACT] ** 2; w = np.zeros(M); C = [slice(i, i + 50000) for i in range(0, len(X), 50000)]
    def J(w): return sum((np.logaddexp(0, e := K * (X[c] @ w)) - r[c] * e).sum() for c in C) + .5 * (D * w * w).sum()
    def grad(w, H):
        G, A = D * w, np.diag(D)
        for c in C:
            x = X[c].astype(float); p = 1 / (1 + np.exp(-K * (x @ w))); G = G + K * x.T @ (p - r[c])
            if H: A = A + K * K * (x * (p * (1 - p))[:, None]).T @ x
        return G, A
    j = J(w)
    for it in range(40):
        G, H = grad(w, True); st = -np.linalg.solve(H, G); t = 1.
        while (n := J(w + t * st)) > j and t > 1e-6: t /= 2
        w, j = w + t * st, n
        if np.abs(t * st).max() < 1e-3: break
    else: raise SystemExit("Ньютон не сошёлся")
    _, H = grad(w, True); U = np.zeros((g.max() + 1, M))
    for c in C:
        x = X[c].astype(float); np.add.at(U, g[c], K * x * (1 / (1 + np.exp(-K * (x @ w))) - r[c])[:, None])
    Hi = np.linalg.inv(H); return w, Hi @ (U.T @ U) @ Hi, it + 1


def verdicts(w, V, u, L):
    """Итоги по разделу 5 протокола. Без V - только сторона, без погрешности."""
    lin = lambda a: (a[ACT] @ w, 0 if V is None else Z * math.sqrt(max(0, a[ACT] @ V @ a[ACT])))
    U, out = lin(u)[0], []
    for name, A, lo, hi in L:
        I, O, txt = [], [], []
        for a in A:
            v = a[ACT] @ w / U; txt.append((v, lin(a - v * u)[1] / U)); ins, outs = [], []
            for b, s in ((lo, 1), (hi, -1)):
                if math.isfinite(b): x, e = lin(s * (a - b * u)); ins.append(x - e > 0 or V is None and x >= 0); outs.append(x + e < 0)
            I.append(all(ins)); O.append(any(outs))
        out.append((name, "совпало" if all(I) else "не совпало" if any(O) else "неясно", txt))
    return out


def show(title, o):
    print("\n" + title)
    for n, v, t in o: print(f"  {n:42} {v:11} " + ";  ".join(f"{a:+.3f} ± {e:.3f}" for a, e in t))


if __name__ == "__main__":
    mode, tmp = sys.argv[1], sys.argv[2]; sp = [R / f"data/selfplay{i}.csv" for i in ("", 2, 3, 4, 5)]
    X, r, g, s, kn = load(sp, f"{tmp}/p4-all.npz"); u, L = quantities(s, kn)
    assert max(np.abs(blind() @ a).max() for a in [x for _, A, _, _ in L for x in A] + [u]) < 1e-9, "невидимые сдвиги"
    print(f"позиций {len(X)}, партий {g.max() + 1}; невидимые сдвиги величин не меняют")
    if mode == "test":
        rng = np.random.default_rng(4); i = rng.random(len(X)) < .25; X, g = X[i], g[i]; bad = tot = 0
        for k in range(3):                                       # придуманные веса, результаты разыграны по ним
            w = rng.normal(0, 1, M) * T.SCALE[ACT] * .5; w[:5] = np.array([100, 250, 350, 600, 800]) * rng.uniform(.8, 1.2, 5)
            y = (rng.random(len(X)) < 1 / (1 + np.exp(-K * (X @ w)))).astype(float); f, V, n = fit(X, y, g, 1); U = u[ACT] @ w
            for _, A, _, _ in L:
                for a in A: v = a[ACT] @ w / U; c = (a - v * u)[ACT]; e = math.sqrt(c @ V @ c); bad += abs(c @ f) > Z * e; tot += 1
            true, got = verdicts(w, None, u, L), verdicts(f, V, u, L)
            wrong = [a[0] for a, b in zip(true, got) if b[1] != "неясно" and a[1] != b[1]]
            print(f"проба {k + 1}: шагов {n}, неясно {sum(b[1] == 'неясно' for b in got)}, неверных итогов {len(wrong)} {wrong}")
        print(f"истинное значение вне интервала 99,5%: {bad} из {tot}")
    else:
        res = {}
        for lam in (1, .1, 10):
            w, V, n = fit(X, r, g, lam); o = verdicts(w, V, u, L); res[f"lambda {lam}"] = o; show(f"{'ОСНОВНОЙ РАСЧЁТ' if lam == 1 else 'Устойчивость'}: lambda = {lam}, шагов {n}, пешка u = {u[ACT] @ w:.1f}", o)
        XA, rA, gA, sA, kA = load([R / "data/p1/control_a.csv"], f"{tmp}/p4-a.npz"); uA, LA = quantities(sA, kA); w, V, n = fit(XA, rA, gA, 1)
        res["контроль A"] = o = verdicts(w, V, uA, LA); show(f"Повторение: контроль A, позиций {len(XA)}, пешка u = {uA[ACT] @ w:.1f}", o)
        res["веса 1.4"] = o = verdicts(W14[ACT], None, u, L); show(f"Веса версии 1.4, без погрешности, пешка u = {u[ACT] @ W14[ACT]:.1f}", o)
        json.dump(res, open(R / "research/P4/rules.json", "w"), ensure_ascii=False, indent=1)

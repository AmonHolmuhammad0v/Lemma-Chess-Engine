"""P4, разведка ПОСЛЕ результата: какой край даёт королю в эндшпиле высокую оценку. На итоги протокола не влияет."""
import sys; from rules import *
X, r, g, s, kn = load([], f"{sys.argv[1]}/p4-all.npz"); u, _ = quantities(s, kn); w, V, _ = fit(X, r, g, 1); U = u[ACT] @ w
c4 = SQ("d4 e4 d5 e5"); inv = {a: i for i, a in enumerate(ACT)}; ix = lambda q: inv[P + 64 * 6 + q]
S = {"1-я горизонталь": SQ(" ".join(f + "1" for f in "abcdefgh")), "8-я горизонталь": SQ(" ".join(f + "8" for f in "abcdefgh")),
     "a и h, 2-7": SQ(" ".join(f + str(k) for f in "ah" for k in range(2, 8)))}
print("край минус центр (d4 e4 d5 e5), пешек, ± 2,84 погрешности; позиций, где признак клетки не ноль, в среднем на клетку")
print(f"центр: {np.mean([(X[:, ix(q)] != 0).sum() for q in c4]):.0f}")
for n, q in S.items():
    a = np.zeros(M); a[[ix(k) for k in q]] = 1 / len(q); a[[ix(k) for k in c4]] = -1 / 4; v = a @ w / U; e = a - v * u[ACT]
    print(f"{n:16} {v:+.2f} ± {Z * math.sqrt(e @ V @ e) / U:.2f}   {np.mean([(X[:, ix(k)] != 0).sum() for k in q]):.0f}")

"""Разведка на наборе настройки: где таблица выигрывает у одной формы. Веса подобраны на этих же данных."""
from p1lib import *
X, r, g, src = load("tune"); W = np.load(ROOT / "research/P1/weights_tuning.npz")
c = X[:, NB:]; pieces = np.zeros(len(r))
rows = [q["fen"].split()[0] for i in ("", 2, 3, 4, 5) for q in csv.DictReader(open(ROOT / f"data/selfplay{i}.csv"))]
ph = np.array([min(24, sum({"n": 1, "b": 1, "r": 2, "q": 4}.get(z, 0) for z in f.lower())) for f in rows])
pawns = np.array([f.lower().count("p") for f in rows])
L = {k: loss(X, r, W[k]) for k in ("без подвижности", "линейная", "корень", "насыщение 0.25", "таблица")}
def show(n, m):
    a = {k: v[m].sum() for k, v in L.items()}; d = a["без подвижности"] - a["таблица"]
    print(f"{n:28} позиций {m.sum():7}  выигрыш таблицы {d:7.1f}  R корень {(a['корень']-a['таблица'])/d:.2f}  R насыщение {(a['насыщение 0.25']-a['таблица'])/d:.2f}  R линейная {(a['линейная']-a['таблица'])/d:.2f}")
show("все", ph >= 0)
for a, b in ((0, 2), (3, 5), (6, 11), (12, 17), (18, 24)): show(f"фаза {a}-{b}", (ph >= a) & (ph <= b))
show("без пешек", pawns == 0); show("есть пешки", pawns > 0); show("пешки и фаза >= 6", (pawns > 0) & (ph >= 6))

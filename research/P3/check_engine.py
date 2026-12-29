"""Оценка движков на 6000 позициях: check_engine.py ДВИЖОК_1.4 ДВИЖОК_С_РАВНЫМИ_ТАБЛИЦАМИ ДВИЖОК_С_РАЗНЫМИ
Первые два должны совпасть точно; третий сверяется с w*x, подвижность разных фаз считается здесь независимо."""
import csv, subprocess, sys, re
from phase import *
rows = [q["fen"] for f in SP for q in csv.DictReader(open(f))][::116][:6000]
def evals(e):
    o = subprocess.run([e], input="".join(f"position fen {f}\neval\n" for f in rows) + "quit\n", text=True, capture_output=True).stdout
    v = [int(x) for x in re.findall(r"total \(white's view\): (-?\d+)", o)]; m = [int(x) for x in re.findall(r"^mobility +-?\d+ +-?\d+ +(-?\d+)$", o, re.M)]
    assert len(v) == len(m) == len(rows); return np.array(v), np.array(m)
a, b, c = map(evals, sys.argv[1:4]); print("равные таблицы и версия 1.4: различий", (a[0] != b[0]).sum(), "из", len(rows))
ph = np.array([min(24, sum({"n": 1, "b": 1, "r": 2, "q": 4}.get(z, 0) for z in f.split()[0].lower())) / 24 for f in rows])
x = np.array([T.features((f, NRM))[6:10] for f in rows]); mg, eg = np.array(TEST[0]), np.array(TEST[1])
want = (x @ mg) * ph + (x @ eg) * (1 - ph); print("разные таблицы: наибольшее отличие вклада подвижности от формулы (55)", abs(c[1] - want).max().round(1), "сотых пешки, среднее", abs(c[1] - want).mean().round(2))
print("прочие слагаемые: различий", ((c[0] - c[1]) != (a[0] - a[1])).sum())

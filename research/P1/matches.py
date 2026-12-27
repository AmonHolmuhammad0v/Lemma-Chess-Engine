"""Итог матчей по парам дебютов: matches.py sqrt-linear | table-sqrt"""
import glob, math, sys
from collections import defaultdict
from pathlib import Path
el = lambda p: 400 * math.log10(p / (1 - p)); res = []
for name in sys.argv[1:]:
    P = defaultdict(list); C = [0, 0, 0]
    for f in sorted(glob.glob(str(Path(__file__).resolve().parents[2] / f"data/p1/{name}-*.txt"))):
        for l in open(f):
            tag, r, mv = l.split(" ", 2); s = {"1-0": 1, "0-1": 0}.get(r, .5); s = s if tag == "new" else 1 - s
            P[f, " ".join([w for w in mv.split() if not w.rstrip(".").isdigit()][:8])].append(s); C[int(2 - 2 * s)] += 1
    m = [x for v in P.values() for x in ([sum(v) / 2] if len(v) == 2 else [sum(v) / len(v)])]; n = len(m); mu = sum(m) / n
    se = math.sqrt(sum((x - mu) ** 2 for x in m) / (n - 1) / n); z = (mu - .5) / se; res.append((name, C, n, mu, se, math.erfc(abs(z) / 2 ** .5)))
o = sorted(res, key=lambda q: q[-1]); run = 0
for i, (name, C, n, mu, se, p) in enumerate(o):
    run = max(run, min(1, p * (len(o) - i))); print(f"{name}: +{C[0]} ={C[1]} -{C[2]}, пар {n}, доля {mu:.4f}, Эло {el(mu):+.1f} [{el(mu-1.96*se):+.1f}, {el(mu+1.96*se):+.1f}], с поправкой 97.5% [{el(mu-2.241*se):+.1f}, {el(mu+2.241*se):+.1f}], p {p:.4g}, по Холму {run:.4g}")

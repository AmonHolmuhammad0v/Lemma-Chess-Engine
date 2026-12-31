"""P2: шансы заметить связь для правила протокола (до опыта, данные придуманы). power.py
Потеря точности - прикидка 28.12.2026 на старых партиях; потеря Эло - логнормальная, медиана 15; r - связь истинных величин (корреляция логарифмов)."""
import math
import numpy as np
from scipy.stats import norm, rankdata
R = np.random.default_rng(3400); n = 12; M = 20000
L = np.array([527, 235, 162, 150, 97, 85, 65, 55, 32, 29, 22, 19.]); SL = np.array([104, 103, 73, 33, 23, 43, 38, 41, 32, 44, 22, 20]) / 1.96 * math.sqrt(34956 / 12000)
SE = 5.0                                                     # погрешность Эло при 2000 партий: 2,9 * sqrt(3)
rank = lambda a: np.argsort(np.argsort(a, axis=-1), axis=-1)
rho = lambda a, b: 1 - 6 * ((rank(a) - rank(b)) ** 2).sum(-1) / (n * (n * n - 1))
null = rho(np.tile(np.arange(n), (400000, 1)), R.random((400000, n))); u = np.sort(null)
c = next(v for v in np.unique(np.round(u, 6)) if (null >= v - 1e-6).mean() <= .025)
print(f"порог rho при 2,5% ложных: {c:.3f}")
z = np.log(L); z = (z - z.mean()) / z.std()
for sig in (.8, 1.2):
    for r in (0, .5, .7, .9, 1):
        E = 15 * np.exp(sig * (r * z + math.sqrt(1 - r * r) * R.normal(size=(M, n)))); e = E + SE * R.normal(size=(M, n)); l = L + SL * R.normal(size=(M, n))
        print(f"разброс {sig}, связь {r}: подтвердим в {100 * (rho(l, e) >= c - 1e-6).mean():.0f}% случаев; 80% опытов имеют rho в [{np.quantile(rho(l, e), .1):.2f}, {np.quantile(rho(l, e), .9):.2f}]")
for d in (0, 10, 15, 20, 30, 40):                             # одна группа, самая строгая ступень Холма
    print(f"вклад группы {d} Эло: виден при поправке Бонферрони на 12 в {100 * norm.sf(norm.isf(.025 / 12) - d / SE):.0f}% случаев")

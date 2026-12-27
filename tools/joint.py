#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Совместный подбор 500 весов: старые наборы + свежий. Проверка только на свежих отложенных партиях.
joint.py feat - посчитать признаки; joint.py fit - подбор; веса -> joint_w.npy"""
import csv, math, os, sys, tempfile
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
import numpy as np
from multiprocessing import Pool
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/"
S = os.path.join(tempfile.gettempdir(), "lemma-joint-")  # промежуточные файлы
sys.path.insert(0, P + "tools"); sys.dont_write_bytecode = True
import tune as T

def load():
    w0, normal = T.read_weights()
    rows, shift, fresh = [], 0, []
    for i, f in enumerate(["selfplay", "selfplay2", "selfplay3", "selfplay4", "selfplay5"]):
        part = list(csv.DictReader(open(f"{P}data/{f}.csv")))
        g = [int(q["game"]) + shift for q in part]
        shift = max(g) + 1
        rows += [(q["fen"], a, float(q["result"]), float(q["eval"]), i == 4) for q, a in zip(part, g)]
    return w0, normal, rows

if sys.argv[1] == "feat":
    w0, normal, rows = load()
    X = np.lib.format.open_memmap(S + "jX.npy", "w+", np.float32, (len(rows), T.N_ALL))
    with Pool(4) as p:
        for i, x in enumerate(p.imap(T.features, ((q[0], normal) for q in rows), 1000)):
            X[i] = x
    X.flush()
    np.savez(S + "jm.npz", g=[q[1] for q in rows], r=[q[2] for q in rows], e=[q[3] for q in rows], f=[q[4] for q in rows], w0=w0)
    fr = np.array([q[4] for q in rows]); d = np.abs(X[fr] @ w0.astype(np.float32) - np.array([q[3] for q in rows])[fr])
    print(len(rows), "позиций; свежих", fr.sum(), "расхождение с C++: макс", d.max(), "среднее", d.mean())
    raise SystemExit

m = np.load(S + "jm.npz"); g, r, fr, w0 = m["g"], m["r"], m["f"], m["w0"]
act = np.append(np.arange(T.N_KING), np.arange(T.N_PAWNS, T.N_ALL))
X = np.load(S + "jX.npy", mmap_mode="r")[:, act]; X = np.ascontiguousarray(X)
z0, sc = w0[act], T.SCALE[act]
u = np.random.default_rng(5).random(g.max() + 1)[g]
va, te = fr & (u >= .6) & (u < .8), fr & (u >= .8)
tr = ~(va | te)
k = T.fit_k(X[tr] @ z0, r[tr])
print("k", round(k, 6), "обучение/выбор/проверка", tr.sum(), va.sum(), te.sum(), "партий проверки", len(np.unique(g[te])), flush=True)

def newton(mask, lam, w):
    I = np.flatnonzero(mask); D = lam / sc ** 2; C = np.array_split(I, max(1, len(I) // 40000))
    def obj(v): return sum(T.logloss(X[c] @ v, r[c], k).sum() for c in C) + .5 * (D * (v - z0) ** 2).sum()
    f = obj(w)
    for _ in range(12):
        G, H = D * (w - z0), np.diag(D).astype(float)
        for c in C:
            x = X[c]; p = 1 / (1 + np.exp(-k * (x @ w))); G += k * (x.T @ (p - r[c]))
            y = x * np.sqrt(p * (1 - p)).astype(np.float32)[:, None]; H += k * k * (y.T @ y).astype(float)
        st = np.linalg.solve(H, G); t = 1.
        while (n := obj(w - t * st)) > f + 1e-6 and t > 1e-4: t /= 2
        w = w - t * st; f = min(f, n)
        if np.abs(t * st).max() < 1e-2: break
    return w

L = lambda v, q: T.logloss(X[q] @ v, r[q], k)
best, w = None, z0.copy(); base = L(z0, va).mean(); print("выбор, до подбора", round(base, 5))
for lam in (3000, 1000, 300, 100, 30, 10, 3):
    w = newton(tr, lam, w); lv = L(w, va).mean()
    print("lambda", lam, "обучение", round(L(w, tr).mean(), 5), "выбор", round(lv, 5), flush=True)
    if best is None or lv < best[0]: best = (lv, lam, w.copy())
_, lam, w = best
d, se = T.clustered(L(w, te) - L(z0, te), g[te])
print(f"lambda {lam}; проверка {L(z0,te).mean():.5f} -> {L(w,te).mean():.5f}, {d:+.5f} ± {1.96*se:.5f}")
full = w0.copy(); full[act] = newton(np.ones(len(g), bool), lam, w)
np.save(S + "joint_w.npy", full)
ch = np.abs(full[act] - z0); print("изменение весов: среднее", ch.mean().round(2), "макс", ch.max().round(1))
print("основные", z0[:10].round(1), full[:10].round(1)); print("новые 20", w0[T.N_PAWNS:].round(1), full[T.N_PAWNS:].round(1))

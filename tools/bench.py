#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Замер движка: ./tools/bench.py ДВИЖОК [ещё движки] [--depth 13] [--runs 5]
Подпись - число узлов и ходы на постоянной глубине, один поток, Hash 64. Одинаковая подпись значит:
на этих позициях поиск и оценка ведут себя одинаково. Скорость - медиана по прогонам, движки чередуются.
Запускать на свободной машине: другие программы искажают скорость, но не подпись."""
import argparse, hashlib, statistics, subprocess

FENS = ["startpos", "fen r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3",
        "fen r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "fen 8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "fen r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", "fen 4k3/pp3ppp/8/3P4/8/8/PP3PPP/4K3 w - - 0 1"]


def measure(engine, depth):
    p = subprocess.Popen([engine], stdin=-1, stdout=-1, text=True); rows, nodes, ms = [], 0, 0
    for f in FENS:
        p.stdin.write(f"ucinewgame\nposition {f}\ngo depth {depth}\n"); p.stdin.flush()
        for l in p.stdout:
            if l.startswith("info depth"): last = l.split()
            if l.startswith("bestmove"): break
        n, t = (int(last[last.index(k) + 1]) for k in ("nodes", "time")); nodes += n; ms += t; rows.append((n, l.split()[1]))
    p.stdin.write("quit\n"); p.stdin.close(); p.wait()
    return rows, nodes, nodes / max(ms, 1) / 1000


a = argparse.ArgumentParser(); a.add_argument("engine", nargs="+"); a.add_argument("--depth", type=int, default=13); a.add_argument("--runs", type=int, default=5); a = a.parse_args()
R = {e: [] for e in a.engine}
for i in range(a.runs):
    for e in a.engine[i % len(a.engine):] + a.engine[:i % len(a.engine)]: R[e].append(measure(e, a.depth))
base = None
for e, x in R.items():
    assert all(q[0] == x[0][0] for q in x), f"{e}: один поток, а подпись меняется"
    v = [q[2] for q in x]; m = statistics.median(v); base = base or m
    print(f"{e}\n  подпись {hashlib.sha256(repr(x[0][0]).encode()).hexdigest()[:12]}, узлов {x[0][1]}, глубина {a.depth}\n  {m:.3f} млн узлов/с (от {min(v):.3f} до {max(v):.3f}), к первому {100 * (m / base - 1):+.1f}%")
    print("  " + ", ".join(f"{n} {m}" for n, m in x[0][0]))

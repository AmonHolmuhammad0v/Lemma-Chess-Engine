"""Скорость версий: speed.py ПАПКА. Каждая сравнивается с полной в соседних коротких запусках, порядок чередуется; итог - медиана отношений."""
import math, subprocess, sys, statistics as st
F = ["startpos", "fen r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "fen r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
     "fen 8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "fen r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"]
P = {v: subprocess.Popen([f"{sys.argv[1]}/{v}/engine"], stdin=-1, stdout=-1, text=True) for v in ["full"] + [f"no{j:02}" for j in range(1, 13)]}
def nps(v, f):
    p = P[v]; p.stdin.write(f"ucinewgame\nposition {f}\ngo movetime 50\n"); p.stdin.flush(); last = ""
    for l in p.stdout:
        if " nps " in l: last = l.split()
        if l.startswith("bestmove"): return int(last[last.index("nps") + 1])
Q = {v: {f: [] for f in F} for v in P if v != "full"}
for rep in range(8):
    for v in Q:
        for f in F: a, b = (nps(v, f), nps("full", f)) if rep % 2 else (nps("full", f), nps(v, f))[::-1]; Q[v][f].append(math.log(a / b))
for v, q in Q.items(): m = [st.median(x) for x in q.values()]; print(f"{v} к полной {100 * (math.exp(st.mean(m)) - 1):+.1f}%, по позициям от {100 * (math.exp(min(m)) - 1):+.0f}% до {100 * (math.exp(max(m)) - 1):+.0f}%")
for p in P.values(): p.kill()

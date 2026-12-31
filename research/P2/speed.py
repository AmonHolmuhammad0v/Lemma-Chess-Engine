"""Скорость вариантов: speed.py ПАПКА. Одинаковые позиции, порядок чередуется."""
import subprocess, sys, statistics as st
F = ["startpos", "fen r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "fen r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
     "fen 8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "fen r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"]
N = {v: [] for v in ['full'] + [f'no{j:02}' for j in range(1, 13)]}
for rep in range(5):
    for v in list(N)[rep * 3 % 13:] + list(N)[:rep * 3 % 13]:
        p = subprocess.Popen([f"{sys.argv[1]}/{v}/engine"], stdin=-1, stdout=-1, text=True); n = 0
        for f in F:
            p.stdin.write(f"ucinewgame\nposition {f}\ngo movetime 150\n"); p.stdin.flush(); last = ""
            for l in p.stdout:
                if " nps " in l: last = l.split()
                if l.startswith("bestmove"): break
            n += int(last[last.index("nps") + 1])
        p.kill(); N[v].append(n / len(F))
b = st.median(N["full"])
for v, x in N.items(): print(f"{v:7} {st.median(x)/1e6:.3f} млн узлов/с, к полной {100*(st.median(x)/b-1):+.1f}%")

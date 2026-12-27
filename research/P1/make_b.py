"""Контроль B: 2000 партий, шесть пар соперников, 50 мс на ход. make_b.py ДВИЖОК ВЫХОД.csv ПАРТИИ.txt [партий] [зерно]"""
import csv, random, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import chess, chess.engine
from match import random_opening
from gauntlet import start
exe, out, raw = sys.argv[1:4]; total = int(sys.argv[4]) if len(sys.argv) > 4 else 2000; seed = int(sys.argv[5]) if len(sys.argv) > 5 else 2702
E = {"Lemma": ([exe], {}), "Fruit": (["/usr/games/fruit"], {}), "Glaurung": (["/usr/games/glaurung"], {}),
     "Stockfish": (["/usr/games/stockfish"], {"UCI_LimitStrength": True, "UCI_Elo": 2800})}
P = [("Lemma", "Fruit"), ("Lemma", "Glaurung"), ("Lemma", "Stockfish"), ("Fruit", "Glaurung"), ("Fruit", "Stockfish"), ("Glaurung", "Stockfish")]
random.seed(seed)
tasks = [(i, P[i % 6], random_opening()) for i in range(total // 2)]   # каждое начало дважды, со сменой цвета

def one(q):
    i, (a, b), op = q; res = []
    ea, eb = start(*E[a]), start(*E[b])
    try:
        for white, black, nw, nb in ((ea, eb, a, b), (eb, ea, b, a)):
            bd, game, quiet = op.copy(), object(), []
            while not bd.is_game_over(claim_draw=True):
                m = (white if bd.turn else black).play(bd, chess.engine.Limit(time=.05), game=game).move
                if not bd.is_check() and not bd.is_capture(m) and not m.promotion: quiet.append(bd.fen())
                bd.push(m)
            r = {"1-0": 1, "0-1": 0}.get(bd.result(claim_draw=True), .5)
            random.Random(f"{seed}-{i}-{nw}").shuffle(quiet)
            res.append((i, nw, nb, r, quiet[:20], " ".join(m.uci() for m in bd.move_stack)))
    finally:
        ea.close(); eb.close()
    return res

with ThreadPoolExecutor(4) as pool, open(out, "w", newline="") as f, open(raw, "w") as h:
    w = csv.writer(f); w.writerow(["game", "result", "eval", "fen", "white", "black"])   # game - номер начала: две партии зависимы
    for res in pool.map(one, tasks):
        for i, nw, nb, r, quiet, mv in res:
            h.write(f"{i} {nw} {nb} {r} {mv}\n"); h.flush()
            for fen in quiet: w.writerow([i, r, 0, fen, nw, nb])

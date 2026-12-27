#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Матч двух UCI-движков: ./tools/match.py НОВЫЙ СТАРЫЙ [--games 200] [--movetime 0.05]

Каждый дебют играется дважды со сменой цвета. Нужен пакет: pip install chess
"""
import argparse
import math
import os
import random
from concurrent.futures import ThreadPoolExecutor

import chess
import chess.engine


def random_opening(plies=8):
    """Случайные легальные ходы, чтобы партии не повторялись."""
    while True:
        b = chess.Board()
        for _ in range(plies):
            b.push(random.choice(list(b.legal_moves)))
            if b.is_game_over():
                break
        else:
            return b


SAVED = []


def play(white, black, board, limit, tag="new"):
    game = object()
    while not board.is_game_over(claim_draw=True):
        eng = white if board.turn else black
        board.push(eng.play(board, limit, game=game).move)
    SAVED.append(f"{tag} {board.result(claim_draw=True)} {chess.Board(board.root().fen()).variation_san(board.move_stack)}")
    return {"1-0": 1.0, "0-1": 0.0}.get(board.result(claim_draw=True), 0.5)


def elo(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -400 * math.log10(1 / p - 1)


def options(text):
    return dict(x.split("=") for x in text.split(",")) if text else {}


def run_pairs(a, openings):
    """Один поток: своя пара процессов-движков, свой список дебютов."""
    limit = chess.engine.Limit(time=a.movetime)
    results = []
    new = chess.engine.SimpleEngine.popen_uci(a.new)
    try:
        old = chess.engine.SimpleEngine.popen_uci(a.old)
        try:
            new.configure(options(a.new_opt)); old.configure(options(a.old_opt))
            if a.old_elo:
                old.configure({"UCI_LimitStrength": True, "UCI_Elo": a.old_elo})
            for op in openings:
                results.append((play(new, old, op.copy(), limit),
                                1 - play(old, new, op.copy(), limit, "old")))
        finally:
            old.quit()
    finally:
        new.quit()
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("new")
    ap.add_argument("old")
    ap.add_argument("--games", type=int, default=200)
    ap.add_argument("--movetime", type=float, default=0.05, help="секунд на ход")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1),
                    help="партий одновременно (не больше числа ядер, иначе время исказится)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--old-elo", type=int, help="UCI_Elo для старого движка (например, Stockfish)")
    ap.add_argument("--new-opt", default="", help="например OwnBook=true,BookStyle=solid")
    ap.add_argument("--old-opt", default="")
    ap.add_argument("--startpos", action="store_true", help="без случайных дебютов (для проверки книги)")
    ap.add_argument("--pgn", help="сохранить партии: ходы и итог, по строке на партию")
    a = ap.parse_args()
    random.seed(a.seed)
    openings = [chess.Board() if a.startpos else random_opening() for _ in range(max(1, a.games // 2))]
    jobs = max(1, min(a.jobs, len(openings)))
    with ThreadPoolExecutor(jobs) as pool:
        parts = pool.map(lambda i: run_pairs(a, openings[i::jobs]), range(jobs))
        pairs = [r for part in parts for r in part]

    if a.pgn:
        open(a.pgn, "w").write("\n".join(SAVED) + "\n")
    games = [r for pair in pairs for r in pair]
    # Партии в паре зависимы (общий дебют), поэтому дисперсию считаем по парам.
    means = [sum(p) / 2 for p in pairs]
    n = len(means)
    mean = sum(means) / n
    print(f"+{games.count(1.0)} ={games.count(0.5)} -{games.count(0.0)}  "
          f"score {mean:.3f}  Elo {elo(mean):+.0f}")
    if n > 1:
        se = math.sqrt(sum((x - mean) ** 2 for x in means) / (n - 1) / n)
        print(f"95% interval: [{elo(mean - 1.96 * se):+.0f}, {elo(mean + 1.96 * se):+.0f}] Elo")


if __name__ == "__main__":
    main()

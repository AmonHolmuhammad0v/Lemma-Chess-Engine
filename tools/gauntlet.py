#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Турнир движка против нескольких соперников с часами.

  ./tools/gauntlet.py ./engine результаты.jsonl [--games 80] [--base 10] [--inc 0.1] [--jobs 3]
                      [--book book/openings.txt] [--only Stockfish-2600,Fruit-2.1]

Партии дописываются в файл по одной: прерванный турнир продолжается той же командой.
--report только печатает итог. Нужен пакет: pip install chess
"""
import argparse
import json
import math
import os
import random
import re
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import chess
import chess.engine

from match import elo, random_opening

SF = "/usr/games/stockfish"
# имя: (команда, настройки, рейтинг соперника или None, если надёжного числа нет)
OPPONENTS = {
    "Stockfish-2200": ([SF], {"UCI_LimitStrength": True, "UCI_Elo": 2200}, 2200),
    "Stockfish-2400": ([SF], {"UCI_LimitStrength": True, "UCI_Elo": 2400}, 2400),
    "Stockfish-2600": ([SF], {"UCI_LimitStrength": True, "UCI_Elo": 2600}, 2600),
    "Stockfish-2800": ([SF], {"UCI_LimitStrength": True, "UCI_Elo": 2800}, 2800),
    "Fruit-2.1": (["/usr/games/fruit"], {}, None),
    "Glaurung-2.2": (["/usr/games/glaurung"], {}, None),
}
GRACE = 0.05  # запас на передачу хода между процессами, с


def book_openings(path, count, plies=10):
    """Разные начала из дебютной книги: первые plies полуходов каждого варианта."""
    seen = {}
    for line in open(path):
        words = re.sub(r"\{[^}]*\}|#.*", " ", line).split()
        if len(words) < plies:
            continue
        b = chess.Board()
        for w in words[:plies]:
            b.push_san(w)
        seen.setdefault(b.epd(), b)
    found = list(seen.values())
    random.shuffle(found)
    if len(found) < count:
        raise SystemExit(f"в книге только {len(found)} разных начал")
    return found[:count]


def play(engines, board, base, inc):
    """engines = {цвет: движок}. Возвращает (очки белых, причина, полуходы)."""
    clock = {chess.WHITE: base, chess.BLACK: base}
    game = object()
    while not board.is_game_over(claim_draw=True):
        side = board.turn
        limit = chess.engine.Limit(white_clock=clock[True], black_clock=clock[False],
                                   white_inc=inc, black_inc=inc)
        t = time.monotonic()
        move = engines[side].play(board, limit, game=game).move
        clock[side] -= time.monotonic() - t
        if clock[side] < -GRACE:
            return (0.0 if side else 1.0), "time", len(board.move_stack)
        clock[side] = max(clock[side], 0.001) + inc
        board.push(move)
    score = {"1-0": 1.0, "0-1": 0.0}.get(board.result(claim_draw=True), 0.5)
    return score, "normal", len(board.move_stack)


def start(cmd, options):
    e = chess.engine.SimpleEngine.popen_uci(cmd)
    want = {"Hash": 64, "Threads": 1, "OwnBook": False, **options}
    e.configure({k: v for k, v in want.items() if k in e.options})
    return e


def report(path):
    pairs = defaultdict(dict)
    odd = defaultdict(int)
    for line in open(path):
        g = json.loads(line)
        pairs[g["opponent"], g["opening"]][g["white"]] = g["score"]
        if g["reason"] != "normal":
            odd[g["opponent"], "мы" if g["score"] == 0 else "соперник"] += 1
    by = defaultdict(list)
    for (opp, _), r in sorted(pairs.items()):
        if len(r) == 2:
            by[opp].append((r[True], r[False]))
    print(f"{'соперник':16} {'+':>4}{'=':>4}{'-':>4}  очки   разница Эло (95%)      наш рейтинг")
    for opp, ps in by.items():
        games = [x for p in ps for x in p]
        m = [sum(p) / 2 for p in ps]
        n, mean = len(m), sum(m) / len(m)
        se = math.sqrt(sum((x - mean) ** 2 for x in m) / max(1, n - 1) / n)
        lo, hi = elo(mean - 1.96 * se), elo(mean + 1.96 * se)
        ref = OPPONENTS[opp][2]
        ours = f"{ref + elo(mean):.0f} [{ref + lo:.0f}, {ref + hi:.0f}]" if ref else "-"
        print(f"{opp:16} {games.count(1.0):4}{games.count(0.5):4}{games.count(0.0):4}  {mean:.3f}  "
              f"{elo(mean):+5.0f} [{lo:+.0f}, {hi:+.0f}]   {ours}")
    # Общая оценка R по соперникам с рейтингом: максимум правдоподобия,
    # сумма (очки - ожидание(R)) = 0; погрешность - по парам партий.
    data = [(OPPONENTS[o][2], sum(p) / 2) for o, ps in by.items() if OPPONENTS[o][2] for p in ps]
    if len(data) > 1:
        ex = lambda R, ref: 1 / (1 + 10 ** ((ref - R) / 400))
        lo, hi = 0.0, 5000.0
        for _ in range(60):
            R = (lo + hi) / 2
            if sum(y - ex(R, ref) for ref, y in data) > 0:
                lo = R
            else:
                hi = R
        c = math.log(10) / 400
        info = sum(c * ex(R, ref) * (1 - ex(R, ref)) for ref, _ in data)
        se = math.sqrt(sum((y - ex(R, ref)) ** 2 for ref, y in data)) / info
        print(f"общая оценка: {R:.0f} [{R - 1.96 * se:.0f}, {R + 1.96 * se:.0f}] ({2 * len(data)} партий)")
    for (opp, who), k in odd.items():
        print(f"просрочка времени: {opp}, {who}: {k}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("engine")
    ap.add_argument("out")
    ap.add_argument("--games", type=int, default=80, help="партий с каждым соперником")
    ap.add_argument("--base", type=float, default=10)
    ap.add_argument("--inc", type=float, default=0.1)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--book", help="начала из файла книги вместо случайных ходов")
    ap.add_argument("--only", help="соперники через запятую")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    if a.report:
        return report(a.out)

    done = set()
    if os.path.exists(a.out):
        done = {(g["opponent"], g["opening"], g["white"]) for g in map(json.loads, open(a.out))}
    random.seed(a.seed)
    openings = book_openings(a.book, a.games // 2) if a.book else [random_opening() for _ in range(a.games // 2)]
    names = a.only.split(",") if a.only else [o for o in OPPONENTS if o != "Stockfish-2800"]
    # Соперники чередуются: при остановке у всех поровну партий.
    tasks = [(o, i, w) for i in range(len(openings)) for o in names for w in (True, False)
             if (o, i, w) not in done]
    lock = threading.Lock()

    def one(task):
        opp, i, white = task
        cmd, options, _ = OPPONENTS[opp]
        us = start([a.engine], {})
        try:
            them = start(cmd, options)
            try:
                b = openings[i].copy()
                s, why, plies = play({white: us, not white: them}, b, a.base, a.inc)
            finally:
                them.close()
        finally:
            us.close()
        row = {"opponent": opp, "opening": i, "white": white, "score": s if white else 1 - s,
               "reason": why, "plies": plies, "moves": " ".join(m.uci() for m in b.move_stack)}
        with lock, open(a.out, "a") as f:
            f.write(json.dumps(row) + "\n")

    with ThreadPoolExecutor(a.jobs) as pool:
        for f in [pool.submit(one, t) for t in tasks]:
            f.result()
    report(a.out)


if __name__ == "__main__":
    main()

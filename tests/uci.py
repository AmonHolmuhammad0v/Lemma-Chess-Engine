#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Крайние случаи UCI: ./tests/uci.py ДВИЖОК [секунд на случай]
Для каждого случая движок обязан ответить вовремя, дать ожидаемый ответ и выйти с кодом 0.
Годится и для сборки с -fsanitize=address,undefined или -fsanitize=thread (см. docs/TESTING.md)."""
import re, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

ENGINE, LIMIT = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 10
MOVE, NONE = r"^bestmove [a-h][1-8][a-h][1-8][nbrq]?$", r"^bestmove 0000$"
BAD = "^info string invalid position$"
# название, команды (~ - пауза 0,3 с), что должно встретиться в ответе
CASES = [
    ("go без position", "go depth 3", MOVE), ("depth 0", "go depth 0", MOVE), ("nodes 1", "go nodes 1", MOVE),
    ("depth 500 и nodes", "go depth 500 nodes 3000", MOVE), ("movetime 0", "go movetime 0", MOVE), ("movetime -5", "go movetime -5", MOVE),
    ("часы 0", "go wtime 0 btime 0", MOVE), ("часы отрицательные", "go wtime -500 btime -500", MOVE),
    ("отрицательные у чёрных", "position startpos moves e2e4\ngo wtime 1000 btime -1", MOVE),
    ("movestogo 0", "go wtime 300 btime 300 movestogo 0", MOVE), ("movestogo -3", "go wtime 300 btime 300 movestogo -3", MOVE),
    ("infinite и stop", "go infinite\n~\nstop", MOVE), ("go поверх go", "go infinite\n~\ngo depth 3", MOVE), ("stop без go", "stop\nstop", ""),
    ("isready во время поиска", "go infinite\nisready\n~\nstop", MOVE), ("perft во время поиска", "go infinite\ngo perft 2", "^nodes 400 "),
    ("FEN мусор", "position fen xxx\ngo depth 2", BAD), ("FEN пустой", "position fen\ngo depth 2", BAD), ("FEN из двух полей", "position fen 4k3/8/8/8/8/8/8/4K3 w\ngo depth 2", "^bestmove e1"),
    ("нет короля", "position fen 8/8/8/8/8/8/8/4K3 w - - 0 1\ngo depth 2", BAD), ("два короля", "position fen 4k2k/8/8/8/8/8/8/4K3 w - - 0 1\ngo depth 2", BAD),
    ("пешка на 8-й", "position fen P3k3/8/8/8/8/8/8/4K3 w - - 0 1\ngo depth 2", BAD), ("шах стороне не на ходу", "position fen 4k3/8/8/8/8/8/8/4RK2 w - - 0 1\ngo depth 2", BAD),
    ("9 полей в ряду", "position fen 4k4/8/8/8/8/8/8/4K3 w - - 0 1\ngo depth 2", BAD), ("рокировка без ладьи", "position fen 4k3/8/8/8/8/8/8/4K3 w KQkq - 0 1\ngo perft 1", "^nodes 5 "),
    ("ложное взятие на проходе", "position fen 4k3/8/8/8/8/8/8/4K3 w - e6 0 1\ngo depth 2", MOVE), ("огромные счётчики", "position fen 4k3/8/8/8/8/8/P7/4K3 w - - 9999999999 99999999999\ngo depth 2", MOVE),
    ("218 ходов", "position fen R6R/3Q4/1Q4Q1/4Q3/2Q4Q/Q4Q2/pp1Q4/kBNN1KB1 w - - 0 1\ngo perft 1", "^nodes 218 "), ("18 ферзей", "position fen qqqqkqqq/qq6/8/8/8/8/QQ6/QQQQKQQQ w - - 0 1\ngo depth 1", MOVE),
    ("нелегальный ход", "position startpos moves e2e4 e7e5 e1e3 a2a3\ngo depth 2", "^info string illegal move e1e3$"), ("ход-мусор", "position startpos moves zz\ngo depth 1", "^info string illegal move zz$"),
    ("пат", "position fen 7k/5Q2/6K1/8/8/8/8/8 b - - 0 1\ngo depth 3", NONE), ("мат", "position fen 7k/6Q1/6K1/8/8/8/8/8 b - - 0 1\ngo depth 3", NONE), ("100 полуходов", "position fen 4k3/8/8/8/8/8/R7/4K3 w - - 100 90\ngo depth 4", MOVE),
    ("Hash 0", "setoption name Hash value 0\ngo depth 3", MOVE), ("Hash 1", "setoption name Hash value 1\ngo depth 5", MOVE), ("Hash словом", "setoption name Hash value abc\ngo depth 3", MOVE),
    ("Hash во время поиска", "go infinite\n~\nsetoption name Hash value 8\ngo depth 4", MOVE), ("Threads 4", "setoption name Threads value 4\ngo depth 8", MOVE), ("Threads 4 и stop", "setoption name Threads value 4\ngo infinite\n~\nstop\ngo depth 4", MOVE),
    ("Threads 0", "setoption name Threads value 0\ngo depth 3", MOVE), ("книга", "setoption name OwnBook value true\ngo depth 1", "^info string book:"), ("пустой setoption", "setoption\nsetoption name\ngo depth 1", MOVE),
    ("неизвестная команда", "ponderhit\nabc\n\ngo depth 1", MOVE),
]


def run(case):
    name, text, want = case
    p = subprocess.Popen([ENGINE], stdin=-1, stdout=-1, stderr=-1, text=True)
    out, err, change = [], [], threading.Condition()

    def read():
        for l in p.stdout:
            with change: out.append(l.rstrip()); change.notify()
    readers = [threading.Thread(target=read), threading.Thread(target=lambda: err.append(p.stderr.read()))]
    for t in readers: t.start()

    def wait(ready, seconds):
        with change: return change.wait_for(ready, seconds)
    searches = sum(l.startswith("go") and "perft" not in l for l in text.split("\n")); problem = ""
    try:
        p.stdin.write("isready\n"); p.stdin.flush()
        if not wait(lambda: "readyok" in out, 30): problem = "не запустился"
        for l in text.split("\n"):
            if l == "~": time.sleep(.3)
            else: p.stdin.write(l + "\n"); p.stdin.flush()
        p.stdin.write("isready\n"); p.stdin.flush(); ready = text.split("\n").count("isready") + 2
        if not problem and not wait(lambda: sum(l.startswith("bestmove") for l in out) >= searches and out.count("readyok") >= ready, LIMIT): problem = f"нет ответа за {LIMIT:g} с"
        p.stdin.write("quit\n"); p.stdin.close(); p.wait(LIMIT)
    except (BrokenPipeError, subprocess.TimeoutExpired) as e:
        problem = problem or type(e).__name__
    if p.poll() is None: p.kill()
    p.wait()
    for t in readers: t.join()
    if not problem and p.returncode: problem = f"код выхода {p.returncode}"
    if not problem and "".join(err): problem = "сообщения в stderr"
    if not problem and want and not any(re.search(want, l) for l in out): problem = f"нет ответа вида {want}"
    return name, problem, "".join(err)[:1500]


with ThreadPoolExecutor(4) as pool:
    results = list(pool.map(run, CASES))
for name, problem, err in results:
    print(("FAIL  " if problem else "ok    ") + name + (f": {problem}\n{err}" if problem else ""))
bad = sum(bool(r[1]) for r in results)
print(f"\nслучаев {len(results)}, ошибок {bad}")
sys.exit(bool(bad))

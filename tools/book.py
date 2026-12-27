#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Собирает дебютную книгу: book/openings.txt -> src/book_data.h.

  ./tools/book.py                 проверить ходы и собрать файл
  ./tools/book.py --judge         заново оценить каждый ход движком-судьёй (book/judge.json)
  ./tools/book.py --names DIR     сверить названия со справочником lichess-org/chess-openings (*.tsv)

Ход, который теряет больше LIMIT (у гамбита GAMBIT_LIMIT) сотых пешки, помечается `?`:
движок узнаёт такую позицию, но сам этот ход из книги не играет.
"""
import argparse
import csv
import io
import json
import pathlib
import re

import chess
import chess.engine
import chess.pgn

ROOT = pathlib.Path(__file__).resolve().parent.parent
JUDGE = ROOT / "book/judge.json"
NODES, LIMIT, GAMBIT_LIMIT = 400_000, 60, 110
QUIET = {"Ферзевый гамбит", "Гамбит Рети"}  # гамбиты по названию: пешка возвращается, играются и в книге без гамбитов


def read():
    """Список вариантов; вариант = список (ход, название, гамбит ли)."""
    lines = []
    for n, row in enumerate(open(ROOT / "book/openings.txt", encoding="utf-8"), 1):
        row = row.strip()
        if not row or row[0] == "#":
            continue
        b, line = chess.Board(), []
        for t in re.findall(r"\{[^}]*\}|\S+", row):
            if t[0] == "{":
                name = t[1:-1]
                line[-1] = (line[-1][0], name.lstrip("*"), name[0] == "*")
            else:
                try:
                    line.append((b.push_san(t), "", False))
                except ValueError as e:
                    raise SystemExit(f"строка {n}: {e}")
        lines.append(line)
    return lines


def walk(lines):
    """(позиция до хода, ход, название, гамбит, позиция после) без повторов."""
    seen = {}
    for line in lines:
        b = chess.Board()
        for move, name, gambit in line:
            before = b.epd()
            b.push(move)
            old = seen.get((before, move.uci()))
            seen[before, move.uci()] = (b.epd(), name or (old[1] if old else ""), gambit or bool(old and old[2]))
    return seen


def judge(lines):
    epds = sorted({e for (a, _), v in walk(lines).items() for e in (a, v[0])})
    score = json.loads(JUDGE.read_text()) if JUDGE.exists() else {}
    with chess.engine.SimpleEngine.popen_uci("/usr/games/stockfish") as sf:
        for e in epds:
            if e not in score:
                r = sf.analyse(chess.Board(e + " 0 1"), chess.engine.Limit(nodes=NODES), game=object())
                score[e] = r["score"].white().score(mate_score=3000)
    JUDGE.write_text(json.dumps({e: score[e] for e in epds}, indent=0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge", action="store_true")
    ap.add_argument("--names")
    a = ap.parse_args()
    lines = read()
    if a.names:
        eco = {}
        for f in sorted(pathlib.Path(a.names).glob("*.tsv")):
            for r in csv.DictReader(open(f), delimiter="\t"):
                eco[chess.pgn.read_game(io.StringIO(r["pgn"])).end().board().epd()] = r["name"]
        for (_, m), (e, name, _) in walk(lines).items():
            if name:
                print(f"{name:50} {eco.get(e, '--- нет в справочнике')}")
        return
    if a.judge:
        judge(lines)
    score = json.loads(JUDGE.read_text())
    steps = walk(lines)
    bad = {}
    for (before, move), (after, name, gambit) in steps.items():
        loss = (score[before] - score[after]) * (1 if " w " in before else -1)
        if loss > (GAMBIT_LIMIT if gambit else LIMIT):
            bad[before, move] = loss
            print(f"не играть: {move} {loss:4}  {name}  {before}")
    names = []
    out = ["// Lemma, шахматный движок. Copyright (C) 2026 deserve", "// SPDX-License-Identifier: GPL-3.0-or-later",
           "// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.",
           "// Создано tools/book.py из book/openings.txt, вручную не менять.",
           "// Ход? - только узнавать, самому не играть; ход#n - после него позиция называется BOOK_NAMES[n];",
           "// ход*n - то же, и этот ход - гамбит; ход+n - гамбит, который играется и в книге без гамбитов.", "static const char* const BOOK_LINES[] = {"]
    for line in lines:
        b, s = chess.Board(), []
        for move, name, gambit in line:
            u = move.uci()
            t = u + ("?" if (b.epd(), u) in bad else "")
            if name:
                if name not in names:
                    names.append(name)
                t += ("+" if name in QUIET else "*" if gambit else "#") + str(names.index(name))
            b.push(move)
            s.append(t)
        out.append(f'    "{" ".join(s)}",')
    out += ["};", "static const char* const BOOK_NAMES[] = {"] + [f'    "{n}",' for n in names] + ["};", ""]
    (ROOT / "src/book_data.h").write_text("\n".join(out), encoding="utf-8")
    print(f"вариантов {len(lines)}, позиций {len({v[0] for v in steps.values()}) + 1}, ходов {len(steps)}, "
          f"названий {len(names)}, гамбитных ходов {sum(v[2] for v in steps.values())}, помечено `?`: {len(bad)}")


if __name__ == "__main__":
    main()

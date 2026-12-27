#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Рисунки и таблица турнира для docs/lemma-paper.pdf: печатает JSON {имя: html}. Только стандартная библиотека."""
import csv, json, math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLUE, INK, MUTED, GRID = "#257de0", "#191919", "#666666", "#e4e4e4"
ru = lambda x, n: f"{x:.{n}f}".replace(".", ",").replace("-", "−")
sg = lambda x: ("+" if round(x) > 0 else "") + ru(x, 0)


class Fig:
    def __init__(s, w, h, box, xr, yr):
        s.w, s.h, s.box, s.xr, s.yr, s.b = w, h, box, xr, yr, []
    def x(s, v): l, _, r, _ = s.box; return l + (v - s.xr[0]) / (s.xr[1] - s.xr[0]) * (r - l)
    def y(s, v): _, t, _, b = s.box; return b - (v - s.yr[0]) / (s.yr[1] - s.yr[0]) * (b - t)
    def line(s, x1, y1, x2, y2, c=GRID, w=1, extra=""):
        s.b.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" stroke-width="{w}" {extra}/>')
    def text(s, x, y, t, a="middle", c=MUTED):
        s.b.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{a}" fill="{c}">{t}</text>')
    def dot(s, x, y): s.b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{BLUE}" stroke="#fff" stroke-width="2"/>')
    def svg(s, label):
        return f'<svg viewBox="0 0 {s.w} {s.h}" role="img" aria-label="{label}" font-family="Liberation Sans,Arial,sans-serif" font-size="11">{"".join(s.b)}</svg>'


def calibration():
    f, k = Fig(560, 270, (50, 14, 545, 225), (-800, 800), (0, 1)), 1.081 * math.log(10) / 400
    for v in (0, .25, .5, .75, 1):
        f.line(50, f.y(v), 545, f.y(v)); f.text(43, f.y(v) + 4, ru(v, 2), "end")
    for v in range(-800, 801, 400): f.text(f.x(v), 243, sg(v))
    f.text(297, 262, "Оценка движка, сотые доли пешки (лучше белым →)")
    pts = " ".join(f"{f.x(e):.1f},{f.y(1 / (1 + math.exp(-k * e))):.1f}" for e in range(-800, 801, 20))
    f.b.append(f'<polyline points="{pts}" fill="none" stroke="{MUTED}" stroke-width="2" stroke-linejoin="round"/>')
    bins = defaultdict(list)
    for r in csv.DictReader(open(ROOT / "data/selfplay.csv")):
        e = int(r["eval"])
        if -800 <= e < 800: bins[(e + 800) // 100].append((e, float(r["result"])))
    for q in bins.values(): f.dot(f.x(sum(a for a, _ in q) / len(q)), f.y(sum(b for _, b in q) / len(q)))
    f.dot(72, 34); f.text(82, 38, "партии, среднее по интервалу", "start", INK)
    f.line(62, 52, 78, 52, MUTED, 2); f.text(82, 56, "модель", "start", INK)
    return f.svg("Средний результат партий и модель в зависимости от оценки")


def forest():
    rows = [("Подвижность", 61, 31, 93), ("Подбор 10 весов", -6, -33, 21), ("Подбор 458 весов", 55, 28, 83),
            ("Null move + LMR", 78, 52, 105), ("Null move при включённом LMR", 29, 6, 52),
            ("Проходные, 16 весов", 40, 15, 66), ("Проходные, все 474 веса", 17, -7, 40), ("Безопасность короля", 16, 0, 31),
            ("Оценка разменов SEE (B)", 59, 35, 83), ("Слабые пешки (отклонено)", 10, -5, 25),
            ("Итоговый подбор 480 весов", 17, 1, 32)]
    f = Fig(560, 385, (195, 8, 500, 340), (-50, 125), (0, 11))
    for v in (-50, 0, 50, 100):
        f.line(f.x(v), 8, f.x(v), 340, MUTED if v == 0 else GRID, 1.5 if v == 0 else 1); f.text(f.x(v), 357, sg(v))
    f.text(347, 378, "Прирост, Эло (точка и 95% интервал)")
    for i, (n, m, lo, hi) in enumerate(rows):
        y = 25 + i * 30
        f.text(185, y + 4, n, "end", INK); f.line(f.x(lo), y, f.x(hi), y, BLUE, 2); f.dot(f.x(m), y)
        f.text(550, y + 4, sg(m), "end", INK)
    return f.svg("Прирост силы от каждого изменения")


def passed():
    v = [.247, .186, .215, .221, .216, .211, .189, .236]
    e = [.008, .008, .008, .009, .009, .008, .008, .007]
    f = Fig(560, 215, (50, 12, 545, 170), (-.5, 7.5), (.16, .26))
    for t in (.16, .18, .20, .22, .24, .26):
        f.line(50, f.y(t), 545, f.y(t)); f.text(43, f.y(t) + 4, f"{t * 100:.0f}%", "end")
    for i in range(8):
        f.line(f.x(i), f.y(v[i] - e[i]), f.x(i), f.y(v[i] + e[i]), BLUE, 2); f.dot(f.x(i), f.y(v[i])); f.text(f.x(i), 188, "abcdefgh"[i])
    f.text(297, 208, "Вертикаль (ось начинается с 16%)")
    return f.svg("Доля пешек, на вертикали которых позже появилась проходная")


def tournament():
    """Два турнира рядом: до и после проходных, безопасности короля, SEE и итогового подбора."""
    el = lambda p: -400 * math.log10(1 / p - 1)
    ru_opp = ("Stockfish-2200", "Stockfish-2400", "Stockfish-2600", "Fruit-2.1", "Glaurung-2.2")
    cells, total = defaultdict(str), 0
    for path in ("data/gauntlet.jsonl", "data/gauntlet2.jsonl"):
        pairs = defaultdict(dict)
        for g in map(json.loads, open(ROOT / path)): pairs[g["opponent"], g["opening"]][g["white"]] = g["score"]
        for o in ru_opp:
            by = [(r[True], r[False]) for (q, _), r in pairs.items() if q == o and len(r) == 2]
            g = [x for p in by for x in p]; m = [sum(p) / 2 for p in by]; n = len(m); a = sum(m) / n; total += 2 * n
            se = math.sqrt(sum((x - a) ** 2 for x in m) / (n - 1) / n)
            cells[o] += (f"<td>+{g.count(1.0)} ={g.count(.5)} −{g.count(0.0)}</td>"
                         f"<td>{sg(el(a))} [{sg(el(a - 1.96 * se))}, {sg(el(a + 1.96 * se))}]</td>")
    return "".join(f"<tr><td>{o.replace('-', ' ')}</td>{cells[o]}</tr>" for o in ru_opp), str(total)


t, n = tournament()
print(json.dumps({"calibration": calibration(), "forest": forest(), "passed": passed(), "tournament": t, "games": n}))

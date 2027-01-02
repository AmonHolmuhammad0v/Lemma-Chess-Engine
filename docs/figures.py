#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Рисунки и таблица турнира для docs/lemma-paper.pdf: печатает JSON {имя: html}. Только стандартная библиотека."""
import csv, json, math, re, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLUE, INK, MUTED, GRID = "#257de0", "#191919", "#666666", "#e4e4e4"
EN = "en" in sys.argv[1:]      # английские рисунки: подписи переводит tr() в конце файла
ru = lambda x, n: f"{x:.{n}f}".replace(".", "." if EN else ",").replace("-", "−")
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


def groups():
    """P2: потеря точности и потеря силы без каждой группы. По горизонтали логарифмическая шкала."""
    C = json.load(open(ROOT / "research/P2/confirm.json")); lg = math.log10; el = lambda p: 400 * lg(p / (1 - p))
    names = ["проходные", "таблицы полей фигур", "подвижность", "угрозы", "право хода", "атака на короля", "пара слонов", "укрытие короля", "пешечная структура", "таблицы короля", "ладьи", "форпосты"]
    put = {0: (-10, -9, "end"), 1: (-10, 17, "end"), 2: (-10, -9, "end"), 3: (10, 16, "start"), 4: (-10, 16, "end"), 5: (-26, -54, "end"), 6: (14, 16, "start"), 7: (-26, -38, "end"),
           8: (-22, -20, "end"), 9: (10, 16, "start"), 10: (8, 18, "start"), 11: (-10, -9, "end")}    # место подписи; у трёх близких точек - с выноской
    f = Fig(560, 330, (50, 10, 545, 280), (lg(7), lg(600)), (-15, 85))
    for v in (0, 20, 40, 60, 80): f.line(50, f.y(v), 545, f.y(v), MUTED if v == 0 else GRID); f.text(43, f.y(v) + 4, sg(v), "end")
    for v in (10, 20, 50, 100, 200, 500): f.line(f.x(lg(v)), 10, f.x(lg(v)), 280); f.text(f.x(lg(v)), 297, str(v))
    f.text(297, 320, "Рост ошибки без группы, × 0,00001 (логарифмическая шкала)"); f.text(56, 20, "Потеря силы, Эло", "start")
    for j in range(12):
        d, s, m, e = 1e5 * C["dL"][j], 196e3 * C["sL"][j], C["score"][j], 1.96 * C["se"][j]; x, y = f.x(lg(d)), f.y(el(m))
        f.line(f.x(lg(d - s)), y, f.x(lg(d + s)), y, BLUE, 1, 'opacity=".45"'); f.line(x, f.y(el(m - e)), x, f.y(el(m + e)), BLUE, 1, 'opacity=".45"')
    for j in range(12):
        x, y = f.x(lg(1e5 * C["dL"][j])), f.y(el(C["score"][j])); dx, dy, a = put.get(j, (10, -9, "start"))
        if j in (5, 7, 8): f.line(x, y, x + dx + 3, y + dy - 4, MUTED, .8)
        f.dot(x, y); f.text(x + dx, y + dy, names[j], a, INK)
    return f.svg("Потеря точности и потеря силы без каждой из 12 групп признаков")


def slopes():
    """Наклон калибровки версии 1.4: research/article/calibration.txt и М, 32.4."""
    cal = {m[1]: (float(m[2]), float(m[3])) for m in re.finditer(r"контроль (\w), веса 1\.4:.*наклон ([\d.]+) ± ([\d.]+)", (ROOT / "research/article/calibration.txt").read_text())}
    rows = [(f"Партии с собой, контроль {c}", *cal[c]) for c in "ACD"] + [("Все чужие движки", .83, .07), ("Fruit и Glaurung", .92, .07), ("Stockfish ограниченной силы", .49, .11)]
    f = Fig(560, 225, (205, 8, 495, 180), (.3, 1.2), (0, 6))
    for v in (.4, .6, .8, 1, 1.2): f.line(f.x(v), 8, f.x(v), 180, MUTED if v == 1 else GRID, 1.5 if v == 1 else 1); f.text(f.x(v), 197, ru(v, 1))
    f.text(350, 217, "Наклон b; верная модель – 1")
    for i, (n, m, e) in enumerate(rows):
        y = 22 + i * 28; f.text(195, y + 4, n, "end", INK); f.line(f.x(m - e), y, f.x(m + e), y, BLUE, 2); f.dot(f.x(m), y); f.text(552, y + 4, ru(m, 2), "end", INK)
    return f.svg("Наклон калибровки на своих и чужих партиях")


def reliability():
    """Обещание модели и результат по десяти интервалам, контроль D: research/article/reliability.json."""
    rows = json.load(open(ROOT / "research/article/reliability.json"))["D"]; n = sum(q[0] for q in rows)
    f = Fig(560, 400, (70, 10, 540, 290), (0, 1), (0, 1))
    for v in (0, .2, .4, .6, .8, 1): f.line(70, f.y(v), 540, f.y(v)); f.text(62, f.y(v) + 4, ru(v, 1), "end"); f.text(f.x(v), 388, ru(v, 1))
    f.line(f.x(0), f.y(0), f.x(1), f.y(1), MUTED, 1.2, 'stroke-dasharray="5 4"'); f.text(f.x(.66), f.y(.58), "верная модель", "start")
    for c, x, y, e in rows:
        f.line(f.x(x), f.y(y - e), f.x(x), f.y(y + e), BLUE, 2); f.dot(f.x(x), f.y(y))
    f.line(70, 372, 540, 372, MUTED)
    for i, (c, *_) in enumerate(rows):
        h = 50 * c / max(q[0] for q in rows); x0 = f.x(i / 10) + 2; w = f.x(.1) - f.x(0) - 4
        f.b.append(f'<rect x="{x0:.1f}" y="{372 - h:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" fill="{BLUE}" opacity=".35"/>'); f.text(x0 + w / 2, 372 - h - 4, f"{100 * c / n:.0f}%")
    f.text(76, 22, "Средний результат в партиях", "start"); f.text(534, 284, "обещание модели p", "end"); f.text(62, 360, "Доля", "end"); f.text(62, 372, "позиций", "end")
    return f.svg("Обещанный и настоящий результат на контроле D по десяти интервалам")


def scheme():
    """Схема исследования: откуда данные, что подбирается и какие три проверки."""
    f = Fig(560, 300, (0, 0, 560, 300), (0, 1), (0, 1))
    def box(x, y, w, h, lines, fill="#fff", edge=MUTED):
        f.b.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" fill="{fill}" stroke="{edge}"/>')
        for i, q in enumerate(lines): f.b.append(f'<text x="{x + w / 2}" y="{y + h / 2 + 4 + 14 * (i - (len(lines) - 1) / 2):.1f}" text-anchor="middle" fill="{INK}"' + (' font-weight="bold"' if i == 0 else "") + f'>{q}</text>')
    def arrow(x1, y1, x2, y2):
        f.line(x1, y1, x2, y2, MUTED, 1.3); d = math.atan2(y2 - y1, x2 - x1)
        f.b.append(f'<polygon fill="{MUTED}" points="{x2},{y2} ' + " ".join(f"{x2 - 8 * math.cos(d + s):.1f},{y2 - 8 * math.sin(d + s):.1f}" for s in (.4, -.4)) + '"/>')
    box(8, 20, 158, 66, ["Партии с собой", "34 956 партий", "693 625 позиций"]); box(201, 20, 158, 66, ["Подбор весов", "минимум ошибки (2)", "510 весов"]); box(394, 20, 158, 66, ["Оценка", "E и вероятность p", "по формуле (1)"])
    arrow(166, 53, 201, 53); arrow(359, 53, 394, 53)
    f.line(473, 86, 473, 120, MUTED, 1.3); f.line(87, 120, 473, 120, MUTED, 1.3)
    for x in (87, 280, 473): arrow(x, 120, x, 146)
    B = "#eef3fa"
    box(8, 146, 158, 134, ["1. Предсказание", "новые партии,", "не бывшие в подборе:", "3 × 12 000 с собой,", "3120 с чужими движками", "P1, P3, раздел 5"], B, BLUE)
    box(201, 146, 158, 134, ["2. Сила", "матчи двух версий:", "38 000 партий,", "12 версий без одной", "группы признаков", "P1, P2, P3, раздел 6"], B, BLUE)
    box(394, 146, 158, 134, ["3. Смысл", "какие веса видны", "данным; 11 прогнозов", "из учебника;", "конь и фаза игры", "P3, P4, раздел 7"], B, BLUE)
    return f.svg("Схема: партии с собой, подбор весов, оценка и три проверки")


EN_TEXT = {
    "проходные": "passed pawns", "таблицы полей фигур": "piece-square tables", "подвижность": "mobility", "угрозы": "threats", "право хода": "side to move", "атака на короля": "king attack", "пара слонов": "bishop pair", "укрытие короля": "king shelter",
    "пешечная структура": "pawn structure", "таблицы короля": "king tables", "ладьи": "rooks", "форпосты": "outposts", "Рост ошибки без группы, × 0,00001 (логарифмическая шкала)": "Error growth without the group, × 0.00001 (log scale)", "Потеря силы, Эло": "Loss of strength, Elo",
    "Потеря точности и потеря силы без каждой из 12 групп признаков": "Loss of accuracy and of strength without each of 12 feature groups", "Партии с собой, контроль A": "Self-play, control A", "Партии с собой, контроль C": "Self-play, control C", "Партии с собой, контроль D": "Self-play, control D",
    "Все чужие движки": "All other engines", "Fruit и Glaurung": "Fruit and Glaurung", "Stockfish ограниченной силы": "Strength-limited Stockfish", "Наклон b; верная модель – 1": "Slope b; a correct model has 1", "Наклон калибровки на своих и чужих партиях": "Calibration slope on own and other games",
    "верная модель": "correct model", "Средний результат в партиях": "Mean result in the games", "обещание модели p": "model’s promise p", "Доля": "Share of", "позиций": "positions", "Обещанный и настоящий результат на контроле D по десяти интервалам": "Promised and actual result on control D in ten intervals",
    "Партии с собой": "Self-play games", "34 956 партий": "34,956 games", "693 625 позиций": "693,625 positions", "Подбор весов": "Fitting the weights", "минимум ошибки (2)": "minimum of loss (2)", "510 весов": "510 weights", "Оценка": "Evaluation", "E и вероятность p": "E and probability p", "по формуле (1)": "by formula (1)",
    "1. Предсказание": "1. Prediction", "новые партии,": "fresh games,", "не бывшие в подборе:": "not used in fitting:", "3 × 12 000 с собой,": "3 × 12,000 self-play,", "3120 с чужими движками": "3120 with other engines", "P1, P3, раздел 5": "P1, P3, Section 5",
    "2. Сила": "2. Strength", "матчи двух версий:": "matches of two versions:", "38 000 партий,": "38,000 games,", "12 версий без одной": "12 versions without one", "группы признаков": "feature group", "P1, P2, P3, раздел 6": "P1, P2, P3, Section 6",
    "3. Смысл": "3. Meaning", "какие веса видны": "which weights the data", "данным; 11 прогнозов": "can see; 11 textbook", "из учебника;": "predictions;", "конь и фаза игры": "knight and game phase", "P3, P4, раздел 7": "P3, P4, Section 7", "Схема: партии с собой, подбор весов, оценка и три проверки": "Scheme: self-play games, fitting, evaluation and three checks"}
def tr(svg):
    svg = re.sub(r'(?<=>)[^<]+(?=</text>)|(?<=aria-label=")[^"]+', lambda m: EN_TEXT.get(m[0], m[0]), svg); assert not re.search("[а-яА-Я]", svg), re.findall("[^<>]*[а-яА-Я][^<>]*", svg); return svg


if EN: print(json.dumps({q.__name__: tr(q()) for q in (groups, slopes, reliability, scheme)})); sys.exit()
t, n = tournament()
print(json.dumps({"calibration": calibration(), "forest": forest(), "passed": passed(), "groups": groups(), "slopes": slopes(), "reliability": reliability(), "scheme": scheme(), "tournament": t, "games": n}))

# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Матчи P1: проверка подсчёта другим способом (пары по строкам файла и ходам) и согласие частей. Разведка."""
import math, re
from pathlib import Path
import chess
D = Path(__file__).resolve().parents[2] / "data/p1"; el = lambda p: 400 * math.log10(p / (1 - p))
def chi2(x, k):  # вероятность превысить x при k степенях свободы (k = 1 или 3)
    q = math.erfc(math.sqrt(x / 2)); return q if k == 1 else q + math.sqrt(2 * x / math.pi) * math.exp(-x / 2)
for name, seeds in (("sqrt-linear", range(2711, 2715)), ("table-sqrt", range(2721, 2725))):
    parts, ends, plies, first = [], {}, [], [0, 0, 0]
    for sd in seeds:
        G = {"new": {}, "old": {}}
        for l in open(D / f"{name}-{sd}.txt"):
            tag, r, mv = l.rstrip("\n").split(" ", 2); b = chess.Board(); san = [w for w in mv.split() if not re.fullmatch(r"\d+\.+", w)]
            for w in san: b.push_san(w)                       # каждая партия проигрывается заново, ходы должны быть возможны
            assert b.result(claim_draw=True) == r, (sd, mv[:60], r, b.result(claim_draw=True))
            key = " ".join(san[:8]); assert key not in G[tag], "дебют повторился"
            G[tag][key] = {"1-0": 1.0, "0-1": 0.0}.get(r, .5); plies.append(len(san)); first[{"1-0": 0, "0-1": 2}.get(r, 1)] += 1
            t = "мат" if b.is_checkmate() else "пат" if b.is_stalemate() else "мало фигур" if b.is_insufficient_material() else "повторение или 50 ходов"
            ends[t] = ends.get(t, 0) + 1
        assert G["new"].keys() == G["old"].keys() and len(G["new"]) == 500, "пары не сошлись"
        x = [(G["new"][k] + 1 - G["old"][k]) / 2 for k in G["new"]]; m = sum(x) / 500
        parts.append((m, sum((q - m) ** 2 for q in x) / 499 / 500, x))
    allx = [q for p in parts for q in p[2]]; m = sum(allx) / 2000; se = math.sqrt(sum((q - m) ** 2 for q in allx) / 1999 / 2000)
    w = [1 / p[1] for p in parts]; mw = sum(a * p[0] for a, p in zip(w, parts)) / sum(w); Q = sum(a * (p[0] - mw) ** 2 for a, p in zip(w, parts))
    y = [q for p in parts[1:] for q in p[2]]; my = sum(y) / 1500; vy = sum((q - my) ** 2 for q in y) / 1499 / 1500; z = (parts[0][0] - my) / math.sqrt(parts[0][1] + vy)
    print(f"{name}: доля {m:.4f}, Эло {el(m):+.1f} [{el(m - 1.96 * se):+.1f}, {el(m + 1.96 * se):+.1f}], p {math.erfc(abs(m - .5) / se / 2 ** .5):.4g}")
    print("  части, Эло:", ", ".join(f"{el(p[0]):+.1f} ± {el(p[0] + 1.96 * math.sqrt(p[1])) - el(p[0]):.1f}" for p in parts), f"; согласие Q = {Q:.2f}, p = {chi2(Q, 3):.2f}")
    print(f"  прежний сервер {el(parts[0][0]):+.1f}, новый {el(my):+.1f}, p разницы {math.erfc(abs(z) / 2 ** .5):.2f}")
    print(f"  белые +{first[0]} ={first[1]} -{first[2]}, полуходов в среднем {sum(plies) / 4000:.0f}, концовки {ends}")

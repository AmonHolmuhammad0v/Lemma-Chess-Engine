"""Английская версия: docs/lemma-article-en.src.html из docs/lemma-article.src.html и переводов 1-main, 2-math, 3-protocols.
Строка перевода: «номер|кусок | кусок». Номер - порядковый номер строки русского файла с кириллицей, куски заменяют тексты между тегами,
¤ - следующая формула. Формулы и теги берутся из русского файла сами; число кусков, формул и все числа сверяются.
Русский текст поменялся - номера съедут, и сверка это покажет. Потом: node docs/build.js lemma-article-en"""
import re, sys
from collections import Counter
from pathlib import Path
H = Path(__file__).parent; R = H.parents[2]; CYR = re.compile("[а-яёА-ЯЁ]")
TR = {}
for f in ("1-main", "2-math", "3-protocols"):
    for l in (H / f"{f}.txt").read_text().splitlines(): n, t = l.split("|", 1); assert int(n) not in TR, n; TR[int(n)] = t.split(" | ")
MT = {r"\text{форма}": r"\text{form}", r"\text{таблица}": r"\text{table}", r"\text{без подвижности}": r"\text{no mobility}", r"\text{без}": r"\text{none}", r"\text{мат}": r"\text{mat}", r"\text{верт}": r"\text{file}", r"\text{7-я}": r"\text{7th}",
      r"\text{пешка}": r"\text{pawn}", r"\text д": r"\text{mg}", r"\text э": r"\text{eg}", r"\text{д}": r"\text{mg}", r"\text{э}": r"\text{eg}", r"\text{«один»: }": r"\text{“one”: }", r"\text{«два»: }": r"\text{“two”: }", r"\text{данные}": r"\text{data}",
      r"\text{принять}": r"\text{accept}", r"\text{матч 1 подтверждён}": r"\text{match 1 confirmed}", r"\text{матч 2 подтверждён, если сыгран}": r"\text{match 2 confirmed, if played}"}
SAME = {"Доказательство.": "Proof.", "Проверка.": "Check.", "Оговорка.": "Remark.", "подтверждено": "confirmed", "не подтверждено": "not confirmed", "совпало": "agreed", "не совпало": "disagreed", "неясно": "unclear", "подбор": "fitting", "да": "yes", "нет": "no",
        "проходит": "passes", "отклонён": "rejected", "отклонены": "rejected", "Чтобы сравнение было честным:": "To make the comparison fair:", "1. Вопрос": "1. Question", "2. Что уже известно": "2. What is already known", "5. Гипотезы и правила": "5. Hypotheses and rules",
        "6. Матчи": "6. Matches", "6. Прогнозы автора, до запуска": "6. The author’s predictions, before launch", "7. Порядок": "7. Order of work", "8. Ограничения, известные заранее": "8. Limitations known in advance",
        "Изменения после запуска записываются в раздел «Отклонения», старый текст не правится.": "Changes after launch are recorded in the “Deviations” section; the old text is not edited."}
RX = [(r"Теорема (A\.\d+\.?)", r"Theorem \1"), (r"Утверждение (A\.\d+\.?)", r"Proposition \1"), (r"Лемма (A\.\d+\.?)", r"Lemma \1"), (r"Табл\. (\d+)\.", r"Table \1."), (r"Рис\. (\d+)\.", r"Figure \1."), (r"Ответ (\d)\.", r"Answer \1."), (r"контроль (P\d)", r"control for \1"), (r"\(М (\d+)\)(\.?)", r"(M \1)\2"), (r"(\d+) Эло", r"\1 Elo")]
def num(s):
    """Число по-английски: 0,5 -> 0.5; 34 956 -> 34,956; 27.12.2026 -> 2026-12-27."""
    s = re.sub(r"(\d\d)\.(\d\d)\.(202\d)", r"\3-\2-\1", s); s = re.sub(r"(?<=\d)[ \u00a0](?=\d{3}(?!\d))", "\x03", s); s = re.sub(r"(?<=\d),(?=\d)", ".", s); return s.replace("\x03", ",")
def math(s):
    s = re.sub(r"(?<=\d)\{,\}(?=\d)", ".", s); s = re.sub(r"(?<=\d)\\,(?=\d{3}\b)", "{,}", s)
    for a, b in MT.items(): s = s.replace(a, b)
    assert not CYR.search(s), s; return s
MATH = re.compile(r"\$\$.+?\$\$|\$[^$]+\$"); bad, used, out, k = [], set(), [], 0
digits = lambda s: Counter(re.findall(r"\d+(?:[.,]\d+)*", re.sub(r"<[^>]*>", " ", s)))
for line in (R / "docs/lemma-article.src.html").read_text().split("\n"):
    if CYR.search(line): k += 1
    M = [math(m) for m in MATH.findall(line)]; s = MATH.sub("¤", line); cyr = bool(CYR.search(line)); parts = re.split(r"(<[^>]+>)", s); tr = TR.get(k, []) if cyr else []; pos = mi = 0
    if cyr and k in TR: used.add(k)
    for i, p in enumerate(parts):
        c = 0 if p.startswith("<") else p.count("¤"); mine, mi = M[mi:mi + c], mi + c
        if p.startswith("<"): continue
        t = p.strip()
        if CYR.search(p):
            e = SAME.get(t)
            for a, b in RX:
                if e is None and re.fullmatch(a, t): e = re.sub(a, b, t)
            if e is None:
                if pos >= len(tr): bad.append(f"{k}: нет перевода «{t[:60]}»"); continue
                e = tr[pos].strip(); pos += 1
                if e.count("¤") != c: bad.append(f"{k}: формул {c}, в переводе {e.count('¤')}: {e[:60]}"); continue
                a, b = digits(num(p)), digits(e)
                if a != b: bad.append(f"{k}? числа: {dict(a - b)} -> {dict(b - a)}")
            q = re.match(r"\s*", p)[0] + e + (re.search(r"\s*$", p)[0] if t else "")
        else: q = num(p).replace("№", "No.")
        for m in mine: q = q.replace("¤", m, 1)
        parts[i] = q
    if pos != len(tr) : bad.append(f"{k}: лишние куски {tr[pos:]}"[:150])
    out.append("".join(parts))
bad += [f"{n}: строки нет" for n in TR if n not in used]
t = "\n".join(out).replace("Kholmuhammadov Abdurahmon", "Abdurahmon Kholmuhammadov").replace(" </b>.", "</b>."); t = re.sub(r"(</(?:b|i|code)>) ([.,;:)])", r"\1\2", t); t = re.sub(r"\( (<(?:i|code)>)", r"(\1", t); t = re.sub(r" ± ?(?=\d)", "\u00a0±\u00a0", t)
SP = (r"(</(?:b|i|code|span)>)(?=[A-Za-z0-9(])", r"(?<=[A-Za-z0-9,;:.)])(?=<(?:b|i|code)>)"); joins = [t[max(0, m.start() - 30):m.end() + 30].replace("\n", " ") for r in SP for m in re.finditer(r, t)]
t = re.sub(SP[0], r"\1 ", t); t = re.sub(SP[1], " ", t); print("вставлены пробелы:", *joins, sep="\n  ")
t = re.sub(r"(<b>(?:Theorem|Proposition|Lemma) A\.\d+)</b>", r"\1.</b>", t)
rest = [l[:100] for l in t.split("\n") if CYR.search(l)]; (R / "docs/lemma-article-en.src.html").write_text(t)
hard = [b for b in bad if "?" not in b[:6]]; print("\n".join(bad)); print("ошибок", len(hard), "числа проверить", len(bad) - len(hard), "кириллица", len(rest)); print("\n".join(rest[:8]))

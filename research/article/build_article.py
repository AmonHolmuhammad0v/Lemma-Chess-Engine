"""Собирает docs/lemma-article.src.html: main.html + appendix_a.html (доказательства из lemma-math) + протоколы + history.html (C, D).
Править нужно эти файлы и источники, а не собранный. Потом: node docs/build.js lemma-article
В appendix_a.html строка «@@ начало ||| конец» вставляет кусок lemma-math от строки с таким началом до строки с таким концом.
{{t:50}} и {{e:18}} - номер здесь для утверждения и формулы lemma-math, {{m:1}} - формула основного текста."""
import re, subprocess, sys
from pathlib import Path
H = Path(__file__).parent; R = H.parents[1]; M = (R / "docs/lemma-math.src.html").read_text(); paper = (R / "docs/lemma-paper.src.html").read_text()
main = (H / "main.html").read_text().strip(); A = (H / "appendix_a.html").read_text().strip()
i = paper.index("<tr><th>Группа (число"); i = paper.rindex("<table", 0, i); q = paper[i:paper.index("</table>", i) + 8]; k = q.index("<tr>")
main = main.replace("{{p2table:8}}", q[:k] + "<caption><b>Табл. 8.</b> P2: вклад двенадцати групп признаков в точность и в силу.</caption>" + q[k:])   # та же таблица, что в рабочем отчёте
FIX = [(" (сдвиг из утверждения 15)", ""), (" (Про целые веса, которые стоят в движке, см. утверждение 41.)", ""), (" (добавлено 28.12.2026)", ""), (" (исправлено 27.12.2026)", ""), (" На 66 999 позициях из случайных партий (раздел 35) среднее то же, 1,3, а наибольшее 12,7: там больше необычных позиций.", ""),
       ("; эту проверку надо добавить в программу", ""), (" Поэтому «+21 Эло» у версии 1.4 совместимо и с приростом 10.", " Поэтому измеренные «+21 Эло» у версии 1.4 (приложение C) совместимы и с приростом 10."), (" Раздел 11.3 говорит это о вертикалях, здесь то же для всех весов.", ""),
       (" (см. утверждение 41)", ""), (", $n_0$", "")]
START = ('<div class="thm"><b>', "<p>", "<ul>", "<table")
def cut(a, b):
    i, j = M.find("\n" + a), None; assert i >= 0 and M.count("\n" + a) == 1, (M.count("\n" + a), a)
    j = M.find("\n" + b, i + 1); assert j > 0, b
    s = M[i + 1:j].strip()
    for x, y in FIX: s = s.replace(x, y)
    return "\x01" + s + "\x02"                                    # пометка: внутри куска номера из lemma-math
A = re.sub(r"^@@ (.*?) \|\|\| (.*)$", lambda m: cut(m[1], m[2].strip()), A, flags=re.M)
# номера по порядку появления
TAG, THM = {}, {}
def tag(m): TAG.setdefault(m[1], f"A.{len(TAG) + 1}"); return f"\\tag{{{TAG[m[1]]}}}"
A = re.sub(r"\\tag\{(\d+)\}", tag, A)
def thm(m): THM.setdefault(m[2], f"A.{len(THM) + 1}"); return f'<b>{m[1]} {THM[m[2]]}{m[3]}</b> <span style="color:#666">(М {m[2]})</span>'
A = re.sub(r"(?<=thm\"\>)<b>(Теорема|Утверждение|Лемма) (\d+)(\.?)</b>", thm, A)
lost = []
def inside(m):
    s = m[1]
    def e(q):
        if q[1] in TAG: return f"({TAG[q[1]]})"
        lost.append(q[0]); return q[0]
    s = re.sub(r"(?<![\w)\]{}])\((\d\d?)\)", e, s)
    def t(q):
        if q[2] in THM: return f"{q[1]} {THM[q[2]]}"
        lost.append(q[0]); return q[0]
    s = re.sub(r"((?:[Уу]тверждени|[Тт]еорем|[Лл]емм)[а-я]*) (\d+)", t, s)
    lost.extend(re.findall(r"(?:раздел\w*|теоремы|из|в) \d\d?\.\d|разделе? \d+", s)); return s
A = re.sub("\x01(.*?)\x02", inside, A, flags=re.S)
def ref(s):
    s = re.sub(r"\{\{t:(\d+)\}\}", lambda m: THM[m[1]], s); s = re.sub(r"\{\{e:(\d+)\}\}", lambda m: f"({TAG[m[1]]})", s); return re.sub(r"\{\{m:(\d+)\}\}", r"(\1)", s)
main, A = ref(main), ref(A)

subprocess.run([sys.executable, str(R / "research/protocols/build_all.py")], check=True); P = (R / "docs/lemma-protocols.src.html").read_text()
P = P[P.index('<h2 style="break-before:page">Часть 1.'):]; P = re.sub(r'<h2 style="break-before:page">Часть (\d)\. P\d: ', lambda m: f'<h2 style="break-before:{"auto" if m[1] == "1" else "page"}">B.{m[1]}. Протокол P{m[1]}: ', P).replace("Приложение к части ", "Приложение к B.")
# какие номера lemma-math и рабочего отчёта встречаются в протоколах и где они здесь
B = ref((H / "appendix_b.html").read_text().strip())
(R / "docs/lemma-article.src.html").write_text(re.sub(" ± ?(?=[0-9])", "\u00a0±\u00a0", "\n\n".join([main, A, B, P.strip(), ref((H / "history.html").read_text().strip())])) + "\n")
print("утверждения:", THM); print("формулы:", TAG); print("ссылки без перевода:", sorted(set(lost)))

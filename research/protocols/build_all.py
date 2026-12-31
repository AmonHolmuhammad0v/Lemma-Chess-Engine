"""Собирает docs/lemma-protocols.src.html из отдельных протоколов. Править нужно их, а не общий файл.
Потом: node docs/build.js lemma-protocols"""
import html, re
from pathlib import Path
D = Path(__file__).parent; out = [(D / "intro.html").read_text().strip()]
def part(f, k):
    s = (D / f).read_text().strip()
    s = re.sub(r"<h2>(.*?)</h2>", r"<h3>\1</h3>", s)                        # разделы протокола - на уровень ниже
    return re.sub(r"<h1>Протокол (P\d): (.*?)</h1>", lambda m: f'<h2 style="break-before:page">Часть {k}. {m[1]}: {m[2]}</h2>', s)
out += [part("P1-mobility.src.html", 1),
        '<h2 style="break-before:page">Часть 2. P2: какие группы признаков дают силу</h2>\n<p>Протокола нет, исследование отложено 28.12.2026. Решено только число партий: 12 групп признаков, по 2000 партий на группу. '
        'Протокол появится здесь до начала опытов.</p>',
        part("P3-phase.src.html", 3),
        part("P4-rules.src.html", 4)]
def pred(k, n):
    md = (D / f"P{k}-predictions.md").read_text().strip()
    return [f"<h3>Приложение к части {n}. Прогнозы автора дословно</h3>", '<pre style="white-space:pre-wrap;break-inside:auto">' + html.escape(md, quote=False).replace("$", "&#36;") + "</pre>"]
out[-1:-1] = pred(3, 3); out += pred(4, 4)
(D.parents[1] / "docs/lemma-protocols.src.html").write_text("\n".join(out) + "\n")

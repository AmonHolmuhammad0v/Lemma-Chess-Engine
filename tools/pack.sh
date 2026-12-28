# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
set -e
cd "$(dirname "$0")/.."; S=${S:?укажите папку для временных файлов}
# docs/lemma-math.* и docs/lemma-paper.* меняет только Research: здесь они лишь копируются в архив.
python3 - <<'E'
import re,pathlib
p=pathlib.Path('/home/user/lemma-code.md');old=p.read_text();F=re.findall(r'^## Файл: (.+)$',old,re.M);o=old[:old.index('\n## Файл: ')]
if 'tools/margins.cpp' not in F:F.append('tools/margins.cpp')
for x in('tools/joint.py','tools/web_match.js','tools/lichess_bot.py','web/bot.src.html'):
    if x not in F:F.append(x)
for f in F:o+=f'\n## Файл: {f}\n`````\n{pathlib.Path(f).read_text().rstrip()}\n`````\n'
p.write_text(o)
E
rm -f run_tests /home/user/lemma-site.zip; rm -rf tools/__pycache__; (cd web/site && python3 -m zipfile -c /home/user/lemma-site.zip *)
ls -A; rm -rf $S/z; mkdir $S/z; cp -r . $S/z/lemma; rm -rf $S/z/lemma/engine $S/z/lemma/.git; [ -n "$1" ] || rm -f $S/z/lemma/data/gauntlet4.jsonl
(cd $S/z; python3 -c "import shutil;shutil.make_archive('/home/user/lemma','zip','.','lemma')"); ls -la /home/user/lemma*

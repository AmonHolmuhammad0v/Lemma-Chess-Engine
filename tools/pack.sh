# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
set -e
cd "$(dirname "$0")/.."; S=${S:?укажите папку для временных файлов}
python3 - <<'E'
import re,glob,pathlib
p='docs/lemma-paper.src.html';s=open(p).read()
def n(g):return sum(len(open(f).read().splitlines()) for f in glob.glob(g) if not f.endswith('.pyc') and pathlib.Path(f).is_file())
for k,g in(('src/board.*','src/board.*'),('src/search.*','src/search.*'),('src/eval.*','src/eval.*'),('tools/','tools/*')):
    a='<td><code>%s</code></td><td>'%k;i=s.index(a)+len(a);s=s[:i]+re.sub(r'^\d+',str(n(g)),s[i:i+9])+s[i+9:]
open(p,'w').write(s)
p=pathlib.Path('/home/user/lemma-code.md');old=p.read_text();F=re.findall(r'^## Файл: (.+)$',old,re.M);o=old[:old.index('\n## Файл: ')]
if 'tools/margins.cpp' not in F:F.append('tools/margins.cpp')
for x in('tools/joint.py','tools/web_match.js','tools/lichess_bot.py','web/bot.src.html'):
    if x not in F:F.append(x)
for f in F:o+=f'\n## Файл: {f}\n`````\n{pathlib.Path(f).read_text().rstrip()}\n`````\n'
p.write_text(o)
E
node docs/build.js lemma-paper
rm -f run_tests /home/user/lemma-site.zip; rm -rf tools/__pycache__; (cd web/site && python3 -m zipfile -c /home/user/lemma-site.zip *)
ls -A; rm -rf $S/z; mkdir $S/z; cp -r . $S/z/lemma; rm -rf $S/z/lemma/engine $S/z/lemma/.git; [ -n "$1" ] || rm -f $S/z/lemma/data/gauntlet4.jsonl
(cd $S/z; python3 -c "import shutil;shutil.make_archive('/home/user/lemma','zip','.','lemma')"); ls -la /home/user/lemma*

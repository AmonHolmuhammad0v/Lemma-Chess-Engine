#!/bin/sh
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
# Собирает web/lemma.html: одну страницу с движком внутри. Нужны emscripten и python3 с пакетом chess.
set -e
cd "$(dirname "$0")"
mkdir -p build/mt
SRC="../src/board.cpp ../src/book.cpp ../src/eval.cpp ../src/search.cpp api.cpp"
FLAGS="-O3 -std=c++17 -sMODULARIZE=1 -sEXPORT_NAME=Lemma -sEXPORTED_RUNTIME_METHODS=cwrap
  -sEXPORTED_FUNCTIONS=_mc_init,_mc_game,_mc_best,_mc_book,_mc_line,_mc_explain,_mc_second,_mc_traits,_mc_import,_mc_weak"
# Две сборки: однопоточная лежит внутри страницы и работает везде, многопоточная - отдельными файлами на сайте.
em++ $FLAGS $SRC -o build/engine.js -sSINGLE_FILE=1 -sENVIRONMENT=worker,node -sALLOW_MEMORY_GROWTH=1 &
one=$!
em++ $FLAGS $SRC -o build/mt/engine.js -pthread -sENVIRONMENT=worker,web -sINITIAL_MEMORY=134217728 -sPTHREAD_POOL_SIZE=self.lemmaPool
wait $one
python3 - <<'P'
import re, chess.svg
pieces = "".join('<symbol id="p%s" viewBox="0 0 45 45">%s</symbol>' % (k, re.sub(r' (id|class)="[^"]*"', "", v))
                 for k, v in chess.svg.PIECES.items())
s = open("index.src.html").read()
engine = open("build/engine.js").read()
assert "</script" not in engine
open("lemma.html", "w").write(s.replace("<!--PIECES-->", pieces).replace("/*ENGINE*/", engine))
P
ls -l lemma.html

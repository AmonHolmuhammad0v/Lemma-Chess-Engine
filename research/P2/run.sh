#!/bin/bash
# S=ВРЕМЕННАЯ_ПАПКА run.sh ПАПКА_С_ДВИЖКАМИ ФАЙЛ_С_ПОДПИСЬЮ ["номера частей 0-23"]. По 1000 партий, полная версия против версии без группы; готовые части пропускаются.
# Части 0-11 - по одной на группу (зёрна 3401-3412), 12-23 - вторые (3413-3424). Счёт в журнале, на экран не выводится.
set -e
cd "$(dirname "$0")/../.."; export PYTHONDONTWRITEBYTECODE=1; mkdir -p data/p2
for i in ${3:-$(seq 0 23)}; do
  j=$(printf %02d $((i % 12 + 1))); n=full-no$j-$((3401 + i)); f=data/p2/$n.txt; [ -f $f ] && continue
  python3 tools/match.py $1/full/engine $1/no$j/engine --games 1000 --movetime 0.05 --jobs 4 --seed $((3401 + i)) --pgn $S/$n.part > $S/$n.log 2>&1
  mv $S/$n.part $f; mv $S/$n.log research/P2/match-$n.log; git add research/P2 data/p2; (echo "P2: матч без группы $j, часть $((i + 1)) из 24, 1000 партий"; echo; cat "$2") | git commit -q -F -; git push -q origin HEAD 2>/dev/null || true
done

#!/bin/bash
# Матч P3: run.sh ПАПКА_С_ДВИЖКАМИ НОВЫЙ СТАРЫЙ ПЕРВОЕ_ЗЕРНО ФАЙЛ_С_ПОДПИСЬЮ. Шесть частей по 1000 партий; готовые части пропускаются. Шестой аргумент - номера частей.
set -e
cd "$(dirname "$0")/../.."; export PYTHONDONTWRITEBYTECODE=1; mkdir -p data/p3
for i in ${6:-0 1 2 3 4 5}; do
  n=$2-$3-$(($4 + i)); f=data/p3/$n.txt; [ -f $f ] && continue
  python3 tools/match.py $1/$2/engine $1/$3/engine --games 1000 --movetime 0.05 --jobs 4 --seed $(($4 + i)) --pgn $f.part > research/P3/match-$n.log 2>&1
  mv $f.part $f; git add research/P3 data/p3; (echo "P3: матч $2 - $3, часть $((i + 1)) из шести, 1000 партий"; echo; cat "$5") | git commit -q -F -; git push -q origin HEAD || true
done
[ $(ls data/p3/$2-$3-*.txt | wc -l) = 6 ] && python3 research/P3/matches.py $2-$3 | tee research/P3/$2-$3.txt

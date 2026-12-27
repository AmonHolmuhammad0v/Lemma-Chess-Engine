#!/bin/bash
# Шаги 4-5 протокола P1. run.sh ПАПКА_С_ВАРИАНТАМИ ФАЙЛ_С_ПОДПИСЬЮ_КОММИТА
set -e
cd "$(dirname "$0")/../.."; V=$1; export PYTHONDONTWRITEBYTECODE=1; mkdir -p data/p1
save() { git add -A research data/p1; (echo "$1"; cat "$SIG") | git commit -q -F -; echo "$(date -u +%H:%M) $1"; }
SIG=$2
if [ ! -f research/P1/control_a.sha256 ]; then
  ./selfplay data/p1/control_a.csv 12000 5000 4 2701; sha256sum data/p1/control_a.csv > research/P1/control_a.sha256; save "P1: контроль A создан, расчётов на нём не было"
fi
if [ ! -f research/P1/control_b.sha256 ]; then
  python3 research/P1/make_b.py ./engine data/p1/control_b.csv data/p1/control_b_games.txt; sha256sum data/p1/control_b*.* > research/P1/control_b.sha256; save "P1: контроль B создан, расчётов на нём не было"
fi
if [ ! -f research/P1/confirm.json ]; then
  python3 research/P1/features.py A data/p1/control_a.csv; python3 research/P1/features.py B data/p1/control_b.csv
  python3 research/P1/confirm.py > research/P1/confirm.txt 2>&1; save "P1: гипотезы 1-3, результат"
fi
for q in "sqrt linear 2711" "table sqrt 2721" "sqrt linear 2712" "table sqrt 2722" "sqrt linear 2713" "table sqrt 2723" "sqrt linear 2714" "table sqrt 2724"; do
  set -- $q; f=data/p1/$1-$2-$3.txt; [ -f $f ] && continue
  python3 tools/match.py $V/$1/engine $V/$2/engine --games 1000 --movetime 0.05 --jobs 4 --seed $3 --pgn $f > research/P1/match-$1-$2-$3.log 2>&1
  save "P1: матч $1 - $2, часть $3 из четырёх, 1000 партий"
done
python3 research/P1/matches.py sqrt-linear table-sqrt > research/P1/matches.txt; save "P1: гипотезы 4-5, итог матчей"
echo ВСЁ

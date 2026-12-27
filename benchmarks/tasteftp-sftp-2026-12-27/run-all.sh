#!/usr/bin/env bash
# 방향 · 파일 묶음마다: 제품별 예열 1회, 측정 5회. 회차마다 제품 순서를 한 칸씩 돌린다.
cd "$(dirname "$0")"; . ./env.sh
apps=(tasteftp filezilla winscp cyberduck)
for combo in "download big" "upload big" "download small" "upload small"; do
  for app in "${apps[@]}"; do BENCH_LABEL=warmup python bench.py $app $combo; done
  for r in 0 1 2 3 4; do
    for i in 0 1 2 3; do BENCH_LABEL=measure python bench.py ${apps[$(((r+i)%4))]} $combo; done
  done
done
echo ALL-DONE

#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
export MSYS_NO_PATHCONV=1
export ROUTE_W=2.0
export ROUTE_PASS0_EXPAND=1000000
export ROUTE_ITER_EXPAND=1500000,4000000,8000000
export ROUTE_ORDER=short
for b in 1 2 3 4; do
  mkdir -p .work_b05_fix_20261205/out/b$b
  nohup python -u .work_b05r_route_20261202/route_board.py \
      .work_b05_fix_20261205/dumps/b$b.json \
      .work_b05_fix_20261205/out/b$b \
      --step 10 --time 7200 --rounds 3 \
      > .work_b05_fix_20261205/out/b$b/route.log 2>&1 &
done
echo launched

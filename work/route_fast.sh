#!/bin/bash
# 快失败预算：每边最大 2M 展开，pass0 几秒就放弃；只为拿到一份完整计划。
# 用法: route_fast.sh <dump> <outdir>
cd /d/Document/tempPrj/74Series-CNN || exit 1
MSYS_NO_PATHCONV=1 ROUTE_W=2.0 ROUTE_ORDER=short ROUTE_MAX_EXPAND=2000000 \
  python -u .work_b05r_route_20261202/route_board.py "$1" "$2" --step 10 --time 1500 --rounds 2

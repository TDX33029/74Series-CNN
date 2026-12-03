#!/bin/sh
# keep the per-board clearance repair running while plans land
cd /d/Document/tempPrj/74Series-CNN || exit 1
export ROUTE_W=2.0 ROUTE_PASS0_EXPAND=250000 ROUTE_ORDER=short
export ROUTE_ITER_EXPAND=1000000,3000000,8000000
while true; do
  python -u .work_b05r_route_20261202/repair_worker.py --max-rounds 3 --time 1200 \
    >> .work_b05r_route_20261202/repair.log 2>&1
  sleep 90
done

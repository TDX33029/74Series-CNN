#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
P=tools/routing_batch/plans/B09-2_FC2/_runs
for k in 0 1 2 3 4 5 6 7; do
  python -I -u tools/routing_batch/_b092/router3.py \
    --board tools/routing_batch/applied/B09-2_FC2/_after_cleanup.json \
    --needs $P/needs_h$k.json --out $P/h8_$k.json \
    --extra 0.0 --max-states 3000000 --order asis --rounds 3 --rip-k 6 \
    > $P/h8_$k.log 2>&1 &
done
wait
for k in 0 1 2 3 4 5 6 7; do
  echo "=== h8_$k ==="
  grep -E "pass1|plan nets|wrote" $P/h8_$k.log | tail -2
done

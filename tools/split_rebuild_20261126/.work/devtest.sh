#!/bin/bash
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
W=d0489fea-92c4-4b20-a99a-39f289949ecb
i=0
while IFS='|' read -r u n k lc; do
  [ -z "$u" ] && continue
  i=$((i+1))
  y=$((1400 + i*60))
  out=$(MSYS_NO_PATHCONV=1 timeout 90 easyeda sch place --lib 0819f05c4eef4c71ace90d822a990e87 --uuid "$u" --x 200 --y $y --rotation 0 --designator "DT$i" --window $W 2>&1)
  if echo "$out" | grep -q '"ok": true'; then echo "OK   $n"; else echo "FAIL $n  <<<"; fi
  sleep 1
done < .work/devices.txt

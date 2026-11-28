#!/bin/bash
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
W=d0489fea-92c4-4b20-a99a-39f289949ecb
i=0
for row in "CD74HC74E|f017e985ca4d46cc97403cf6ffb571f1" "Res_0402|91a2612de3e3479bbbf64adbcfa73f93" "S8050|19cbdd966f174763acafb09641d60f4c" "SN74HC02N|9bda4f4b3fbe41b689cbb4f44f6e12fa" "SN74HC04N|f2c816c06698442a8439dbd93a667f68" "SN74HC08N|b10e8d402a8040fbb0d4d8acb8990111" "SN74HC86N|0d0c8f2aa8a04af8ba13e444b486633f"; do
  n=${row%%|*}; u=${row##*|}
  i=$((i+1))
  # wait for queue to drain
  for t in 1 2 3 4 5 6 7 8; do
    if MSYS_NO_PATHCONV=1 timeout 30 easyeda project info --window $W 2>&1 | grep -q '"ok": true'; then break; fi
    sleep 5
  done
  y=$((200 + i*80))
  out=$(MSYS_NO_PATHCONV=1 timeout 90 easyeda sch place --lib 0819f05c4eef4c71ace90d822a990e87 --uuid "$u" --x 900 --y $y --rotation 0 --designator "RT$i" --window $W 2>&1)
  if echo "$out" | grep -q '"ok": true'; then echo "OK   $n"; else echo "FAIL $n"; fi
done

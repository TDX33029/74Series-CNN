#!/bin/bash
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
OUT=../../.work_20261128/netlist_probe.tsv
: > "$OUT"
python -I - <<'PY' > ../../.work_20261128/pairs.txt
import json
rows=json.load(open('../../.work_20261128/board_pages.json',encoding='utf-8'))
for b,n,s,ps in rows:
    print(b, ps[0] if ps else '')
PY
while read board page; do
  if [ -z "$page" ]; then printf "%s\tNO_PAGE\n" "$board" >> "$OUT"; continue; fi
  r=$(MSYS_NO_PATHCONV=1 timeout 150 easyeda sch netlist --project 74CNN-BRD --doc "$page" 2>&1)
  if echo "$r" | grep -q "artifact saved"; then
    printf "%s\tOK\n" "$board" >> "$OUT"
  else
    msg=$(echo "$r" | grep -oE '"message":"[^"]*"|"message": "[^"]*"' | head -1)
    printf "%s\tFAIL\t%s\n" "$board" "$msg" >> "$OUT"
  fi
  sleep 3
done < ../../.work_20261128/pairs.txt
echo ALLDONE >> "$OUT"

#!/bin/bash
# 批量对账：逐板打开页 -> 导出网表 -> reconcile
set -u
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
OUT="../../.work_20261128/reconcile_all.tsv"
ENETDIR="../../.work_20261128/enets"
mkdir -p "$ENETDIR"
: > "$OUT"

python -I - > ../../.work_20261128/tasks.tsv <<'PY'
import json
rows=json.load(open('../../.work_20261128/board_pages.json',encoding='utf-8'))
for b,name,sch,ps in rows:
    print(b, name, ps[0] if ps else '')
PY

while read -r board bname page; do
  board=${board%$'\r'}; bname=${bname%$'\r'}; page=${page%$'\r'}
  [ -z "${page:-}" ] && { printf "%s\tNO_PAGE\n" "$board" >> "$OUT"; continue; }
  echo "[$board] page=$page" >&2

  # legacy connector from the authoritative netlist (J<digits> that is not J_B*)
  legacy=$(python -I - "$board" <<'PY'
import re,sys,os
b=sys.argv[1]
p=f"split_netlists/{b}.txt"
lines=open(p,encoding='utf-8',errors='replace').read().splitlines()
refs=[lines[i+1].strip() for i,l in enumerate(lines) if l.strip()=='DESIGNATOR' and i+1<len(lines)]
print(','.join(r for r in refs if re.match(r'^J\d+$',r) and not r.startswith('J_B')))
PY
)

  open_r=$(MSYS_NO_PATHCONV=1 timeout 120 easyeda doc open "$page" --project 74CNN-BRD 2>&1)
  if ! echo "$open_r" | grep -q "opened"; then
    printf "%s\tOPEN_FAIL\t%s\n" "$board" "$(echo "$open_r" | head -1)" >> "$OUT"
    sleep 4; continue
  fi

  nl_r=$(MSYS_NO_PATHCONV=1 timeout 200 easyeda sch netlist --project 74CNN-BRD --doc "$page" 2>&1)
  enet=$(echo "$nl_r" | grep -oE 'artifact saved: .*' | sed 's/artifact saved: //' | tr -d '\r')
  if [ -z "$enet" ] || [ ! -f "$enet" ]; then
    printf "%s\tNETLIST_FAIL\t%s\n" "$board" "$(echo "$nl_r" | grep -oE '"message": "[^"]*"' | head -1)" >> "$OUT"
    sleep 4; continue
  fi

  cp "$enet" "$ENETDIR/$board.enet"
  rec=$(cd "D:/Document/tempPrj/74Series-CNN" && python -I tools/split_rebuild_20261126/reconcile/reconcile.py --board "$board" --enet "$ENETDIR/$board.enet" --legacy "$legacy" 2>&1)
  printf "%s\t%s\t%s\n" "$board" "$(echo "$rec" | head -1)" "$legacy" >> "$OUT"
  sleep 3
done < ../../.work_20261128/tasks.tsv

echo ALLDONE >> "$OUT"

#!/bin/bash
# 全 48 板体检：逐板打开 -> 导出网表 -> audit
set -u
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
OUT="../../.work_20261128/audit_all.tsv"
ENETDIR="../../.work_20261128/enets2"
mkdir -p "$ENETDIR"
: > "$OUT"

python -I - > ../../.work_20261128/tasks2.tsv <<'PY'
import json
rows=json.load(open('../../.work_20261128/board_pages.json',encoding='utf-8'))
for b,name,sch,ps in rows:
    page = ps[0] if ps else ''
    print(f"{b}\t{name}\t{page}")
PY

while IFS=$'\t' read -r board bname page; do
  board=${board%$'\r'}; page=${page%$'\r'}
  if [ -z "${page:-}" ]; then printf "%s\tNO_PAGE\n" "$board" >> "$OUT"; continue; fi

  legacy=$(python -I - "$board" <<'PY'
import re,sys
b=sys.argv[1]
lines=open(f"split_netlists/{b}.txt",encoding='utf-8',errors='replace').read().splitlines()
refs=[lines[i+1].strip() for i,l in enumerate(lines) if l.strip()=='DESIGNATOR' and i+1<len(lines)]
has_new=any(r.startswith('J_B') for r in refs)
# only a legacy connector that coexists with its J_B* replacement is excludable
print(','.join(r for r in refs if re.match(r'^J\d+$',r) and not r.startswith('J_B')) if has_new else '')
PY
)

  MSYS_NO_PATHCONV=1 timeout 120 easyeda doc open "$page" --project 74CNN-BRD >/dev/null 2>&1
  nl_r=$(MSYS_NO_PATHCONV=1 timeout 200 easyeda sch netlist --project 74CNN-BRD --doc "$page" 2>&1)
  enet=$(echo "$nl_r" | grep -oE 'artifact saved: .*' | sed 's/artifact saved: //' | tr -d '\r')
  if [ -z "$enet" ] || [ ! -f "$enet" ]; then
    printf "%s\tNETLIST_FAIL\n" "$board" >> "$OUT"
    sleep 3; continue
  fi
  cp "$enet" "$ENETDIR/$board.enet"

  rec=$(cd "D:/Document/tempPrj/74Series-CNN" && python -I tools/split_rebuild_20261126/reconcile/audit.py --board "$board" --enet "$ENETDIR/$board.enet" --legacy "$legacy" 2>&1 | head -1)
  printf "%s\t%s\n" "$board" "$(echo "$rec" | sed "s/^$board: //")" >> "$OUT"
  sleep 2
done < ../../.work_20261128/tasks2.tsv

echo ALLDONE >> "$OUT"

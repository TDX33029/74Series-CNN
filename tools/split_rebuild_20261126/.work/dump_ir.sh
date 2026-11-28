#!/bin/bash
set -u
PROJ=55e025f4a40c4e6bbd30f7418396e7c3
OUT=.work/ir_new
mkdir -p $OUT
declare -A PAGES=(
 [B04-1_CONV1]="bc61960b1ca1663f 578445ee79b4265c"
 [B04-2_CONV1]=""
 [B04-3_CONV1]=""
 [B04-4_CONV1]="1257630ab7816e7d ae355fbe36d1f775"
 [B04-5_CONV1]=""
 [B04-6_CONV1]=""
)
for b in "${!PAGES[@]}"; do
  for p in ${PAGES[$b]}; do
    f=$OUT/${b}__${p}.json
    MSYS_NO_PATHCONV=1 easyeda sch connectivity --page $p --project $PROJ > $f 2>$OUT/${b}__${p}.err
    n=$(python -I -c "import json;d=json.load(open('$f',encoding='utf-8'));print(len(d.get('components') or []),len(d.get('nets') or []),len(d.get('connections') or []))" 2>/dev/null || echo ERR)
    echo "$b $p -> $n"
  done
done

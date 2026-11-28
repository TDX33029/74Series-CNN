#!/bin/bash
# 顺序执行 B04-2A 连接批次，出错即停
set -u
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
DIR="../../.work_20261128/a_batches"
LOG="../../.work_20261128/a_run.log"
: > "$LOG"

for f in $(ls "$DIR"/*.json | sort); do
  name=$(basename "$f")
  out=$(MSYS_NO_PATHCONV=1 timeout 700 easyeda sch autoconnect \
        --project 74CNN-BRD --doc e4620f23d743e5a7 \
        --spec "$DIR/$name" --json 2>&1)
  ok=$(echo "$out" | grep -oE '"ok": (true|false)' | head -1)
  suc=$(echo "$out" | grep -oE '"succeeded": \[' -A100 | grep -cE '"' )
  printf "%s\t%s\n" "$name" "$ok" >> "$LOG"
  echo "[$name] $ok" >&2
  case "$ok" in
    *true*) sleep 2 ;;
    *) echo "STOP at $name" >&2; echo "STOP at $name" >> "$LOG"
       echo "$out" | tail -30 >> "$LOG"; exit 1 ;;
  esac
done
echo ALLDONE >> "$LOG"

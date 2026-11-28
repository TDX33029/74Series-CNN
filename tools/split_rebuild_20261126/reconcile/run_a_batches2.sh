#!/bin/bash
# 顺序执行 B04-2A 连接批次；单批失败只记录，继续下一批
set -u
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
DIR="../../.work_20261128/a_batches"
LOG="../../.work_20261128/a_run2.log"
FAILED="../../.work_20261128/a_failed.txt"
: > "$LOG"
: > "$FAILED"

for f in $(ls "$DIR"/*.json | sort); do
  name=$(basename "$f")
  out=$(MSYS_NO_PATHCONV=1 timeout 700 easyeda sch autoconnect \
        --project 74CNN-BRD --doc e4620f23d743e5a7 \
        --spec "$DIR/$name" --json 2>&1)
  ok=$(echo "$out" | grep -oE '"ok": (true|false)' | head -1)
  case "$ok" in
    *true*)  printf "%s\tOK\n" "$name" >> "$LOG"; echo "[$name] OK" >&2 ;;
    *)       printf "%s\tFAIL\n" "$name" >> "$LOG"; echo "[$name] FAIL" >&2
             echo "$out" | grep -oE '"failed": \[[^]]*\]' >> "$FAILED"
             ;;
  esac
  sleep 2
done
echo ALLDONE >> "$LOG"

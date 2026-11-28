#!/bin/bash
# 用 sch connect 逐脚接（TSV: pin \t net \t kind \t direction \t offset）
set -u
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
TSV="$1"
LOG="${2:-../../.work_20261128/fix_connect.log}"
DOC=e4620f23d743e5a7
: > "$LOG"
while IFS=$'\t' read -r pin net kind dir off; do
  [ -z "$pin" ] && continue
  out=$(MSYS_NO_PATHCONV=1 timeout 150 easyeda sch connect \
        --project 74CNN-BRD --doc "$DOC" \
        --pin "$pin" --kind "$kind" --net "$net" \
        --direction "$dir" --offset "$off" 2>&1)
  ok=$(printf '%s' "$out" | grep -oE '"ok": (true|false)' | head -1)
  case "$ok" in
    *true*) printf '%s\tOK\n' "$pin" >> "$LOG" ;;
    *)      printf '%s\tFAIL\n' "$pin" >> "$LOG"
            printf '%s\n' "$out" | grep -oE '"(code|message)": "[^"]*"' | head -4 >> "$LOG" ;;
  esac
  sleep 1
done < "$TSV"
echo ALLDONE >> "$LOG"

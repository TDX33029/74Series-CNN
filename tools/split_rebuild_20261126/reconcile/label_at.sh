#!/bin/bash
# 在指定坐标贴网络标签（TSV: pin \t net \t x \t y）
set -u
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
TSV="$1"
LOG="${2:-../../.work_20261128/netflag.log}"
DOC=e4620f23d743e5a7
: > "$LOG"
while IFS=$'\t' read -r pin net x y; do
  [ -z "$pin" ] && continue
  out=$(MSYS_NO_PATHCONV=1 timeout 120 easyeda sch netflag \
        --project 74CNN-BRD --doc "$DOC" \
        --kind net_label --net "$net" --x "$x" --y "$y" 2>&1)
  ok=$(printf '%s' "$out" | grep -oE '"ok": (true|false)' | head -1)
  case "$ok" in
    *true*) printf '%s\t%s\tOK\n' "$pin" "$net" >> "$LOG" ;;
    *)      printf '%s\t%s\tFAIL\n' "$pin" "$net" >> "$LOG"
            printf '%s\n' "$out" | grep -oE '"(code|message)": "[^"]*"' | head -3 >> "$LOG" ;;
  esac
  sleep 1
done < "$TSV"
echo ALLDONE >> "$LOG"

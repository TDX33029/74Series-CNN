#!/bin/bash
# 逐板导出 .enet 快照，带自动重连与失败重试。
set -u
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
MAP="${1:-../../.work_20261128/board_pages.tsv}"
OUT="${2:-../../.work_20261128/enets}"
FILTER="${3:-}"
mkdir -p "$OUT"
LOG="$OUT/export.log"
touch "$LOG"

ensure_window() {
  for i in 1 2 3 4 5 6 7 8 9 10; do
    if ! MSYS_NO_PATHCONV=1 easyeda health 2>/dev/null | grep -q "没有 EasyEDA 窗口"; then
      return 0
    fi
    echo "  [wait] EDA 窗口未连接 ($i)" >&2
    sleep 10
  done
  return 1
}

do_open() {  # $1=pageUuid
  local uuid="$1" out
  out=$(MSYS_NO_PATHCONV=1 timeout 200 easyeda doc open "$uuid" --project 74CNN-BRD 2>&1)
  case "$out" in
    *'"ok": true'*) return 0 ;;
    *'no connected window'*) return 90 ;;
    *) printf '%s\n' "$out" | head -3 >&2; return 1 ;;
  esac
}

do_netlist() {  # $1=pageUuid -> prints path
  local uuid="$1" nl path
  nl=$(MSYS_NO_PATHCONV=1 timeout 260 easyeda sch netlist --project 74CNN-BRD --doc "$uuid" 2>&1)
  path=$(printf '%s' "$nl" | grep -oE '"path": "[^"]*\.enet"' | tail -1 | sed -e 's/^"path": "//' -e 's/"$//')
  if [ -z "$path" ]; then
    case "$nl" in
      *'no connected window'*) return 90 ;;
    esac
    return 1
  fi
  printf '%s' "$path" | sed -e 's/\\\\/\//g' -e 's/\\/\//g'
  return 0
}

while IFS=$'\t' read -r board schuuid pageuuid; do
  [ -z "$board" ] && continue
  if [ -n "$FILTER" ]; then
    case "$board" in *"$FILTER"*) ;; *) continue ;; esac
  fi
  [ -f "$OUT/$board.enet" ] && continue

  for attempt in 1 2 3; do
    ensure_window || { printf '%s\tNOWINDOW\n' "$board" >> "$LOG"; break; }
    do_open "$pageuuid"; rc=$?
    if [ "$rc" = "90" ]; then
      printf '%s\tRETRY_NOWINDOW\n' "$board" >> "$LOG"
      sleep 20; continue
    fi
    [ "$rc" != "0" ] && { printf '%s\tOPENFAIL\n' "$board" >> "$LOG"; break; }

    up=$(do_netlist "$pageuuid"); rc=$?
    if [ "$rc" = "90" ]; then
      printf '%s\tRETRY_NOWINDOW_NL\n' "$board" >> "$LOG"
      sleep 20; continue
    fi
    [ "$rc" != "0" ] && { printf '%s\tNLFAIL\n' "$board" >> "$LOG"; break; }

    if cp "$up" "$OUT/$board.enet" 2>/dev/null; then
      printf '%s\tOK\n' "$board" >> "$LOG"
    else
      printf '%s\tCOPYFAIL\t%s\n' "$board" "$up" >> "$LOG"
    fi
    break
  done
  sleep 1
done < "$MAP"
echo ALLDONE >> "$LOG"

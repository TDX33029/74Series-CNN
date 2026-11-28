#!/bin/bash
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
LIST=.work/to_delete.txt
LOG=.work/del_progress.log
J=.work/del_journal.txt
touch "$J"
restart_eda() {
  echo "[$(date +%H:%M:%S)] restart EDA" >> "$LOG"
  powershell -NoProfile -Command "Stop-Process -Name lceda-pro -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 4" >/dev/null 2>&1
  python -I -c "
import json
p=r'C:\Users\Lenovo\AppData\Local\LCEDA-Pro\window-state.json'
json.dump({'bounds':{'x':100,'y':60,'width':1600,'height':950},'maximized':False,'fullscreen':False},open(p,'w'))"
  ("/c/Program Files/lceda-pro/lceda-pro.exe" >/dev/null 2>&1 &)
  for i in $(seq 1 20); do
    sleep 6
    H=$(easyeda daemon health 2>/dev/null)
    if echo "$H" | grep -q "✓ connector"; then
      W=$(echo "$H" | grep -o '"windowId": *"[a-f0-9-]\{36\}"' | head -1 | grep -o '[a-f0-9-]\{36\}')
      if [ -n "$W" ]; then
        MSYS_NO_PATHCONV=1 easyeda project open --project-uuid 86c1d8c59be2462ebb49fab075a5c297 --window "$W" --allow-discard-unsaved >/dev/null 2>&1
        sleep 20
        echo "$W" > .work/win.txt
        echo "[$(date +%H:%M:%S)] EDA up win=$W" >> "$LOG"
        return 0
      fi
    fi
  done
  return 1
}
[ -s .work/win.txt ] || restart_eda
while read -r NAME; do
  [ -z "$NAME" ] && continue
  grep -qx "$NAME" "$J" && { echo "[skip] $NAME" >> "$LOG"; continue; }
  W=$(cat .work/win.txt)
  OUT=$(MSYS_NO_PATHCONV=1 timeout 300 easyeda board delete --name "$NAME" --window "$W" 2>&1)
  if echo "$OUT" | grep -q '"ok": true'; then
    echo "$NAME" >> "$J"
    echo "[ok] $NAME" >> "$LOG"
  else
    echo "[fail] $NAME :: $(echo "$OUT" | grep -o '"message": *"[^"]*"' | head -1)" >> "$LOG"
    restart_eda || { echo "[abort] EDA 无法恢复" >> "$LOG"; break; }
    W=$(cat .work/win.txt)
    OUT2=$(MSYS_NO_PATHCONV=1 timeout 300 easyeda board delete --name "$NAME" --window "$W" 2>&1)
    if echo "$OUT2" | grep -q '"ok": true'; then
      echo "$NAME" >> "$J"; echo "[ok-retry] $NAME" >> "$LOG"
    else
      echo "[FAIL2] $NAME" >> "$LOG"
    fi
  fi
done < "$LIST"
echo "DONE deleted=$(wc -l < "$J")/26" >> "$LOG"

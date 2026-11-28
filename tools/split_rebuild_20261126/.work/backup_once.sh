#!/bin/bash
# 单次备份尝试：重启 EDA -> 开工程 -> 立即 project export
cd "D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126"
TS=$(date +%Y%m%d_%H%M%S)
OUT="backup_epro2/74CNN-BRD_BEFORE_CLEANUP_$TS.epro2"
mkdir -p backup_epro2
powershell -NoProfile -Command "Stop-Process -Name lceda-pro -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 4"
python - <<'PY'
import json,os
p=r"C:\Users\Lenovo\AppData\Local\LCEDA-Pro\window-state.json"
json.dump({"bounds":{"x":100,"y":60,"width":1600,"height":950},"maximized":False,"fullscreen":False},open(p,"w"))
PY
"/c/Program Files/lceda-pro/lceda-pro.exe" >/dev/null 2>&1 &
for i in $(seq 1 16); do
  sleep 6
  if easyeda daemon health 2>/dev/null | grep -q "✓ connector"; then echo "connector up (${i}x6s)"; break; fi
done
W=$(easyeda daemon health 2>/dev/null | grep -o '"windowId": *"[a-f0-9-]\{36\}"' | head -1 | grep -o '[a-f0-9-]\{36\}')
echo "W=$W"
MSYS_NO_PATHCONV=1 easyeda project open --project-uuid 86c1d8c59be2462ebb49fab075a5c297 --window $W --allow-discard-unsaved >/dev/null 2>&1
for i in $(seq 1 12); do
  sleep 5
  if MSYS_NO_PATHCONV=1 easyeda project info --window $W 2>/dev/null | grep -q '"ok": true'; then echo "project open"; break; fi
done
sleep 25
echo "=== export ==="
MSYS_NO_PATHCONV=1 easyeda project export --project-uuid 86c1d8c59be2462ebb49fab075a5c297 --out "$OUT" --window $W 2>&1 | tail -6
ls -la "$OUT" 2>/dev/null && echo "BACKUP_OK $OUT"

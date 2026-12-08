#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
P=86c1d8c59be2462ebb49fab075a5c297
Q=f915e75a7ef6476a9362d994bfcd2727
export MSYS_NO_PATHCONV=1
hth(){ curl -s -m 8 http://127.0.0.1:60832/health 2>/dev/null | python -c "import sys,json;d=json.load(sys.stdin);print(len(d.get('windows') or []))" 2>/dev/null; }
memmb(){ powershell -NoProfile -Command "[int]((Get-Process lceda-pro | Sort-Object -Descending WorkingSet64 | Select-Object -First 1).WorkingSet64/1MB)" 2>/dev/null | tr -d '\r\n'; }
restart_eda(){
  echo "#### $(date +%H:%M:%S) 重启 EDA (windows=$(hth))"
  powershell -NoProfile -Command "taskkill /IM lceda-pro.exe /F" >/dev/null 2>&1; sleep 3
  powershell -NoProfile -Command "Start-Process 'C:\Program Files\lceda-pro\lceda-pro.exe'" >/dev/null 2>&1
  timeout 60 easyeda daemon start --background >/dev/null 2>&1
  for i in $(seq 1 24); do sleep 10; [ "$(hth)" = "1" ] && break; done
  W=$(curl -s -m 8 http://127.0.0.1:60832/health | python -c "import sys,json;print((json.load(sys.stdin).get('windows') or [{}])[0].get('windowId',''))" 2>/dev/null)
  for i in 1 2 3; do timeout 300 easyeda project open --project-uuid $P --window "$W" --allow-discard-unsaved --skip-version-check >/dev/null 2>&1 && break; sleep 15; done
  sleep 20
  echo "#### EDA 恢复 windows=$(hth) mem=$(memmb)MB"
}
run(){
  n=$(hth); [ "$n" = "1" ] || restart_eda
  m=$(memmb); [ -z "$m" ] && m=0
  if [ "$m" -gt 5000 ]; then echo "#### 内存 ${m}MB 偏高，先重启"; restart_eda; fi
  echo "=== $(date +%H:%M:%S) $1 start mem=$(memmb)MB"
  timeout 1200 python -u .work_b05r_route_20261202/pour_board.py "$2" ".work_route_20261205/pour_q4/$1" --project "$3" 2>&1 | grep -E "^  (project|L[0-9]+|rebuild|save|drc|connection)"
  echo "=== $(date +%H:%M:%S) $1 end   mem=$(memmb)MB windows=$(hth)"
  sleep 2
}
run B11-1_BUSFAB 5f343c18d39c83a3 $P
run B11-2_BUSFAB 2e26629e9e9ccc81 $P
run B12-2_HOSTIO 0a492c0aa955e7cc $P
run B12-3_HOSTIO 19fcdf94ef2e226b $P
run B01_SUPERVISOR 564310954c577de3 $P
run B04R_CONV1-1 e24a9142b0f38e03 $Q
run B04R_CONV1-3 6fe8357523c65649 $Q
run B04R_CONV1-4 76a12f9e9bce6469 $Q
run B04R_CONV1-6 9c7a15c5a39b6fee $Q
run B04R_CONV1-7 64bc482d19916713 $Q
run B04R_CONV1-9 7c0b6e54ace01c56 $Q
run B04R_CONV1-10 74a6e2263e1c025f $Q
run B04R_CONV1-11 59cd0b445c5584b0 $Q
echo "=== ALL DONE $(date +%H:%M:%S)"

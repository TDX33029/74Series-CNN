#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
P=86c1d8c59be2462ebb49fab075a5c297
Q=f915e75a7ef6476a9362d994bfcd2727
export MSYS_NO_PATHCONV=1

hth(){ curl -s -m 8 http://127.0.0.1:60832/health 2>/dev/null | python -c "import sys,json;d=json.load(sys.stdin);w=d.get('windows') or [];print(len(w))" 2>/dev/null; }
mem(){ powershell -NoProfile -Command "(Get-Process lceda-pro | Sort-Object -Descending WorkingSet64 | Select-Object -First 1).WorkingSet64" 2>/dev/null | tr -d '\r\n' ; }

ensure_eda(){
  local n=$(hth)
  [ "$n" = "1" ] && return 0
  echo "#### $(date +%H:%M:%S) 连接器掉线 (windows=$n)，重启 EDA"
  powershell -NoProfile -Command "taskkill /IM lceda-pro.exe /F" >/dev/null 2>&1
  sleep 3
  powershell -NoProfile -Command "Start-Process 'C:\Program Files\lceda-pro\lceda-pro.exe'" >/dev/null 2>&1
  timeout 60 easyeda daemon start --background >/dev/null 2>&1
  for i in $(seq 1 20); do sleep 10; [ "$(hth)" = "1" ] && break; done
  timeout 300 easyeda project open --project-uuid $P --allow-discard-unsaved --skip-version-check >/dev/null 2>&1
  for i in $(seq 1 12); do
    sleep 10
    c=$(timeout 200 easyeda doc ls 2>/dev/null | grep -c '^ *pcb')
    [ "$c" -gt 50 ] && { echo "#### EDA 恢复，pcb 页 $c"; return 0; }
  done
  echo "#### !! EDA 恢复失败"
  return 1
}

run(){
  ensure_eda || return 1
  echo "=== $(date +%H:%M:%S) $1 start  mem=$(( $(mem) / 1048576 ))MB"
  timeout 500 python -u .work_b05r_route_20261202/pour_board.py "$2" ".work_route_20261205/pour_q4/$1" --project "$3" 2>&1 | tail -4
  echo "=== $(date +%H:%M:%S) $1 end    mem=$(( $(mem) / 1048576 ))MB windows=$(hth)"
  sleep 3
}
run B03-6_MEMORY e4b2cb67c3463844 $P
run B03-7_MEMORY 046a237b7518687e $P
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

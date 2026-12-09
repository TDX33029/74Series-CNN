#!/bin/bash
# 残网批量：先等 B12-1 的写板收尾 → 并发布线 → 串行写板。
# 依据 K55/K94/K99：EDA 空闲时布线并发 3；写板期间并发必须 ≤1。
cd /d/Document/tempPrj/74Series-CNN || exit 1
export MSYS_NO_PATHCONV=1
LOG=.work_route_20261205/batch.log
echo "== batch start $(date +%H:%M:%S)" >> "$LOG"

wait_writer() {
  while powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object {\$_.CommandLine -like '*res_all.py apply*' -or \$_.CommandLine -like '*apply_nets.py*'} | Select-Object -First 1 -Quiet" >/dev/null 2>&1; do
    sleep 15
  done
}

echo "-- 等写板器退出 $(date +%H:%M:%S)" >> "$LOG"
sleep 30

SMALL="B08A_FC1_b5,B08A_FC1_b6,B08A_FC1_b7,B05A_POOL1_b1,B05A_POOL1_b4,B10A_ARGMAX_b1,B10A_ARGMAX_b3,B07A_POOL2_b4,B09A_FC2_b10,B09A_FC2_b6,B09A_FC2_b7,B09A_FC2_b8,B09A_FC2_b9,B09A_FC2_b2,B06A_CONV2_b3,B06A_CONV2_b5,B06A_CONV2_b6"
BIG="B04R_CONV1-2,B04R_CONV1-8,B09A_FC2_b5"

echo "-- route small (3 jobs) $(date +%H:%M:%S)" >> "$LOG"
python work/res_queue.py route --jobs 3 --time 2400 --boards "$SMALL" >> "$LOG" 2>&1
echo "-- route small done $(date +%H:%M:%S)" >> "$LOG"

echo "-- route big (3 jobs, 7200s) $(date +%H:%M:%S)" >> "$LOG"
python work/res_queue.py route --jobs 3 --time 7200 --boards "$BIG" >> "$LOG" 2>&1
echo "-- route big done $(date +%H:%M:%S)" >> "$LOG"

echo "-- apply serial $(date +%H:%M:%S)" >> "$LOG"
python work/res_queue.py apply >> "$LOG" 2>&1
echo "-- apply done $(date +%H:%M:%S)" >> "$LOG"

echo "== batch done $(date +%H:%M:%S)" >> "$LOG"

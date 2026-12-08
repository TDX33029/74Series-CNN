#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
export MSYS_NO_PATHCONV=1
BOARDS="B11-1_BUSFAB B11-2_BUSFAB B12-2_HOSTIO B03-2_MEMORY B03-5_MEMORY B03-6_MEMORY B03-7_MEMORY B01_SUPERVISOR B12-3_HOSTIO B03-8_MEMORY B13_LUT_REF B03-3_MEMORY B03-4_MEMORY B12-1_HOSTIO B03-1_MEMORY"

restart_daemon() {
  echo "   !! 重启 daemon $(date +%H:%M:%S)"
  easyeda daemon stop >/dev/null 2>&1
  sleep 2
  nohup easyeda daemon start >/dev/null 2>&1 &
  for i in $(seq 1 18); do
    sleep 10
    if easyeda health 2>/dev/null | grep -q 'connector 1 个窗口'; then
      echo "   daemon 已恢复 $(date +%H:%M:%S)"
      return 0
    fi
  done
  return 1
}

for b in $BOARDS; do
  LOG=".work_route_20261205/fin_$b.log"
  : > "$LOG"
  for pass in 1 2 3 4; do
    echo "########## $b pass$pass $(date +%H:%M:%S)"
    # 每轮最多 2 轮、每轮最多 10 个脚 —— 单次会话写入 ≤20 个孔，避免把宿主写死
    timeout 600 python work/power_finish.py "$b" --rounds 2 >> "$LOG" 2>&1
    if grep -qE 'connector did not respond|DISPATCH_FAILED|no window is connected|文档未就绪' "$LOG"; then
      restart_daemon || echo "   !! daemon 起不来"
    fi
    if grep -q '电源未连 {}' "$LOG"; then
      echo "   == $b 已清零"
      break
    fi
    # 若本轮完全没进展（没有新增孔）就没必要再试
    if ! grep -q '写入 孔' "$LOG"; then
      echo "   == $b 无进展，停止"
      break
    fi
  done
  tail -3 "$LOG"
done
echo "########## ALL DONE $(date +%H:%M:%S)"

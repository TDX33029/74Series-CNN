#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
export MSYS_NO_PATHCONV=1
BOARDS="B11-1_BUSFAB B11-2_BUSFAB B12-2_HOSTIO B03-2_MEMORY B03-5_MEMORY B03-6_MEMORY B03-7_MEMORY B01_SUPERVISOR B12-3_HOSTIO B03-8_MEMORY B13_LUT_REF B03-3_MEMORY B03-4_MEMORY B12-1_HOSTIO B03-1_MEMORY"

restart_daemon() {
  echo "!! 重启 daemon $(date +%H:%M:%S)"
  easyeda daemon stop >/dev/null 2>&1
  sleep 2
  nohup easyeda daemon start >/dev/null 2>&1 &
  for i in $(seq 1 15); do
    sleep 10
    if easyeda health 2>/dev/null | grep -q 'connector 1 个窗口'; then
      echo "   daemon 已恢复"
      return 0
    fi
  done
  return 1
}

for b in $BOARDS; do
  for attempt in 1 2; do
    echo "########## $b try$attempt $(date +%H:%M:%S)"
    timeout 720 python work/power_finish.py "$b" --rounds 4 > ".work_route_20261205/fin_$b.log" 2>&1
    if grep -qE 'connector did not respond|DISPATCH_FAILED|文档未就绪' ".work_route_20261205/fin_$b.log" && [ $attempt -eq 1 ]; then
      echo "  -> 连接器异常，重启 daemon 后重试"
      restart_daemon || echo "  !! daemon 起不来"
      continue
    fi
    break
  done
  tail -6 ".work_route_20261205/fin_$b.log"
done
echo "########## ALL DONE $(date +%H:%M:%S)"

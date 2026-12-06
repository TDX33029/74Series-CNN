#!/bin/bash
# 写板器退出后自动接力：导出 B05~B10 最新网表（串行持锁，不抢 EDA）
cd /d/Document/tempPrj/74Series-CNN
export MSYS_NO_PATHCONV=1
LOG=.work_route_20261205/netlist_export.log
{
  echo "=== $(date '+%F %T') 等写板器退出（writer.pid 消失）==="
  # 以 writer.pid 为唯一判据：它消失就说明没有任何写板器占 EDA
  until [ ! -f .work_route_20261205/writer.pid ]; do sleep 30; done
  echo "=== $(date '+%F %T') 写板器已退出，开始导网表 ==="
  python work/export_netlists_b05_b10.py
  rc=$?
  # 建 LATEST 指针，方便随时定位最新一份
  latest=$(ls -1d netlists/*-B05-B10-latest 2>/dev/null | tail -1)
  if [ -n "$latest" ]; then
    rm -f netlists/LATEST 2>/dev/null
    ln -s "$(basename "$latest")" netlists/LATEST 2>/dev/null || \
      echo "$latest" > netlists/LATEST.txt
    echo "LATEST -> $latest"
  fi
  echo "=== rc=$rc $(date '+%F %T') ==="
} > "$LOG" 2>&1
echo "NETLIST_EXPORT_DONE $(date '+%F %T') rc=$rc" >> "$LOG"

#!/bin/bash
# 电源收尾：**一个宿主会话 = 一块板**。
# 依据 easyeda-agent skill  references/environment-setup.md#写入超时与宿主写通道卡住（#317）：
#   单会话累计数百次写入后，写调用不再返回（读还正常），重启 daemon/连接器无效，
#   只有重启 EasyEDA 宿主能恢复；小批次/限速不是已验证的修复。
# 所以每块板做完就：save（脚本内部）→ 重启宿主 → 回读 → 下一块。
cd /d/Document/tempPrj/74Series-CNN
export MSYS_NO_PATHCONV=1
BOARDS="B11-1_BUSFAB B11-2_BUSFAB B12-2_HOSTIO B03-2_MEMORY B03-5_MEMORY B03-6_MEMORY B03-7_MEMORY B01_SUPERVISOR B12-3_HOSTIO B03-8_MEMORY B13_LUT_REF B03-3_MEMORY B03-4_MEMORY B12-1_HOSTIO B03-1_MEMORY"

host_restart() {
  echo "   -- 重启宿主 $(date +%H:%M:%S)"
  timeout 400 python tools/eda_recover.py --force-recover >/dev/null 2>&1
  for i in $(seq 1 24); do
    if easyeda health 2>/dev/null | grep -q 'connector 1 个窗口'; then
      echo "   -- 宿主就绪 $(date +%H:%M:%S)"
      return 0
    fi
    sleep 10
  done
  return 1
}

for b in $BOARDS; do
  LOG=".work_route_20261205/fin_$b.log"
  : > "$LOG"
  for pass in 1 2; do
    echo "########## $b pass$pass $(date +%H:%M:%S)"
    timeout 600 python work/power_finish.py "$b" --rounds 2 >> "$LOG" 2>&1
    if grep -q '电源未连 {}' "$LOG"; then
      echo "   == $b 已清零"
      break
    fi
    if ! grep -q '写入 ' "$LOG"; then
      echo "   == $b 本轮无写入，停止"
      break
    fi
    host_restart || echo "   !! 宿主起不来"
  done
  tail -2 "$LOG"
  # 每块板一个干净会话
  host_restart || echo "   !! 宿主起不来"
done
echo "########## ALL DONE $(date +%H:%M:%S)"

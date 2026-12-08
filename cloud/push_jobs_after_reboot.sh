#!/bin/bash
# 重启后把两类任务推上云（幂等，可重复执行）
#
#   bash cloud/push_jobs_after_reboot.sh signal    # 10 块残网板：重布
#   bash cloud/push_jobs_after_reboot.sh power     # 电源缝合规划（喂 dump+drc 目录）
#   bash cloud/push_jobs_after_reboot.sh status    # 看远端队列
#
# 前提：
#   signal —— .work_route_20261205/dumps/<board>.json 必须是**重启后重新导出的**
#             （旧 dump 缺今天刚缝的电源铜，会按旧铜布线 → 写进去撞 DRC）
#   power  —— .work_route_20261205/q4_power/<board>/dump_clean_0.json + drc_0.json
set -uo pipefail
cd "$(dirname "$0")/.."

HOST=xc7a75t@cancon.hpccube.com
PORT=65023
KEY=~/.ssh/cancon_rsa
SSH="ssh -i $KEY -p $PORT -o StrictHostKeyChecking=no"
SCP="scp -i $KEY -P $PORT -o StrictHostKeyChecking=no"
R=/public/home/xc7a75t/pcbroute

SIGNAL_BOARDS="B01_SUPERVISOR,B03-2_MEMORY,B03-3_MEMORY,B04R_CONV1-2,B04R_CONV1-5,B04R_CONV1-8,B06A_CONV2_b8,B08A_FC1_b5,B08A_FC1_b6,B09A_FC2_b5"

case "${1:-}" in
signal)
  echo "== 1) 上传 dump（必须是重启后新导出的）=="
  for b in ${SIGNAL_BOARDS//,/ }; do
    f=.work_route_20261205/dumps/$b.json
    [ -f "$f" ] || { echo "MISSING $f"; exit 2; }
    $SCP "$f" "$HOST:$R/job/dumps/$b.json" || exit 3
    echo "  up $b"
  done
  echo "== 2) 提交布线作业 =="
  $SSH "cd $R/job && BOARDS='$SIGNAL_BOARDS' sbatch --export=ALL,BOARDS='$SIGNAL_BOARDS' $R/run.slurm" || exit 4
  ;;
power)
  D=.work_route_20261205/q4_power
  [ -d "$D" ] || { echo "MISSING $D"; exit 2; }
  $SSH "mkdir -p $R/job/power_dumps $R/job/power_drc $R/job/power_out"
  echo "== 1) 上传 dump_clean + drc =="
  for b in $(ls "$D"); do
    [ -f "$D/$b/dump_clean_0.json" ] && $SCP "$D/$b/dump_clean_0.json" "$HOST:$R/job/power_dumps/$b.json"
    [ -f "$D/$b/drc_0.json" ] && $SCP "$D/$b/drc_0.json" "$HOST:$R/job/power_drc/$b.json"
    echo "  up $b"
  done
  echo "== 2) 提交电源规划作业 =="
  $SSH "cd $R/job && sbatch --export=ALL $R/run_power.slurm" || exit 4
  ;;
status)
  $SSH "squeue -u \$USER; echo ---; ls -lt $R/job/out | head -5; ls -lt $R/job/power_out 2>/dev/null | head -5"
  ;;
*)
  sed -n '2,12p' "$0"; exit 1;;
esac

#!/bin/bash
#SBATCH --job-name=pcbpwrq4
#SBATCH --partition=kshdtest01
#SBATCH --account=xc7a75t
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=28000M
#SBATCH --time=1-00:00:00
#SBATCH --output=/public/home/xc7a75t/pcbroute/pwrq4-%j.out
#SBATCH --error=/public/home/xc7a75t/pcbroute/pwrq4-%j.err

# 电源缝合规划作业（纯离线，不碰 EDA）
# 输入：~/pcbroute/job/power_dumps/<board>.json（dump_clean）
#       ~/pcbroute/job/power_drc/<board>.json（pcb drc --json 输出）
# 输出：~/pcbroute/job/power_out/<board>.json（新增短线+过孔计划）
set -uo pipefail

VENV=/public/home/xc7a75t/venv
export LD_LIBRARY_PATH=/public/software/Biosoft/python3.9.6-gcc485/lib:${LD_LIBRARY_PATH:-}
cd /public/home/xc7a75t/pcbroute/job || { echo "!! 目录不存在"; exit 1; }

BOARDS="${BOARDS:-}"
WORKERS="${WORKERS:-7}"
RADIUS="${RADIUS:-520}"

ARGS=(--dir power_dumps --drc power_drc --out power_out --workers "$WORKERS" --radius "$RADIUS")
if [ -n "$BOARDS" ]; then
  ARGS+=(--boards "$BOARDS")
fi

echo "=== 电源规划开始 $(date '+%F %T')  boards=${BOARDS:-ALL}  radius=$RADIUS ==="
timeout --signal=TERM --kill-after=120 20h "$VENV/bin/python" -u run_power.py "${ARGS[@]}"
rc=$?
echo "=== 结束 $(date '+%F %T') rc=$rc ==="
exit $rc

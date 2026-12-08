#!/bin/bash
#SBATCH --job-name=pcbq4
#SBATCH --partition=kshdtest01
#SBATCH --account=xc7a75t
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=28000M
#SBATCH --time=1-00:00:00
#SBATCH --output=/public/home/xc7a75t/pcbroute/q4-%j.out
#SBATCH --error=/public/home/xc7a75t/pcbroute/q4-%j.err

# 小规格版：分区常态只剩 2/4/8 核碎片，16 核作业会长期 PENDING。
set -uo pipefail

VENV=/public/home/xc7a75t/venv
export LD_LIBRARY_PATH=/public/software/Biosoft/python3.9.6-gcc485/lib:${LD_LIBRARY_PATH:-}
export ROUTE_VIA_PAD_INFLATE="${ROUTE_VIA_PAD_INFLATE:-20}"
export PCBSEEDS="${PCBSEEDS:-/public/home/xc7a75t/pcbroute/job/seeds_q4}"
cd /public/home/xc7a75t/pcbroute/job || { echo "!! 目录不存在"; exit 1; }

BOARDS="${BOARDS:-}"
WORKERS="${WORKERS:-7}"
TIME_CAP="${TIME_CAP:-7200}"
ROUNDS="${ROUNDS:-3}"

echo "=== 作业开始 $(date '+%F %T')  boards=${BOARDS:-ALL} workers=$WORKERS ==="
ARGS=(--workers "$WORKERS" --time "$TIME_CAP" --rounds "$ROUNDS" --resume)
if [ -n "$BOARDS" ]; then
  ARGS+=(--boards "$BOARDS")
else
  ARGS+=(--all)
fi
timeout --signal=TERM --kill-after=300 22h "$VENV/bin/python" -u run_cloud.py "${ARGS[@]}"
rc=$?
echo "=== 结束 $(date '+%F %T') rc=$rc ==="
exit $rc

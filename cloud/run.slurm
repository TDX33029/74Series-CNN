#!/bin/bash
#SBATCH --job-name=pcbroute
#SBATCH --partition=kshdtest01
#SBATCH --account=xc7a75t
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=56000M
#SBATCH --time=3-00:00:00
#SBATCH --output=/public/home/xc7a75t/pcbroute/slurm-%j.out
#SBATCH --error=/public/home/xc7a75t/pcbroute/slurm-%j.err

# HPCC 集群布线作业（2026-12-06 实测事实）
#   * 账户类型 **共享型**：199 节点 6368 核里常态只有 ~100~150 核空闲，
#     且分散在各 MIXED 节点上（最大单块空闲 8~16 核）。
#   * 集群 `PrivateData=jobs` ⇒ `squeue` 只能看到自己的作业，
#     `sinfo` 才是全局真实占用。**不要用 squeue 判断"有没有人排队"**。
#   * 提交必须带 `#SBATCH --account=xc7a75t`，否则报
#     `Invalid account or account/partition combination`（会静默提交失败）。
#   * 配额：单用户最多 20 个运行/提交作业 ⇒ 想多拿核就**多提交几个作业**，
#     而不是单个作业要满节点（满节点请求会长期 PENDING）。
#   * 每作业 16 核 / 56 GB / 并发 15 是实测能排上的规格（8/16 核均 15s 内调度）。
#
# 提交：  sbatch ~/pcbroute/run.slurm
# 状态：  squeue -u $USER   （只显示自己，正常）
# 日志：  tail -f ~/pcbroute/slurm-<jobid>.out
# 取消：  scancel <jobid>

set -uo pipefail

VENV=/public/home/xc7a75t/venv
export LD_LIBRARY_PATH=/public/software/Biosoft/python3.9.6-gcc485/lib:${LD_LIBRARY_PATH:-}
export PCBROUTE_PYTHON=$VENV/bin/python
# 🚨 2026-12-06 实测修正：连接器焊盘 50mil 宽 / 100mil 节距 ⇒ 缝只有 50mil。
# 默认 VIA_PAD_INFLATE=30 要求过孔中心离焊盘 30mil，50-60<0 ⇒ 焊盘旁根本打不了孔换层，
# 表现为「连接器↔器件」类网必然失败（占全部残余失败网 49.4%）。
# 真实规则下限 = VIA_R(12.01) + PAD_CLR(5.98) = 17.99，取 20 留 2mil 余量。
# 定点验证：B06A_CONV2_b7 起始 10 个失败网，30 → 仍 10；20 → **0**。
export ROUTE_VIA_PAD_INFLATE="${ROUTE_VIA_PAD_INFLATE:-20}"

cd /public/home/xc7a75t/pcbroute/job || { echo "!! 目录不存在"; exit 1; }

echo "=== 作业开始 $(date '+%F %T') ==="
echo "节点 $(hostname)   核数 $(nproc)   内存 $(free -g | awk '/^Mem:/{print $2}') GB"
echo "解释器 $($VENV/bin/python -V 2>&1)"
$VENV/bin/python -c 'import numpy,scipy;print("numpy",numpy.__version__,"scipy",scipy.__version__)'

WORKERS="${WORKERS:-15}"
TIME_CAP="${TIME_CAP:-7200}"
ROUNDS="${ROUNDS:-3}"
BOARDS="${BOARDS:-}"          # 空=全部；可 export BOARDS=B08A_FC1_b3,B06A_CONV2_b2

echo "并发 $WORKERS  每块 --time $TIME_CAP --rounds $ROUNDS  boards=${BOARDS:-ALL}"
echo

ARGS=(--workers "$WORKERS" --time "$TIME_CAP" --rounds "$ROUNDS" --resume)
if [ -n "$BOARDS" ]; then
  ARGS+=(--boards "$BOARDS")
else
  ARGS+=(--all)
fi

# 外层看门狗：作业总时长上限 70 小时（略小于 3 天配额），防止个别板卡死拖垮整个作业
timeout --signal=TERM --kill-after=300 70h \
  "$VENV/bin/python" -u run_cloud.py "${ARGS[@]}"
rc=$?

echo
echo "=== 作业结束 $(date '+%F %T')  rc=$rc ==="
exit $rc
